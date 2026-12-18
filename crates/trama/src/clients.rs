use crate::{
    mux::{self, NewSession},
    shell::{Shell, clean_env},
    workspace::Project,
};
use serde_json::{Map, Value};
use std::{
    os::unix::fs::PermissionsExt,
    path::{Path, PathBuf},
    process::{Command, Stdio},
};
use trama_storage::{Profile, Result};

const KEYS: [&str; 4] = ["tool", "planning_tool", "development_tool", "conflict_tool"];
pub const TOOLS: [&str; 5] = ["codex", "claude", "pi", "opencode", "agy"];
pub fn name(tool: &str) -> &'static str {
    match tool {
        "codex" => "Codex",
        "claude" => "Claude Code",
        "pi" => "Pi",
        "opencode" => "OpenCode",
        "agy" => "Google Antigravity",
        _ => "—",
    }
}
fn executable(tool: &str) -> Option<PathBuf> {
    if !TOOLS.contains(&tool) {
        return None;
    }
    std::env::split_paths(&std::env::var_os("PATH")?)
        .filter(|d| d.is_absolute())
        .map(|d| d.join(tool))
        .find(|p| {
            p.metadata()
                .is_ok_and(|m| m.is_file() && m.permissions().mode() & 0o111 != 0)
        })
}
#[derive(Clone, Debug, PartialEq)]
pub struct Choices {
    pub available: Vec<&'static str>,
    pub selected: [&'static str; 4],
    pub full: bool,
}
impl Choices {
    pub fn load(map: &Map<String, Value>) -> Self {
        let available = TOOLS
            .into_iter()
            .filter(|t| executable(t).is_some())
            .collect::<Vec<_>>();
        let selected = KEYS.map(|key| {
            let value = map
                .get(key)
                .or_else(|| map.get("tool"))
                .and_then(Value::as_str);
            available
                .iter()
                .copied()
                .find(|t| Some(*t) == value)
                .or_else(|| available.first().copied())
                .unwrap_or("")
        });
        Self {
            available,
            selected,
            full: map.get("full_permissions") == Some(&Value::Bool(true)),
        }
    }
    pub fn save(&self, map: &mut Map<String, Value>) {
        let prior = Self::load(map);
        if prior.selected != self.selected {
            for (key, tool) in KEYS.into_iter().zip(self.selected) {
                if !tool.is_empty() {
                    map.insert(key.into(), tool.into());
                }
            }
        }
        if self.full != prior.full {
            map.insert("full_permissions".into(), self.full.into());
        }
    }
    pub fn cycle(&mut self, index: usize, delta: isize) {
        if index == 4 {
            self.full = !self.full;
            return;
        }
        let n = self.available.len();
        if n > 0 {
            let i = self
                .available
                .iter()
                .position(|v| *v == self.selected[index])
                .unwrap_or_default();
            self.selected[index] =
                self.available[(i as isize + delta).rem_euclid(n as isize) as usize]
        }
    }
    pub fn value(&self, index: usize, en: bool) -> String {
        if index == 4 {
            return match (en, self.full) {
                (false, true) => "Totales",
                (false, false) => "Normales",
                (true, true) => "Full",
                (true, false) => "Normal",
            }
            .into();
        }
        if self.available.is_empty() {
            return if en { "None installed" } else { "Sin instalar" }.into();
        }
        name(self.selected[index]).into()
    }
}
pub struct Launch<'a> {
    pub tool: &'a str,
    pub mode: &'a str,
    pub folder: &'a Path,
    pub key: &'a str,
    pub message: String,
    pub images: &'a [PathBuf],
    pub resume: Option<&'a str>,
}
fn supports(path: &Path, tool: &str, flag: &str, resume: bool) -> bool {
    let mut cmd = Command::new("timeout");
    cmd.arg("3").arg(path).stdin(Stdio::null());
    if resume && tool == "codex" {
        cmd.arg("resume");
    }
    let Ok(out) = cmd
        .arg(if tool == "pi" && flag.is_empty() {
            "--version"
        } else {
            "--help"
        })
        .output()
    else {
        return false;
    };
    if !out.status.success() {
        return false;
    }
    let mut text = String::from_utf8_lossy(&out.stdout).into_owned();
    if tool == "agy" {
        text.push_str(&String::from_utf8_lossy(&out.stderr))
    }
    if tool == "pi" && flag.is_empty() {
        return text.trim() == "1.10.0";
    }
    let option = |want: &str| {
        text.lines().any(|line| {
            let mut words = line.split_whitespace();
            let Some(mut word) = words.next() else {
                return false;
            };
            if word.starts_with('-') && !word.starts_with("--") {
                word = words.next().unwrap_or("")
            }
            word.split([',', '=']).next() == Some(want)
        })
    };
    option(flag)
        && (!resume
            || match tool {
                "claude" => option("--resume"),
                "opencode" => option("--session"),
                "agy" => option("--conversation"),
                _ => true,
            })
}
impl Launch<'_> {
    pub fn start(&self, profile: &mut Profile, project: &Path, en: bool) -> Result<Shell> {
        self.launch(profile, project, en, false)
    }
    fn launch(
        &self,
        profile: &mut Profile,
        project: &Path,
        en: bool,
        additional: bool,
    ) -> Result<Shell> {
        let tool = self.tool;
        let bin = executable(tool).ok_or(if en {
            "Agent not installed"
        } else {
            "Agente no instalado"
        })?;
        if !self.folder.is_dir() || self.folder.canonicalize()? != self.folder {
            return Err("Agent · folder".into());
        }
        let server = profile.server.clone();
        let parallel = additional
            || (self.mode == "develop"
                && self.resume.is_some()
                && profile
                    .transaction(|tx| live(tx, &server, project, self.key))?
                    .is_some());
        let prefix = if parallel { "cx-extra-" } else { "cx-" };
        let name = format!(
            "{prefix}{}",
            &uuid::Uuid::new_v4().simple().to_string()[..16]
        );
        let flag = match tool {
            "codex" => "--dangerously-bypass-approvals-and-sandbox",
            "opencode" => "--auto",
            "pi" => "",
            _ => "--dangerously-skip-permissions",
        };
        let requested = profile.settings().get("full_permissions") == Some(&Value::Bool(true));
        let full = requested && supports(&bin, tool, flag, self.resume.is_some());
        let initial = if self.key.is_empty() {
            "[]".to_owned()
        } else {
            crate::planning::keys(self.folder)?
        };
        let mut env_map = clean_env();
        env_map.insert("TERM".into(), "xterm-256color".into());
        env_map.insert("OPENSPEC_TELEMETRY".into(), "0".into());
        if let Some(dir) = crate::planning::tree::openspec()
            .parent()
            .filter(|dir| dir.is_absolute())
        {
            let path = std::env::var_os("PATH").unwrap_or_default();
            let mut paths = std::env::split_paths(&path).collect::<Vec<_>>();
            if !paths.iter().any(|d| d == dir) {
                paths.push(dir.to_owned());
            }
            if let Ok(joined) = std::env::join_paths(paths)
                && let Ok(s) = joined.into_string()
            {
                env_map.insert("PATH".into(), s);
            }
        }
        let lang = if en { "en" } else { "es" };
        env_map.insert("TRAMA_AGENT_LANGUAGE".into(), lang.into());
        env_map.insert(
            "TRAMA_CLI".into(),
            std::env::current_exe()?.display().to_string(),
        );
        let guide = profile
            .home
            .join("skills")
            .join(lang)
            .join("trama/SKILL.md");
        std::fs::create_dir_all(guide.parent().unwrap())?;
        if !guide.exists() {
            use std::io::Write;
            std::fs::File::create_new(&guide)?.write_all(if en {
                include_bytes!("../../../panel/skills/en/trama/SKILL.md").as_slice()
            } else {
                include_bytes!("../../../panel/skills/es/trama/SKILL.md").as_slice()
            })?
        }
        env_map.insert("TRAMA_AGENT_GUIDE".into(), guide.display().to_string());
        if matches!(
            self.mode,
            "free" | "develop" | "edit" | "create" | "resolve"
        ) {
            env_map.insert(
                "TRAMA_AGENT_LINK".into(),
                crate::agent::control::path(&profile.home, &name)
                    .display()
                    .to_string(),
            );
        }
        let banner = if requested && !full {
            let warning = if en {
                "Full permissions unavailable. Using normal permissions."
            } else {
                "Permisos totales no disponibles. Se usarán los permisos habituales."
            };
            Some(format!("{} · {warning}", crate::clients::name(tool)))
        } else {
            None
        };
        let mut args: Vec<String> = Vec::new();
        if tool == "agy"
            && supports(&bin, tool, "--settings", false)
            && let Some(settings) = crate::sessions::status_command(&name, self.folder)
        {
            args.push("--settings".into());
            args.push(settings);
        }
        if tool == "codex" {
            args.push("--no-daemon".into());
            if self.resume.is_some() {
                args.push("resume".into());
            }
            args.push("-C".into());
            args.push(self.folder.to_string_lossy().into_owned());
            if !full {
                args.push("--sandbox".into());
                args.push("workspace-write".into());
            }
            for image in self.images {
                args.push(format!("--image={}", image.display()));
            }
        }
        if full && !flag.is_empty() {
            args.push(flag.into());
        }
        let new_id = (self.resume.is_none()
            && matches!(tool, "pi" | "claude")
            && supports(&bin, tool, "--session-id", false))
        .then(|| uuid::Uuid::new_v4().to_string());
        if let Some(id) = &new_id {
            args.extend(["--session-id".into(), id.clone()]);
        }
        if let Some(id) = self.resume {
            if id.is_empty() || id.starts_with('-') || id.chars().any(char::is_control) {
                return Err("Agent · id".into());
            }
            match tool {
                "claude" => args.push("--resume".into()),
                "opencode" | "pi" => args.push("--session".into()),
                "agy" => args.push("--conversation".into()),
                _ => (),
            }
            args.push(id.into());
        }
        if !self.message.is_empty() {
            match tool {
                "opencode" => args.push("--prompt".into()),
                "agy" => args.push("--prompt-interactive".into()),
                "codex" => args.push("--".into()),
                _ => (),
            }
            let mut text = self.message.clone();
            if tool != "codex" {
                for skill in ["propose", "update-change", "apply-change", "archive-change"] {
                    text = text.replace(
                        &format!("$openspec-{skill}"),
                        &format!(".agents/skills/openspec-{skill}/SKILL.md"),
                    )
                }
            }
            if text.ends_with(';') {
                text.push('\n')
            }
            args.push(text);
        }
        let bin_str = bin.to_str().ok_or("Agent · bin")?.to_owned();
        let mut started = false;
        let result = profile.transaction(|tx| {
            if self.mode == "develop"
                && self.resume.is_none()
                && !additional
                && let Some(live) = live(tx, &server, project, self.key)?
            {
                return Ok(live);
            }
            tx.execute(
                "INSERT INTO agents(name,project,mode,spec,initial,tool) VALUES(?,?,?,?,?,?)",
                rusqlite::params![name, project.to_str(), self.mode, self.key, initial, tool],
            )?;
            tx.execute(
                "INSERT INTO agent_runs(name,started,native) VALUES (?,unixepoch(),?)",
                rusqlite::params![
                    name,
                    self.resume
                        .or(new_id.as_deref())
                        .map(|id| format!("{tool}:{id}"))
                        .unwrap_or_default()
                ],
            )?;
            if self.mode == "develop" {
                let prior = serde_json::to_string(&crate::sessions::alerts::archives(self.folder))?;
                let spec = if let Some(branch) = self.key.strip_prefix("branch/") {
                    tx.query_row(
                        "SELECT origin FROM branches WHERE name=? AND project=?",
                        rusqlite::params![branch, project.to_str()],
                        |r| r.get::<_, String>(0),
                    )?
                } else {
                    self.key.into()
                };
                tx.execute(
                    "INSERT INTO developments(name,folder,spec,prior) VALUES(?,?,?,?)",
                    rusqlite::params![name, self.folder.to_str(), spec, prior],
                )?;
            }
            if matches!(self.mode, "free" | "issue" | "resume") {
                tx.execute("INSERT INTO free_tabs(name) VALUES(?)", [&name])?;
            }
            let pid = mux::new_session(
                &server,
                NewSession {
                    name: &name,
                    cwd: self.folder,
                    cols: 90,
                    rows: 26,
                    program: &bin_str,
                    args: &args,
                    env: env_map.clone(),
                    remain_on_failed: true,
                    banner: banner.clone(),
                },
            )?;
            started = true;
            let stamp = proc_stamp(pid).ok_or("pid")?;
            tx.execute(
                "INSERT INTO agent_origins(name,phase,folder,pid,stamp) VALUES(?,?,?,?,?)",
                rusqlite::params![name, self.mode, self.folder.to_str(), pid, stamp],
            )?;
            Ok(name.clone())
        });
        if started && result.is_ok() {
            crate::agent::control::launched(name.clone());
        }
        if result.is_err() && started {
            let _ = mux::kill_session(&server, &name);
        }
        Ok(Shell {
            name: result?,
            server,
            bottom: profile
                .settings()
                .get("shell_layout")
                .is_some_and(|s| s == "bottom"),
        })
    }
}
fn live(
    db: &rusqlite::Connection,
    server: &str,
    project: &Path,
    key: &str,
) -> Result<Option<String>> {
    let mut rows = db.prepare(
        "SELECT name FROM agents WHERE project=? AND mode='develop' AND spec=? AND name NOT LIKE 'cx-extra-%' ORDER BY rowid DESC",
    )?;
    for row in rows.query_map([project.to_str(), Some(key)], |r| r.get::<_, String>(0))? {
        let name = row?;
        if alive(db, server, &name)? {
            return Ok(Some(name));
        }
    }
    Ok(None)
}
pub fn ensure(tool: &str, en: bool) -> Result<()> {
    if executable(tool).is_none() {
        return Err(if en {
            "Agent not installed"
        } else {
            "Agente no instalado"
        }
        .into());
    }
    Ok(())
}
pub fn develop(p: &Project, profile: &mut Profile, tool: &str) -> Result<Shell> {
    develop_with(p, profile, tool, false)
}
pub fn active_development(p: &Project, profile: &mut Profile) -> Result<Option<String>> {
    let Some(root) = p.worktree() else {
        return Ok(None);
    };
    let server = profile.server.clone();
    profile.transaction(|tx| {
        for b in crate::branches::list(tx, &p.path)? {
            if root == b.root {
                return live(tx, &server, &p.path, &b.key().to_string_lossy());
            }
        }
        Ok(None)
    })
}
pub fn develop_with(
    p: &Project,
    profile: &mut Profile,
    tool: &str,
    additional: bool,
) -> Result<Shell> {
    let entry = p
        .catalog
        .current()
        .filter(|e| e.kind == trama_core::catalog::Kind::Change)
        .ok_or("OpenSpec")?;
    let origin = entry
        .key
        .strip_prefix(p.path.join("openspec"))?
        .to_str()
        .ok_or("OpenSpec")?;
    let server = profile.server.clone();
    if !additional && let Some(name) = active_development(p, profile)? {
        return Ok(Shell {
            name,
            server,
            bottom: profile
                .settings()
                .get("shell_layout")
                .is_some_and(|s| s == "bottom"),
        });
    }
    ensure(tool, p.english)?;
    let branch = crate::planning::tree::open(profile, p, origin, tool)?;
    let task=p.tr("Desarrolla únicamente el cambio seleccionado. Conserva los demás requisitos. No cambies de rama, no hagas commits ni publiques. Ejecuta las pruebas y marca las tareas completadas en tasks.md y valida el cambio en modo estricto. Solo si todo pasa, sincroniza y archiva con $openspec-archive-change.","Implement only the selected change. Preserve unrelated requirements. Do not switch branches, commit or publish. Run tests, check off completed tasks in tasks.md and validate strictly. Only if everything passes, synchronize and archive with $openspec-archive-change.");
    Launch {
        tool,
        folder: &branch.folder,
        key: &branch.key,
        mode: "develop",
        images: &[],
        resume: None,
        message: if additional {
            String::new()
        } else {
            format!("$openspec-apply-change {}\n{task}", entry.title)
        },
    }
    .launch(profile, &p.path, p.english, additional)
}

fn proc_stamp(pid: u32) -> Option<String> {
    #[cfg(target_os = "linux")]
    {
        std::fs::read_to_string(format!("/proc/{pid}/stat"))
            .ok()?
            .rsplit_once(") ")
            .and_then(|(_, v)| v.split_whitespace().nth(19))
            .map(str::to_owned)
    }
    #[cfg(not(target_os = "linux"))]
    {
        Some(pid.to_string())
    }
}

pub fn alive(db: &rusqlite::Connection, server: &str, name: &str) -> Result<bool> {
    use rusqlite::OptionalExtension;
    if !name.starts_with("cx-") || !name.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-') {
        return Ok(false);
    }
    let Some(info) = mux::session_info(server, name)? else {
        return Ok(false);
    };
    if info.dead || info.pid == 0 {
        return Ok(false);
    }
    let pid = info.pid;
    let origin = db
        .query_row(
            "SELECT pid,stamp FROM agent_origins WHERE name=?",
            [name],
            |r| Ok((r.get::<_, u32>(0)?, r.get::<_, String>(1)?)),
        )
        .optional()?;
    let Some((original, stamp)) = origin else {
        return Ok(true);
    };
    Ok(original == pid && proc_stamp(pid).as_deref() == Some(stamp.as_str()))
}
