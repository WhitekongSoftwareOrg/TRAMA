use super::Record;
use rusqlite::{Connection, OpenFlags};
use serde_json::Value;
use std::{
    env, fs,
    io::{BufRead, BufReader, Read},
    path::{Path, PathBuf},
    time::Duration,
};
use trama_storage::Result;

fn root(key: &str, fallback: PathBuf) -> PathBuf {
    env::var_os(key)
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .unwrap_or(fallback)
}
fn sqlite(path: &Path, tool: &str, items: &mut Vec<Record>) -> Result<()> {
    if !path.is_file() || path.is_symlink() {
        return Err("history".into());
    }
    let db = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY)?;
    db.busy_timeout(Duration::from_millis(100))?;
    let (table, folder, updated) = match tool {
        "codex" => ("threads", "cwd", "updated_at"),
        "opencode" => ("session", "directory", "time_updated"),
        _ => ("agy_history", "cwd", "updated"),
    };
    let mut q = db.prepare(&format!("SELECT * FROM {table} ORDER BY {updated} DESC"))?;
    let mut rows = q.query([])?;
    while let Some(r) = rows.next()? {
        let text = |k: &str| r.get::<_, String>(k).unwrap_or_default();
        let source = text("source");
        if source.starts_with('{')
            || source.starts_with("subagent")
            || r.get::<_, bool>("archived").unwrap_or(false)
            || ["parent_id", "time_archived", "agent_role"]
                .iter()
                .any(|k| {
                    r.get_ref(*k)
                        .is_ok_and(|v| v != rusqlite::types::ValueRef::Null)
                })
        {
            continue;
        }
        let log = text("rollout_path");
        if !log.is_empty() && !Path::new(&log).is_file() {
            continue;
        }
        let Ok(time) = r.get::<_, f64>("recency_at").or_else(|_| r.get(updated)) else {
            continue;
        };
        let title = if text("name").is_empty() {
            text("title")
        } else {
            text("name")
        };
        if let Some(item) = Record::saved(tool, &text("id"), &text(folder), &title, time) {
            items.push(item)
        }
    }
    Ok(())
}

fn log(path: &Path, tool: &str) -> Option<Record> {
    let file = fs::File::open(path).ok()?;
    let mut stamp = file
        .metadata()
        .ok()?
        .modified()
        .ok()?
        .duration_since(std::time::UNIX_EPOCH)
        .ok()?
        .as_secs_f64();
    let (mut id, mut folder, mut title) = (String::new(), String::new(), String::new());
    for line in BufReader::new(file.take(2 * 1024 * 1024))
        .lines()
        .take(200)
        .map_while(|l| l.ok())
    {
        let Ok(v) = serde_json::from_str::<Value>(&line) else {
            continue;
        };
        let kind = v["type"].as_str().unwrap_or("");
        let mut take = |data: &Value, key: &str| {
            if let Some(s) = data[key].as_str() {
                id = s.into()
            }
            if let Some(s) = data["cwd"].as_str() {
                folder = s.into()
            }
        };
        match tool {
            "codex" => {
                if kind == "session_meta" {
                    if v["payload"]["source"].is_object() {
                        return None;
                    }
                    take(&v["payload"], "id")
                }
                if v["payload"]["type"] == "user_message" && title.is_empty() {
                    title = v["payload"]["message"].as_str().unwrap_or("").into()
                }
            }
            "pi" => {
                if kind == "session" {
                    take(&v, "id")
                }
                if kind == "session_info" {
                    title = v["name"].as_str().unwrap_or("").into()
                }
            }
            "claude" => {
                if v["isSidechain"] == true {
                    return None;
                }
                take(&v, "sessionId");
                if let Some(s) = v["customTitle"].as_str().or_else(|| v["summary"].as_str()) {
                    title = s.into()
                }
            }
            _ => {
                if !v["parentID"].is_null() || !v["time"]["archived"].is_null() {
                    return None;
                }
                id = v["id"].as_str()?.into();
                folder = v["directory"].as_str()?.into();
                title = v["title"].as_str().unwrap_or("").into();
                stamp = v["time"]["updated"].as_f64().unwrap_or(stamp)
            }
        }
        if title.is_empty()
            && (kind == "user" || v["message"]["role"] == "user")
            && v["isMeta"] != true
        {
            let content = &v["message"]["content"];
            title = content
                .as_str()
                .or_else(|| content[0]["text"].as_str())
                .unwrap_or("")
                .into();
        }
    }
    let mut item = Record::saved(tool, &id, &folder, &title, stamp)?;
    if tool == "pi" {
        item.file = Some(path.to_owned())
    }
    Some(item)
}
// Codex keeps the current rollout open. Match its metadata to this process
// instead of inferring the conversation from the newest file in a worktree.
pub(super) fn codex_thread(pid: u32, folder: &Path) -> Option<String> {
    // The npm launcher may own the PTY while the native client writes the log.
    let children =
        fs::read_to_string(format!("/proc/{pid}/task/{pid}/children")).unwrap_or_default();
    let clients = children
        .split_whitespace()
        .filter_map(|s| s.parse::<u32>().ok())
        .filter(|child| {
            fs::read_link(format!("/proc/{child}/exe"))
                .is_ok_and(|exe| exe.file_name().is_some_and(|s| s == "codex"))
        });
    let mut ids = std::iter::once(pid)
        .chain(clients)
        .filter_map(|pid| fs::read_dir(format!("/proc/{pid}/fd")).ok())
        .flatten()
        .flatten()
        .filter_map(|fd| fs::read_link(fd.path()).ok())
        .filter(|p| {
            p.file_name()
                .and_then(|s| s.to_str())
                .is_some_and(|s| s.starts_with("rollout-") && s.ends_with(".jsonl"))
                && p.is_file()
                && !p.is_symlink()
        })
        .filter_map(|p| log(&p, "codex"))
        .filter(|r| r.folder == folder)
        .map(|r| r.id);
    let id = ids.next()?;
    ids.all(|other| other == id).then_some(id)
}
fn walk(path: &Path, tool: &str, depth: usize, items: &mut Vec<Record>) {
    if depth == 0 || path.is_symlink() {
        return;
    }
    for entry in fs::read_dir(path).into_iter().flatten().flatten() {
        let path = entry.path();
        if path.is_symlink() {
            continue;
        }
        if path.is_dir() {
            walk(&path, tool, depth - 1, items)
        } else if path.is_file()
            && !entry.file_name().to_string_lossy().starts_with("agent-")
            && path
                .extension()
                .is_some_and(|s| s == if tool == "opencode" { "json" } else { "jsonl" })
            && let Some(item) = log(&path, tool)
        {
            items.push(item)
        }
    }
}
pub(super) fn collect(store: &Path) -> Vec<Record> {
    collect_for(store, None)
}

pub(super) fn collect_for(store: &Path, tool: Option<&str>) -> Vec<Record> {
    let mut items = vec![];
    let Some(home) = env::var_os("HOME").map(PathBuf::from) else {
        return items;
    };
    if tool.is_none_or(|t| t == "agy") {
        let _ = sqlite(&store.join("trama.db"), "agy", &mut items);
    }
    if tool.is_none_or(|t| t == "codex") {
        let codex = root("CODEX_HOME", home.join(".codex"));
        let mut states = fs::read_dir(root("CODEX_SQLITE_HOME", codex.clone()))
            .into_iter()
            .flatten()
            .flatten()
            .map(|e| e.path())
            .filter(|p| {
                p.file_name()
                    .is_some_and(|s| s.to_string_lossy().starts_with("state_"))
                    && p.extension().is_some_and(|s| s == "sqlite")
            })
            .collect::<Vec<_>>();
        states.sort_by_cached_key(|p| {
            std::cmp::Reverse(p.metadata().and_then(|m| m.modified()).ok())
        });
        if !states
            .iter()
            .any(|p| sqlite(p, "codex", &mut items).is_ok())
        {
            walk(&codex.join("sessions"), "codex", 10, &mut items)
        }
    }
    if tool.is_none_or(|t| t == "opencode") {
        let oc = root("XDG_DATA_HOME", home.join(".local/share")).join("opencode");
        if sqlite(&oc.join("opencode.db"), "opencode", &mut items).is_err() {
            walk(&oc.join("storage/session"), "opencode", 2, &mut items)
        }
    }
    if tool.is_none_or(|t| t == "claude") {
        walk(
            &root("CLAUDE_CONFIG_DIR", home.join(".claude")).join("projects"),
            "claude",
            2,
            &mut items,
        );
    }
    if tool.is_none_or(|t| t == "pi") {
        walk(
            &root(
                "PI_CODING_AGENT_SESSION_DIR",
                root("PI_CODING_AGENT_DIR", home.join(".pi/agent")).join("sessions"),
            ),
            "pi",
            10,
            &mut items,
        );
    }
    items
}
pub(super) fn verify(path: &Path, id: &str, cwd: &Path) -> bool {
    !path.is_symlink()
        && path.is_file()
        && log(path, "pi").is_some_and(|item| item.id == id && item.folder == cwd)
}
