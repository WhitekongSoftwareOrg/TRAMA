use std::{env, io::Write, path::Path, process::Command, process::Stdio};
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
                | "TRAMA_CLI"
                | "CODEX_THREAD_ID"
                | "CODEX_INTERNAL_ORIGINATOR_OVERRIDE"
        )
}

pub(crate) fn tmux(server: &str) -> Command {
    let mut cmd = Command::new("tmux");
    cmd.env_clear()
        .envs(env::vars_os().filter(|(k, _)| allowed(&k.to_string_lossy())));
    cmd.args(["-L", server, "-f", "/dev/null"]);
    cmd
}

impl Shell {
    pub fn open(profile: &mut Profile, project: &Path) -> Result<Self> {
        let server = profile.server.clone();
        let bottom = profile
            .settings()
            .get("shell_layout")
            .is_some_and(|s| s == "bottom");
        let project = project.to_str().ok_or("Ruta no válida")?;
        let mut spawned = None;
        let result=profile.transaction(|tx|{
            let sessions=tmux(&server).args(["list-sessions","-F","#{session_name}"]).output()?;
            let active=String::from_utf8(sessions.stdout)?;
            let mut query=tx.prepare("SELECT name FROM agents WHERE mode='shell' AND project=? ORDER BY rowid DESC")?;
            for row in query.query_map([project],|row|row.get::<_,String>(0))?{
                let name=row?;
                if active.lines().any(|s|s==name){return Ok(name)}
            }
            let name=format!("cx-{}",&uuid::Uuid::new_v4().to_string().replace('-', "")[..16]);
            let shell=env::var("SHELL").ok().filter(|s|Path::new(s).is_absolute() && Path::new(s).is_file()).unwrap_or_else(||"/bin/sh".into());
            let output=tmux(&server).args(["new-session","-d","-s",&name,"-c",project,"-x","90","-y","26","/usr/bin/env","TERM=tmux-256color",&shell,"-i"]).output()?;
            if !output.status.success(){return Err(String::from_utf8_lossy(&output.stderr).into_owned().into())}
            spawned=Some(name.clone());
            tx.execute("INSERT INTO agents(name,project,mode,spec,initial,tool) VALUES (?,?,'shell','','[]','shell')",[&name,project])?;
            tx.execute("INSERT INTO agent_runs(name,started,native) VALUES (?,unixepoch(),'')",[&name])?;
            Ok(name)
        });
        if result.is_err()
            && let Some(name) = spawned
        {
            let _ = tmux(&server)
                .args(["kill-session", "-t", &format!("={name}")])
                .output();
        }
        Ok(Self {
            server,
            name: result?,
            bottom,
        })
    }

    pub fn screen(&self, width: u16, height: u16) -> Result<String> {
        let out = tmux(&self.server)
            .args([
                "resize-window",
                "-t",
                &self.name,
                "-x",
                &width.max(1).to_string(),
                "-y",
                &height.max(1).to_string(),
                ";",
                "capture-pane",
                "-p",
                "-t",
                &self.name,
            ])
            .output()?;
        if !out.status.success() {
            return Err("tmux".into());
        }
        Ok(String::from_utf8_lossy(&out.stdout).into_owned())
    }
    pub fn input(&self, text: &str, paste: bool) -> Result<()> {
        let mut command = tmux(&self.server);
        if paste {
            command
                .args([
                    "load-buffer",
                    "-b",
                    &self.name,
                    "-",
                    ";",
                    "paste-buffer",
                    "-d",
                    "-p",
                    "-b",
                    &self.name,
                    "-t",
                    &self.name,
                ])
                .stdin(Stdio::piped());
        } else {
            command
                .args(["send-keys", "-t", &self.name, "-H"])
                .args(text.bytes().map(|b| format!("{b:02x}")));
        }
        let mut child = command.spawn()?;
        if let Some(mut stdin) = child.stdin.take() {
            stdin.write_all(text.as_bytes())?
        }
        if !child.wait()?.success() {
            return Err("tmux".into());
        }
        Ok(())
    }

    #[cfg(feature = "gtk-reference")]
    pub fn attach(&self, terminal: &vte4::Terminal) {
        use gtk::{gio, glib};
        use vte4::prelude::*;
        let remove: Vec<_> = env::vars_os()
            .filter(|(k, _)| !allowed(&k.to_string_lossy()))
            .map(|(k, _)| k)
            .collect();
        let mut argv = vec!["/usr/bin/env"];
        for key in &remove {
            if let Some(k) = key.to_str() {
                argv.extend(["-u", k])
            }
        }
        argv.extend([
            "tmux",
            "-L",
            &self.server,
            "-f",
            "/dev/null",
            "attach-session",
            "-t",
            &self.name,
        ]);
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
