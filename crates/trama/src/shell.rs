use crate::mux::{self, NewSession};
use std::{collections::BTreeMap, env, path::Path};
use trama_storage::{Profile, Result};

#[derive(Clone)]
pub struct Shell {
    pub server: String,
    pub name: String,
    pub bottom: bool,
}

pub(crate) fn allowed(key: &str) -> bool {
    !key.starts_with("TRAMA_AGENT_")
        && !matches!(
            key,
            "TMUX"
                | "TMUX_PANE"
                | "TRAMA_MUX"
                | "TRAMA_MUX_SESSION"
                | "TRAMA_CLI"
                | "CODEX_THREAD_ID"
                | "CODEX_INTERNAL_ORIGINATOR_OVERRIDE"
        )
}

pub(crate) fn clean_env() -> BTreeMap<String, String> {
    let mut map = BTreeMap::new();
    for (k, v) in env::vars() {
        if allowed(&k) {
            map.insert(k, v);
        }
    }
    map
}

fn default_shell() -> (String, Vec<String>) {
    #[cfg(unix)]
    {
        let shell = env::var("SHELL")
            .ok()
            .filter(|s| Path::new(s).is_absolute() && Path::new(s).is_file())
            .unwrap_or_else(|| "/bin/sh".into());
        (shell, vec!["-i".into()])
    }
    #[cfg(not(unix))]
    {
        let shell = env::var("COMSPEC")
            .ok()
            .filter(|s| !s.is_empty())
            .unwrap_or_else(|| "cmd.exe".into());
        (shell, Vec::new())
    }
}

impl Shell {
    pub fn open(profile: &mut Profile, project: &Path) -> Result<Self> {
        let server = profile.server.clone();
        let bottom = profile
            .settings()
            .get("shell_layout")
            .is_some_and(|s| s == "bottom");
        let project_str = project.to_str().ok_or("Ruta no válida")?;
        let mut spawned = None;
        let result = profile.transaction(|tx| {
            let active = mux::list_sessions(&server)?;
            let mut query = tx.prepare(
                "SELECT name FROM agents WHERE mode='shell' AND project=? ORDER BY rowid DESC",
            )?;
            for row in query.query_map([project_str], |row| row.get::<_, String>(0))? {
                let name = row?;
                if active.iter().any(|s| s.name == name && !s.dead) {
                    return Ok(name);
                }
            }
            let name = format!(
                "cx-{}",
                &uuid::Uuid::new_v4().to_string().replace('-', "")[..16]
            );
            let (program, args) = default_shell();
            let mut env_map = clean_env();
            env_map.insert("TERM".into(), "xterm-256color".into());
            mux::new_session(
                &server,
                NewSession {
                    name: &name,
                    cwd: project,
                    cols: 90,
                    rows: 26,
                    program: &program,
                    args: &args,
                    env: env_map,
                    remain_on_failed: false,
                    banner: None,
                },
            )?;
            spawned = Some(name.clone());
            tx.execute(
                "INSERT INTO agents(name,project,mode,spec,initial,tool) VALUES (?,?,'shell','','[]','shell')",
                [&name, project_str],
            )?;
            tx.execute(
                "INSERT INTO agent_runs(name,started,native) VALUES (?,unixepoch(),'')",
                [&name],
            )?;
            Ok(name)
        });
        if result.is_err()
            && let Some(name) = spawned
        {
            let _ = mux::kill_session(&server, &name);
        }
        Ok(Self {
            server,
            name: result?,
            bottom,
        })
    }

    pub fn screen(&self, width: u16, height: u16) -> Result<String> {
        mux::capture(
            &self.server,
            &self.name,
            Some((width.max(1), height.max(1))),
        )
    }

    pub fn input(&self, text: &str, paste: bool) -> Result<()> {
        mux::input(&self.server, &self.name, text, paste)
    }

    #[cfg(feature = "gtk-reference")]
    pub fn attach(&self, terminal: &vte4::Terminal) {
        use gtk::{gio, glib};
        use vte4::prelude::*;
        let Ok(exe) = env::current_exe() else {
            return;
        };
        let Some(exe_str) = exe.to_str() else {
            return;
        };
        let argv = [exe_str, "--mux-attach", &self.server, &self.name];
        let weak = terminal.downgrade();
        terminal.spawn_async(
            vte4::PtyFlags::DEFAULT,
            None,
            &argv,
            &[],
            glib::SpawnFlags::DEFAULT,
            || {},
            5000,
            None::<&gio::Cancellable>,
            move |result| {
                if let Err(e) = result
                    && let Some(view) = weak.upgrade()
                {
                    view.feed(e.to_string().as_bytes())
                }
            },
        );
    }
}
