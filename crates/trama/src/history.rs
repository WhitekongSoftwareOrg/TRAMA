//! Vista de consulta independiente del filtro y de la selección del lector.
use crate::workspace::Project;
use rusqlite::{Connection, OpenFlags, OptionalExtension};
use std::{
    collections::BTreeMap,
    path::{Path, PathBuf},
    thread::JoinHandle,
    time::{Duration, Instant},
};
use trama_core::{catalog::Kind, git};
use trama_storage::Result;

#[derive(Default)]
pub struct View {
    base: String,
    documents: bool,
    index: usize,
    next: Option<Instant>,
    worker: Option<JoinHandle<Output>>,
    output: Output,
}
#[derive(Default, PartialEq)]
struct Output {
    refs: Vec<String>,
    count: usize,
    base: String,
    text: String,
    english: bool,
}
impl View {
    pub fn text(&self) -> &str {
        &self.output.text
    }
    pub fn reset(&mut self) {
        self.worker = None;
        self.next = None;
        self.output.text.clear();
    }
    pub fn cycle(&mut self) {
        let refs = &self.output.refs;
        if refs.is_empty() {
            return;
        }
        let index = refs
            .iter()
            .position(|v| v == &self.output.base)
            .map_or(0, |i| (i + 1) % refs.len());
        self.base = refs[index].clone();
        self.index = 0;
        self.reset();
    }
    pub fn step(&mut self, delta: isize) {
        if self.documents && self.output.count > 0 {
            self.index =
                (self.index as isize + delta).rem_euclid(self.output.count as isize) as usize;
            self.reset()
        }
    }
    pub fn toggle_documents(&mut self) {
        self.documents = !self.documents;
        self.reset()
    }
    pub fn poll(&mut self, p: &mut Project) -> bool {
        p.monitor.tree_visible = true;
        let mut changed = false;
        if self.worker.as_ref().is_some_and(|job| job.is_finished()) {
            let result = self.worker.take().unwrap().join().unwrap_or_default();
            if result.english == p.english && result != self.output {
                self.output = result;
                changed = true;
            }
        }
        if self.worker.is_none()
            && (self.output.english != p.english || self.next.is_none_or(|t| t <= Instant::now()))
        {
            let root = p.path.clone();
            let db = p.database.clone();
            let entries = p
                .catalog
                .entries
                .iter()
                .map(|e| (e.kind, e.title.clone(), p.branches.get(&e.key).cloned()))
                .collect();
            let selected = self.base.clone();
            let docs = self.documents.then_some(self.index);
            let en = p.english;
            let remote = p.monitor.remote.clone();
            self.next = Some(Instant::now() + Duration::from_secs(3));
            self.worker = std::thread::Builder::new()
                .spawn(move || {
                    render(&root, &db, entries, &selected, docs, en, &remote).unwrap_or_else(|_| {
                        Output {
                            english: en,
                            text: if en {
                                "No history available"
                            } else {
                                "Sin historial disponible"
                            }
                            .into(),
                            ..Default::default()
                        }
                    })
                })
                .ok();
        }
        changed
    }
}
type Item = (Kind, String, Option<PathBuf>);
fn render(
    root: &Path,
    database: &Path,
    entries: Vec<Item>,
    selected: &str,
    docs: Option<usize>,
    en: bool,
    remote: &crate::status::Remote,
) -> Result<Output> {
    let db = Connection::open_with_flags(database, OpenFlags::SQLITE_OPEN_READ_ONLY)?;
    let selected = if selected.is_empty() {
        db.query_row(
            "SELECT ref FROM project_bases WHERE project=?",
            [root.to_str()],
            |r| r.get::<_, String>(0),
        )
        .optional()?
        .unwrap_or_default()
    } else {
        selected.to_owned()
    };
    let branches = crate::branches::list(&db, root)?;
    let trees = branches
        .iter()
        .map(|b| (b.name.clone(), b.root.clone()))
        .collect::<BTreeMap<_, _>>();
    let history = git::history(root, &selected, &trees).ok_or("Git")?;
    let tr = |es: &'static str, english: &'static str| if en { english } else { es };
    let mut lines = vec![format!("Base · {}", git::short(&history.base))];
    let mut count = 0;
    if let Some(index) = docs {
        let revision = history.revision.as_deref().ok_or("Git")?;
        let items = git::snapshot(root, revision)?;
        let documents: Vec<_> = items.into_iter().flat_map(|e| e.documents).collect();
        count = documents.len();
        if count == 0 {
            lines.push(tr("Sin documentos OpenSpec", "No OpenSpec documents").into())
        } else {
            let i = index % count;
            let doc = &documents[i];
            lines.push(format!(
                "{} · ← {}/{} →",
                tr("Solo lectura", "Read only"),
                i + 1,
                count
            ));
            lines.push(doc.path.strip_prefix(root)?.display().to_string());
            lines.push(String::new());
            lines.push(doc.text.clone());
        }
    } else {
        let mut linked = BTreeMap::<String, Vec<String>>::new();
        let mut unassigned = vec![];
        for (kind, title, path) in entries {
            let label = match kind {
                Kind::Draft => tr("Borrador", "Draft"),
                Kind::Spec => tr("Vigente", "Current"),
                Kind::Archive => tr("Archivado", "Archived"),
                Kind::Change => tr("Cambio", "Change"),
            };
            let name = format!("{label} · {title}");
            if let Some(branch) = branches
                .iter()
                .find(|b| Some(&b.root) == path.as_ref() && history.branches.contains_key(&b.name))
            {
                linked.entry(branch.name.clone()).or_default().push(name)
            } else {
                unassigned.push(name)
            }
        }
        for (name, mut state) in history.branches {
            if state != Some(true)
                && let Some(target) = &history.revision
                && let Some(branch) = branches.iter().find(|b| b.name == name)
                && let Some((head, false)) = git::local_state(&branch.root, &name)
                && remote.merged(branch, &head, target)
            {
                state = Some(true)
            }
            let status = match state {
                Some(true) => tr("Integrada", "Integrated"),
                Some(false) => tr("Sin integrar", "Not integrated"),
                None => tr("Sin verificar", "Unverified"),
            };
            let items = linked
                .remove(&name)
                .map(|v| v.join(", "))
                .unwrap_or_else(|| tr("Sin especificación", "No specification").into());
            lines.push(format!("\n{name} · {status}\n  {items}"));
        }
        lines.push(String::new());
        lines.push(if history.graph.is_empty() {
            tr("Historial incompleto", "Incomplete history").into()
        } else {
            history.graph
        });
        if !unassigned.is_empty() {
            lines.push(format!(
                "\n{}",
                tr("Sin rama propia", "No dedicated branch")
            ));
            lines.extend(unassigned);
        }
    }
    Ok(Output {
        refs: history.refs,
        count,
        base: history.base,
        text: lines.join("\n"),
        english: en,
    })
}
