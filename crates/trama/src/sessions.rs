pub mod alerts;
pub(crate) mod recent;
mod sources;
use crate::{
    clients::{Choices, Launch, name},
    mux,
    shell::Shell,
    workspace::Workspace,
};
pub use recent::History;
use recent::Record;
use std::path::{Path, PathBuf};
use trama_storage::Result;

fn saved_conversation(store: &Path, tool: &str, native: &str, folder: &Path) -> Option<Record> {
    let (provider, id) = native.split_once(':')?;
    if provider != tool || !recent::identifier(id) {
        return None;
    }
    sources::collect_for(store, Some(tool))
        .into_iter()
        .find(|r| r.tool == tool && r.id == id && r.folder == folder)
}

pub(crate) fn resume_development(
    profile: &mut trama_storage::Profile,
    p: &crate::workspace::Project,
    folder: &Path,
    key: &str,
    tool: &str,
    native: &str,
) -> Result<Shell> {
    if native.is_empty() {
        return Err(p
            .tr(
                "Falta el identificador de la conversación",
                "Missing conversation ID",
            )
            .into());
    }
    let record = saved_conversation(&profile.home, tool, native, folder).ok_or(p.tr(
        "Conversación no disponible en esta copia de trabajo",
        "Conversation unavailable in this worktree",
    ))?;
    record.resume_in(
        profile,
        p.english,
        folder,
        Some((&p.path, key, "develop")),
        crate::clients::LaunchKind::Primary,
    )
}

#[derive(Clone)]
pub struct Session {
    pub shell: Shell,
    pub tool: String,
    pub mode: String,
    pub folder: PathBuf,
}
impl Session {
    pub fn label(&self) -> String {
        format!(
            "{} · {} · {}",
            crate::folders::name(&self.folder),
            name(&self.tool),
            self.shell
                .name
                .trim_start_matches("cx-")
                .chars()
                .take(5)
                .collect::<String>()
        )
    }
}
pub fn installation() -> Result<PathBuf> {
    let exe = std::env::current_exe()?;
    let dir = exe.parent().ok_or("Trama")?;
    if let Some(target) = dir.parent()
        && target.ends_with("target")
        && let Some(root) = target.parent()
        && root.join("Cargo.toml").is_file()
    {
        return Ok(root.to_owned());
    }
    Ok(dir.to_owned())
}
pub struct Picker {
    pub agents: Choices,
    pub folders: Vec<PathBuf>,
    pub index: usize,
    pub error: String,
    pub en: bool,
}
impl Picker {
    pub fn new(app: &Workspace, tab: Option<usize>) -> Result<Self> {
        let mut agents = Choices::load(app.profile.settings());
        if agents.available.is_empty() {
            return Err(app
                .tr("No hay agentes instalados", "No agents installed")
                .into());
        }
        if let Some(previous) = app
            .profile
            .settings()
            .get("free_tool")
            .and_then(|v| v.as_str())
            && let Some(tool) = agents.available.iter().find(|t| **t == previous)
        {
            agents.selected[0] = tool
        }
        let mut folders = vec![];
        if let Some(i) = tab {
            let p = app.tabs[i].borrow();
            if p.is_project() {
                folders.push(p.path.clone())
            }
        }
        folders.push(installation()?);
        Ok(Self {
            agents,
            folders,
            index: 0,
            error: String::new(),
            en: app.english,
        })
    }
    pub fn title(&self) -> &'static str {
        if self.en {
            "Free session"
        } else {
            "Sesión libre"
        }
    }
    pub fn label(&self, i: usize) -> String {
        let text = match (i + 1 == self.folders.len(), self.en) {
            (true, false) => "Carpeta de Trama",
            (true, true) => "Trama folder",
            (false, false) => "Proyecto actual",
            (false, true) => "Current project",
        };
        format!("{text} · {}", self.folders[i].display())
    }
    pub fn agent(&self) -> String {
        format!(
            "{} · {}",
            if self.en { "Agent" } else { "Agente" },
            name(self.agents.selected[0])
        )
    }
    pub fn start(&mut self, app: &mut Workspace) -> Result<usize> {
        let folder = &self.folders[self.index];
        let tool = self.agents.selected[0];
        let shell = Launch {
            folder,
            mode: "free",
            tool,
            key: "",
            message: String::new(),
            images: &[],
            resume: None,
        }
        .start(&mut app.profile, folder, self.en)?;
        let mut prefs = app.profile.settings().clone();
        prefs.insert("free_tool".into(), tool.into());
        let index = app.session_tab(shell, tool, "free", folder);
        if let Err(e) = app.profile.save(prefs) {
            app.tabs[index].borrow_mut().outcome = Some(e.to_string())
        }
        Ok(index)
    }
}
impl Workspace {
    pub fn session_tab(
        &mut self,
        mut shell: Shell,
        tool: &str,
        mode: &str,
        folder: &Path,
    ) -> usize {
        if let Some(i) = self.tabs.iter().position(|t| {
            t.borrow()
                .session
                .as_ref()
                .is_some_and(|s| s.shell.name == shell.name)
        }) {
            return i;
        }
        shell.bottom = false;
        self.add_session(Session {
            shell,
            tool: tool.into(),
            mode: mode.into(),
            folder: folder.into(),
        })
    }
    pub fn restore_sessions(&mut self) -> Result<()> {
        let server = self.profile.server.clone();
        let rows=self.profile.transaction(|tx|{
            let mut query=tx.prepare("SELECT a.name,a.tool,a.mode,a.project FROM free_tabs f JOIN agents a USING(name) WHERE a.mode IN ('free','issue','resume') ORDER BY f.rowid")?;
            Ok(query.query_map([],|r|Ok((r.get::<_,String>(0)?,r.get::<_,String>(1)?,r.get::<_,String>(2)?,r.get::<_,String>(3)?)))?.collect::<rusqlite::Result<Vec<_>>>()?)
        })?;
        for (name, tool, mode, folder) in rows {
            if valid(&name)
                && self
                    .profile
                    .transaction(|tx| crate::clients::alive(tx, &server, &name))?
            {
                self.session_tab(
                    Shell {
                        server: server.clone(),
                        name,
                        bottom: false,
                    },
                    &tool,
                    &mode,
                    Path::new(&folder),
                );
            }
        }
        Ok(())
    }
    pub fn close_session(&mut self, i: usize) -> Result<()> {
        let tab = self.tabs[i].borrow();
        if let Some(s) = &tab.session {
            let name = &s.shell.name;
            if !valid(name) {
                return Err("session".into());
            }
            self.profile.transaction(|tx| {
                let count = tx.execute("DELETE FROM free_tabs WHERE name=?", [name])?;
                if count == 1
                    && crate::clients::alive(tx, &s.shell.server, name)?
                    && matches!(s.mode.as_str(), "free" | "issue" | "resume")
                    && mux::kill_session(&s.shell.server, name).is_err()
                    && mux::has_session(&s.shell.server, name)
                {
                    return Err("session".into());
                }
                Ok(())
            })?
        }
        Ok(())
    }
}
fn valid(s: &str) -> bool {
    s.starts_with("cx-") && s.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-')
}

/// La personalización se aplica solo al proceso lanzado. No se toca la configuración del cliente.
pub fn status_command(name: &str, folder: &Path) -> Option<String> {
    let path =
        PathBuf::from(std::env::var_os("HOME")?).join(".gemini/antigravity-cli/settings.json");
    match std::fs::File::open(&path) {
        Ok(file) => {
            use std::io::Read;
            let settings: serde_json::Value = serde_json::from_reader(file.take(262145)).ok()?;
            if settings.as_object()?.contains_key("statusLine") {
                return None;
            }
        }
        Err(e) if e.kind() == std::io::ErrorKind::NotFound && !path.is_symlink() => (),
        _ => return None,
    }
    let exe = std::env::current_exe().ok()?;
    let command = [exe.to_str()?, "--agy-status", name, folder.to_str()?]
        .map(|s| format!("'{}'", s.replace('\'', "'\"'\"'")))
        .join(" ");
    Some(serde_json::json!({"statusLine":{"type":"command","command":command,"stack_with_default":true}}).to_string())
}
pub fn capture(name: &str, folder: &str) -> Result<()> {
    use std::io::Read;
    let data: serde_json::Value = serde_json::from_reader(std::io::stdin().take(65537))?;
    let id = data["conversation_id"].as_str().ok_or("id")?;
    if !valid(name) || !recent::identifier(id) || data["cwd"] != folder {
        return Ok(());
    }
    let title = data["conversation_title"]
        .as_str()
        .unwrap_or("")
        .chars()
        .take(256)
        .collect::<String>();
    let path = trama_storage::directory()?.join("trama.db");
    let mut db =
        rusqlite::Connection::open_with_flags(path, rusqlite::OpenFlags::SQLITE_OPEN_READ_WRITE)?;
    db.busy_timeout(std::time::Duration::from_millis(200))?;
    let tx = db.transaction()?;
    if tx.execute("UPDATE agent_runs SET native=?1 WHERE name=?2 AND (native='' OR native=?1) AND EXISTS (SELECT 1 FROM agents JOIN agent_origins USING(name) WHERE name=?2 AND tool='agy' AND folder=?3)",rusqlite::params![format!("agy:{id}"),name,folder])?==1{
 tx.execute("INSERT OR REPLACE INTO agy_history VALUES(?,?,?,unixepoch())",[id,folder,&title])?;
 }
    tx.commit()?;
    Ok(())
}
