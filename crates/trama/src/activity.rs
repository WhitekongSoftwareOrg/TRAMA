#[cfg(feature = "gtk-reference")]
use crate::workspace::Project;
#[cfg(feature = "gtk-reference")]
use gtk::prelude::*;
#[cfg(feature = "gtk-reference")]
use std::{cell::RefCell, rc::Rc};
use trama_core::catalog::{Catalog, Entry, Kind};

#[derive(Default)]
pub struct Map {
    columns: usize,
    rows: usize,
    first: usize,
    limit: usize,
    selected: Option<usize>,
}
impl Map {
    pub fn layout(&mut self, c: &Catalog, columns: usize, max_rows: usize) {
        let columns = columns.max(1);
        let rows = c.visible.len().div_ceil(columns).min(max_rows);
        let selected = c
            .current()
            .filter(|_| c.pinned.is_none())
            .map(|_| c.selected);
        let reveal = self.selected != selected || self.columns != columns || self.rows != rows;
        self.columns = columns;
        self.rows = rows;
        self.limit = c.visible.len();
        self.selected = selected;
        self.scroll(0);
        if reveal && let Some(index) = selected {
            let row = index / columns;
            self.first = self.first.min(row).max((row + 1).saturating_sub(rows));
        }
    }
    pub fn scroll(&mut self, delta: isize) {
        let max = self
            .limit
            .div_ceil(self.columns.max(1))
            .saturating_sub(self.rows);
        self.first = self.first.saturating_add_signed(delta).min(max);
    }
    pub fn at(&self, x: usize, y: usize) -> Option<usize> {
        if x >= self.columns || y >= self.rows {
            return None;
        }
        let i = (self.first + y) * self.columns + x;
        (i < self.limit).then_some(i)
    }
    pub fn cells(&self) -> impl Iterator<Item = (usize, usize, usize)> + '_ {
        (0..self.rows).flat_map(move |y| {
            (0..self.columns).filter_map(move |x| self.at(x, y).map(|i| (x, y, i)))
        })
    }
    pub fn rows(&self) -> usize {
        self.rows
    }
}

pub fn rgb(entry: &Entry) -> (u8, u8, u8) {
    let (done, total) = entry.tasks();
    match entry.kind {
        _ if entry.agent == trama_core::catalog::AgentState::Working => (249, 177, 81),
        _ if entry.agent == trama_core::catalog::AgentState::Waiting => (247, 202, 85),
        Kind::Spec => (86, 165, 230),
        Kind::Archive => (70, 184, 127),
        Kind::Draft | Kind::Change if done == 0 => (131, 145, 164),
        Kind::Change if total == done => (177, 143, 247),
        Kind::Change | Kind::Draft => (249, 177, 81),
    }
}

#[cfg(feature = "gtk-reference")]
const SIZE: i32 = 18;
#[cfg(feature = "gtk-reference")]
pub fn desktop(state: &Rc<RefCell<Project>>, area: &gtk::DrawingArea, refresh: Rc<dyn Fn()>) {
    let map = Rc::new(RefCell::new(Map::default()));
    area.set_focusable(true);
    area.set_has_tooltip(true);
    area.set_draw_func({
        let map = map.clone();
        let state = state.clone();
        move |area, ctx, w, _| {
            let p = state.borrow();
            let c = &p.catalog;
            let mut grid = map.borrow_mut();
            grid.layout(c, (w / SIZE) as usize, 5);
            let height = grid.rows() as i32 * SIZE;
            if area.content_height() != height {
                let weak = area.downgrade();
                gtk::glib::idle_add_local_once(move || {
                    if let Some(area) = weak.upgrade() {
                        area.set_content_height(height)
                    }
                });
            }
            for (x, y, i) in grid.cells() {
                let (r, g, b) = rgb(&c.entries[c.visible[i]]);
                let x = (x as i32 * SIZE) as f64;
                let y = (y as i32 * SIZE) as f64;
                ctx.set_source_rgb(r as f64 / 255., g as f64 / 255., b as f64 / 255.);
                ctx.rectangle(x + 3., y + 3., 12., 12.);
                let _ = ctx.fill();
                if c.selected == i && c.pinned.is_none() {
                    ctx.rectangle(x + 1., y + 1., 16., 16.);
                    ctx.set_line_width(1.5);
                    let _ = ctx.stroke();
                    ctx.set_source_rgb(0.08, 0.12, 0.18);
                    ctx.rectangle(x + 7., y + 7., 4., 4.);
                    let _ = ctx.fill();
                }
            }
        }
    });
    let click = gtk::GestureClick::new();
    click.set_button(1);
    click.connect_pressed({
        let map = map.clone();
        let state = state.clone();
        let refresh = refresh.clone();
        move |_, _, x, y| {
            let index = map
                .borrow()
                .at(x as usize / SIZE as usize, y as usize / SIZE as usize);
            if let Some(i) = index {
                state.borrow_mut().catalog.select(i);
                refresh()
            }
        }
    });
    area.add_controller(click);
    area.connect_query_tooltip({
        let map = map.clone();
        let state = state.clone();
        move |_, x, y, _, tip| {
            let Some(i) = map
                .borrow()
                .at(x as usize / SIZE as usize, y as usize / SIZE as usize)
            else {
                return false;
            };
            let p = state.borrow();
            let Some(&j) = p.catalog.visible.get(i) else {
                return false;
            };
            let entry = &p.catalog.entries[j];
            tip.set_text(Some(&format!(
                "{} · {}",
                entry.title,
                p.entry_status(entry)
            )));
            true
        }
    });
    let scroll = gtk::EventControllerScroll::new(
        gtk::EventControllerScrollFlags::VERTICAL | gtk::EventControllerScrollFlags::DISCRETE,
    );
    scroll.connect_scroll({
        let map = map.clone();
        move |control, _, dy| {
            map.borrow_mut().scroll(dy as isize);
            if let Some(w) = control.widget() {
                w.queue_draw()
            }
            gtk::glib::Propagation::Stop
        }
    });
    area.add_controller(scroll);
    let keys = gtk::EventControllerKey::new();
    keys.connect_key_pressed(move |control, key, _, _| {
        #[cfg(feature = "gtk-reference")]
        use gtk::gdk::Key;
        let delta = match key {
            Key::Up => -1,
            Key::Down => 1,
            Key::Page_Up => -5,
            Key::Page_Down => 5,
            _ => return gtk::glib::Propagation::Proceed,
        };
        map.borrow_mut().scroll(delta);
        if let Some(w) = control.widget() {
            w.queue_draw()
        }
        gtk::glib::Propagation::Stop
    });
    area.add_controller(keys);
}

#[test]
fn across_pages() {
    use trama_core::catalog::Filter;
    let entries = (0..201)
        .map(|i| Entry::new(i.to_string().into(), Kind::Change, i.to_string(), vec![]))
        .collect();
    let mut c = Catalog {
        entries,
        ..Default::default()
    };
    c.search(Filter::All, String::new());
    let mut grid = Map::default();
    grid.layout(&c, 10, 5);
    assert_eq!(grid.cells().count(), 50);
    grid.scroll(10);
    grid.layout(&c, 10, 5);
    assert_eq!(grid.at(6, 3), Some(136));
    assert_eq!(c.selected, 0);
    c.select(grid.at(6, 3).unwrap());
    assert_eq!(c.page(), 100..200);
    c.select(200);
    grid.layout(&c, 10, 5);
    assert_eq!(grid.at(0, 4), Some(200));
    assert_eq!(grid.at(1, 4), None);
    grid.layout(&c, 42, 5);
    assert_eq!(grid.cells().count(), 201);
    c.search(Filter::Specs, String::new());
    grid.layout(&c, 10, 5);
    assert_eq!(grid.cells().count(), 0);
}

#[derive(Default)]
pub struct Progress {
    pub lines: Vec<String>,
    pub links: Vec<(usize, usize)>,
    checked: Vec<bool>,
    pub selected: usize,
    key: std::path::PathBuf,
}
impl Progress {
    pub fn update(&mut self, p: &crate::workspace::Project) {
        let tr = |a, b| p.tr(a, b);
        let Some(e) = p
            .catalog
            .current()
            .filter(|e| matches!(e.kind, Kind::Change | Kind::Archive))
        else {
            *self = Default::default();
            return;
        };
        if self.key != e.key {
            self.selected = 0;
            self.key = e.key.clone()
        }
        self.lines.clear();
        self.links.clear();
        self.checked.clear();
        let (done, total) = e.tasks();
        let mut tasks = vec![];
        if let Some(doc) = e.documents.iter().find(|d| d.path.ends_with("tasks.md")) {
            use pulldown_cmark::{Event, Options, Parser, TagEnd};
            let mut collecting = false;
            for event in Parser::new_ext(&doc.text, Options::ENABLE_TASKLISTS) {
                match event {
                    Event::TaskListMarker(ok) => {
                        self.checked.push(ok);
                        tasks.push(if ok { "✓  " } else { "○  " }.to_owned());
                        collecting = true
                    }
                    Event::Text(s) | Event::Code(s) if collecting => {
                        tasks.last_mut().unwrap().push_str(&s)
                    }
                    Event::End(TagEnd::Item | TagEnd::Paragraph)
                    | Event::SoftBreak
                    | Event::HardBreak => collecting = false,
                    _ => (),
                }
            }
        }
        let lines = &mut self.lines;
        lines.push(tr("Sigue la trama", "Follow the trama").to_string());
        lines.push(format!(
            "✓  {} · {}",
            tr("Especificación creada", "Specification created"),
            e.title
        ));
        let unknown = tr("Sin verificar", "Unverified");
        let mut target = String::new();
        let mut publication = unknown;
        let mut pr = None;
        let mut integrated = unknown;
        if let Some(g) = &e.git {
            lines.push(format!(
                "✓  {} · {} ← {}",
                tr("Rama creada", "Branch created"),
                g.name,
                if g.source.is_empty() {
                    unknown
                } else {
                    &g.source
                }
            ));
            publication = if g.synced {
                tr("Sincronizada", "Synced")
            } else if e.publication == trama_core::catalog::Publication::Push {
                tr("Pendiente de subir", "Pending push")
            } else {
                unknown
            };
            target = g.target.clone();
            if let Some((number, conflict)) = g.review {
                pr = Some(format!(
                    "✓  Pull request #{number} {}",
                    if conflict {
                        tr("Conflicto", "Conflict")
                    } else {
                        ""
                    }
                ))
            }
            if g.local_merged {
                target = crate::branches::local_base(&g.source)
                    .unwrap_or(&g.source)
                    .to_owned();
                integrated = tr("✓  Integrada localmente", "✓  Merged locally");
            } else {
                integrated = match g.integrated {
                    Some(true) => tr("✓  Integrada", "✓  Integrated"),
                    Some(false) => tr("○  Sin integrar", "○  Not integrated"),
                    None => unknown,
                };
            }
        } else {
            lines.push(tr("○  Sin rama propia", "○  No dedicated branch").into())
        }
        lines.push(format!(
            "{}  {} · {}",
            if done > 0 && done == total {
                "✓"
            } else {
                "○"
            },
            tr("Desarrollo", "Development"),
            p.entry_status(e)
        ));
        let first = lines.len();
        for t in &tasks {
            lines.push(format!("   │  {t}"))
        }
        lines.push(format!(
            "│  {} · {publication}",
            tr("Publicación", "Publication")
        ));
        lines.extend(pr);
        lines.push(format!("└  {integrated} · {target}"));
        lines.push(if let Some(percent) = (done * 100).checked_div(total) {
            format!(
                "{}  {done}/{total} · {}%",
                tr("Progreso", "Progress"),
                percent
            )
        } else {
            tr("Sin tareas", "No tasks").into()
        });
        for (i, t) in tasks.into_iter().enumerate() {
            self.links.push((first + i, lines.len()));
            lines.push(t)
        }
        self.step(0)
    }
    pub fn step(&mut self, d: isize) {
        self.selected = self
            .selected
            .saturating_add_signed(d)
            .min(self.lines.len().saturating_sub(1))
    }
    pub fn select_task(&mut self, index: usize) -> Option<bool> {
        self.selected = self.links.get(index)?.1;
        self.checked.get(index).copied()
    }
    pub fn jump(&mut self) {
        for &(a, b) in &self.links {
            if self.selected == a {
                self.selected = b;
                return;
            }
            if self.selected == b {
                self.selected = a;
                return;
            }
        }
    }
}
