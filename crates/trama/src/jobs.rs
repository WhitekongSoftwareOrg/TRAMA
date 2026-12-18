pub mod view;
use crate::mux::{self, NewSession};
use crate::shell::clean_env;
use chrono::{DateTime, SecondsFormat, TimeDelta, Utc};
use rusqlite::{OptionalExtension, params};
use serde_json::{Value, json};
use std::collections::HashMap;
use std::io::{self, BufRead, Write};
use std::path::Path;
use std::process::{Child, Command, Stdio};
use std::{env, fs, thread, time::Duration};
use trama_storage::{Profile, Result, directory};

type Instant = DateTime<Utc>;
const STORAGE: &str = "Local storage or scheduler unavailable";

fn stamp(time: Instant) -> String {
    time.to_rfc3339_opts(
        if time.timestamp_subsec_micros() == 0 {
            SecondsFormat::Secs
        } else {
            SecondsFormat::Micros
        },
        false,
    )
}

fn turns(
    start: Instant,
    interval: Option<i64>,
    now: Instant,
) -> Option<(Instant, Option<Instant>)> {
    let Some(seconds) = interval else {
        return Some((start, None));
    };
    if seconds <= 0 {
        return None;
    }
    let elapsed = (now - start).num_seconds();
    let due = start.checked_add_signed(TimeDelta::try_seconds(elapsed / seconds * seconds)?)?;
    let next = due.checked_add_signed(TimeDelta::try_seconds(seconds)?)?;
    Some((due, Some(next)))
}

fn flags(agent: &str) -> Option<&'static [&'static str]> {
    match agent {
        "codex" => Some(&["exec", "--skip-git-repo-check", "--"]),
        "claude" | "pi" => Some(&["-p", "--"]),
        "opencode" => Some(&["run", "--"]),
        _ => None,
    }
}

fn ensure(profile: &Profile) -> Result<()> {
    let active = || mux::has_session(&profile.server, "scheduler");
    if !active() {
        let exe = env::current_exe()?;
        let exe_str = exe.to_str().ok_or(STORAGE)?;
        let home_str = profile.home.to_str().ok_or(STORAGE)?;
        let mut env_map = clean_env();
        if let Ok(path) = env::var("PATH") {
            env_map.insert("PATH".into(), path);
        }
        let args = vec!["--scheduler".into(), home_str.into()];
        let _ = mux::new_session(
            &profile.server,
            NewSession {
                name: "scheduler",
                cwd: &profile.home,
                cols: 80,
                rows: 24,
                program: exe_str,
                args: &args,
                env: env_map,
                remain_on_failed: false,
                banner: None,
            },
        );
    }
    for _ in 0..60 {
        if mux::get_option(&profile.server, "scheduler", "@ready")
            .ok()
            .flatten()
            .as_deref()
            == Some("1")
        {
            return Ok(());
        }
        if !active() {
            break;
        }
        thread::sleep(Duration::from_millis(50));
    }
    Err(STORAGE.into())
}

pub fn recover(profile: &mut Profile) -> Result<()> {
    let pending=profile.transaction(|tx|Ok(tx.query_row("SELECT EXISTS(SELECT 1 FROM jobs WHERE next_run IS NOT NULL UNION ALL SELECT 1 FROM job_attempts WHERE finished IS NULL)",[],|r|r.get::<_,bool>(0))?))?;
    if pending {
        ensure(profile)?
    }
    Ok(())
}

fn create(data: &Value) -> Result<Value> {
    let mut profile = Profile::open(&directory()?)?;
    if !data.is_object() {
        return Ok(json!({"error":"JSON object required"}));
    }
    for key in ["name", "instructions", "directory", "start", "mode"] {
        if !data[key]
            .as_str()
            .is_some_and(|s| !s.trim().is_empty() && !s.contains('\0'))
        {
            return Ok(json!({"error":key}));
        }
    }
    let dir = Path::new(data["directory"].as_str().unwrap());
    if !dir.is_absolute() || dir.read_dir().is_err() {
        return Ok(json!({"error":"directory"}));
    }
    let agent = match data.get("agent") {
        Some(a) => a.as_str().unwrap_or(""),
        None => profile
            .settings()
            .get("tool")
            .and_then(Value::as_str)
            .unwrap_or("codex"),
    }
    .to_owned();
    use std::os::unix::fs::PermissionsExt;
    if flags(&agent).is_none()
        || !env::split_paths(&env::var_os("PATH").unwrap_or_default()).any(|p| {
            p.join(&agent)
                .metadata()
                .is_ok_and(|m| m.is_file() && m.permissions().mode() & 0o111 != 0)
        })
    {
        return Ok(json!({"error":"agent"}));
    }
    let start = data["start"].as_str().unwrap();
    let parsed = DateTime::parse_from_rfc3339(start)
        .or_else(|_| DateTime::parse_from_str(start, "%Y-%m-%dT%H:%M%:z"));
    let Some(start) = parsed.ok().map(|t| t.to_utc()).filter(|t| *t > Utc::now()) else {
        return Ok(json!({"error":"start (future ISO 8601 with UTC offset)"}));
    };
    let interval = match data["mode"].as_str() {
        Some("once") if data.get("interval_seconds").is_none() => None,
        Some("periodic")
            if data["interval_seconds"]
                .as_i64()
                .is_some_and(|s| turns(start, Some(s), start).is_some()) =>
        {
            data["interval_seconds"].as_i64()
        }
        Some("once" | "periodic") => return Ok(json!({"error":"interval_seconds"})),
        _ => return Ok(json!({"error":"mode"})),
    };
    ensure(&profile)?;
    let id = uuid::Uuid::new_v4().to_string().replace('-', "");
    let start = stamp(start);
    profile.transaction(|tx| {
        tx.execute(
            "INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?)",
            params![
                id,
                data["name"].as_str(),
                data["instructions"].as_str(),
                dir.to_str(),
                agent,
                start,
                interval,
                start
            ],
        )?;
        Ok(())
    })?;
    Ok(json!({"id":id,"mode":data["mode"],"next_run":start}))
}

fn process_start(pid: u32) -> Option<String> {
    let boot = fs::read_to_string("/proc/sys/kernel/random/boot_id").ok()?;
    let stat = fs::read_to_string(format!("/proc/{pid}/stat")).ok()?;
    let mut fields = stat.rsplit_once(") ")?.1.split_whitespace();
    if fields.next()? == "Z" {
        return None;
    }
    Some(format!("{}:{}", boot.trim(), fields.nth(18)?))
}

struct Job {
    id: String,
    agent: String,
    dir: String,
    text: String,
    start: Instant,
    interval: Option<i64>,
}

fn reserve(profile: &mut Profile, now: Instant) -> Result<Option<Job>> {
    profile.transaction(|tx|{
        let row=tx.query_row("SELECT id,agent,directory,instructions,start,interval_seconds FROM jobs
            WHERE next_run<=? AND NOT EXISTS (SELECT 1 FROM job_attempts WHERE job_id=jobs.id AND finished IS NULL)
            ORDER BY next_run LIMIT 1",[stamp(now)],|r| Ok((r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?,r.get::<_,String>(4)?,r.get(5)?))).optional()?;
        let Some((id,agent,dir,text,start,interval))=row else{return Ok(None)};
        let job=Job{id,agent,dir,text,start:start.parse()?,interval};
        let (due,next)=turns(job.start,job.interval,now).ok_or("interval")?;
        let pid=std::process::id();
        tx.execute("INSERT INTO job_attempts VALUES (?,?,?,NULL,?,?,NULL)",params![job.id,stamp(due),stamp(now),pid,process_start(pid)])?;
        tx.execute("UPDATE jobs SET next_run=? WHERE id=?",params![next.map(stamp),job.id])?;
        Ok(Some(job))
    })
}

fn finish(
    profile: &mut Profile,
    id: &str,
    due: &str,
    error: Option<&str>,
    now: Instant,
) -> Result<()> {
    profile.transaction(|tx|{
        if tx.execute("UPDATE job_attempts SET finished=?,error=? WHERE job_id=? AND due=? AND finished IS NULL",params![stamp(now),error,id,due])?!=0{
            let (start,interval):(String,Option<i64>)=tx.query_row("SELECT start,interval_seconds FROM jobs WHERE id=?",[id],|r|Ok((r.get(0)?,r.get(1)?)))?;
            if let Some((_,Some(next)))=turns(start.parse()?,interval,now){
                tx.execute("UPDATE jobs SET next_run=max(next_run,?) WHERE id=?",params![stamp(next),id])?;
            }
        }
        Ok(())
    })
}

fn tick(profile: &mut Profile, running: &mut HashMap<String, Child>, now: Instant) -> Result<()> {
    let active = profile.transaction(|tx| {
        let mut stmt = tx.prepare(
            "SELECT job_id,due,pid,process_start FROM job_attempts WHERE finished IS NULL",
        )?;
        let rows = stmt.query_map([], |r| {
            Ok((
                r.get::<_, String>(0)?,
                r.get::<_, String>(1)?,
                r.get::<_, u32>(2)?,
                r.get::<_, Option<String>>(3)?,
            ))
        })?;
        Ok(rows.collect::<rusqlite::Result<Vec<_>>>()?)
    })?;
    for (id, due, pid, started) in active {
        if let Some(child) = running.get_mut(&id) {
            if let Some(status) = child.try_wait()? {
                let error =
                    (!status.success()).then(|| format!("exit {}", status.code().unwrap_or(-1)));
                finish(profile, &id, &due, error.as_deref(), now)?;
                running.remove(&id);
            }
        } else if started.is_none() || started != process_start(pid) {
            finish(profile, &id, &due, Some("interrupted"), now)?;
        }
    }
    while let Some(job) = reserve(profile, now)? {
        let due = stamp(turns(job.start, job.interval, now).ok_or("interval")?.0);
        let Some(args) = flags(&job.agent) else {
            finish(profile, &job.id, &due, Some("agent"), now)?;
            continue;
        };
        if !Path::new(&job.dir).is_dir() {
            finish(profile, &job.id, &due, Some("directory"), now)?;
            continue;
        }
        let child = Command::new(&job.agent)
            .args(args)
            .arg(&job.text)
            .current_dir(&job.dir)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn();
        let Ok(child) = child else {
            finish(profile, &job.id, &due, Some("agent"), now)?;
            continue;
        };
        let pid = child.id();
        running.insert(job.id.clone(), child);
        profile.transaction(|tx| {
            tx.execute(
                "UPDATE job_attempts SET pid=?,process_start=? WHERE job_id=? AND due=?",
                params![pid, process_start(pid), job.id, due],
            )?;
            Ok(())
        })?;
    }
    Ok(())
}

pub fn scheduler(home: &Path) -> Result<()> {
    let mut profile = Profile::open(home)?;
    if mux::set_option(&profile.server, "scheduler", "@ready", "1").is_err() {
        return Err(STORAGE.into());
    }
    let mut running = HashMap::new();
    loop {
        if tick(&mut profile, &mut running, Utc::now()).is_err() {
            thread::sleep(Duration::from_secs(1))
        }
        thread::sleep(Duration::from_millis(250));
    }
}

fn schedule(data: &Value) -> Value {
    create(data).unwrap_or_else(|_| json!({"error":STORAGE}))
}

fn rpc(line: &str) -> Option<Value> {
    let mut reply = json!({"jsonrpc":"2.0","id":null});
    let Ok(req) = serde_json::from_str::<Value>(line) else {
        reply["error"] = json!({"code":-32700,"message":"Parse error"});
        return Some(reply);
    };
    if req["jsonrpc"] != "2.0" || req.get("method").is_none() {
        reply["error"] = json!({"code":-32600,"message":"Invalid request"});
        return Some(reply);
    }
    reply["id"] = req.get("id")?.clone();
    let params = req.get("params").cloned().unwrap_or_else(|| json!({}));
    if !params.is_object() || (req["method"] == "tools/call" && params["name"] != "schedule_job") {
        reply["error"] = json!({"code":-32602,"message":"Invalid params"});
        return Some(reply);
    }
    let result = match req["method"].as_str() {
        Some("initialize") => {
            let version = params["protocolVersion"]
                .as_str()
                .filter(|v| matches!(*v, "2024-11-05" | "2025-03-26" | "2025-06-18"))
                .unwrap_or("2025-11-25");
            json!({"protocolVersion":version,"capabilities":{"tools":{}},"serverInfo":{"name":"trama","version":"0.1.0"}})
        }
        Some("ping") => json!({}),
        Some("tools/list") => {
            json!({"tools":[serde_json::from_str::<Value>(include_str!("tool.json")).unwrap()]})
        }
        Some("tools/call") => {
            let value = schedule(&params["arguments"]);
            json!({"content":[{"type":"text","text":value.to_string()}],"isError":value.get("error").is_some()})
        }
        _ => {
            reply["error"] = json!({"code":-32601,"message":"Method not found"});
            return Some(reply);
        }
    };
    reply["result"] = result;
    Some(reply)
}

pub fn run(args: &[String]) -> Result<()> {
    if args == ["mcp"] {
        for line in io::stdin().lock().lines() {
            if let Some(reply) = rpc(&line?) {
                println!("{reply}");
                io::stdout().flush()?
            }
        }
        return Ok(());
    }
    let result = if args == ["jobs", "create"] {
        match serde_json::from_reader(io::stdin().lock()) {
            Ok(data) => schedule(&data),
            Err(_) => json!({"error":"Invalid JSON"}),
        }
    } else {
        json!({"error":"Expected jobs create or mcp"})
    };
    println!("{result}");
    if result.get("error").is_some() {
        std::process::exit(1)
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn reservations() -> Result<()> {
        let dir = tempfile::tempdir()?;
        let mut a = Profile::open(dir.path())?;
        let mut b = Profile::open(dir.path())?;
        let start: Instant = "2030-01-01T10:00:00Z".parse()?;
        for interval in [None, Some(900)] {
            let id = if interval.is_none() { "once" } else { "series" };
            a.transaction(|tx| {
                tx.execute(
                    "INSERT INTO jobs VALUES (?,'test','test','/','pi',?,?,?)",
                    params![id, stamp(start), interval, stamp(start)],
                )?;
                Ok(())
            })?;
            let now = start + TimeDelta::minutes(37);
            assert!(reserve(&mut b, start - TimeDelta::seconds(1))?.is_none());
            assert_eq!(reserve(&mut a, now)?.unwrap().id, id);
            assert!(reserve(&mut b, now)?.is_none());
            let due = if interval.is_some() {
                start + TimeDelta::minutes(30)
            } else {
                start
            };
            finish(&mut a, id, &stamp(due), None, now)?;
            let mut reopened = Profile::open(dir.path())?;
            assert!(reserve(&mut reopened, now)?.is_none());
            assert_eq!(
                reserve(&mut reopened, start + TimeDelta::minutes(45))?.is_some(),
                interval.is_some()
            );
        }
        Ok(())
    }
}
