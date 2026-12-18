use crate::{
    clients::{Choices, Launch},
    workspace::Workspace,
};
use std::path::Path;
use trama_storage::Result;

#[derive(Default)]
pub struct View {
    pub query: String,
    pub rows: Vec<String>,
    pub offset: usize,
    pub error: String,
    next: Option<std::time::Instant>,
}
impl View {
    pub fn poll(&mut self, db: &Path, en: bool) -> bool {
        if self.next.is_some_and(|t| t > std::time::Instant::now()) {
            return false;
        }
        self.next = Some(std::time::Instant::now() + std::time::Duration::from_secs(1));
        match list(db, en, &self.query) {
            Ok(rows) => {
                if rows == self.rows && self.error.is_empty() {
                    return false;
                }
                self.error.clear();
                self.rows = rows;
                self.offset = self.offset.min(self.rows.len().saturating_sub(1))
            }
            Err(e) => self.error = e.to_string(),
        }
        true
    }
    pub fn input(&mut self, value: Option<&str>) {
        if let Some(s) = value {
            self.query.push_str(s)
        } else {
            self.query.pop();
        }
        self.next = None;
        self.offset = 0
    }
}
fn list(db: &Path, en: bool, query: &str) -> Result<Vec<String>> {
    let db = rusqlite::Connection::open_with_flags(db, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)?;
    db.busy_timeout(std::time::Duration::from_millis(100))?;
    let mut q=db.prepare("SELECT j.id,j.name,j.directory,j.interval_seconds,j.next_run,a.started,a.finished,a.error,j.agent FROM jobs j LEFT JOIN job_attempts a ON a.rowid=(SELECT rowid FROM job_attempts WHERE job_id=j.id ORDER BY due DESC LIMIT 1) ORDER BY j.next_run IS NULL,j.next_run,j.name")?;
    let mut rows = q.query([])?;
    let mut result = vec![];
    let tr = |es: &'static str, english: &'static str| if en { english } else { es };
    let needle = query.to_lowercase();
    while let Some(row) = rows.next()? {
        let text = |i| row.get::<_, String>(i).unwrap_or_default();
        let id = text(0);
        let name = text(1);
        if !id.to_lowercase().contains(&needle) && !name.to_lowercase().contains(&needle) {
            continue;
        }
        let mode = row.get::<_, i64>(3).map_or_else(
            |_| tr("Única", "Once").to_owned(),
            |seconds| format!("{} · {seconds}s", tr("Periódica", "Periodic")),
        );
        let running = !text(5).is_empty() && text(6).is_empty();
        let last = if running {
            tr("En ejecución", "Running")
        } else if text(6).is_empty() {
            "—"
        } else if text(7).is_empty() {
            tr("Completada", "Completed")
        } else {
            tr("Fallida", "Failed")
        };
        let state = if running || text(4).is_empty() {
            last
        } else {
            tr("Programada", "Scheduled")
        };
        let when = if text(4).is_empty() {
            "—".to_string()
        } else {
            text(4)
        };
        result.push(format!(
            "{name} · {id} · {state}\n{} · {} · {mode}\n{} {when}   {} {last}",
            text(2),
            text(8),
            tr("Próxima", "Next"),
            tr("Última", "Last")
        ))
    }
    if result.is_empty() {
        result.push(
            if needle.is_empty() {
                tr("Sin tareas programadas", "No scheduled tasks")
            } else {
                tr("Sin resultados", "No matches")
            }
            .into(),
        )
    }
    Ok(result)
}
pub fn start(app: &mut Workspace, i: usize) -> Result<usize> {
    let folder = app.tabs[i].borrow().path.clone();
    let tool = Choices::load(app.profile.settings()).selected[0];
    let skill = crate::sessions::installation()?.join(".agents/skills/trama-schedule/SKILL.md");
    let instructions=app.tr("Ayuda a programar una tarea en Trama. Espera a que la persona explique el encargo. No lo ejecutes. Pregunta por las instrucciones, el directorio, la fecha futura, la zona horaria y el intervalo si se repite. Solo cuando esté todo claro, usa la skill una vez e informa del identificador y próximo inicio.","Help schedule a task in Trama. Wait for the user to explain the task. Do not execute it. Ask for missing instructions, directory, future time, time zone and interval for recurring jobs. Only once complete, use the skill once and report the identifier and next start.");
    let message = format!(
        "{instructions}\n{}\n$TRAMA_CLI jobs create",
        skill.display()
    );
    let shell = Launch {
        folder: &folder,
        tool,
        mode: "free",
        key: "",
        message,
        images: &[],
        resume: None,
    }
    .start(&mut app.profile, &folder, app.english)?;
    Ok(app.session_tab(shell, tool, "free", &folder))
}
