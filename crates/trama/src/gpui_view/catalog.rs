use super::*;
use gpui_kit::component::Disableable;
use trama_core::catalog::{Group, PAGE};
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
        cx: &mut Context<Self>,
    ) -> Div {
        let c = &p.catalog;
        let mut bar = row().gap_1();
        for (k, label, visible) in [
            ("publish", p.tr("Subir", "Push"), p.worktree().is_some()),
            ("pr", "PR", p.worktree().is_some()),
            (
                "d",
                p.tr("Desarrollar", "Develop"),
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
            (
                "agent",
                p.tr("Agente", "Agent"),
                c.current()
                    .is_some_and(|e| e.kind == trama_core::catalog::Kind::Change),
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
        ] {
            if visible {
                bar = bar.child(
                    action_button(k)
                        .icon(hero(match k {
                            "publish" => "cloud-arrow-up",
                            "pr" => "share",
                            "d" => "play",
                            "p" => "pencil-square",
                            "agent" => "plus",
                            "delete" => "trash",
                            _ => "check-circle",
                        }))
                        .when(k != "d", |b| b.outline())
                        .when(k == "d", |b| b.primary())
                        .when(
                            k == "d"
                                && self.desk.current().is_some_and(|d| d.development.is_some()),
                            |b| b.disabled(true).cursor_default(),
                        )
                        .label(label)
                        .on_click(
                            cx.listener(move |this, _, w, cx| this.document_action(k, w, cx)),
                        ),
                )
            }
        }

        if self.desk.current().is_some_and(|d| {
            d.development
                .as_ref()
                .is_some_and(|name| !d.shells.iter().any(|(_, s)| &s.name == name))
        }) {
            bar = bar.child(
                action_button("resume")
                    .label(p.tr("Retomar", "Resume"))
                    .on_click(cx.listener(|this, _, w, cx| this.document_action("d", w, cx))),
            );
        }
        row()
            .flex_shrink_0()
            .border_b_1()
            .border_color(rgb(EDGE))
            .pb_2()
            .child(bar.id("selection-actions").overflow_x_scroll())
    }
    pub(super) fn query_bar(
        &self,
        i: usize,
        p: &crate::workspace::Project,
        filters: Div,
        cx: &mut Context<Self>,
    ) -> Div {
        let c = &p.catalog;
        let new = action_button("new-spec")
            .w_full()
            .primary()
            .icon(hero("document-plus"))
            .label(p.tr("Nueva especificación", "New specification"))
            .on_click(cx.listener(|this, _, w, cx| this.document_action("n", w, cx)));
        let base = row()
            .gap_1()
            .child(kicker("Base"))
            .child(
                div().flex_1().min_w_0().overflow_hidden().child(
                    action_button("base-selector")
                        .compact()
                        .icon(hero("share"))
                        .label(p.base.label())
                        .child(hero("chevron-down").small())
                        .on_click(cx.listener(move |this, _, _, cx| {
                            this.desk.bases = if this.desk.bases.is_some() {
                                None
                            } else {
                                Some(crate::base::refs(&this.workspace.tabs[i].borrow().path))
                            };
                            cx.notify()
                        })),
                ),
            )
            .child(
                action_button("update-base")
                    .compact()
                    .icon(hero("arrow-path"))
                    .accessibility_label(p.tr("Actualizar rama base", "Update base branch"))
                    .text_lg()
                    .w(px(32.))
                    .tooltip(p.tr("Actualizar rama base", "Update base branch"))
                    .on_click(cx.listener(move |this, _, _, cx| {
                        this.workspace.tabs[i].borrow_mut().check_base(true);
                        cx.notify()
                    })),
            );
        let mut tools = col().flex_shrink_0().gap_2().child(base);
        if let Some(bases) = &self.desk.bases {
            let mut menu = col().id("bases").max_h(px(165.)).overflow_y_scroll();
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
            tools = tools.relative().child(
                deferred(
                    menu.absolute()
                        .left_0()
                        .top(px(34.))
                        .w_full()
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
        tools = tools.child(filters).child(new);
        if let Some(field) = &self.search {
            tools = tools.child(Input::new(field))
        }
        if c.filter == Filter::Changes {
            tools = tools.child(
                TabBar::new("groups")
                    .segmented()
                    .xsmall()
                    .children(Group::OPTIONS.map(|g| {
                        KitTab::new()
                            .label(match g {
                                Group::Push => p.tr("Por subir", "To push"),
                                Group::Pr => p.tr("Crear PR", "Create PR"),
                                _ => g.label(p.english),
                            })
                            .cursor_pointer()
                    }))
                    .selected_index(c.group as usize)
                    .on_click(cx.listener(move |this, index: &usize, w, cx| {
                        this.workspace.tabs[i]
                            .borrow_mut()
                            .catalog
                            .subgroup(Group::OPTIONS[*index]);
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
            .child(kicker(format!(
                "{} / {}",
                if c.visible.is_empty() {
                    0
                } else {
                    c.selected + 1
                },
                c.visible.len()
            )));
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
