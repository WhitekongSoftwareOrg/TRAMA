use crate::differences::View;
use ratatui::{
    prelude::*,
    widgets::{Block, Paragraph},
};
pub fn draw(v: &View, f: &mut Frame) {
    let [title, content] =
        Layout::vertical([Constraint::Length(2), Constraint::Min(1)]).areas(f.area());
    let [files, patch] =
        Layout::horizontal([Constraint::Percentage(30), Constraint::Min(1)]).areas(content);
    let tabs = if v.en {
        ["Full branch", "Uncommitted"]
    } else {
        ["Rama completa", "Sin commit"]
    };
    let mut bar = vec![];
    for (i, t) in tabs.iter().enumerate() {
        let label = Span::raw(format!(" {t} "));
        bar.push(if i == usize::from(v.pending) {
            label.reversed()
        } else if v.standalone() {
            label.dim()
        } else {
            label
        })
    }
    bar.push(Span::raw("   ← →    R ↻    Esc"));
    f.render_widget(
        Paragraph::new(vec![Line::from(bar), Line::from(v.caption())]),
        title,
    );
    let rows = v
        .files
        .iter()
        .enumerate()
        .map(|(i, (path, k))| {
            let row = Line::from(format!("{k} {path}"));
            if i == v.index { row.reversed() } else { row }
        })
        .collect::<Vec<_>>();
    f.render_widget(
        Paragraph::new(rows)
            .block(Block::bordered())
            .scroll((v.index.saturating_sub(5) as u16, 0)),
        files,
    );
    let lines = v
        .patch
        .lines()
        .map(|line| {
            if line.starts_with('+') {
                Line::from(line).green()
            } else if line.starts_with('-') {
                Line::from(line).red()
            } else {
                Line::from(line)
            }
        })
        .collect::<Vec<_>>();
    f.render_widget(
        Paragraph::new(lines)
            .block(Block::bordered())
            .scroll((v.scroll, 0)),
        patch,
    )
}
