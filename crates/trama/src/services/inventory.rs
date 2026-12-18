use std::{
    collections::BTreeMap,
    env, fs,
    os::unix::fs::MetadataExt,
    process::{Command, Stdio},
};
use trama_storage::Result;

#[derive(Clone, Debug, Eq, PartialEq, Ord, PartialOrd)]
pub struct Endpoint(pub u16, pub String, pub String);
impl std::fmt::Display for Endpoint {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        write!(f, "{}:{} {}", self.2, self.0, self.1)
    }
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Owner {
    pub name: String,
    pub pid: i32,
    pub start: Option<u64>,
}
impl Owner {
    pub fn read(name: &str, pid: i32) -> Self {
        let dir = format!("/proc/{pid}");
        let start = (|| {
            if pid <= 1 || fs::metadata(&dir).ok()?.uid() != rustix::process::geteuid().as_raw() {
                return None;
            }
            let stat = fs::read_to_string(format!("{dir}/stat")).ok()?;
            let (prefix, fields) = stat.rsplit_once(") ")?;
            if prefix.split_once('(')?.1 != name {
                return None;
            }
            fields.split_whitespace().nth(19)?.parse().ok()
        })();
        Self {
            name: name.into(),
            pid,
            start,
        }
    }
}
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Listener {
    pub owners: Vec<Owner>,
    pub unknown: bool,
}
pub type Ports = BTreeMap<Endpoint, Listener>;
fn command(args: &[&str]) -> Result<String> {
    let output = Command::new("timeout")
        .args(args)
        .stdin(Stdio::null())
        .output()?;
    if !output.status.success() || !output.stderr.is_empty() {
        return Err("Service".into());
    }
    Ok(String::from_utf8(output.stdout)?
        .trim_end_matches('\n')
        .to_owned())
}
pub fn ports() -> Result<Ports> {
    let mut rows = Ports::new();
    for line in command(&["4", "ss", "-H", "-lntup"])?.lines() {
        let fields = line.split_whitespace().collect::<Vec<_>>();
        if fields.len() < 6 || !matches!(fields[0], "tcp" | "udp") {
            return Err("ss".into());
        }
        let (host, port) = fields[4].rsplit_once(':').ok_or("ss")?;
        let row = rows
            .entry(Endpoint(
                port.parse()?,
                fields[0].to_uppercase(),
                host.into(),
            ))
            .or_default();
        let mut count = 0;
        for fragment in line.split("(\"").skip(1) {
            let (name, rest) = fragment.split_once("\",pid=").ok_or("ss")?;
            let pid = rest.split(',').next().ok_or("ss")?.parse()?;
            if !row.owners.iter().any(|o| o.pid == pid) {
                row.owners.push(Owner::read(name, pid))
            }
            count += 1
        }
        row.unknown |= count == 0 || count != line.matches("pid=").count();
    }
    Ok(rows)
}
#[derive(Clone, Debug, PartialEq)]
pub struct Engine {
    host: String,
    id: String,
    option: String,
    value: String,
}
impl Engine {
    pub fn local(&self) -> bool {
        self.host.starts_with("unix://")
    }
    pub fn run(&self, args: &[&str]) -> Result<String> {
        let mut cmd = vec![
            if args.first() == Some(&"stop") {
                "15"
            } else {
                "5"
            },
            "docker",
            &self.option,
            &self.value,
        ];
        cmd.extend(args);
        command(&cmd)
    }
    pub fn read() -> Result<Self> {
        let context = env::var("DOCKER_CONTEXT").unwrap_or_default();
        let (option, value, host) = if context.is_empty()
            && let Ok(host) = env::var("DOCKER_HOST")
            && !host.is_empty()
        {
            ("--host", host.clone(), host)
        } else {
            let name = if context.is_empty() {
                command(&["5", "docker", "context", "show"])?
            } else {
                context
            };
            if name.starts_with('-') || name.is_empty() {
                return Err("Docker".into());
            }
            let host = command(&[
                "5",
                "docker",
                "context",
                "inspect",
                &name,
                "--format",
                "{{.Endpoints.docker.Host}}",
            ])?;
            ("--context", name, host)
        };
        let mut engine = Self {
            option: option.into(),
            value,
            host,
            id: String::new(),
        };
        engine.id = engine.run(&["info", "--format", "{{.ID}}"])?;
        if engine.host.is_empty() || engine.id.is_empty() || engine.id == "<no value>" {
            return Err("Docker".into());
        }
        Ok(engine)
    }
}
#[derive(Clone, Debug, PartialEq)]
pub struct Container {
    pub id: String,
    pub name: String,
    pub image: String,
    pub mapping: String,
    pub started: String,
    pub remove: bool,
    pub published: Vec<Endpoint>,
}
#[derive(Default)]
pub struct Docker {
    pub engine: Option<Engine>,
    pub rows: Vec<(Container, String)>,
}
fn bindings(text: &str) -> Result<Vec<Endpoint>> {
    let ports: serde_json::Value = serde_json::from_str(text)?;
    let mut list = vec![];
    if !ports.is_null() {
        for (dst, addresses) in ports.as_object().ok_or("ports")? {
            if addresses.is_null() {
                continue;
            }
            for a in addresses.as_array().ok_or("bindings")? {
                let host = a["HostIp"].as_str().ok_or("ip")?;
                list.push(Endpoint(
                    a["HostPort"].as_str().ok_or("port")?.parse()?,
                    dst.rsplit_once('/').ok_or("protocol")?.1.to_uppercase(),
                    if host.contains(':') {
                        format!("[{host}]")
                    } else {
                        host.into()
                    },
                ))
            }
        }
    }
    list.sort();
    Ok(list)
}
pub fn docker() -> Result<Docker> {
    let engine = Engine::read().ok();
    let args = [
        "ps",
        "--no-trunc",
        "--format",
        "{{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}",
    ];
    let output = if let Some(e) = &engine {
        e.run(&args)?
    } else {
        command(&[&["5", "docker"][..], &args].concat())?
    };
    let mut rows = vec![];
    for line in output.lines() {
        let fields = line.split('\t').collect::<Vec<_>>();
        let [id, name, image, status, mapping] = fields.as_slice() else {
            return Err("Docker".into());
        };
        if id.len() != 64 || !id.bytes().all(|b| b.is_ascii_hexdigit()) {
            return Err("Docker".into());
        }
        rows.push((
            Container {
                id: id.to_string(),
                name: name.to_string(),
                image: image.to_string(),
                mapping: mapping.to_string(),
                started: String::new(),
                remove: false,
                published: vec![],
            },
            status.to_string(),
        ))
    }
    if let Some(e) = &engine
        && !rows.is_empty()
    {
        let mut args = vec![
            "inspect",
            "--type",
            "container",
            "--format",
            "{{.Id}}\t{{.State.StartedAt}}\t{{.HostConfig.AutoRemove}}\t{{json .NetworkSettings.Ports}}",
        ];
        args.extend(rows.iter().map(|(c, _)| c.id.as_str()));
        if let Ok(details) = e.run(&args) {
            for line in details.lines() {
                if let [id, start, remove, ports] = line.split('\t').collect::<Vec<_>>().as_slice()
                    && let Some((c, _)) = rows.iter_mut().find(|(c, _)| c.id == *id)
                    && let Ok(published) = bindings(ports)
                    && let Ok(remove) = remove.parse::<bool>()
                {
                    c.started = start.to_string();
                    c.remove = remove;
                    c.published = published
                }
            }
        }
    }
    Ok(Docker { engine, rows })
}
pub fn dev(port: u16) -> bool {
    matches!(port,1234|1313|1420|1433|1521|3306|3333|4173|4200|4321|4444|4500|4848|5432|5433|5555|5601|5672|5678|6006|6379|6443|7000|7001|7474|7687|7860|8443|8501|8787|8888|8983|9090|9091|9200|9229|9333|9876|9999|11211|11434|15672|19000|19001|19002|24678|27017|27018|35729|50051|54321|54322|54323|3000..=3020|4000..=4010|5000..=5020|5173..=5190|8000..=8010|8080..=8090|9000..=9010)
}
