//! Cliente de control local v1. Solo se contacta con el enlace heredado.
pub mod control;
use serde_json::{Value, json};
use std::io::{self, BufRead, BufReader, Read, Write};
use std::os::unix::{
    fs::{FileTypeExt, MetadataExt},
    net::UnixStream,
};
use std::{env, fs, path::Path, time::Duration};

const LIMIT: u64 = 256 * 1024;
type Error = (&'static str, Option<String>);
type Result<T> = std::result::Result<T, Error>;
const OFFLINE: Error = ("offline", None);
fn invalid(key: &str) -> Error {
    ("invalid", Some(key.into()))
}

fn validate(schema: &Value, args: &Value) -> Result<()> {
    let fields = args.as_object().ok_or_else(|| invalid("args"))?;
    for key in schema["required"].as_array().unwrap() {
        let key = key.as_str().unwrap();
        if !fields.contains_key(key) {
            return Err(invalid(key));
        }
    }
    for (key, value) in fields {
        let rule = &schema["properties"][key];
        if rule.is_null() {
            return Err(invalid("args"));
        }
        let valid = match rule["type"].as_str() {
            Some("integer") => value.is_i64() || value.is_u64(),
            Some("boolean") => value.is_boolean(),
            Some("array") => value.as_array().is_some_and(|a| {
                a.iter().all(|item| {
                    item.as_str()
                        .is_some_and(|s| !s.is_empty() && !s.contains('\0'))
                })
            }),
            _ => value.as_str().is_some_and(|s| {
                !s.contains('\0')
                    && (!s.is_empty()
                        || matches!(key.as_str(), "ref" | "query" | "font" | "description"))
            }),
        };
        if !valid || rule["enum"].as_array().is_some_and(|a| !a.contains(value)) {
            return Err(invalid(key));
        }
    }
    Ok(())
}

fn request(args: &[&str], protocol: &Value) -> Result<Value> {
    let mut body = Value::Null;
    if matches!(args, ["run", ..] | ["schedule", "create", ..]) {
        let mut bytes = Vec::new();
        io::stdin()
            .take(LIMIT + 1)
            .read_to_end(&mut bytes)
            .map_err(|_| OFFLINE)?;
        if bytes.len() as u64 > LIMIT {
            return Err(invalid("args"));
        }
        body = serde_json::from_slice(&bytes).map_err(|_| invalid("args"))?;
    }
    let mut req =
        match args {
            [cmd @ ("context" | "actions")] => json!({"command":cmd}),
            ["status", id] => json!({"command":"status","id":id}),
            ["run", action] => json!({"command":"run","action":action,"args":body}),
            ["schedule", "list"] => json!({"command":"schedule.list"}),
            ["schedule", verb @ ("show" | "cancel"), id] => {
                json!({"command":format!("schedule.{verb}"),"id":id})
            }
            ["schedule", "create"] if body.is_object() && body.get("command").is_none() => {
                if body.get("version").is_some_and(|v| v != 1) {
                    return Err(("version", None));
                }
                for key in ["action", "args", "key", "at"] {
                    if body.get(key).is_none() {
                        return Err(invalid(key));
                    }
                }
                if body.as_object().unwrap().keys().any(|key| {
                    !matches!(key.as_str(), "version" | "action" | "args" | "key" | "at")
                }) {
                    return Err(invalid("args"));
                }
                body["command"] = json!("schedule.create");
                body
            }
            _ => return Err(invalid("command")),
        };
    req["version"] = json!(1);
    for key in ["id", "action", "key", "at"] {
        if req.get(key).is_some_and(|v| {
            !v.as_str()
                .is_some_and(|s| !s.is_empty() && !s.contains('\0'))
        }) {
            return Err(invalid(key));
        }
    }
    if let Some(action) = req["action"].as_str() {
        let args = &req["args"];
        if !args.is_object() {
            return Err(invalid("args"));
        }
        let schema = protocol["actions"].get(action).ok_or(("action", None))?;
        validate(schema, args)?;
        if args.get("status").is_some() && args["filter"] != "changes" {
            return Err(invalid("status"));
        }
        match action {
            "terminal.input" | "clipboard.paste" | "plan.attach" => {
                let (a, b) = match action {
                    "terminal.input" => ("key", "text"),
                    "clipboard.paste" => ("session", "field"),
                    _ => ("path", "index"),
                };
                if args.get(a).is_some() == args.get(b).is_some() {
                    return Err(invalid(&format!("{a}/{b}")));
                }
            }
            "clipboard.copy" => {
                let source = args["source"].as_str().unwrap();
                for (key, needed) in [
                    ("entry", "document"),
                    ("document", "document"),
                    ("session", "terminal"),
                ] {
                    if args.get(key).is_some() != (source == needed) {
                        return Err(invalid("source"));
                    }
                }
            }
            _ => (),
        }
    }
    Ok(req)
}

fn private(path: &Path, socket: bool) -> io::Result<()> {
    let dir = path
        .parent()
        .ok_or(io::ErrorKind::InvalidInput)?
        .symlink_metadata()?;
    let file = path.symlink_metadata()?;
    let uid = rustix::process::getuid().as_raw();
    if dir.uid() != uid
        || file.uid() != uid
        || !dir.is_dir()
        || dir.mode() & 0o7777 != 0o700
        || file.mode() & 0o7777 != 0o600
        || !(if socket {
            file.file_type().is_socket()
        } else {
            file.is_file()
        })
    {
        return Err(io::ErrorKind::PermissionDenied.into());
    }
    Ok(())
}

fn send(req: Value) -> Result<Value> {
    let link = env::var_os("TRAMA_AGENT_LINK").ok_or(OFFLINE)?;
    let link = Path::new(&link);
    private(link, false).map_err(|_| OFFLINE)?;
    let data = fs::read_to_string(link).map_err(|_| OFFLINE)?;
    let lines: Vec<_> = data.lines().collect();
    let [address, token] = lines.as_slice() else {
        return Err(OFFLINE);
    };
    private(Path::new(address), true).map_err(|_| OFFLINE)?;
    let mut socket = UnixStream::connect(address).map_err(|_| OFFLINE)?;
    let timeout = Some(Duration::from_secs(10));
    socket.set_read_timeout(timeout).map_err(|_| OFFLINE)?;
    socket.set_write_timeout(timeout).map_err(|_| OFFLINE)?;
    let mut packet = json!([token, req]).to_string();
    if packet.len() as u64 > LIMIT {
        return Err(invalid("args"));
    }
    packet.push('\n');
    socket.write_all(packet.as_bytes()).map_err(|_| OFFLINE)?;
    let mut reply = String::new();
    BufReader::new(socket)
        .read_line(&mut reply)
        .map_err(|_| OFFLINE)?;
    serde_json::from_str(&reply).map_err(|_| OFFLINE)
}

pub fn run(args: &[String]) -> i32 {
    let english = env::var("TRAMA_AGENT_LANGUAGE").as_deref() == Ok("en");
    let protocol: Value = serde_json::from_str(include_str!("protocol.json")).unwrap();
    let args: Vec<_> = args.iter().map(String::as_str).collect();
    let response = |status| json!({"version":1,"id":uuid::Uuid::new_v4().to_string().replace('-',""),"target":null,"status":status});
    let result = if matches!(args.as_slice(), [] | ["help" | "--help"]) {
        let mut value = response("succeeded");
        value["data"] = json!({"help":if english{include_str!("../../../panel/skills/en/trama/SKILL.md")}else{include_str!("../../../panel/skills/es/trama/SKILL.md")}});
        value
    } else {
        request(&args, &protocol)
            .and_then(send)
            .unwrap_or_else(|(code, field)| {
                let mut value = response("failed");
                value["error"] =
                    json!({"code":code,"message":protocol["errors"][code][usize::from(english)]});
                if let Some(key) = field {
                    value["error"]["field"] = json!(key)
                }
                value
            })
    };
    println!("{result}");
    i32::from(result["status"] == "failed")
}
