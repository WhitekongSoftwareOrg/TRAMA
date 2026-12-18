use crate::workspace::Project;
use ratatui::{
    prelude::*,
    widgets::{Block, BorderType, Borders, Paragraph},
};
use trama_core::catalog::{Catalog, Filter, Group};

#[derive(Default)]
pub(super) struct Navigation {
    pub grid: crate::activity::Map,
    pub map: Rect,
    pub preview: Option<(std::path::PathBuf, Text<'static>)>,
    pub notice: Option<&'static str>,
    pub cursor: usize,
    pub expanded: bool,
    pub list_only: bool,
    pub hits: Vec<(Rect, Hit)>,
    pub list: Rect,
    pub document: Rect,
}

#[derive(Clone, Copy)]
pub(super) enum Hit {
    Filter(Filter),
    Group(Group),
    History(char),
    Search,
    Row(usize),
    Document(isize),
    Copy,
    Edit,
    Complete,
    Delete,
}

impl Navigation {
    pub fn controls(&mut self, frame: &mut Frame, area: Rect, tab: &Project, searching: bool) {
        let compact = area.width < 63;
        let width = if compact { 28 } else { 48 };
        let [bar, query] =
            Layout::horizontal([Constraint::Length(width), Constraint::Min(1)]).areas(area);
        let labels = match (tab.english, compact) {
            (true, true) => ["All", "Plan", "Base", "Pend."],
            (false, true) => ["Todo", "Plan", "Base", "Pend."],
            (true, false) => ["All", "Changes", "Current", "Pending"],
            (false, false) => ["Todas", "Cambios", "Vigentes", "Pendientes"],
        };
        let filters = [Filter::All, Filter::Changes, Filter::Specs, Filter::Pending];
        for ((rect, filter), label) in Layout::horizontal([Constraint::Ratio(1, 4); 4])
            .split(bar)
            .iter()
            .zip(filters)
            .zip(labels)
        {
            let active = filter == tab.catalog.filter;
            let block = Block::new()
                .border_type(BorderType::Rounded)
                .borders(if active {
                    Borders::TOP | Borders::LEFT | Borders::RIGHT
                } else {
                    Borders::ALL
                });
            let mut item = Paragraph::new(label).centered().block(block);
            if active {
                item = item.cyan().bold()
            }
            frame.render_widget(item, *rect);
            self.hits.push((*rect, Hit::Filter(filter)));
        }
        let field = Paragraph::new(format!("/ {}", tab.catalog.query)).block(Block::bordered());
        frame.render_widget(if searching { field.reversed() } else { field }, query);
        self.hits.push((query, Hit::Search));
    }

    pub fn groups(&mut self, frame: &mut Frame, area: Rect, tab: &Project) -> Rect {
        if tab.catalog.filter != Filter::Changes {
            return area;
        }
        let columns = if area.width >= 80 {
            4
        } else if area.width >= 46 {
            2
        } else {
            1
        };
        let count = 4 / columns;
        let [header, rest] =
            Layout::vertical([Constraint::Length(count), Constraint::Min(0)]).areas(area);
        for (i, group) in Group::OPTIONS.into_iter().enumerate() {
            let col = i as u16 % columns;
            let row = i as u16 / columns;
            let width = header.width / columns;
            let rect =
                Rect::new(header.x + width * col, header.y + row, width, 1).intersection(header);
            let active = group == tab.catalog.group;
            let label = group.label(tab.english);
            let text = if width >= 24 {
                format!("{} {label}", i + 1)
            } else {
                label.into()
            };
            let item = Paragraph::new(text).centered();
            frame.render_widget(if active { item.reversed().bold() } else { item }, rect);
            self.hits.push((rect, Hit::Group(group)));
        }
        rest
    }
    pub fn activity(&mut self, frame: &mut Frame, area: Rect, tab: &Project) -> Rect {
        let c = &tab.catalog;
        let width = (area.width / 2).max(1);
        self.grid.layout(
            c,
            width as usize,
            area.height.saturating_sub(6).min(5) as usize,
        );
        let [list, map] = Layout::vertical([
            Constraint::Min(0),
            Constraint::Length(self.grid.rows() as u16),
        ])
        .areas(area);
        self.map = map;
        for (x, y, i) in self.grid.cells() {
            let rect = Rect::new(map.x + x as u16 * 2, map.y + y as u16, 2.min(area.width), 1);
            let (r, g, b) = crate::activity::rgb(&c.entries[c.visible[i]]);
            let item = if c.selected == i && c.pinned.is_none() {
                "▣"
            } else {
                "■"
            };
            frame.render_widget(Paragraph::new(item).fg(Color::Rgb(r, g, b)), rect);
            self.hits.push((rect, Hit::Row(i)));
        }
        list
    }
    pub fn rows(&mut self, frame: &mut Frame, area: Rect, tab: &Project) {
        let c = &tab.catalog;
        self.list = area;
        if c.visible.is_empty() {
            frame.render_widget(
                Paragraph::new(tab.tr("Sin resultados", "No results")).block(Block::bordered()),
                area,
            );
            return;
        }
        let page = c.page();
        let first = page.start.saturating_sub(1);
        let last = page.end.min(c.visible.len() - 1);
        self.cursor = self.cursor.clamp(first, last);
        let wide = area.width >= 76;
        let width = usize::from(area.width.saturating_sub(3)).max(1);
        let mut y = area.y;
        if wide {
            let fields = tab.headers().map(str::to_owned);
            let header = table_lines("  ", &fields, width, true);
            frame.render_widget(
                Paragraph::new(header).bold().cyan(),
                Rect::new(area.x, y, area.width, 1),
            );
            y += 1;
        }
        let rows = (first..=last)
            .map(|i| {
                let focus = i == self.cursor;
                let marker = match (i == c.selected && c.pinned.is_none(), focus) {
                    (true, true) => "▌›",
                    (true, false) => "▌ ",
                    (false, true) => " ›",
                    _ => "  ",
                };
                let mut lines = if i < page.start || i >= page.end {
                    let text = if i < page.start {
                        tab.tr("Anterior", "Previous")
                    } else {
                        tab.tr("Siguiente", "Next")
                    };
                    vec![Line::from(format!("{marker} {text}")).bold()]
                } else {
                    table_lines(marker, &tab.fields(&c.entries[c.visible[i]]), width, wide)
                };
                lines.push(Line::from("─".repeat(area.width as usize)).dark_gray());
                (i, lines)
            })
            .collect::<Vec<_>>();
        let mut start = self.cursor - first;
        let mut space =
            usize::from(area.bottom().saturating_sub(y)).saturating_sub(rows[start].1.len());
        if self.cursor + 1 == page.end && last == page.end {
            space = space.saturating_sub(2)
        }
        while start > 0 && rows[start - 1].1.len() <= space {
            start -= 1;
            space -= rows[start].1.len()
        }
        for (i, lines) in rows.into_iter().skip(start) {
            if y >= area.bottom()
                || (i > self.cursor && lines.len() > usize::from(area.bottom() - y))
            {
                break;
            }
            let rect = Rect::new(
                area.x,
                y,
                area.width,
                lines.len().min(usize::from(area.bottom() - y)) as u16,
            );
            let row = Paragraph::new(lines);
            frame.render_widget(
                if i == self.cursor {
                    row.reversed()
                } else {
                    row
                },
                rect,
            );
            self.hits.push((rect, Hit::Row(i)));
            y += rect.height;
        }
    }

    pub fn step(&mut self, c: &Catalog, delta: isize) {
        let page = c.page();
        self.cursor = self.cursor.saturating_add_signed(delta).clamp(
            page.start.saturating_sub(1),
            page.end.min(c.visible.len().saturating_sub(1)),
        );
    }
    pub fn activate(&mut self, c: &mut Catalog) {
        c.select(self.cursor);
        self.cursor = c.selected;
        self.list_only = false;
    }
}

fn wrap(text: &str, width: usize) -> Vec<String> {
    let mut lines = Vec::new();
    let mut line = String::new();
    let mut used = 0;
    for ch in text.chars() {
        let n = Span::raw(ch.to_string()).width();
        if used + n > width && !line.is_empty() {
            lines.push(std::mem::take(&mut line));
            used = 0
        }
        line.push(ch);
        used += n;
    }
    if !line.is_empty() {
        lines.push(line)
    }
    lines
}

fn table_lines(marker: &str, fields: &[String; 4], width: usize, wide: bool) -> Vec<Line<'static>> {
    let mut lines = Vec::new();
    if wide {
        let widths = [width - 53, 18, 16, 19];
        let cols: Vec<_> = fields
            .iter()
            .zip(widths)
            .map(|(field, n)| wrap(field, n - 1))
            .collect();
        for row in 0..cols.iter().map(Vec::len).max().unwrap_or_default() {
            let mut spans = vec![Span::raw(format!(
                "{} ",
                if row == 0 { marker } else { "  " }
            ))];
            for (i, col) in cols.iter().enumerate() {
                let cell = Span::raw(col.get(row).cloned().unwrap_or_default());
                let pad = widths[i].saturating_sub(cell.width());
                spans.push(if i == 0 { cell.bold() } else { cell });
                spans.push(Span::raw(" ".repeat(pad)));
            }
            lines.push(Line::from(spans))
        }
    } else {
        for (i, field) in fields.iter().enumerate() {
            for part in wrap(field, width) {
                let line = Line::from(format!(
                    "{} {part}",
                    if lines.is_empty() { marker } else { "  " }
                ));
                lines.push(if i == 0 { line.bold() } else { line })
            }
        }
    }
    lines
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::Workspace;
    use trama_storage::{Profile, Result};

    #[test]
    fn cursor_and_page_controls() -> Result<()> {
        let tmp = tempfile::tempdir()?;
        let root = tmp.path().join("repo");
        for i in 1..=201 {
            let folder = root.join(format!("openspec/specs/entry-{i:03}"));
            std::fs::create_dir_all(&folder)?;
            std::fs::write(folder.join("spec.md"), format!("Document {i}"))?;
        }
        let mut app = Workspace::new(Profile::open(&tmp.path().join("data"))?, root.clone())?;
        app.open(root)?;
        let mut tab = app.tabs[0].borrow_mut();
        let mut nav = Navigation::default();
        let mut terminal = Terminal::new(ratatui::backend::TestBackend::new(80, 24))?;
        let mut rows = |nav: &mut Navigation, tab: &Project| -> Result<Vec<usize>> {
            nav.hits.clear();
            terminal.draw(|frame| nav.rows(frame, frame.area(), tab))?;
            Ok(nav
                .hits
                .iter()
                .filter_map(|(_, hit)| match hit {
                    Hit::Row(i) => Some(*i),
                    _ => None,
                })
                .collect())
        };
        // Una cabecera y once filas completas de contenido y separador.
        assert_eq!(rows(&mut nav, &tab)?, (0..11).collect::<Vec<_>>());
        assert_eq!(nav.hits[0].0.y, 1);
        assert!(nav.hits.iter().all(|(rect, _)| rect.height == 2));
        for page in [0, 100] {
            nav.step(&tab.catalog, 99);
            assert_eq!(tab.catalog.selected, page);
            assert_eq!(rows(&mut nav, &tab)?.last(), Some(&(page + 100)));
            nav.step(&tab.catalog, 1);
            assert_eq!(tab.catalog.page(), page..page + 100);
            nav.activate(&mut tab.catalog);
            assert_eq!(tab.catalog.selected, page + 100);
        }
        assert_eq!(rows(&mut nav, &tab)?, vec![199, 200]);
        assert_eq!(tab.catalog.read().unwrap().text, "Document 201");
        nav.step(&tab.catalog, -1);
        nav.activate(&mut tab.catalog);
        assert_eq!(tab.catalog.page(), 100..200);
        assert_eq!(tab.catalog.read().unwrap().text, "Document 200");
        tab.catalog.search(Filter::Specs, "  ENTRY-00 ".into());
        nav.cursor = tab.catalog.selected;
        assert_eq!(nav.cursor, 0);
        assert_eq!(tab.catalog.visible.len(), 9);
        Ok(())
    }
}
