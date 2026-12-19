//! Actions that need the live GPUI window, after local authorization.
use super::*;
use documents::Dialog;
use serde_json::{Value, json};
type Reply = std::result::Result<Value, &'static str>;

fn terminal_key(key: &str, application: bool) -> Option<String> {
    let arrow = if application { "\x1bO" } else { "\x1b[" };
    Some(match key {
        "enter" => "\r".into(),
        "tab" => "\t".into(),
        "escape" => "\x1b".into(),
        "space" => " ".into(),
        "backspace" => "\x7f".into(),
        "delete" => "\x1b[3~".into(),
        "pageup" => "\x1b[5~".into(),
        "pagedown" => "\x1b[6~".into(),
        "up" | "down" | "right" | "left" | "home" | "end" => format!(
            "{arrow}{}",
            match key {
                "up" => "A",
                "down" => "B",
                "right" => "C",
                "left" => "D",
                "home" => "H",
                _ => "F",
            }
        ),
        _ if key.starts_with("ctrl+")
            && key.len() == 6
            && key.as_bytes()[5].is_ascii_alphabetic() =>
        {
            char::from(key.as_bytes()[5] & 31).to_string()
        }
        _ if key.chars().count() == 1 && !key.contains(char::is_control) => key.into(),
        _ => return None,
    })
}

impl Desktop {
    pub(super) fn agent_ui(
        &mut self,
        action: &str,
        a: &Value,
        w: &mut Window,
        cx: &mut Context<Self>,
    ) -> Reply {
        if self.web_request.is_some() || self.shortcuts.is_some() {
            return Err("dialog");
        }
        let text = |key: &str| a[key].as_str().unwrap_or_default();
        let lines = a["lines"]
            .as_i64()
            .unwrap_or_default()
            .clamp(-1000000, 1000000) as isize;
        match action {
            "settings.preview" => {
                let theme = text("theme");
                let accent = text("accent");
                if !crate::settings::valid(accent) || !crate::settings::PALETTES.contains_key(theme)
                {
                    return Err("invalid");
                }
                let p = self.prefs.as_mut().ok_or("dialog")?;
                p.values.theme = theme.into();
                p.values.accent = accent.into();
                self.apply_accent(cx);
                Ok(json!({"preview":true}))
            }
            "folder.browse" => {
                let path = PathBuf::from(text("path"));
                if !path.is_absolute() || !path.is_dir() {
                    return Err("target");
                }
                let mut folders = Folders::new(path.clone());
                folders.hidden = a["hidden"].as_bool().ok_or("invalid")?;
                folders.navigate(&path).map_err(|_| "target")?;
                self.folders = folders;
                self.switch(None, w, cx);
                Ok(json!({"paths":self.folders.matches}))
            }
            "history.search" | "history.filter" | "session.resume" => {
                let history = if matches!(self.dialog, Some(Dialog::Sessions(_))) {
                    &mut self.conversations
                } else {
                    &mut self.home.history
                };
                if !history.ready() {
                    return Err("unavailable");
                }
                let id = |r: &crate::sessions::recent::Record| {
                    r.live
                        .clone()
                        .unwrap_or_else(|| format!("{}:{}", r.tool, r.id))
                };
                if action == "session.resume" {
                    let i = history
                        .rows()
                        .iter()
                        .position(|r| id(r) == text("session"))
                        .ok_or("session")?;
                    history.index = i;
                    self.resume(w, cx);
                    let tab = self.current.ok_or("session")?;
                    if self.terminal.is_none() || self.dialog.is_some() {
                        return Err("session");
                    }
                    return Ok(json!({"tab":self.workspace.tabs[tab].borrow().id}));
                }
                let mut history = std::mem::take(history);
                history.index = 0;
                history.query = text("query").into();
                history.tool = crate::clients::TOOLS
                    .iter()
                    .position(|s| *s == text("tool"))
                    .map_or(0, |i| i + 1);
                if action == "history.filter" {
                    self.switch(None, w, cx);
                    self.home.history = history;
                    return Ok(
                        json!({"sessions":self.home.history.rows().into_iter().map(id).collect::<Vec<_>>()}),
                    );
                }
                if !matches!(self.dialog, Some(Dialog::Sessions(_))) {
                    self.conversations_dialog(w, cx);
                }
                self.conversations = history;
                if let Some(Dialog::Sessions(input)) = &self.dialog {
                    input.update(cx, |field, cx| {
                        field.set_value(text("query").to_owned(), w, cx);
                        field.focus(w, cx)
                    });
                }
                Ok(
                    json!({"sessions":self.conversations.rows().into_iter().map(|r|json!({"id":id(r),"tool":r.tool})).collect::<Vec<_>>()}),
                )
            }
            "alert.open" => {
                let i = self.alerts.priority().ok_or("unavailable")?;
                self.alerts.error.clear();
                self.open_alert(i, w, cx);
                if !self.alerts.error.is_empty() {
                    return Err("failed");
                }
                Ok(json!({"session":self.terminal.as_ref().ok_or("session")?.name}))
            }
            "field.select" | "clipboard.paste" if a.get("field").is_some() => {
                let field = text("field");
                let paste = if action == "clipboard.paste" {
                    Some(
                        cx.read_from_clipboard()
                            .and_then(|v| v.text())
                            .ok_or("unavailable")?,
                    )
                } else {
                    None
                };
                macro_rules! edit {
                    ($input:expr) => {{
                        $input.update(cx, |f, cx| {
                            f.focus(w, cx);
                            if let Some(s) = paste {
                                f.insert(s, w, cx)
                            } else {
                                f.select_all(w, cx)
                            }
                        });
                    }};
                }
                match (&self.dialog, field) {
                    (Some(Dialog::Sessions(input)), "session-search") => edit!(input),
                    (Some(Dialog::Git { name, .. }), "git-name") => edit!(name),
                    (Some(Dialog::Git { email, .. }), "git-email") => edit!(email),
                    (
                        Some(Dialog::Plan {
                            field, path: None, ..
                        }),
                        "description",
                    ) => edit!(field),
                    (
                        Some(Dialog::Plan {
                            path: Some(path), ..
                        }),
                        "path",
                    ) => edit!(path),
                    (None, "repo-url" | "repo-parent") => {
                        let d = self
                            .cloning
                            .as_ref()
                            .filter(|d| !d.form.busy())
                            .ok_or("unavailable")?;
                        let input = if field == "repo-url" {
                            &d.url
                        } else {
                            &d.folder
                        };
                        edit!(input)
                    }
                    _ => return Err("unavailable"),
                }
                Ok(json!({"field":field}))
            }
            "clipboard.copy" if text("source") != "terminal" => {
                if self.terminal.is_some() || self.desk.panel().is_some() {
                    return Err("unavailable");
                }
                let v = self.desk.buffer().ok_or("unavailable")?;
                let value = if text("source") == "selection" {
                    let s = v
                        .field
                        .as_ref()
                        .ok_or("unavailable")?
                        .read(cx)
                        .selected_text()
                        .to_string();
                    if s.is_empty() {
                        return Err("unavailable");
                    }
                    s
                } else {
                    let p = self.workspace.tabs[self.current.ok_or("target")?].borrow();
                    let entry = p.catalog.current().ok_or("target")?;
                    let root = p.branches.get(&entry.key).unwrap_or(&p.path);
                    if entry
                        .key
                        .strip_prefix(p.path.join("openspec"))
                        .ok()
                        .and_then(|v| v.to_str())
                        != Some(text("entry"))
                        || v.path.strip_prefix(root).ok().and_then(|v| v.to_str())
                            != Some(text("document"))
                        || !entry.documents.iter().any(|d| d.path == v.path)
                    {
                        return Err("target");
                    }
                    v.source.clone()
                };
                cx.write_to_clipboard(ClipboardItem::new_string(value));
                Ok(json!({"copied":true}))
            }
            "terminal.input" | "terminal.focus" | "terminal.scroll" | "clipboard.copy"
            | "clipboard.paste" => {
                let panel = self
                    .terminal
                    .as_mut()
                    .filter(|p| p.name == text("session"))
                    .ok_or("session")?;
                match action {
                    "terminal.scroll" => panel.scroll(-lines),
                    "clipboard.copy" => cx.write_to_clipboard(ClipboardItem::new_string(
                        panel.screen().contents().trim_end().to_owned(),
                    )),
                    "terminal.focus" => self.focus.focus(w, cx),
                    _ => {
                        let (value, paste) = if action == "clipboard.paste" {
                            (
                                cx.read_from_clipboard()
                                    .and_then(|v| v.text())
                                    .ok_or("unavailable")?,
                                true,
                            )
                        } else if let Some(key) = a["key"].as_str() {
                            (
                                terminal_key(key, panel.screen().application_cursor())
                                    .ok_or("invalid")?,
                                false,
                            )
                        } else {
                            (text("text").to_owned(), true)
                        };
                        self.focus.focus(w, cx);
                        if !panel.send(&value, paste) {
                            return Err("failed");
                        }
                    }
                }
                Ok(json!({"session":panel.name}))
            }
            "view.scroll" => {
                let area = text("area");
                let pos = match area {
                    "service-list" | "right" => {
                        let h = if area == "service-list"
                            && matches!(self.dialog, Some(Dialog::Services))
                            && self.services.prompt().is_none()
                        {
                            &self.service_scroll
                        } else if area == "right"
                            && f32::from(w.viewport_size().width) - self.desk.widths.left >= 500.
                        {
                            &self.right_scroll
                        } else {
                            return Err("unavailable");
                        };
                        let mut offset = h.offset();
                        offset.y =
                            (offset.y - px(lines as f32 * 18.)).clamp(-h.max_offset().y, px(0.));
                        h.set_offset(offset);
                        f64::from(f32::from(-offset.y)) / 18.
                    }
                    _ => {
                        let field = if area == "reader"
                            && self.desk.panel().is_none()
                            && self.terminal.is_none()
                        {
                            self.desk.buffer().and_then(|v| v.field.clone())
                        } else if area == "patch-scroll"
                            && matches!(self.desk.panel(), Some(Dialog::Diff(_)))
                        {
                            self.desk.patch.borrow().as_ref().map(|(_, e)| e.clone())
                        } else {
                            None
                        };
                        field.ok_or("unavailable")?.update(cx, |f, cx| {
                            f.scroll_by_y_f64(lines as f64 * 18., cx);
                            f.scroll_y_f64() / 18.
                        })
                    }
                };
                Ok(json!({"position":pos}))
            }
            _ => self.agent_publication(action, a, w, cx),
        }
    }
}
impl Desktop {
    pub(super) fn publication_ready(&self) -> bool {
        matches!(&self.dialog,Some(Dialog::Publication(panel)) if panel.ready)
    }
    fn agent_publication(
        &mut self,
        action: &str,
        args: &Value,
        w: &mut Window,
        cx: &mut Context<Self>,
    ) -> Reply {
        let i = self.current.ok_or("target")?;
        {
            let p = self.workspace.tabs[i].borrow();
            let e = p.catalog.current().ok_or("target")?;
            if !p.is_project()
                || p.closing.is_some()
                || e.key
                    .strip_prefix(p.path.join("openspec"))
                    .ok()
                    .and_then(|v| v.to_str())
                    != args["entry"].as_str()
            {
                return Err("target");
            }
        }
        if action == "conflict.resolve" {
            if !matches!(&self.dialog,Some(Dialog::Publication(panel)) if !panel.conflicts.is_empty())
            {
                return Err("unavailable");
            }
            self.dialog_key("a", false, w, cx);
            if self.dialog.is_some() {
                return Err("failed");
            }
            return Ok(json!({"session":self.terminal.as_ref().ok_or("failed")?.name}));
        }
        if self.dialog.is_none() {
            let mut panel = crate::publication::Panel::new(
                &self.workspace.tabs[i].borrow(),
                action != "git.upload",
            )
            .map_err(|_| "unavailable")?;
            if action == "pr.create" && panel.ready {
                panel.draft(args).map_err(|_| "invalid")?
            }
            if (action == "pr.open" && panel.link.is_none())
                || (action == "conflict.check" && !panel.can_compare())
            {
                return Err("unavailable");
            }
            self.dialog = Some(Dialog::Publication(Box::new(panel)));
            self.focus.focus(w, cx);
            w.set_window_title(if action == "git.upload" {
                self.workspace.tr("Revisar subida", "Review push")
            } else {
                "PR"
            });
        }
        let Some(Dialog::Publication(panel)) = &mut self.dialog else {
            return Err("dialog");
        };
        match action {
            "pr.open" => {
                let url = panel
                    .link
                    .as_deref()
                    .filter(|url| url.starts_with("https://"))
                    .ok_or("unavailable")?;
                std::process::Command::new("xdg-open")
                    .arg(url)
                    .spawn()
                    .map_err(|_| "failed")?;
                Ok(json!({"opened":true}))
            }
            "conflict.check" if panel.can_compare() => {
                panel.compare();
                if !panel.checked() {
                    return Err("failed");
                }
                Ok(json!({"conflicts":panel.conflicts.len()}))
            }
            "pr.create" | "git.upload" => Ok(json!({"url":panel.link})),
            _ => Err("unavailable"),
        }
    }
}

#[::core::prelude::v1::test]
fn terminal_keys_obey_cursor_mode_and_reject_unknown_names() {
    assert_eq!(terminal_key("left", false).as_deref(), Some("\x1b[D"));
    assert_eq!(terminal_key("left", true).as_deref(), Some("\x1bOD"));
    assert_eq!(terminal_key("ctrl+c", false).as_deref(), Some("\x03"));
    assert_eq!(terminal_key("shift", false), None);
    assert_eq!(terminal_key("ctrl+enter", false), None);
}
