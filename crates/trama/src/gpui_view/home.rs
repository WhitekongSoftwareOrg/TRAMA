use super::*;
use crate::sessions::History;

#[derive(Clone, Copy, PartialEq, Debug)]
enum Block {
    Recent,
    Folders,
    Sessions,
}

pub(super) struct Home {
    pub ribbon: Entity<ribbon::Ribbon>,
    pub history: History,
    pub input: Entity<InputState>,
    block: Block,
    recent_focus: FocusHandle,
    pub restore: Option<FocusHandle>,
    recent: usize,
    labels: Vec<String>,
    panel: ScrollHandle,
    projects: ScrollHandle,
    pub folders: ScrollHandle,
    sessions: ScrollHandle,
    compact: bool,
}

impl Home {
    pub fn new(
        workspace: &Workspace,
        folders: &Entity<InputState>,
        w: &mut Window,
        cx: &mut Context<Desktop>,
    ) -> Self {
        let input = cx.new(|cx| {
            InputState::new(w, cx)
                .placeholder(workspace.tr("Buscar conversaciones", "Search conversations"))
        });
        cx.subscribe_in(&input, w, |this, field, event: &InputEvent, _, cx| {
            if matches!(event, InputEvent::Change) {
                this.home.history.query = field.read(cx).value().to_string();
                this.home.history.index = 0;
                this.home.sessions.scroll_to_item(0);
                this.home.reveal();
                cx.notify()
            }
        })
        .detach();
        let recent_focus = cx.focus_handle().tab_stop(true);
        for (handle, block) in [
            (folders.read(cx).focus_handle(cx), Block::Folders),
            (input.read(cx).focus_handle(cx), Block::Sessions),
            (recent_focus.clone(), Block::Recent),
        ] {
            cx.on_focus(&handle, w, move |this, _, cx| {
                this.home.block = block;
                this.home.reveal();
                cx.notify()
            })
            .detach();
        }
        let mut history = History::default();
        history.refresh(workspace);
        Self {
            labels: Self::labels(workspace),
            ribbon: cx.new(|_| ribbon::Ribbon::default()),
            recent_focus,
            restore: None,
            history,
            input,
            block: Block::Folders,
            recent: 0,
            panel: ScrollHandle::new(),
            projects: ScrollHandle::new(),
            folders: ScrollHandle::new(),
            sessions: ScrollHandle::new(),
            compact: false,
        }
    }
    fn labels(workspace: &Workspace) -> Vec<String> {
        workspace
            .projects
            .iter()
            .take(12)
            .map(|p| {
                let status = if p.is_dir()
                    && let Ok((changes, specs)) = trama_core::catalog::local_counts(p)
                {
                    format!(
                        "{} {changes}  ·  {} {specs}",
                        workspace.tr("Cambios", "Changes"),
                        workspace.tr("Vigentes", "Specs")
                    )
                } else {
                    workspace.tr("No disponible", "Unavailable").to_owned()
                };
                format!("{}  ·  {status}", name(p))
            })
            .collect()
    }
    pub fn refresh_projects(&mut self, workspace: &Workspace) {
        self.labels = Self::labels(workspace);
        self.recent = 0;
        self.projects.scroll_to_item(0);
    }
    pub fn reveal(&self) {
        let index = match self.block {
            Block::Recent => 0,
            Block::Folders => usize::from(self.compact),
            Block::Sessions => usize::from(self.compact) + 1,
        };
        self.panel.scroll_to_item(index);
    }
}

impl Desktop {
    pub(super) fn dismiss_to_workspace(&mut self, w: &mut Window, cx: &mut Context<Self>) {
        if self.current.is_some() {
            self.switch(self.current, w, cx);
        } else {
            self.cloning = None;
            w.set_window_title("Trama");
            if let Some(handle) = self.home.restore.take() {
                handle.focus(w, cx);
            } else {
                self.input.update(cx, |f, cx| f.focus(w, cx));
            }
            cx.notify();
        }
    }

    pub(super) fn home_key(&mut self, key: &str, w: &mut Window, cx: &mut Context<Self>) -> bool {
        use Block::*;
        let block = self.home.block;
        if !self.home.recent_focus.is_focused(w)
            && !self.home.input.read(cx).focus_handle(cx).is_focused(w)
        {
            return false;
        }
        let delta = if key == "up" { -1 } else { 1 };
        match (key, block) {
            ("enter", Recent) => {
                if let Some(path) = self.workspace.projects.get(self.home.recent) {
                    self.choose(path.clone(), w, cx);
                }
            }
            ("up" | "down", Recent) => {
                self.home.recent = self
                    .home
                    .recent
                    .saturating_add_signed(delta)
                    .min(self.workspace.projects.len().min(12).saturating_sub(1));
                self.home.projects.scroll_to_item(self.home.recent);
            }
            ("up" | "down", Sessions) => {
                let h = &mut self.home.history;
                h.index = h
                    .index
                    .saturating_add_signed(delta)
                    .min(h.home_rows().len().saturating_sub(1));
                self.home.sessions.scroll_to_item(h.index);
            }
            ("enter", Sessions) => self.resume(w, cx),
            _ => return false,
        }
        self.home.reveal();
        true
    }

    pub(super) fn home(&mut self, size: Size<Pixels>, cx: &mut Context<Self>) -> Div {
        let compact = size.width < px(760.);
        if self.home.compact != compact {
            self.home.compact = compact;
            self.home.reveal();
        }
        let tr = |es, en| self.workspace.tr(es, en);
        let selection = self.selection();
        let mut projects = col()
            .id("recent-list")
            .when(!self.workspace.projects.is_empty(), |s| {
                s.track_focus(&self.home.recent_focus).tab_index(0)
            })
            .track_scroll(&self.home.projects)
            .flex_1()
            .min_h_0()
            .overflow_y_scroll();
        if self.workspace.projects.is_empty() {
            projects = projects.child(tr("Sin proyectos recientes", "No recent projects"));
        }
        for (i, (path, label)) in self
            .workspace
            .projects
            .iter()
            .zip(&self.home.labels)
            .enumerate()
        {
            let dest = path.clone();
            projects = projects.child(
                div()
                    .id(("recent", i))
                    .flex_shrink_0()
                    .cursor_pointer()
                    .rounded_md()
                    .p_1()
                    .truncate()
                    .when(
                        self.home.block == Block::Recent && i == self.home.recent,
                        |s| s.bg(selection),
                    )
                    .hover(move |s| s.bg(selection))
                    .child(div().truncate().child(label.clone()))
                    .child(div().text_xs().truncate().child(path.display().to_string()))
                    .on_click(cx.listener(move |this, _, w, cx| this.choose(dest.clone(), w, cx))),
            );
        }
        let recent = col()
            .gap_2()
            .flex_none()
            .when(compact, |s| s.h(px(104.)).w_full())
            .when(!compact, |s| s.h(px(278.)).w(px(272.)))
            .child(
                div()
                    .font_weight(FontWeight::SEMIBOLD)
                    .child(tr("Recientes", "Recent")),
            )
            .child(projects);
        let list = col()
            .min_w_0()
            .gap_2()
            .h(px(278.))
            .child(
                row()
                    .justify_between()
                    .child(
                        div()
                            .text_xl()
                            .font_weight(FontWeight::SEMIBOLD)
                            .child(tr("Abrir proyecto", "Open project")),
                    )
                    .child(
                        action_button("clone-open")
                            .bg(rgb(EDGE))
                            .icon(hero("share"))
                            .label(tr("Clonar", "Clone"))
                            .on_click(cx.listener(|this, _, w, cx| this.clone_dialog(w, cx))),
                    ),
            )
            .child(
                row()
                    .gap_2()
                    .child(
                        action_button("up")
                            .bg(rgb(EDGE))
                            .icon(hero("arrow-up"))
                            .accessibility_label(tr("Subir carpeta", "Parent folder"))
                            .on_click(cx.listener(|this, _, w, cx| {
                                this.browse(this.folders.base.join(".."), w, cx)
                            })),
                    )
                    .child(
                        div()
                            .flex_1()
                            .truncate()
                            .text_sm()
                            .child(self.folders.base.display().to_string()),
                    ),
            )
            .child(Input::new(&self.input).bg(rgb(PANEL)).text_color(rgb(INK)));
        let mut items = col()
            .id("folders")
            .track_scroll(&self.home.folders)
            .flex_1()
            .min_h_0()
            .overflow_y_scroll();
        for (i, path) in self.folders.matches.iter().enumerate() {
            let dest = path.clone();
            let inner = path.clone();
            let label = if self.folders.base == *path {
                format!(
                    "{}  ·  {}",
                    name(path),
                    tr("Carpeta actual", "Current folder")
                )
            } else {
                name(path)
            };
            let active = i == self.folders.selected;
            items =
                items.child(
                    row()
                        .flex_shrink_0()
                        .gap_2()
                        .px_3()
                        .py_1()
                        .rounded_md()
                        .when(active, |s| s.bg(self.selection()))
                        .hover(|s| s.bg(rgb(EDGE)))
                        .child(
                            div()
                                .id(("folder", i))
                                .cursor_pointer()
                                .flex_1()
                                .truncate()
                                .py_1()
                                .child(label)
                                .on_click(cx.listener(move |this, _, w, cx| {
                                    this.choose(dest.clone(), w, cx)
                                })),
                        )
                        .child(
                            action_button(("inside", i))
                                .ghost()
                                .icon(hero("chevron-right"))
                                .accessibility_label(tr("Entrar en carpeta", "Browse folder"))
                                .on_click(cx.listener(move |this, _, w, cx| {
                                    this.browse(inner.clone(), w, cx)
                                })),
                        ),
                );
        }
        if self.folders.matches.is_empty() {
            items = items.child(div().child(tr("Sin resultados", "No results")))
        }
        let list = list.child(items).flex_none().when(!compact, |s| s.flex_1());
        let mut rows = col()
            .id("home-sessions")
            .track_scroll(&self.home.sessions)
            .flex_1()
            .min_h_0()
            .overflow_y_scroll();
        let history = &self.home.history;
        let results = history.home_rows();
        if results.is_empty() {
            rows = rows.child(if !history.ready() {
                "…"
            } else if history.query.trim().is_empty() {
                tr("Sin sesiones recientes", "No recent sessions")
            } else {
                tr("Sin resultados", "No results")
            });
        }
        for (i, item) in results.into_iter().enumerate() {
            let record = item.clone();
            rows = rows.child(
                div()
                    .id(("session", i))
                    .flex_shrink_0()
                    .p_1()
                    .rounded_md()
                    .truncate()
                    .cursor_pointer()
                    .when(
                        i == history.index && self.home.block == Block::Sessions,
                        |s| s.bg(selection),
                    )
                    .hover(move |s| s.bg(selection))
                    .child(
                        row()
                            .gap_2()
                            .children(icons::agent(&item.tool))
                            .child(div().min_w_0().truncate().child(item.label())),
                    )
                    .on_click(cx.listener(move |this, _, w, cx| {
                        if this.home.history.home_rows().get(i).copied() == Some(&record) {
                            this.home.history.index = i;
                            this.resume(w, cx)
                        }
                    })),
            );
        }
        let sessions = col()
            .h(px(230.))
            .flex_none()
            .gap_2()
            .child(
                row()
                    .gap_3()
                    .child(
                        action_button("history")
                            .bg(rgb(EDGE))
                            .icon(hero("chat-bubble-left-right"))
                            .label(tr("Sesiones · F3", "Sessions · F3"))
                            .on_click(
                                cx.listener(|this, _, w, cx| this.conversations_dialog(w, cx)),
                            ),
                    )
                    .child(
                        div().flex_1().min_w_0().child(
                            Input::new(&self.home.input)
                                .bg(rgb(PANEL))
                                .text_color(rgb(INK)),
                        ),
                    ),
            )
            .child(rows);
        let panel = col()
            .id("home-panel")
            .track_scroll(&self.home.panel)
            .overflow_y_scroll()
            .w_full()
            .max_w(px(864.))
            .max_h_full()
            .flex_shrink_1()
            .rounded_xl()
            .border_1()
            .border_color(rgb(EDGE))
            .p_4()
            .gap_4()
            .bg(panel_fill(rgb(self.palette().0)))
            .text_color(rgb(INK))
            .text_sm();
        let panel = if compact {
            panel.child(recent).child(list)
        } else {
            panel.child(
                row()
                    .gap_4()
                    .items_start()
                    .flex_none()
                    .child(recent)
                    .child(list),
            )
        };
        col()
            .relative()
            .flex_1()
            .min_h_0()
            .items_center()
            .justify_center()
            .p_3()
            .child(panel.child(sessions))
    }
}

const INK: u32 = 0xf4f8ff;

fn luminance(color: Rgba) -> f32 {
    let linear = |v: f32| {
        if v <= 0.04045 {
            v / 12.92
        } else {
            ((v + 0.055) / 1.055).powf(2.4)
        }
    };
    0.2126 * linear(color.r) + 0.7152 * linear(color.g) + 0.0722 * linear(color.b)
}

// Los controles de Kit usan el tema oscuro, incluso en las paletas claras.
fn panel_fill(background: Rgba) -> Rgba {
    let tint = background.blend(rgb(PANEL).opacity(0.87));
    tint.opacity(if luminance(background) > 0.25 {
        0.83
    } else {
        0.76
    })
}

#[core::prelude::v1::test]
fn contrast_in_all_themes() {
    let mut minimum = f32::MAX;
    for palette in crate::settings::PALETTES.values() {
        let bg = rgb(u32::from_str_radix(&palette[0][1..], 16).unwrap());
        let fill = panel_fill(bg);
        assert!(fill.a < 1.);
        let gap = bg.blend(fill);
        let tones = ribbon::ICE.map(|color| rgb(color).blend(fill));
        assert!(
            tones
                .iter()
                .any(|&tone| (luminance(tone) - luminance(gap)).abs() > 0.01)
        );
        for surface in [
            gap,
            rgb(0).blend(fill),
            rgb(0xffffff).blend(fill),
            rgb(EDGE),
            rgb(PANEL).blend(rgb(0xffffff).opacity(0.24)),
        ]
        .into_iter()
        .chain(tones)
        {
            let contrast = (luminance(rgb(INK)) + 0.05) / (luminance(surface) + 0.05);
            minimum = minimum.min(contrast);
            assert!(contrast >= 4.5, "{}: {contrast}", palette[0]);
        }
    }
    eprintln!(
        "{} paletas, mínimo {minimum:.2}:1",
        crate::settings::PALETTES.len()
    );
}
