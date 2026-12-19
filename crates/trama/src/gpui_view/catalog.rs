use super::*;
use gpui_kit::component::Disableable;
use trama_core::catalog::{Group, PAGE};

pub(super) const CHANGE_GROUPS: [Group; 2] = [Group::All, Group::Working];

impl Desktop {
    pub(super) fn find(&mut self, w: &mut Window, cx: &mut Context<Self>) {
        let Some(i) = self.current else { return };
        let p = self.workspace.tabs[i].borrow();
        if let Some(field) = &self.search {
            field.update(cx, |field, cx| field.focus(w, cx));
            return;
        }
        let field = cx.new(|cx| {
            InputState::new(w, cx)
                .placeholder(p.tr("Buscar…", "Search…"))
                .default_value(p.catalog.query.clone())
        });
        drop(p);
        cx.subscribe_in(&field, w, |this, field, event: &InputEvent, _, cx| {
            if matches!(event, InputEvent::Change)
                && let Some(i) = this.current
                && this.search.as_ref() == Some(field)
            {
                let c = &mut this.workspace.tabs[i].borrow_mut().catalog;
                c.search(c.filter, field.read(cx).value().to_string());
                cx.notify()
            }
        })
        .detach();
        field.update(cx, |field, cx| field.focus(w, cx));
        self.search = Some(field);
        cx.notify();
    }
    pub(super) fn selection_actions(
        &self,
        p: &crate::workspace::Project,
        available: f32,
        cx: &mut Context<Self>,
    ) -> Div {
        let c = &p.catalog;
        let mut bar = row().gap_1();
        let actions = [
            (
                "d",
                if self.desk.current().is_some_and(|d| d.started) {
                    p.tr("Retomar", "Resume")
                } else {
                    p.tr("Desarrollar", "Develop")
                },
                c.current()
                    .is_some_and(|e| e.kind == trama_core::catalog::Kind::Change),
            ),
            (
                "p",
                p.tr("Modificar", "Modify"),
                c.current().is_some_and(|e| {
                    matches!(
                        e.kind,
                        trama_core::catalog::Kind::Change | trama_core::catalog::Kind::Spec
                    )
                }),
            ),
            ("terminal", "Terminal", true),
            (
                "r",
                p.tr("Revisar con Codex", "Review with Codex"),
                p.can_review(),
            ),
            (
                "delete",
                p.tr("Borrar", "Delete"),
                crate::deletion::available(p),
            ),
            (
                "k",
                p.tr("Completar", "Complete"),
                crate::completion::Request::from_project(p).is_some(),
            ),
        ];
        // Reserve room for each icon, button padding and the translated labels.
        let labelled_width: f32 = actions
            .iter()
            .filter(|(_, _, visible)| *visible)
            .map(|(_, label, _)| 52. + 8. * label.chars().count() as f32)
            .sum();
        for (k, label, visible) in actions {
            if visible {
                bar = bar.child(
                    action_button(k)
                        .icon(hero(match k {
                            "terminal" => "command-line",
                            "r" => "magnifying-glass",
                            "d" => "play",
                            "p" => "pencil-square",
                            "delete" => "trash",
                            _ => "check-circle",
                        }))
                        .when(k != "d", |b| b.outline())
                        .when(k == "d", |b| b.primary())
                        .when(available < 440., |b| b.small())
                        .when(available >= labelled_width || k == "d", |b| b.label(label))
                        .when(available < labelled_width, |b| {
                            b.accessibility_label(label).tooltip(label)
                        })
                        .on_click(cx.listener(move |this, _, w, cx| match k {
                            "terminal" => this.toggle(w, cx),
                            _ => this.document_action(k, w, cx),
                        })),
                )
            }
        }

        row()
            .flex_shrink_0()
            .border_b_1()
            .border_color(rgb(EDGE))
            .pb_2()
            .child(bar.id("selection-actions").overflow_x_scroll())
    }
    pub(super) fn base_indicator(
        &self,
        i: usize,
        p: &crate::workspace::Project,
        cx: &mut Context<Self>,
    ) -> Div {
        let branch = p.base.branch_name();
        let mut indicator = row().flex_shrink_0().child(
            action_button("base-selector")
                .ghost()
                .compact()
                .accessibility_label(format!("Base {branch}"))
                .tooltip(p.tr(
                    "La rama seleccionada se usará para crear las ramas de las especificaciones.",
                    "The selected branch will be used to create branches for specifications.",
                ))
                .child(
                    row()
                        .gap_1()
                        .text_xs()
                        .text_color(rgb(MUTED))
                        .child("Base")
                        .child(hero("git-branch").small())
                        .child(div().max_w(px(220.)).truncate().child(branch.to_owned())),
                )
                .on_click(cx.listener(move |this, _, _, cx| {
                    this.desk.bases = if this.desk.bases.is_some() {
                        None
                    } else {
                        Some(crate::base::refs(&this.workspace.tabs[i].borrow().path))
                    };
                    cx.notify()
                })),
        );
        let status = &p.base.status;
        if !status.is_empty() {
            let label = p.tr("Sincronizar rama base", "Sync base branch");
            indicator = indicator.child(
                action_button("sync-base")
                    .ghost()
                    .compact()
                    .small()
                    .icon(hero("arrow-path"))
                    .child(div().max_w(px(112.)).truncate().child(status.clone()))
                    .tooltip(format!("{label} · {branch} · {status}"))
                    .accessibility_label(label)
                    .disabled(status == "…")
                    .on_click(cx.listener(move |this, _, _, cx| {
                        let mut tab = this.workspace.tabs[i].borrow_mut();
                        let p = &mut *tab;
                        p.base.synchronize(&p.path, &p.database, p.english);
                        cx.notify()
                    })),
            );
        }
        if let Some(bases) = &self.desk.bases {
            let mut menu = col().id("bases").max_h(px(165.)).overflow_y_scroll();
            if !p.base.status.is_empty() {
                menu = menu.child(kicker(p.base.status.clone()).px_2().py_1());
            }
            menu = menu.child(
                action_button("update-base")
                    .ghost()
                    .compact()
                    .icon(hero("arrow-path"))
                    .label(p.tr("Actualizar rama base", "Update base branch"))
                    .on_click(cx.listener(move |this, _, _, cx| {
                        this.desk.bases = None;
                        this.workspace.tabs[i].borrow_mut().check_base(true);
                        cx.notify()
                    })),
            );
            for (id, reference) in bases.iter().cloned().enumerate() {
                let label = if reference.is_empty() {
                    "HEAD"
                } else {
                    trama_core::git::short(&reference)
                };
                menu = menu.child(
                    action_button(("ref", id))
                        .ghost()
                        .compact()
                        .label(label.to_owned())
                        .on_click(cx.listener(move |this, _, w, cx| {
                            let mut tab = this.workspace.tabs[i].borrow_mut();
                            let root = tab.path.clone();
                            match tab.base.options(
                                &root,
                                &mut this.workspace.profile,
                                Some(&reference),
                                "",
                            ) {
                                Ok(_) => {
                                    tab.invalidate_graph();
                                    tab.check_base(false);
                                    this.notice.clear()
                                }
                                Err(e) => this.notice = e.to_string(),
                            }
                            this.desk.bases = None;
                            this.focus.focus(w, cx);
                            cx.notify()
                        })),
                )
            }
            indicator = indicator.relative().child(
                deferred(
                    menu.absolute()
                        .left_0()
                        .bottom(px(28.))
                        .w(px(280.))
                        .bg(rgb(PANEL))
                        .border_1()
                        .border_color(rgb(EDGE))
                        .rounded_md()
                        .shadow_lg()
                        .occlude()
                        .on_mouse_down_out(cx.listener(|this, _, _, cx| {
                            this.desk.bases = None;
                            cx.notify()
                        })),
                )
                .with_priority(2),
            );
        }
        indicator
    }

    pub(super) fn query_bar(
        &self,
        i: usize,
        p: &crate::workspace::Project,
        filters: Div,
        session_active: bool,
        cx: &mut Context<Self>,
    ) -> Div {
        let c = &p.catalog;
        let new = action_button("new-spec")
            .w_full()
            .primary()
            .icon(hero("document-plus"))
            .label(p.tr("Nueva especificación", "New specification"))
            .on_click(cx.listener(|this, _, w, cx| this.document_action("n", w, cx)));
        let mut tools = col().flex_shrink_0().gap_2().child(filters).child(new);
        if let Some(field) = &self.search {
            tools = tools.child(Input::new(field))
        }
        if c.filter == Filter::Changes {
            tools =
                tools.child(
                    TabBar::new("groups")
                        .segmented()
                        .xsmall()
                        .children(CHANGE_GROUPS.map(|group| {
                            KitTab::new().label(group.label(p.english)).cursor_pointer()
                        }))
                        .selected_index(
                            CHANGE_GROUPS
                                .iter()
                                .position(|g| *g == c.group)
                                .unwrap_or_default(),
                        )
                        .on_click(cx.listener(move |this, index: &usize, w, cx| {
                            this.workspace.tabs[i]
                                .borrow_mut()
                                .catalog
                                .subgroup(CHANGE_GROUPS[*index]);
                            this.focus.focus(w, cx);
                            cx.notify();
                        })),
                );
        }
        let mut bar = row()
            .px_2()
            .gap_1()
            .child(kicker(p.tr("ACTIVIDAD", "ACTIVITY")))
            .child(div().flex_1())
            .child(kicker(if session_active {
                c.visible.len().to_string()
            } else {
                let position = if c.visible.is_empty() {
                    0
                } else {
                    c.selected + 1
                };
                format!("{position} / {}", c.visible.len())
            }));
        if c.visible.len() > PAGE {
            for (k, d) in [
                ("chevron-left", -(PAGE as isize)),
                ("chevron-right", PAGE as isize),
            ] {
                bar = bar.child(
                    action_button(k)
                        .icon(hero(k))
                        .accessibility_label(if d < 0 {
                            p.tr("Anterior", "Previous")
                        } else {
                            p.tr("Siguiente", "Next")
                        })
                        .on_click(cx.listener(move |this, _, _, cx| {
                            let c = &mut this.workspace.tabs[i].borrow_mut().catalog;
                            c.select(c.selected.saturating_add_signed(d));
                            cx.notify()
                        })),
                )
            }
        }
        col()
            .flex_shrink_0()
            .p_2()
            .gap_1()
            .border_b_1()
            .border_color(rgb(EDGE))
            .child(bar.h(px(40.)))
            .child(tools)
    }
}

impl Desktop {
    pub(super) fn validate_button(
        &self,
        p: &crate::workspace::Project,
        e: &trama_core::catalog::Entry,
        id: impl Into<ElementId>,
        compact: bool,
        cx: &Context<Self>,
    ) -> Option<Button> {
        use crate::integration::{Request, complete};
        let request = Request::new(p, e)?;
        let target = request.target();
        let merged = e.git.as_ref()?.local_merged;
        let label = if merged {
            p.tr("Integrada", "Integrated")
        } else {
            p.tr("Validar", "Validate")
        };
        let tip = if merged {
            format!(
                "{} {target}",
                p.tr("Ya integrada en", "Already merged into")
            )
        } else if !complete(e) {
            format!(
                "{} {target}",
                p.tr(
                    "Completa todas las tareas para validar y fusionar en",
                    "Complete all tasks to validate and merge into"
                )
            )
        } else {
            format!(
                "{} {target}",
                p.tr(
                    "Validar y fusionar con Git en",
                    "Validate and merge with Git into"
                )
            )
        };
        let key = e.key.clone();
        let enabled = !merged && complete(e);
        let button = action_button(id)
            .small()
            .icon(hero("check-circle"))
            .when(compact, |b| b.ghost().compact())
            .when(!compact, |b| b.label(label).outline())
            .accessibility_label(tip.clone())
            .tooltip(tip)
            .disabled(!enabled);
        Some(button.on_click(cx.listener(move |this, _, w, cx| {
            cx.stop_propagation();
            let Some(i) = this.current else { return };
            let p = this.workspace.tabs[i].borrow();
            let Some(pos) = p.catalog.position(&key) else {
                return;
            };
            let entry = &p.catalog.entries[p.catalog.visible[pos]];
            if !enabled || !complete(entry) || Request::new(&p, entry).as_ref() != Some(&request) {
                return;
            }
            let blocked = p.closing.is_some()
                || p.branches
                    .get(&key)
                    .and_then(|root| this.desk.items.get(&(p.id.clone(), root.clone())))
                    .is_some_and(|d| d.has_drafts(cx) || d.applying);
            let dialog = if blocked {
                let message = p.tr(
                    "Guarda los borradores y espera a que terminen las operaciones en curso.",
                    "Save drafts and wait for ongoing operations to finish.",
                );
                documents::Dialog::MergeError(message.into())
            } else {
                documents::Dialog::Merging(request.clone().start())
            };
            drop(p);
            this.select_entry(i, pos, w, cx);
            this.notice.clear();
            this.dialog = Some(dialog);
            // Bind the terminal to the clicked specification before opening an agent.
            this.prepare(i, w, cx);
            this.focus.focus(w, cx);
            cx.notify()
        })))
    }
}
