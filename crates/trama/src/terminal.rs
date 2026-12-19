mod appearance;
mod delete;
mod differences;
mod editor;
mod navigation;
use crate::{
    Workspace,
    folders::{Folders, name},
};
use crossterm::{
    event::{self, Event, KeyCode},
    execute,
    terminal::*,
};
use navigation::{Hit, Navigation};
use ratatui::{
    prelude::*,
    widgets::{Block, Borders, List, ListState, Paragraph},
};
use std::io::{self, Write};
use trama_core::catalog::Filter;
use trama_storage::Result;

struct Restore(bool);
impl Drop for Restore {
    fn drop(&mut self) {
        if self.0 {
            let _ = write!(io::stdout(), "\x1b]111\x07");
        }
        let _ = execute!(
            io::stdout(),
            event::DisableBracketedPaste,
            event::DisableMouseCapture,
            LeaveAlternateScreen,
            crossterm::cursor::Show
        );
        let _ = disable_raw_mode();
    }
}

pub fn run(mut app: Workspace) -> Result<()> {
    enable_raw_mode()?;
    let bg = std::env::var("TRAMA_TERMINAL_BG").as_deref() != Ok("0")
        && std::env::var("TERM").as_deref() != Ok("dumb");
    let _guard = Restore(bg);
    execute!(
        io::stdout(),
        EnterAlternateScreen,
        event::EnableMouseCapture,
        event::EnableBracketedPaste
    )?;
    let mut connections = crate::connections::Connections::default();
    let mut pairing = false;
    let web = crate::web::Web::start().ok();
    let mut control = crate::agent::control::Control::start(&app).ok();
    let mut prefs = crate::settings::Settings::load(app.profile.settings());
    let mut attachment: Option<String> = None;
    let mut plan: Option<(crate::planning::Plan, tui_textarea::TextArea<'static>)> = None;
    let mut git_form: Option<(crate::base::Form, usize)> = None;
    let mut publication: Option<crate::publication::Panel> = None;
    let mut review_offset = 0u16;
    let mut conversations = crate::sessions::History::default();
    conversations.refresh(&app);
    let mut browsing = false;
    let mut services = crate::services::Panel::default();
    let mut showing_services = false;
    let mut resizing_services = false;
    let mut service_width = app
        .profile
        .settings()
        .get("services")
        .and_then(|v| v.as_u64())
        .unwrap_or(32);
    let mut alerts = crate::sessions::alerts::Alerts::default();
    let mut showing_alerts = false;
    let mut progress: Option<crate::activity::Progress> = None;
    let mut activation = None;
    let mut picker: Option<crate::sessions::Picker> = None;
    let mut diff: Option<crate::differences::View> = None;
    let mut deletion: Option<delete::Prompt> = None;
    let mut editor: Option<editor::Editor> = None;
    let mut settings: Option<appearance::Form> = None;
    if bg {
        write!(io::stdout(), "\x1b]11;{}\x07", prefs.colors().0)?;
    }
    let mut term = Terminal::new(CrosstermBackend::new(io::stdout()))?;
    let mut selection = ListState::default().with_selected(Some(0));
    #[derive(Default)]
    struct Pane {
        shell: Option<crate::shell::Shell>,
        history: Option<crate::history::View>,
        history_offset: u16,
        nav: Navigation,
        searching: bool,
        offset: u16,
    }
    let mut views = vec![Pane::default()];
    let session_view = |t: &crate::workspace::Project| Pane {
        shell: t.session.as_ref().map(|s| s.shell.clone()),
        ..Pane::default()
    };
    views.extend(app.tabs.iter().map(|t| session_view(&t.borrow())));
    let mut current = 0usize;
    let mut last = 0usize;
    let mut cloning: Option<crate::clone::CloneForm> = None;
    let mut editing = false;
    let mut folders = Folders::new(app.cwd.clone());
    let mut message = String::new();
    let mut scene = crate::scenes::Scene::first()?;
    let interval = std::time::Duration::from_millis(250);
    let mut next = std::time::Instant::now() + interval;
    let mut recent = Vec::new();
    let mut reload = true;
    loop {
        if let Some(c) = &mut control {
            c.sections.clear();
            for (section, visible) in [
                ("terminal", views[current].shell.is_some()),
                ("connections", pairing),
                ("services", showing_services),
                ("progress", progress.is_some()),
                ("sessions", browsing),
                ("free", picker.is_some()),
                ("diff", diff.is_some()),
                ("settings", settings.is_some()),
                ("git", git_form.is_some()),
                ("plan", plan.is_some()),
                ("clone", cloning.is_some()),
            ] {
                if visible {
                    c.sections.push(section)
                }
            }
            c.plan_files = plan
                .as_ref()
                .filter(|_| attachment.is_none())
                .map(|(form, _)| form.files.len());
            c.all_ports = services.all;
            c.widths.clear();
            let cols = u64::from(term.size()?.width);
            if showing_services && cols >= 64 && services.prompt().is_none() {
                let max = cols - 33;
                c.widths
                    .insert("services", (22, max, service_width.clamp(22, max)));
            }
            c.tick(
                &mut app,
                current.checked_sub(1),
                pairing
                    || showing_alerts
                    || progress.is_some()
                    || showing_services
                    || browsing
                    || picker.is_some()
                    || settings.is_some()
                    || plan.is_some()
                    || editor.is_some()
                    || deletion.is_some()
                    || publication.is_some()
                    || git_form.is_some()
                    || diff.is_some()
                    || cloning.is_some(),
            );
            use crate::agent::control::Effect;
            let effect = c.effect.take();
            if let Some(
                Effect::Progress(i, _)
                | Effect::Editor(i, _)
                | Effect::Plan(i, _)
                | Effect::Services(i, _)
                | Effect::Diff(i, _),
            ) = &effect
            {
                current = *i + 1;
                last = current;
                editing = false;
                views[current] = Pane::default();
                let mut p = app.tabs[*i].borrow_mut();
                p.files.visible = false;
                views[current].nav.cursor = p.catalog.selected;
            }
            match effect {
                Some(Effect::Resize(_, cols)) => service_width = cols,
                Some(Effect::EditPlan(edit)) => {
                    if let Some((form, field)) = &mut plan
                        && let Some(text) = edit.apply(form)
                    {
                        *field = tui_textarea::TextArea::default();
                        field.set_block(Block::bordered().title(form.title()));
                        field.insert_str(text);
                    }
                }
                Some(Effect::Background(selected)) => scene = selected,
                Some(Effect::Quit) => break,
                Some(Effect::Progress(_, view)) => progress = Some(view),
                Some(Effect::Connections) => {
                    pairing = true;
                    connections.generate()
                }
                Some(Effect::Services(_, all)) => {
                    services.show(app.english);
                    if let Some(all) = all {
                        services.all = all
                    }
                    showing_services = true
                }
                Some(Effect::Editor(_, draft)) => {
                    editor = editor::Editor::from_draft(*draft, app.english).ok()
                }
                Some(Effect::Plan(_, form)) => {
                    let mut field = tui_textarea::TextArea::default();
                    field.set_block(Block::bordered().title(form.title()));
                    plan = Some((*form, field))
                }
                Some(Effect::Diff(_, view)) => {
                    term.clear()?;
                    diff = Some(*view)
                }

                Some(crate::agent::control::Effect::Removed(i)) => {
                    app.tabs.remove(i);
                    views.remove(i + 1);
                    let adjust = |id: usize| (id - usize::from(i + 1 < id)).min(app.tabs.len());
                    current = adjust(current);
                    last = adjust(last);
                }
                Some(crate::agent::control::Effect::Preferences) => {
                    prefs = crate::settings::Settings::load(app.profile.settings())
                }
                Some(Effect::Shell(i, shell) | Effect::Created(i, shell, _)) => {
                    current = i + 1;
                    last = current;
                    editing = false;
                    views[current].shell = Some(shell);
                }
                Some(crate::agent::control::Effect::Switch(index)) => {
                    current = index.map_or(0, |i| i + 1);
                    editing = false;
                    last = current;
                    while views.len() <= app.tabs.len() {
                        views.push(session_view(&app.tabs[views.len() - 1].borrow()))
                    }
                    if current > 0 && app.tabs[current - 1].borrow().is_project() {
                        views[current] = Pane::default();
                        views[current].nav.cursor = app.tabs[current - 1].borrow().catalog.selected;
                    }
                }
                None => (),
            }
        }
        let approval = web.as_ref().and_then(|w| w.pending());
        let access = control.as_ref().and_then(|c| c.panel.as_deref());
        let review = control.as_ref().and_then(|c| c.prompt(app.english));
        conversations.poll();
        services.poll();
        if current > 0 {
            reload = true
        } else if reload && !editing && cloning.is_none() {
            recent = app.projects.iter().map(|p| app.recent_label(p)).collect();
            reload = false;
        }
        if let Some(path) = cloning.as_mut().and_then(|f| f.poll()) {
            cloning = None;
            match app.open(path) {
                Ok(i) => {
                    current = i + 1;
                    if current == views.len() {
                        views.push(Pane::default())
                    }
                    last = current;
                    selection.select(Some(0));
                    message.clear();
                }
                Err(e) => message = e.to_string(),
            }
        }
        alerts.tick(&app, views[current].shell.as_ref().map(|s| s.name.as_str()));
        if !showing_alerts
            && progress.is_none()
            && !showing_services
            && !browsing
            && picker.is_none()
            && settings.is_none()
            && plan.is_none()
            && editor.is_none()
            && deletion.is_none()
            && publication.is_none()
            && git_form.is_none()
            && diff.is_none()
            && cloning.is_none()
            && alerts.has_action()
        {
            activation = alerts.action().map(|id| (id, true));
        }
        if let Some((id, read)) = activation.take() {
            match alerts.open(id, &mut app, read) {
                Ok((i, session)) => {
                    current = i + 1;
                    last = current;
                    editing = false;
                    showing_alerts = false;
                    while views.len() <= app.tabs.len() {
                        views.push(session_view(&app.tabs[views.len() - 1].borrow()))
                    }
                    views[current].shell = session;
                    views[current].history = None;
                    views[current].nav.cursor = app.tabs[i].borrow().catalog.selected
                }
                Err(e) => {
                    alerts.error = e.to_string();
                    message = e.to_string();
                    showing_alerts = true
                }
            }
        }
        let Pane {
            shell,
            history,
            history_offset,
            nav,
            searching,
            offset,
        } = &mut views[current];
        for tab in &app.tabs {
            tab.borrow_mut().check_base(false);
        }
        if current > 0 {
            let mut project = app.tabs[current - 1].borrow_mut();
            if let Some(view) = history {
                view.poll(&mut project);
            }
            let c = &project.catalog;
            let key = c.visible.get(nav.cursor).map(|&i| c.entries[i].key.clone());
            let document = c.read().map(|d| d.path.clone());
            if project.poll_catalog() {
                let c = &project.catalog;
                nav.cursor = key
                    .as_deref()
                    .and_then(|path| c.position(path))
                    .unwrap_or(c.selected);
                if document.as_ref() != c.read().map(|d| &d.path) {
                    *offset = 0
                }
                nav.preview = None;
            }
        }
        nav.hits.clear();
        nav.map = Rect::default();
        nav.list = Rect::default();
        nav.document = Rect::default();
        if let Some(view) = &mut progress {
            let mut tab = app.tabs[current - 1].borrow_mut();
            tab.monitor.tree_visible = true;
            view.update(&tab)
        }
        let mut progress_hit = None;
        let mut targets = Vec::new();
        let mut shortcuts = Vec::new();
        let mut service_hit = None;
        let mut alert_hit = None;
        let mut bell = None;
        let mut web_hit = None;
        let mut home_rows = None;
        let mut file_rows = None;
        let mut paste_button = Rect::default();
        let mut render = |frame: &mut ratatui::Frame| {
            let [tabs, area] =
                Layout::vertical([Constraint::Length(3), Constraint::Min(1)]).areas(frame.area());
            let overflow = app.tabs.len() + 1 > (tabs.width.saturating_sub(3) as usize / 16).max(1);
            let mut tabs = tabs;
            if tabs.width >= 9 {
                let mut actions = vec![("+", KeyCode::Char('t'))];
                if overflow && tabs.width >= 24 {
                    actions.extend([("›", KeyCode::PageDown), ("‹", KeyCode::PageUp)]);
                }
                for (symbol, code) in actions {
                    tabs.width -= 3;
                    let rect = Rect::new(tabs.right(), tabs.y, 3, tabs.height);
                    frame.render_widget(
                        Paragraph::new(symbol).bold().block(
                            Block::bordered().border_type(ratatui::widgets::BorderType::Rounded),
                        ),
                        rect,
                    );
                    shortcuts.push((rect, code));
                }
            }
            let capacity = (tabs.width as usize / 16).max(1);
            let start = (current + 1).saturating_sub(capacity);
            let end = (start + capacity).min(app.tabs.len() + 1);
            let columns = Layout::horizontal(vec![
                Constraint::Ratio(1, (end - start) as u32);
                end - start
            ])
            .split(tabs);
            for (i, col) in (start..end).zip(columns.iter()) {
                let label = if i == 0 {
                    app.tr("Inicio", "Home").to_owned()
                } else {
                    app.tabs[i - 1].borrow().label()
                };
                let borders = if current == i {
                    Borders::TOP | Borders::LEFT | Borders::RIGHT
                } else {
                    Borders::ALL
                };
                let block = Block::new()
                    .borders(borders)
                    .border_type(ratatui::widgets::BorderType::Rounded);
                let close = if i > 0 && col.width >= 6 {
                    Rect::new(col.right() - 4, col.y + 1, 3, 1)
                } else {
                    Rect::default()
                };
                targets.push((i, *col, close));
                let block = block.padding(ratatui::widgets::Padding::right(close.width));
                let mut tab = Paragraph::new(label).centered().block(block);
                if current == i {
                    tab = tab.cyan().bold()
                }
                frame.render_widget(tab, *col);
                if close.width > 0 {
                    frame.render_widget(Paragraph::new(" × "), close);
                }
            }
            if current > 0 {
                let tab = app.tabs[current - 1].borrow();
                if let Some(j) = &tab.jobs {
                    let header = app.tr("Programar · Ctrl+S", "Schedule · Ctrl+S");
                    frame.render_widget(
                        Paragraph::new(format!(
                            "{header}  ❯ {}▏ {}\n{}",
                            j.query,
                            j.error,
                            j.rows[j.offset..].join("\n\n")
                        )),
                        area,
                    );
                    return;
                }
                if tab.session.is_some() {
                    if let Some(s) = shell.as_ref() {
                        frame.render_widget(
                            Paragraph::new(
                                s.screen(area.width, area.height)
                                    .unwrap_or_else(|e| e.to_string()),
                            ),
                            area,
                        );
                    }
                    return;
                }
                let project = &tab.path;
                let c = &tab.catalog;
                let [title, controls, body, hints] = Layout::vertical([
                    Constraint::Length(1),
                    Constraint::Length(3),
                    Constraint::Min(1),
                    Constraint::Length(1),
                ])
                .areas(area);
                let caption = tab.message().map(str::to_owned).unwrap_or_else(|| {
                    if tab.can_review() {
                        format!(
                            "{} · {}",
                            tab.tr("R Revisar con Codex", "R Review with Codex"),
                            project.display()
                        )
                    } else {
                        project.display().to_string()
                    }
                });
                let caption = if tab.message().is_none() {
                    format!("{} · {caption}", tab.base.label())
                } else {
                    caption
                };
                let title = if title.width >= 46 && crate::deletion::available(&tab) {
                    let [rest, action] =
                        Layout::horizontal([Constraint::Min(1), Constraint::Length(10)])
                            .areas(title);
                    frame.render_widget(
                        Paragraph::new(tab.tr(" [Borrar]", " [Delete]")).red(),
                        action,
                    );
                    nav.hits.push((action, Hit::Delete));
                    rest
                } else {
                    title
                };
                if tab.closing.is_none() && crate::completion::Request::from_project(&tab).is_some()
                {
                    let [label, action] =
                        Layout::horizontal([Constraint::Min(0), Constraint::Length(33)])
                            .areas(title);
                    frame.render_widget(Paragraph::new(caption).bold(), label);
                    frame.render_widget(
                        Paragraph::new(
                            tab.tr("Ctrl+K Marcar como completada", "Ctrl+K Mark as completed"),
                        )
                        .cyan()
                        .reversed(),
                        action,
                    );
                    nav.hits.push((action, Hit::Complete));
                } else {
                    frame.render_widget(Paragraph::new(caption).bold(), title)
                }
                nav.controls(frame, controls, &tab, *searching);
                let body = if let Some(session) = shell.as_ref() {
                    let [above, below] = Layout::vertical([
                        Constraint::Percentage(if session.bottom { 50 } else { 0 }),
                        Constraint::Min(1),
                    ])
                    .areas(body);
                    let text = session
                        .screen(below.width, below.height)
                        .unwrap_or_else(|e| e.to_string());
                    frame.render_widget(Paragraph::new(text), below);
                    frame.render_widget(Paragraph::new("F5 Terminal   F10"), hints);
                    if !session.bottom {
                        return;
                    }
                    above
                } else {
                    body
                };
                let body = if tab.files.visible {
                    let [files, rest] = Layout::horizontal([
                        Constraint::Percentage(if body.width < 80 { 100 } else { 32 }),
                        Constraint::Min(0),
                    ])
                    .areas(body);
                    let heading = if !tab.files.original && tab.worktree().is_some() {
                        app.tr("Rama", "Branch")
                    } else {
                        app.tr("Proyecto", "Project")
                    };
                    let mut focus = ListState::default().with_selected(Some(tab.files.index));
                    frame.render_stateful_widget(
                        List::new(tab.files.rows.iter().map(|(_, text)| text.as_str()))
                            .block(Block::bordered().title(heading))
                            .highlight_style(Style::new().reversed()),
                        files,
                        &mut focus,
                    );
                    file_rows = Some((files.inner(Margin::new(1, 1)), focus.offset()));
                    let hint = if tab.files.error.is_empty() {
                        app.tr("Tab Rama/Proyecto   Intro Expandir   O Abrir   R Recargar   Esc Volver","Tab Branch/Project   Enter Expand   O Open   R Refresh   Esc Back")
                    } else {
                        &tab.files.error
                    };
                    frame.render_widget(Paragraph::new(hint), hints);
                    if rest.width == 0 {
                        return;
                    }
                    rest
                } else {
                    body
                };
                let body = if history.is_none() && !nav.expanded {
                    nav.groups(frame, body, &tab)
                } else {
                    body
                };
                let [left, right] = if nav.expanded {
                    [Rect::default(), body]
                } else if nav.list_only {
                    [body, Rect::default()]
                } else {
                    Layout::horizontal([Constraint::Percentage(35), Constraint::Min(1)]).areas(body)
                };
                if let Some(graph) = history.as_ref() {
                    nav.hits.clear();
                    frame.render_widget(ratatui::widgets::Clear, controls);
                    let labels = [
                        app.tr("G Especificaciones", "G Specifications"),
                        app.tr("B Otra base", "B Next base"),
                        app.tr("V Leer base", "V Read base"),
                    ];
                    for (i, (label, code)) in labels.into_iter().zip(['g', 'b', 'v']).enumerate() {
                        let rect = Rect::new(controls.x, controls.y + i as u16, controls.width, 1);
                        frame.render_widget(Paragraph::new(label).cyan(), rect);
                        nav.hits.push((rect, Hit::History(code)));
                    }
                    nav.list = left;
                    frame.render_widget(
                        Paragraph::new(graph.text())
                            .wrap(ratatui::widgets::Wrap { trim: false })
                            .scroll((*history_offset, 0))
                            .block(Block::bordered()),
                        left,
                    );
                } else {
                    if !left.is_empty() {
                        let area = nav.activity(frame, left, &tab);
                        nav.rows(frame, area, &tab)
                    }
                }
                if history.is_none() {
                    let rect = Rect::new(hints.x, hints.y, 16.min(hints.width), 1);
                    nav.hits.push((rect, Hit::History('g')));
                }
                nav.document = right;
                if let Some(doc) = c.read() {
                    let name = format!("‹  ›  {}", doc.path.file_name().unwrap().to_string_lossy());
                    if right.width > 6 {
                        for (x, delta) in [(1, -1), (4, 1)] {
                            nav.hits.push((
                                Rect::new(right.x + x, right.y, 2, 1),
                                Hit::Document(delta),
                            ));
                        }
                    }
                    if nav
                        .preview
                        .as_ref()
                        .is_none_or(|(path, _)| *path != doc.path)
                    {
                        nav.preview = Some((doc.path.clone(), crate::preview::render(&doc.text)));
                    }
                    frame.render_widget(
                        Paragraph::new(nav.preview.as_ref().unwrap().1.clone())
                            .wrap(ratatui::widgets::Wrap { trim: false })
                            .scroll((*offset, 0))
                            .block(Block::bordered().title(name)),
                        right,
                    );
                } else {
                    frame.render_widget(
                        Paragraph::new(tab.empty_message())
                            .wrap(ratatui::widgets::Wrap { trim: false })
                            .block(Block::bordered()),
                        right,
                    );
                }
                if right.width >= 21 && c.read().is_some() && right.height > 0 {
                    let copy = Rect::new(right.right() - 10, right.y, 9, 1);
                    frame.render_widget(Paragraph::new(tab.tr("[Copiar]", "[Copy]")).cyan(), copy);
                    nav.hits.push((copy, Hit::Copy));
                    if tab.closing.is_none()
                        && right.width >= 32
                        && trama_core::edit::Draft::target(c, tab.editor_root()).is_some()
                    {
                        let edit = Rect::new(right.right() - 19, right.y, 9, 1);
                        frame.render_widget(
                            Paragraph::new(tab.tr("[Editar]", "[Edit]")).cyan(),
                            edit,
                        );
                        nav.hits.push((edit, Hit::Edit));
                    }
                }
                if let Some(notice) = nav.notice {
                    frame.render_widget(Paragraph::new(notice).cyan(), hints);
                    return;
                }
                if tab.files.visible {
                    return;
                }
                frame.render_widget(
                    Paragraph::new(app.tr(
                        "G Árbol Git     F2 Lista  F5 Terminal  F6 Ampliar  F7 Archivos  Tab Filtro  / Buscar  F10",
                        "G Git tree      F2 List  F5 Terminal  F6 Expand  F7 Files  Tab Filter  / Search  F10 Exit",
                    )),
                    hints,
                );
                return;
            }
            if let Some(form) = &cloning {
                if area.width >= 34 && area.height >= 4 {
                    paste_button = Rect::new(area.right() - 11, area.y + 1, 9, 1);
                }
                let target = form
                    .destination()
                    .map_or_else(String::new, |path| path.display().to_string());
                let lines = vec![
                    Line::from(app.tr("Clonar repositorio", "Clone repository")).bold(),
                    Line::from(""),
                    Line::from(format!(
                        "{} URL    {}",
                        if form.focus_parent { " " } else { "❯" },
                        form.url
                    )),
                    Line::from(format!(
                        "{} {}   {}",
                        if form.focus_parent { "❯" } else { " " },
                        app.tr("En", "In"),
                        form.parent
                    )),
                    Line::from(format!("→ {target}")).cyan(),
                    Line::from(form.message.as_str()),
                    Line::from(app.tr(
                        "Tab Cambiar campo   Ctrl+V Pegar   Intro Clonar   Esc Cancelar",
                        "Tab Switch field   Ctrl+V Paste   Enter Clone   Esc Cancel",
                    )),
                ];
                frame.render_widget(
                    Paragraph::new(lines)
                        .wrap(ratatui::widgets::Wrap { trim: false })
                        .block(Block::bordered()),
                    area,
                );
                if paste_button.width > 0 {
                    frame.render_widget(
                        Paragraph::new(app.tr("[ Pegar ]", "[ Paste ]")).cyan(),
                        paste_button,
                    );
                }
                return;
            }
            if editing {
                let [path, query, body, info, hint] = Layout::vertical([
                    Constraint::Length(1),
                    Constraint::Length(1),
                    Constraint::Min(1),
                    Constraint::Length(1),
                    Constraint::Length(1),
                ])
                .areas(area);
                frame.render_widget(Paragraph::new(folders.base.display().to_string()), path);
                frame.render_widget(
                    Paragraph::new(format!("❯ {}▏", folders.query)).cyan(),
                    query,
                );
                let items = folders.matches.iter().map(|p| {
                    if p == &folders.base {
                        app.tr("Abrir esta carpeta", "Open this folder").to_owned()
                    } else {
                        format!("▸ {}", name(p))
                    }
                });
                let mut selected = ListState::default().with_selected(Some(folders.selected));
                frame.render_stateful_widget(
                    List::new(items)
                        .block(Block::bordered())
                        .highlight_style(Style::new().reversed()),
                    body,
                    &mut selected,
                );
                home_rows = Some((body.inner(Margin::new(1, 1)), selected.offset(), 1));
                frame.render_widget(Paragraph::new(message.as_str()), info);
                frame.render_widget(Paragraph::new(app.tr("↑ ↓ Seleccionar  → Entrar  ← Subir  Ctrl+H Ocultas  Intro Abrir  Esc Volver","↑ ↓ Select  → Browse  ← Parent  Ctrl+H Hidden  Enter Open  Esc Back")),hint);
                return;
            }
            let [header, body, info, footer] = Layout::vertical([
                Constraint::Length(2),
                Constraint::Min(1),
                Constraint::Length(2),
                Constraint::Length(1),
            ])
            .areas(area);
            frame.render_widget(Paragraph::new("Trama").bold().cyan(), header);
            let [art, credit, body] = Layout::vertical([
                Constraint::Percentage(45),
                Constraint::Length(1),
                Constraint::Min(3),
            ])
            .areas(body);
            frame.render_widget(&scene, art);
            frame.render_widget(Paragraph::new(scene.credit()).centered(), credit);
            let body = if conversations.rows().is_empty() || body.height < 6 {
                body
            } else {
                let [projects, sessions] =
                    Layout::vertical([Constraint::Percentage(55), Constraint::Min(3)]).areas(body);
                frame.render_widget(
                    List::new(conversations.rows().iter().take(6).map(|r| r.label()))
                        .block(Block::bordered().title(conversations.label(app.english))),
                    sessions,
                );
                projects
            };
            let block = Block::bordered().title(app.tr(" Proyectos ", " Projects "));
            let list = List::new(
                recent
                    .iter()
                    .map(|s: &String| ratatui::widgets::ListItem::new(s.as_str())),
            )
            .block(block)
            .highlight_style(Style::new().reversed())
            .highlight_symbol("› ");
            frame.render_stateful_widget(list, body, &mut selection);
            home_rows = Some((body.inner(Margin::new(1, 1)), selection.offset(), 2));
            frame.render_widget(Paragraph::new(message.as_str()), info);
            frame.render_widget(
                Paragraph::new(app.tr(
                    "A Añadir   C Clonar   Ctrl+T Buscar carpeta   F1 Proyectos   F9 Ajustes   F10 Salir",
                    "A Add   C Clone   Ctrl+T Find folder   F1 Projects   F9 Settings   F10 Exit",
                )),
                footer,
            );
        };
        let frame=term.draw(|frame| {
 if let Some(reference)=&approval{frame.render_widget(Paragraph::new(crate::web::approval(reference,app.english)).wrap(ratatui::widgets::Wrap{trim:false}).block(Block::bordered().title("Trama")),frame.area());return}

 if let Some(text)=access{frame.render_widget(Paragraph::new(text).wrap(ratatui::widgets::Wrap{trim:false}).block(Block::bordered().title("Trama")),frame.area());return}
 if let Some(text)=&review{frame.render_widget(Paragraph::new(text.as_str()).wrap(ratatui::widgets::Wrap{trim:false}).block(Block::bordered().title(app.tr("Solicitud del agente","Agent request"))),frame.area());return}

            if pairing{frame.render_widget(Paragraph::new(format!("{}\n{}",connections.text(app.english),app.tr("G Generar código    Esc Cerrar","G Generate code    Esc Close"))).wrap(ratatui::widgets::Wrap{trim:false}).block(Block::bordered().title(app.tr("Conexiones","Connections"))),frame.area());return}
 if let Some(view)=&progress{
 let mut state=ListState::default().with_selected(Some(view.selected));
 let area=frame.area();
 let title=if view.lines.is_empty(){app.tr("Selecciona un cambio","Select a change")}else{app.tr("F4 Progreso   ↑ ↓   Intro   Esc","F4 Progress   ↑ ↓   Enter   Esc")};
 let rows=view.lines.iter().map(|line|{let width=area.width.saturating_sub(3).max(1)as usize;let chars=line.chars().collect::<Vec<_>>();Text::from(chars.chunks(width).map(|part|Line::from(part.iter().collect::<String>())).collect::<Vec<_>>())}).collect::<Vec<_>>();
 let heights=rows.iter().map(Text::height).collect::<Vec<_>>();
 frame.render_stateful_widget(List::new(rows).block(Block::bordered().title(title)).highlight_style(Style::new().reversed()),area,&mut state);
 progress_hit=Some((state.offset(),heights))
 }else if showing_alerts{
 let [head,list,hint]=Layout::vertical([Constraint::Length(1),Constraint::Min(1),Constraint::Length(1)]).areas(frame.area());
 let rows=alerts.rows();
 frame.render_widget(Paragraph::new(format!("{} {}   ❯ {}▏",alerts.bell(),app.tr("Avisos","Alerts"),alerts.query)),head);
 let mut state=ListState::default().with_selected(Some(alerts.index));
 if rows.is_empty(){frame.render_widget(Paragraph::new(app.tr("Sin avisos","No alerts")),list)}else{
 frame.render_stateful_widget(List::new(rows.into_iter().map(|(_,text)|text)).block(Block::bordered()).highlight_style(Style::new().reversed()),list,&mut state);
 alert_hit=Some((list.inner(Margin::new(1,1)),state.offset()));
 }
 frame.render_widget(Paragraph::new(format!("↑ ↓   Enter   Esc    {}",alerts.error)),hint)
 }else if showing_services{
 let p=&services;
 let mut area=frame.area();
 if area.width>=64 && p.prompt().is_none() {
     render(frame);
     let width = service_width.clamp(22,u64::from(area.width)-33) as u16;
     area.x=area.right()-width;
     area.width=width;
     frame.render_widget(ratatui::widgets::Clear,area);
 }
 let [header,body,hint]=Layout::vertical([Constraint::Length(1),Constraint::Min(1),Constraint::Length(1)]).areas(area);
 let tabs=if p.all{app.tr(" Desarrollo     [Todos]"," Development    [All]")}else{app.tr("[Desarrollo]     Todos","[Development]    All")};
 frame.render_widget(Paragraph::new(format!("{tabs}   F12 {}   R ↻    Esc",p.title())).cyan(),header);
 if let Some(text)=p.prompt(){
 frame.render_widget(Paragraph::new(text).wrap(ratatui::widgets::Wrap{trim:false}).block(Block::bordered()),body)
 }else{
 let mut state=ListState::default().with_selected(Some(p.index));
 frame.render_stateful_widget(List::new(p.rows()).block(Block::bordered()).highlight_style(Style::new().reversed()),body,&mut state);
 service_hit=Some((body.inner(Margin::new(1,1)),state.offset()));
 }
 frame.render_widget(Paragraph::new(p.info()),hint)
 }else if browsing {
                let h = &conversations;
                let [search, list, hint] = Layout::vertical([
                    Constraint::Length(1),
                    Constraint::Min(1),
                    Constraint::Length(1),
                ])
                .areas(frame.area());
                frame.render_widget(
                    Paragraph::new(format!("{}    ❯ {}▏", h.label(app.english), h.query)),
                    search,
                );
                frame.render_stateful_widget(
                    List::new(h.rows().iter().map(|r| r.label()))
                        .highlight_style(Style::new().reversed())
                        .block(Block::bordered()),
                    list,
                    &mut ListState::default().with_selected(Some(h.index)),
                );
                frame.render_widget(
                    Paragraph::new(format!("↑ ↓   Enter   Esc    {}", h.error)),
                    hint,
                )
            } else if let Some(p) = &picker {
                let mut lines = vec![Line::from(format!("← {} →", p.agent())).cyan()];
                for i in 0..p.folders.len() {
                    lines.push(Line::from(format!(
                        "{} {}",
                        if i == p.index { "❯" } else { " " },
                        p.label(i)
                    )))
                }
                lines.push(Line::from(p.error.clone()));
                lines.push(Line::from("↑ ↓   Enter   Esc"));
                frame.render_widget(
                    Paragraph::new(lines).block(Block::bordered().title(p.title())),
                    frame.area(),
                );
            } else if let Some(panel) = &publication {
                let [body, footer] = Layout::vertical([Constraint::Min(2), Constraint::Length(1)])
                    .areas(frame.area());
                frame.render_widget(
                    Paragraph::new(panel.text())
                        .wrap(ratatui::widgets::Wrap { trim: false })
                        .scroll((review_offset, 0))
                        .block(Block::bordered().title(if panel.pr {
                            "PR"
                        } else {
                            app.tr("Revisar subida", "Review push")
                        })),
                    body,
                );
                frame.render_widget(
                    Paragraph::new(app.tr(
                        "↑ ↓  Ctrl+C Copiar   Esc Cerrar",
                        "↑ ↓  Ctrl+C Copy   Esc Close",
                    )),
                    footer,
                );
                appearance::paint(frame, &prefs);
            } else if let Some(v) = &diff {
                differences::draw(v, frame);
                appearance::paint(frame, &prefs);
            } else if let Some((form, index)) = &git_form {
                let mut lines = Vec::new();
                for (i, (label, value)) in [
                    (app.tr("Nombre", "Name"), form.name.clone()),
                    (app.tr("Correo", "Email"), form.email.clone()),
                    ("Base", form.label()),
                    (
                        "GitHub",
                        match form.enabled {
                            Some(true) => "SSH",
                            Some(false) => "HTTPS",
                            None => "—",
                        }
                        .to_owned(),
                    ),
                ]
                .into_iter()
                .enumerate()
                {
                    let line = Line::from(format!(" {label} · {value}"));
                    lines.push(if i == *index { line.reversed() } else { line })
                }
                lines.push(Line::from(" ↑ ↓   ← →    Ctrl+S    Esc"));
                lines.push(Line::from(form.error.clone()).red());
                frame.render_widget(
                    Paragraph::new(lines).block(Block::bordered().title("Git")),
                    frame.area(),
                );
                appearance::paint(frame, &prefs);
            } else if let Some((form, field)) = &mut plan {
                let [body, files, error, help] = Layout::vertical([
                    Constraint::Min(2),
                    Constraint::Length(2),
                    Constraint::Length(2),
                    Constraint::Length(1),
                ])
                .areas(frame.area());
                frame.render_widget(&*field, body);
                frame.render_widget(
                    Paragraph::new(
                        form.files
                            .iter()
                            .map(|f| f.name())
                            .collect::<Vec<_>>()
                            .join(" · "),
                    ),
                    files,
                );
                frame.render_widget(Paragraph::new(attachment.as_ref().map(|s|format!("❯ {s}▏")).unwrap_or_else(||form.error.clone())), error);
 frame.render_widget(
 Paragraph::new(if form.en {
                        "Ctrl+S Send   Ctrl+O File   Ctrl+V Paste   Ctrl+D Remove last   Esc Cancel"
                    } else {
                        "Ctrl+S Enviar   Ctrl+O Archivo   Ctrl+V Pegar   Ctrl+D Quitar último   Esc Cancelar"
                    }),
                    help,
                );
                appearance::paint(frame, &prefs);
            } else if let Some(prompt) = &mut deletion {
                prompt.render(frame);
                appearance::paint(frame, &prefs);
            } else if let Some(form) = &mut editor {
                form.render(frame);
                appearance::paint(frame, &prefs);
            } else if let Some(form) = &mut settings {
                form.render(frame);
                appearance::paint(frame, &form.draft);
            } else {
render(frame);
 appearance::paint(frame,&prefs);
 let rect=frame.area();if rect.width>8&&rect.height>0{
 if let Some(w)=&web&&rect.width>30{
 let(label,width)=if rect.width<72{("↗ Web".into(),6)}else{(format!("↗ {}",w.url.trim_start_matches("http://")),21)};
 let area=Rect::new(rect.right()-7-width,rect.bottom()-1,width,1);web_hit=Some(area);
 frame.render_widget(Paragraph::new(label).cyan(),area)
 }else if web.is_none()&&rect.width>45{
 frame.render_widget(Paragraph::new(app.tr("Web no disponible","Web unavailable")).yellow(),Rect::new(rect.right()-25,rect.bottom()-1,18,1))
 }
 let area=Rect::new(rect.right()-7,rect.bottom()-1,7,1);bell=Some(area);
 frame.render_widget(Paragraph::new(alerts.bell()).fg(if alerts.question(){Color::LightBlue}else{Color::White}),area);
 if let Some((_,text))=alerts.toast(){frame.render_widget(Paragraph::new(text).on_blue(),Rect::new(0,area.y,area.x,1))}
 }
            }
        })?;
        if std::time::Instant::now() >= next {
            if current == 0 {
                scene.advance()?;
            }
            next = std::time::Instant::now() + interval;
        }
        let mut remote = None;
        if let Some(web) = &web
            && web.connected()
            && !pairing
            && access.is_none()
            && review.is_none()
            && approval.is_none()
        {
            let (width, height) = (frame.area.width, frame.area.height);
            let lines = (0..height)
                .map(|y| {
                    (0..width)
                        .map(|x| frame.buffer[(x, y)].symbol())
                        .collect::<String>()
                })
                .collect::<Vec<_>>();
            web.draw(lines, width as usize, (0, height as usize));
            remote = web.event(width, height)
        }
        let local = remote.is_none();
        let event = if let Some(e) = remote {
            e
        } else {
            if !event::poll(
                next.saturating_duration_since(std::time::Instant::now())
                    .min(std::time::Duration::from_millis(100)),
            )? {
                continue;
            }
            event::read()?
        };
        if let Some(reference) = approval {
            if local
                && let Event::Key(k) = event
                && let Some(w) = &web
            {
                if k.code == KeyCode::Esc {
                    w.decide(&reference, false)
                } else if k.code == KeyCode::Char('y')
                    && k.modifiers.contains(event::KeyModifiers::CONTROL)
                {
                    w.decide(&reference, true)
                }
            }
            continue;
        }
        if access.is_some() {
            if local
                && let Event::Key(k) = event
                && let Some(c) = &mut control
            {
                c.access(
                    &app,
                    match k.code {
                        KeyCode::Esc | KeyCode::F(10) => "escape",
                        KeyCode::Enter => "enter",
                        KeyCode::Up => "up",
                        KeyCode::Down => "down",
                        _ => "",
                    },
                )
            }
            continue;
        }
        if local
            && let Some(area) = web_hit
            && let Some(w) = &web
            && matches!(event,Event::Mouse(m)if m.kind==event::MouseEventKind::Down(event::MouseButton::Left)&&area.contains(Position::new(m.column,m.row)))
        {
            w.launch();
            continue;
        }
        if pairing {
            if local && let Event::Key(k) = event {
                match k.code {
                    KeyCode::Esc => pairing = false,
                    KeyCode::Char('g') => connections.generate(),
                    _ => (),
                }
            }
            continue;
        }
        if review.is_some() {
            if let Event::Key(k) = event
                && let Some(c) = &mut control
            {
                if k.code == KeyCode::Esc {
                    c.decide(&mut app, false)
                } else if k.modifiers.contains(event::KeyModifiers::CONTROL)
                    && matches!(k.code, KeyCode::Enter | KeyCode::Char('s'))
                {
                    c.decide(&mut app, true)
                }
            }
            continue;
        }
        if let Some(view) = &mut progress {
            match event {
                Event::Key(k) => match k.code {
                    KeyCode::Esc | KeyCode::F(4) => progress = None,
                    KeyCode::Up => view.step(-1),
                    KeyCode::Down => view.step(1),
                    KeyCode::PageUp => view.step(-10),
                    KeyCode::PageDown => view.step(10),
                    KeyCode::Enter => view.jump(),
                    KeyCode::Char('p') if view.pr => {
                        let mut tab = app.tabs[current - 1].borrow_mut();
                        match crate::publication::Panel::new(&tab, true) {
                            Ok(panel) => publication = Some(panel),
                            Err(e) => tab.outcome = Some(e.to_string()),
                        }
                        progress = None
                    }
                    _ => (),
                },
                Event::Mouse(m) => match m.kind {
                    event::MouseEventKind::ScrollDown => view.step(1),
                    event::MouseEventKind::ScrollUp => view.step(-1),
                    event::MouseEventKind::Down(event::MouseButton::Left) => {
                        if let Some((offset, heights)) = progress_hit {
                            let mut end = 1;
                            for (i, h) in heights.into_iter().enumerate().skip(offset) {
                                end += h;
                                if usize::from(m.row) < end {
                                    view.selected = i;
                                    view.jump();
                                    break;
                                }
                            }
                        }
                    }
                    _ => (),
                },
                _ => (),
            }
            continue;
        }
        if showing_alerts {
            let mut choose = false;
            match event {
                Event::Key(k) => match k.code {
                    KeyCode::Esc => showing_alerts = false,
                    KeyCode::Char(c) => {
                        alerts.query.push(c);
                        alerts.index = 0
                    }
                    KeyCode::Backspace => {
                        alerts.query.pop();
                        alerts.index = 0
                    }
                    KeyCode::Up => alerts.select(-1),
                    KeyCode::Down => alerts.select(1),
                    KeyCode::Enter => choose = true,
                    _ => (),
                },
                Event::Mouse(m)
                    if m.kind == event::MouseEventKind::Down(event::MouseButton::Left) =>
                {
                    if let Some((area, offset)) = alert_hit
                        && area.contains(Position::new(m.column, m.row))
                    {
                        alerts.index = offset + usize::from(m.row - area.y);
                        choose = true
                    }
                }
                _ => (),
            }
            if choose {
                activation = alerts.rows().get(alerts.index).map(|(i, _)| (*i, false))
            }
            continue;
        }
        if let Some(area) = bell {
            match event {
                Event::Mouse(m)
                    if m.kind == event::MouseEventKind::Down(event::MouseButton::Left)
                        && m.row == area.y =>
                {
                    if m.column >= area.x {
                        showing_alerts = true
                    } else if let Some((i, _)) = alerts.toast() {
                        activation = Some((i, true));
                        continue;
                    }
                }
                Event::Key(k) if k.code == KeyCode::F(11) => {
                    if !k.modifiers.contains(event::KeyModifiers::SHIFT)
                        && let Some(i) = alerts.priority()
                    {
                        activation = Some((i, false));
                        continue;
                    } else {
                        showing_alerts = true
                    }
                }
                _ => (),
            }
            if showing_alerts {
                alerts.query.clear();
                alerts.error.clear();
                alerts.index = 0;
                continue;
            }
        }
        if showing_services {
            if let Event::Mouse(m) = event {
                use event::{MouseButton, MouseEventKind};
                match m.kind {
                    MouseEventKind::Down(MouseButton::Left)
                        if service_hit
                            .is_some_and(|(area, _)| area.x > 1 && m.column + 1 == area.x) =>
                    {
                        resizing_services = true;
                        continue;
                    }
                    MouseEventKind::Drag(MouseButton::Left) if resizing_services => {
                        let cols = u64::from(term.size()?.width);
                        if cols >= 64 {
                            service_width = cols
                                .saturating_sub(u64::from(m.column))
                                .clamp(22, cols - 33);
                        }
                        continue;
                    }
                    MouseEventKind::Up(MouseButton::Left) if resizing_services => {
                        resizing_services = false;
                        let mut data = app.profile.settings().clone();
                        data.insert("services".into(), service_width.into());
                        app.profile.save(data)?;
                        continue;
                    }
                    _ => (),
                }
            } else {
                resizing_services = false;
            }
            let k = match event {
                Event::Key(k) => match k.code {
                    KeyCode::Esc => "escape",
                    KeyCode::F(12) => "f12",
                    KeyCode::Char('r') => "r",
                    KeyCode::Char('s') if k.modifiers.contains(event::KeyModifiers::CONTROL) => {
                        "confirm"
                    }
                    KeyCode::Tab | KeyCode::Left | KeyCode::Right => "tab",
                    KeyCode::Up => "up",
                    KeyCode::Down => "down",
                    KeyCode::Enter => "enter",
                    _ => "",
                },
                Event::Mouse(m)
                    if m.kind == event::MouseEventKind::Down(event::MouseButton::Left) =>
                {
                    if let Some((area, offset)) = service_hit
                        && area.contains(Position::new(m.column, m.row))
                    {
                        services.index = offset + usize::from(m.row - area.y);
                        "enter"
                    } else if m.row == 0
                        && service_hit.is_some_and(|(area, _)| {
                            let x = m.column.checked_sub(area.x.saturating_sub(1));
                            x.is_some_and(|v| v < 22 && (v < 14) == services.all)
                        })
                    {
                        "tab"
                    } else {
                        ""
                    }
                }
                _ => "",
            };
            showing_services = !services.key(k);
            continue;
        }
        if browsing {
            let h = &mut conversations;
            if let Event::Key(k) = event {
                match k.code {
                    KeyCode::Esc | KeyCode::F(3) => browsing = false,
                    KeyCode::Up => h.step(-1),
                    KeyCode::Down => h.step(1),
                    KeyCode::Tab | KeyCode::F(4) => h.cycle(),
                    KeyCode::Char(c) => {
                        h.query.push(c);
                        h.index = 0
                    }
                    KeyCode::Backspace => {
                        h.query.pop();
                        h.index = 0
                    }
                    KeyCode::Enter => {
                        if let Some((i, session)) = h.open(&mut app) {
                            current = i + 1;
                            last = current;
                            editing = false;
                            browsing = false;
                            while views.len() <= app.tabs.len() {
                                views.push(session_view(&app.tabs[views.len() - 1].borrow()))
                            }
                            views[current].shell = Some(session);
                            views[current].nav.cursor = app.tabs[i].borrow().catalog.selected
                        }
                    }
                    _ => (),
                }
            }
            continue;
        }
        if let Some(p) = &mut picker {
            if let Event::Key(k) = event {
                match k.code {
                    KeyCode::Esc => picker = None,
                    KeyCode::Up | KeyCode::Down => p.index = (p.index + 1) % p.folders.len(),
                    KeyCode::Left => p.agents.cycle(0, -1),
                    KeyCode::Right => p.agents.cycle(0, 1),
                    KeyCode::Enter => match p.start(&mut app) {
                        Ok(i) => {
                            current = i + 1;
                            last = current;
                            views.push(session_view(&app.tabs[i].borrow()));
                            picker = None;
                            editing = false;
                        }
                        Err(e) => p.error = e.to_string(),
                    },
                    _ => (),
                }
            }
            continue;
        }
        if let Some(panel) = &mut publication {
            if let Event::Key(k) = event {
                match (k.code, k.modifiers.contains(event::KeyModifiers::CONTROL)) {
                    (KeyCode::Esc | KeyCode::F(10), _) => publication = None,
                    (KeyCode::Char('s'), true) => {
                        panel.confirm(&app.tabs[current - 1].borrow());
                        review_offset = 0;
                    }
                    (KeyCode::Char('c'), true) => {
                        let _ = copy_source(&panel.text());
                    }
                    (KeyCode::Char('a'), false) if !panel.conflicts.is_empty() => {
                        let p = app.tabs[current - 1].borrow();
                        match panel.assist(&p, &mut app.profile, prefs.agents.selected[3]) {
                            Ok(session) => {
                                *shell = Some(session);
                                publication = None
                            }
                            Err(e) => panel.message = e.to_string(),
                        }
                    }
                    (KeyCode::Char('c'), false) if panel.can_compare() => {
                        panel.compare();
                        review_offset = 0;
                    }
                    (KeyCode::Up, _) => review_offset = review_offset.saturating_sub(1),
                    (KeyCode::Down, _) => review_offset = review_offset.saturating_add(1),
                    _ => (),
                }
            }
            continue;
        }
        if let Some(view) = &mut diff {
            if let Event::Key(k) = event {
                match k.code {
                    KeyCode::Esc | KeyCode::F(8) => diff = None,
                    KeyCode::Up => view.action("up"),
                    KeyCode::Down => view.action("down"),
                    KeyCode::Left => view.action("left"),
                    KeyCode::Right => view.action("right"),
                    KeyCode::PageUp => view.action("pageup"),
                    KeyCode::PageDown => view.action("pagedown"),
                    KeyCode::Char('r') => view.action("r"),
                    _ => (),
                }
            }
            continue;
        }
        if let Some((form, field)) = &mut plan {
            if let Some(path) = &mut attachment {
                match event {
                    Event::Paste(s) => path.push_str(&s),
                    Event::Key(k) => match k.code {
                        KeyCode::Esc => attachment = None,
                        KeyCode::Enter => {
                            if form.attach(path) {
                                attachment = None
                            }
                        }
                        KeyCode::Char(c) => path.push(c),
                        KeyCode::Backspace => {
                            path.pop();
                        }
                        _ => (),
                    },
                    _ => (),
                }
                continue;
            }
            match event {
                Event::Key(k) if k.code == KeyCode::Esc => plan = None,
                Event::Key(k) if k.modifiers.contains(event::KeyModifiers::CONTROL) => match k.code
                {
                    KeyCode::Char('o') => attachment = Some(String::new()),
                    KeyCode::Char('d') => {
                        form.files.pop();
                    }
                    KeyCode::Char('v') => match crate::planning::paste() {
                        Ok(crate::planning::Paste::Files(files)) => form.files.extend(files),
                        Ok(crate::planning::Paste::Text(text)) => {
                            field.insert_str(text);
                        }
                        Err(e) => form.error = e.to_string(),
                    },
                    KeyCode::Char('s') | KeyCode::Enter => {
                        let mut tab = app.tabs[current - 1].borrow_mut();
                        match form.submit(&tab, &mut app.profile, &field.lines().join("\n")) {
                            Ok(session) if form.issue => {
                                let folder = tab.path.clone();
                                drop(tab);
                                let i = app.session_tab(session, form.tool, "issue", &folder);
                                views.push(session_view(&app.tabs[i].borrow()));
                                current = i + 1;
                                last = current;
                                plan = None;
                            }
                            Ok(session) => {
                                *shell = Some(session);
                                tab.reload();
                                plan = None
                            }
                            Err(e) => form.error = e.to_string(),
                        }
                    }
                    _ => {
                        field.input(event);
                    }
                },
                Event::Paste(text) => {
                    field.insert_str(text);
                }
                _ => {
                    field.input(event);
                }
            }
            continue;
        }
        if let Some(prompt) = &mut deletion {
            let mut p = app.tabs[current - 1].borrow_mut();
            if prompt.input(event, &mut p) {
                deletion = None;
                nav.cursor = p.catalog.selected;
                nav.preview = None;
            }
            continue;
        }
        if let Some(form) = &mut editor {
            if form.input(event) {
                editor = None;
                let mut tab = app.tabs[current - 1].borrow_mut();
                tab.reload();
                nav.preview = None;
                nav.cursor = tab.catalog.selected;
            }
            continue;
        }
        if let Some((form, index)) = &mut git_form {
            let field = if *index == 0 {
                &mut form.name
            } else {
                &mut form.email
            };
            match event {
                Event::Paste(text) if *index < 2 => field.push_str(&text),
                Event::Key(k) => match k.code {
                    KeyCode::Esc => git_form = None,
                    KeyCode::Char('s') if k.modifiers.contains(event::KeyModifiers::CONTROL) => {
                        let mut p = app.tabs[current - 1].borrow_mut();
                        match form.save(&mut p, &mut app.profile) {
                            Ok(()) => git_form = None,
                            Err(e) => form.error = e.to_string(),
                        }
                    }
                    KeyCode::Char(c) if *index < 2 => field.push(c),
                    KeyCode::Backspace if *index < 2 => {
                        field.pop();
                    }
                    KeyCode::Down | KeyCode::Tab => *index = (*index + 1) % 4,
                    KeyCode::Up => *index = (*index + 3) % 4,
                    KeyCode::Right | KeyCode::Left if *index == 2 => {
                        form.index = (form.index
                            + if k.code == KeyCode::Right {
                                1
                            } else {
                                form.options.len() - 1
                            })
                            % form.options.len()
                    }
                    KeyCode::Right | KeyCode::Left if *index == 3 => {
                        form.enabled = form.enabled.map(|v| !v)
                    }
                    _ => (),
                },
                _ => (),
            }
            continue;
        }
        if let Some(form) = &mut settings {
            if current > 0 && matches!(event,Event::Key(k) if k.code==KeyCode::Char('g')) {
                match crate::base::Form::new(&app.tabs[current - 1].borrow()) {
                    Ok(f) => git_form = Some((f, 0)),
                    Err(e) => form.error = e.to_string(),
                }
                continue;
            }
            if form.input(event, &mut app) {
                settings = None;
                prefs = crate::settings::Settings::load(app.profile.settings());
                reload = true;
                if bg {
                    write!(io::stdout(), "\x1b]11;{}\x07", prefs.colors().0)?;
                }
            }
            continue;
        }
        let key = match event {
            Event::Key(key) => {
                nav.notice = None;
                key
            }
            Event::Mouse(mouse)
                if mouse.kind == event::MouseEventKind::Down(event::MouseButton::Left)
                    && home_rows.is_some_and(|(rect, _, _)| {
                        rect.contains(Position::new(mouse.column, mouse.row))
                    }) =>
            {
                let (rect, start, height) = home_rows.unwrap();
                let index = start + usize::from(mouse.row - rect.y) / height;
                let code = if editing {
                    if index >= folders.matches.len() {
                        continue;
                    }
                    folders.selected = index;
                    if folders.choice().as_ref() == Some(&folders.base) {
                        KeyCode::Enter
                    } else {
                        KeyCode::Right
                    }
                } else {
                    if index >= app.projects.len() {
                        continue;
                    }
                    selection.select(Some(index));
                    KeyCode::Enter
                };
                event::KeyEvent::new(code, event::KeyModifiers::NONE)
            }
            Event::Mouse(mouse)
                if mouse.kind == event::MouseEventKind::Down(event::MouseButton::Left)
                    && shell.is_none()
                    && file_rows.is_some_and(|(rect, _)| {
                        rect.contains(Position::new(mouse.column, mouse.row))
                    }) =>
            {
                let (rect, start) = file_rows.unwrap();
                let index = start + usize::from(mouse.row - rect.y);
                let mut tab = app.tabs[current - 1].borrow_mut();
                if index >= tab.files.rows.len() {
                    continue;
                }
                tab.files.index = index;
                event::KeyEvent::new(KeyCode::Enter, event::KeyModifiers::NONE)
            }
            Event::Mouse(mouse)
                if mouse.kind == event::MouseEventKind::Down(event::MouseButton::Left)
                    && paste_button.contains(Position::new(mouse.column, mouse.row)) =>
            {
                if let Some(form) = &mut cloning {
                    form.focus_parent = false;
                }
                event::KeyEvent::new(KeyCode::Char('v'), event::KeyModifiers::CONTROL)
            }
            Event::Mouse(mouse)
                if cloning.is_none()
                    && mouse.kind == event::MouseEventKind::Down(event::MouseButton::Left)
                    && shortcuts
                        .iter()
                        .any(|(rect, _)| rect.contains(Position::new(mouse.column, mouse.row))) =>
            {
                let (_, code) = shortcuts
                    .iter()
                    .find(|(rect, _)| rect.contains(Position::new(mouse.column, mouse.row)))
                    .unwrap();
                event::KeyEvent::new(*code, event::KeyModifiers::CONTROL)
            }
            Event::Mouse(mouse) if cloning.is_none() && mouse.row < 3 => {
                use event::{MouseButton, MouseEventKind};
                let point = Position::new(mouse.column, mouse.row);
                let Some(&(i, _, close)) = targets.iter().find(|(_, rect, _)| rect.contains(point))
                else {
                    continue;
                };
                let count = app.tabs.len();
                match mouse.kind {
                    MouseEventKind::Down(button @ (MouseButton::Left | MouseButton::Middle))
                        if i > 0 && (button == MouseButton::Middle || close.contains(point)) =>
                    {
                        app.close_session(i - 1)?;
                        views.remove(i);
                        app.tabs.remove(i - 1);
                        if current > i || current == count {
                            current -= 1
                        }
                        if last > i || last == count {
                            last -= 1
                        }
                    }
                    MouseEventKind::Down(MouseButton::Left) => current = i,
                    MouseEventKind::ScrollUp if count > 0 => {
                        current = if current <= 1 { count } else { current - 1 }
                    }
                    MouseEventKind::ScrollDown if count > 0 => current = current % count + 1,
                    _ => continue,
                }
                if current > 0 {
                    last = current
                }
                editing = false;
                continue;
            }
            Event::Mouse(mouse) if current > 0 && shell.is_none() => {
                use event::{MouseButton, MouseEventKind};
                let point = Position::new(mouse.column, mouse.row);
                let mut tab = app.tabs[current - 1].borrow_mut();
                let c = &mut tab.catalog;
                match mouse.kind {
                    MouseEventKind::Down(MouseButton::Left) => {
                        let Some((_, hit)) = nav.hits.iter().find(|(rect, _)| rect.contains(point))
                        else {
                            continue;
                        };
                        match *hit {
                            Hit::History(code) => {
                                *searching = false;
                                nav.expanded = false;
                                switch_history(history, history_offset, code);
                                continue;
                            }
                            Hit::Group(group) => {
                                c.subgroup(group);
                                nav.cursor = c.selected;
                                *searching = false;
                                continue;
                            }
                            Hit::Filter(f) => {
                                c.search(f, c.query.clone());
                                nav.cursor = c.selected;
                            }
                            Hit::Search => {
                                *searching = true;
                                continue;
                            }
                            Hit::Row(i) => {
                                nav.cursor = i;
                                nav.activate(c)
                            }
                            Hit::Document(d) => c.change_document(d),
                            Hit::Delete => {
                                deletion = delete::Prompt::new(&mut tab);
                                continue;
                            }
                            Hit::Complete => {
                                if let Some(request) =
                                    crate::completion::Request::from_project(&tab)
                                {
                                    tab.complete(request)
                                }
                                continue;
                            }
                            Hit::Edit => {
                                match editor::Editor::open(&tab) {
                                    Ok(form) => editor = Some(form),
                                    Err(e) => nav.notice = Some(e),
                                }
                                continue;
                            }
                            Hit::Copy => {
                                nav.notice = Some(
                                    if c.read().is_some_and(|doc| copy_source(&doc.text).is_ok()) {
                                        app.tr("Markdown copiado", "Markdown copied")
                                    } else {
                                        app.tr("No se pudo copiar", "Could not copy")
                                    },
                                );
                                continue;
                            }
                        }
                        *searching = false;
                        *offset = 0;
                    }
                    MouseEventKind::ScrollUp | MouseEventKind::ScrollDown => {
                        let delta = if mouse.kind == MouseEventKind::ScrollUp {
                            -1
                        } else {
                            1
                        };
                        if nav.map.contains(point) {
                            nav.grid.scroll(delta)
                        } else if nav.list.contains(point) {
                            if history.is_some() {
                                *history_offset =
                                    history_offset.saturating_add_signed(delta as i16 * 3)
                            } else {
                                nav.step(c, delta)
                            }
                        } else if nav.document.contains(point) {
                            *offset = offset.saturating_add_signed(delta as i16 * 3)
                        }
                    }
                    _ => (),
                }
                continue;
            }
            Event::Paste(text) => {
                if let Some(form) = &mut cloning {
                    if !form.busy() {
                        *form.field() = text.trim().lines().next().unwrap_or("").into()
                    }
                } else if let Some(s) = shell.as_ref() {
                    s.input(&text, true)?
                } else if current > 0 && *searching {
                    let mut tab = app.tabs[current - 1].borrow_mut();
                    let c = &mut tab.catalog;
                    c.search(c.filter, format!("{}{}", c.query, text.trim()));
                    nav.cursor = c.selected;
                    *offset = 0;
                } else if editing {
                    folders.query.push_str(text.trim());
                    message = folders
                        .filter()
                        .err()
                        .map_or_else(String::new, |e| e.to_string());
                }
                continue;
            }
            _ => continue,
        };
        let ctrl = key.modifiers.contains(event::KeyModifiers::CONTROL);
        if ctrl && key.code == KeyCode::Char('g') {
            if local && let Some(c) = &mut control {
                c.access(&app, "open")
            }
            continue;
        }
        if key.modifiers.contains(event::KeyModifiers::ALT) && key.code == KeyCode::Char('j') {
            current = app.jobs_tab(current.checked_sub(1)) + 1;
            last = current;
            editing = false;
            if current == views.len() {
                views.push(Pane::default())
            }
            continue;
        }
        if local
            && key.modifiers.contains(event::KeyModifiers::ALT)
            && key.code == KeyCode::Char('c')
        {
            pairing = true;
            continue;
        }
        if key.code == KeyCode::F(12) {
            showing_services = true;
            services.show(app.english);
            continue;
        }
        if key.code == KeyCode::F(3) {
            browsing = true;
            conversations = Default::default();
            conversations.refresh(&app);
            continue;
        }
        if ctrl && key.code == KeyCode::Char('n') {
            match crate::sessions::Picker::new(&app, current.checked_sub(1)) {
                Ok(p) => picker = Some(p),
                Err(e) => message = e.to_string(),
            }
            continue;
        }
        if key.code == KeyCode::F(10) {
            break;
        }
        if let Some(form) = &mut cloning {
            match key.code {
                KeyCode::Esc => cloning = None,
                _ if form.busy() => (),
                KeyCode::Tab => form.focus_parent = !form.focus_parent,
                KeyCode::Enter => form.start(),
                KeyCode::Backspace => {
                    form.field().pop();
                }
                KeyCode::Char('v') if ctrl => {
                    if let Some(text) = clipboard()
                        && let Some(line) = text.trim().lines().next()
                    {
                        form.message.clear();
                        *form.field() = line.into()
                    } else {
                        form.message = app
                            .tr(
                                "Sin texto. Prueba Ctrl+Mayús+V.",
                                "No text. Try Ctrl+Shift+V.",
                            )
                            .into()
                    }
                }
                KeyCode::Char(c) if !ctrl => form.field().push(c),
                _ => (),
            }
            continue;
        }
        if key.code == KeyCode::F(9) {
            settings = Some(appearance::Form::new(&prefs));
            continue;
        }
        if current == 0 && !editing && !ctrl && matches!(key.code, KeyCode::Char('c' | 'C')) {
            cloning = Some(crate::clone::CloneForm::new(&folders.base, app.english));
            continue;
        }
        if key.code == KeyCode::F(1)
            || (ctrl && matches!(key.code, KeyCode::Char('t' | 'o')))
            || (current == 0 && !editing && matches!(key.code, KeyCode::Char('a' | 'A')))
        {
            if current != 0 {
                last = current
            }
            current = 0;
            editing = key.code != KeyCode::F(1);
            folders.query.clear();
            folders.invalidate();
            message = folders
                .filter()
                .err()
                .map_or_else(String::new, |e| e.to_string());
            continue;
        }
        let count = app.tabs.len();
        if ctrl && count > 0 {
            match key.code {
                KeyCode::PageUp | KeyCode::PageDown => {
                    current = if key.code == KeyCode::PageUp {
                        if current <= 1 { count } else { current - 1 }
                    } else {
                        current % count + 1
                    };
                    editing = false;
                    continue;
                }
                KeyCode::Char('w') => {
                    if current != 0 {
                        app.close_session(current - 1)?;
                        views.remove(current);
                        app.tabs.remove(current - 1);
                        current = current.min(count - 1);
                        last = current;
                    } else {
                        current = last.min(count)
                    }
                    editing = false;
                    continue;
                }
                _ => (),
            }
        }
        if current > 0 && app.tabs[current - 1].borrow().jobs.is_some() {
            if ctrl && key.code == KeyCode::Char('s') {
                match crate::jobs::view::start(&mut app, current - 1) {
                    Ok(i) => {
                        views.push(session_view(&app.tabs[i].borrow()));
                        current = i + 1;
                        last = current
                    }
                    Err(e) => {
                        app.tabs[current - 1]
                            .borrow_mut()
                            .jobs
                            .as_mut()
                            .unwrap()
                            .error = e.to_string()
                    }
                }
            } else if let Some(j) = &mut app.tabs[current - 1].borrow_mut().jobs {
                match key.code {
                    KeyCode::Char(c) if !ctrl => j.input(Some(&c.to_string())),
                    KeyCode::Backspace => j.input(None),
                    KeyCode::Esc => {
                        j.query.clear();
                        j.input(None)
                    }
                    KeyCode::Up => j.offset = j.offset.saturating_sub(1),
                    KeyCode::Down => j.offset = (j.offset + 1).min(j.rows.len().saturating_sub(1)),
                    _ => (),
                }
            }
            continue;
        }
        if current > 0
            && app.tabs[current - 1].borrow().session.is_some()
            && matches!(key.code, KeyCode::F(2 | 5 | 7 | 8))
        {
            continue;
        }
        if current > 0 && key.code == KeyCode::F(4) && app.tabs[current - 1].borrow().is_project() {
            progress = Some(Default::default());
            continue;
        }
        if current > 0 && key.code == KeyCode::F(8) {
            let mut p = app.tabs[current - 1].borrow_mut();
            match crate::differences::View::open(&p) {
                Ok(view) => {
                    term.clear()?;
                    diff = Some(view)
                }
                Err(e) => p.outcome = Some(e.to_string()),
            }
            continue;
        }
        if current > 0 && key.code == KeyCode::F(2) {
            *shell = None;
            *history = None;
            *searching = false;
            app.tabs[current - 1].borrow_mut().files.visible = false;
            nav.expanded = false;
            nav.list_only = term.size()?.width < 80 && !nav.list_only;
            continue;
        }
        if current > 0 && key.code == KeyCode::F(5) {
            if shell.take().is_none() {
                let folder = app.tabs[current - 1].borrow().path.clone();
                *shell = Some(app.shell(&folder)?)
            }
            continue;
        }
        if let Some(s) = shell.as_ref() {
            if key.code == KeyCode::F(1) {
                *shell = None
            } else if key.code != KeyCode::F(10) {
                let text = match key.code {
                    KeyCode::Char('v') if key.modifiers.contains(event::KeyModifiers::CONTROL) => {
                        if let Some(text) = clipboard() {
                            s.input(&text, true)?
                        }
                        continue;
                    }
                    KeyCode::Char(c)
                        if c.is_ascii() && key.modifiers.contains(event::KeyModifiers::CONTROL) =>
                    {
                        ((c as u8 & 31) as char).to_string()
                    }
                    KeyCode::Char(c) => c.to_string(),
                    KeyCode::Enter => "\r".into(),
                    KeyCode::Tab => "\t".into(),
                    KeyCode::Backspace => "\x7f".into(),
                    KeyCode::Esc => "\x1b".into(),
                    KeyCode::Up => "\x1b[A".into(),
                    KeyCode::Down => "\x1b[B".into(),
                    KeyCode::Left => "\x1b[D".into(),
                    KeyCode::Right => "\x1b[C".into(),
                    _ => continue,
                };
                s.input(&text, false)?;
                continue;
            }
        }
        if current > 0 {
            let mut tab = app.tabs[current - 1].borrow_mut();
            if !*searching && history.is_none() && !tab.files.visible {
                match key.code {
                    KeyCode::Char('u' | 'p') if !ctrl => {
                        match crate::publication::Panel::new(&tab, key.code == KeyCode::Char('p')) {
                            Ok(panel) => {
                                publication = Some(panel);
                                review_offset = 0;
                            }
                            Err(e) => tab.outcome = Some(e.to_string()),
                        }
                        continue;
                    }
                    KeyCode::Char('d') if !ctrl => {
                        match crate::clients::develop(
                            &tab,
                            &mut app.profile,
                            prefs.agents.selected[2],
                        ) {
                            Ok(session) => {
                                *shell = Some(session);
                                tab.reload()
                            }
                            Err(e) => tab.outcome = Some(e.to_string()),
                        }
                        continue;
                    }
                    KeyCode::Char('b') if !ctrl => {
                        tab.isolate(&mut app.profile);
                        continue;
                    }
                    KeyCode::Char('u') if ctrl => {
                        tab.check_base(true);
                        continue;
                    }
                    _ => (),
                }
            }
            if key.code == KeyCode::Char('r')
                && !ctrl
                && !*searching
                && !tab.files.visible
                && history.is_none()
            {
                tab.review();
                continue;
            }
            if !ctrl
                && matches!(key.code, KeyCode::Char('n' | 'm' | 'i'))
                && !*searching
                && history.is_none()
                && !tab.files.visible
            {
                match crate::planning::Plan::new(
                    &tab,
                    key.code == KeyCode::Char('m'),
                    prefs.agents.selected[1],
                ) {
                    Ok(mut form) => {
                        if key.code == KeyCode::Char('i') {
                            form.issue = true;
                            form.tool = prefs.agents.selected[0];
                        }
                        let mut field = tui_textarea::TextArea::default();
                        field.set_block(Block::bordered().title(form.title()));
                        plan = Some((form, field))
                    }
                    Err(e) => tab.outcome = Some(e.to_string()),
                }
                continue;
            }
            if key.code == KeyCode::Delete && !*searching && !tab.files.visible && history.is_none()
            {
                deletion = delete::Prompt::new(&mut tab);
                continue;
            }
            if key.code == KeyCode::Char('k')
                && ctrl
                && !*searching
                && history.is_none()
                && !tab.files.visible
            {
                if let Some(request) = crate::completion::Request::from_project(&tab) {
                    tab.complete(request)
                }
                continue;
            }
            if key.code == KeyCode::Char('e') && ctrl && tab.closing.is_none() {
                match editor::Editor::open(&tab) {
                    Ok(form) => editor = Some(form),
                    Err(e) => nav.notice = Some(e),
                }
                continue;
            }
            if key.code == KeyCode::Char('y')
                && ctrl
                && let Some(doc) = tab.catalog.read()
            {
                nav.notice = Some(if copy_source(&doc.text).is_ok() {
                    app.tr("Markdown copiado", "Markdown copied")
                } else {
                    app.tr("No se pudo copiar", "Could not copy")
                });
                continue;
            }
            if key.code == KeyCode::F(7) || (tab.files.visible && key.code == KeyCode::Esc) {
                tab.files.visible = !tab.files.visible;
                if tab.files.visible {
                    tab.refresh_files()
                }
                continue;
            }
            if tab.files.visible {
                match key.code {
                    KeyCode::Up => tab.files.index = tab.files.index.saturating_sub(1),
                    KeyCode::Down => {
                        tab.files.index =
                            (tab.files.index + 1).min(tab.files.rows.len().saturating_sub(1))
                    }
                    KeyCode::Enter | KeyCode::Char('o' | 'O') => {
                        if let Err(e) = tab.files.activate(key.code != KeyCode::Enter) {
                            tab.files.error = e.to_string()
                        }
                    }
                    KeyCode::Tab if tab.worktree().is_some() => {
                        tab.files.original = !tab.files.original;
                        tab.refresh_files()
                    }
                    KeyCode::Char('r' | 'R') => tab.refresh_files(),
                    _ => (),
                }
                continue;
            }
            if key.code == KeyCode::F(6)
                || (key.code == KeyCode::Esc && (nav.expanded || nav.list_only) && !*searching)
            {
                nav.expanded = key.code == KeyCode::F(6) && !nav.expanded;
                nav.list_only = false;
                continue;
            }
            if !*searching && key.code == KeyCode::Char('g') {
                nav.expanded = false;
                switch_history(history, history_offset, 'g');
                continue;
            }
            if history.is_some() {
                match key.code {
                    KeyCode::Left | KeyCode::Right => {
                        if let Some(view) = history {
                            view.step(if key.code == KeyCode::Left { -1 } else { 1 })
                        }
                        *history_offset = 0;
                    }
                    KeyCode::Char(code @ ('b' | 'v')) => {
                        switch_history(history, history_offset, code)
                    }
                    KeyCode::PageUp => *history_offset = history_offset.saturating_sub(10),
                    KeyCode::PageDown => *history_offset = history_offset.saturating_add(10),
                    KeyCode::Up => *history_offset = history_offset.saturating_sub(1),
                    KeyCode::Down => *history_offset = history_offset.saturating_add(1),
                    KeyCode::Esc => *history = None,
                    _ => (),
                }
                continue;
            }
            let c = &mut tab.catalog;
            let old = (c.selected, c.document);
            match key.code {
                KeyCode::Esc if *searching => {
                    *searching = false;
                    c.search(c.filter, String::new())
                }
                KeyCode::Enter if *searching => *searching = false,
                KeyCode::Enter => nav.activate(c),
                KeyCode::Char('v') if ctrl && *searching => {
                    if let Some(text) = clipboard() {
                        c.search(c.filter, format!("{}{}", c.query, text.trim()))
                    }
                }
                KeyCode::Char(ch) if *searching && !ctrl => {
                    c.search(c.filter, format!("{}{ch}", c.query))
                }
                KeyCode::Backspace if *searching => {
                    let mut query = c.query.clone();
                    query.pop();
                    c.search(c.filter, query)
                }
                KeyCode::Char(d @ '1'..='4') if c.filter == Filter::Changes && !ctrl => {
                    c.subgroup(trama_core::catalog::Group::OPTIONS[d as usize - '1' as usize]);
                    nav.cursor = c.selected;
                    continue;
                }
                KeyCode::Char('/') => *searching = true,
                KeyCode::Tab => c.search(
                    match c.filter {
                        Filter::All => Filter::Changes,
                        Filter::Changes => Filter::Specs,
                        Filter::Specs => Filter::Pending,
                        Filter::Pending => Filter::All,
                    },
                    c.query.clone(),
                ),
                KeyCode::Down => nav.step(c, 1),
                KeyCode::Up => nav.step(c, -1),
                KeyCode::Home => nav.cursor = c.page().start,
                KeyCode::End => nav.cursor = c.page().end.saturating_sub(1),
                KeyCode::Left => c.change_document(-1),
                KeyCode::Right => c.change_document(1),
                KeyCode::PageDown if key.modifiers.contains(event::KeyModifiers::ALT) => {
                    nav.grid.scroll(5)
                }
                KeyCode::PageUp if key.modifiers.contains(event::KeyModifiers::ALT) => {
                    nav.grid.scroll(-5)
                }
                KeyCode::PageUp => *offset = offset.saturating_sub(10),
                KeyCode::PageDown => *offset = offset.saturating_add(10),
                _ => (),
            }
            if *searching || matches!(key.code, KeyCode::Tab | KeyCode::Esc) {
                nav.cursor = c.selected
            }
            if old != (c.selected, c.document) || key.code == KeyCode::Tab {
                *offset = 0
            }
            continue;
        }
        if key.code == KeyCode::Esc {
            editing = false;
            current = last.min(app.tabs.len());
            message.clear();
            continue;
        }
        if key.code == KeyCode::Enter {
            let path = if editing {
                folders.choice()
            } else {
                selection
                    .selected()
                    .and_then(|i| app.projects.get(i).cloned())
            };
            if let Some(path) = path {
                match app.open(path) {
                    Ok(i) => {
                        current = i + 1;
                        if current == views.len() {
                            views.push(Pane::default())
                        }
                        last = current;
                        editing = false;
                        selection.select(Some(0));
                        message.clear()
                    }
                    Err(e) => message = e.to_string(),
                }
            }
            continue;
        }
        if editing {
            let result = match key.code {
                KeyCode::Down | KeyCode::Up => {
                    folders.step(if key.code == KeyCode::Down { 1 } else { -1 });
                    continue;
                }
                KeyCode::Right | KeyCode::Tab => {
                    if let Some(dir) = folders.choice() {
                        folders.navigate(&dir)
                    } else {
                        continue;
                    }
                }
                KeyCode::Left => folders.navigate(&folders.base.join("..")),
                KeyCode::Char('v') if ctrl => {
                    if let Some(text) = clipboard() {
                        folders.query = text.trim().to_owned();
                        folders.filter()
                    } else {
                        continue;
                    }
                }
                KeyCode::Char('h') if ctrl => {
                    folders.hidden = !folders.hidden;
                    folders.filter()
                }
                KeyCode::Char(ch) if !ctrl => {
                    folders.query.push(ch);
                    folders.filter()
                }
                KeyCode::Backspace => {
                    folders.query.pop();
                    folders.filter()
                }
                _ => continue,
            };
            message = match result {
                Err(e) => e.to_string(),
                Ok(()) if folders.matches.is_empty() => {
                    app.tr("Sin coincidencias", "No matches").into()
                }
                _ => String::new(),
            }
        } else {
            match key.code {
                KeyCode::Down => selection.select_next(),
                KeyCode::Up => selection.select_previous(),
                _ => (),
            }
        }
    }
    Ok(())
}

fn copy_source(text: &str) -> io::Result<()> {
    use std::process::{Command, Stdio};
    let mut cmd = if std::env::var_os("WAYLAND_DISPLAY").is_some() {
        Command::new("wl-copy")
    } else {
        let mut cmd = Command::new("xclip");
        cmd.args(["-selection", "clipboard"]);
        cmd
    };
    let mut child = cmd
        .stdin(Stdio::piped())
        .stderr(Stdio::null())
        .stdout(Stdio::null())
        .spawn()?;
    let result = child.stdin.take().unwrap().write_all(text.as_bytes());
    let status = child.wait()?;
    result?;
    if status.success() {
        Ok(())
    } else {
        Err(io::Error::other("clipboard"))
    }
}

fn clipboard() -> Option<String> {
    let (cmd, args) = if std::env::var_os("WAYLAND_DISPLAY").is_some() {
        ("wl-paste", vec!["--no-newline"])
    } else {
        ("xclip", vec!["-selection", "clipboard", "-o"])
    };
    let out = std::process::Command::new(cmd).args(args).output().ok()?;
    out.status
        .success()
        .then(|| String::from_utf8_lossy(&out.stdout).into_owned())
}

fn switch_history(history: &mut Option<crate::history::View>, offset: &mut u16, code: char) {
    *offset = 0;
    match (code, history.as_mut()) {
        ('g', Some(_)) => *history = None,
        ('g', None) => *history = Some(Default::default()),
        ('b', Some(view)) => view.cycle(),
        ('v', Some(view)) => view.toggle_documents(),
        _ => (),
    }
}
