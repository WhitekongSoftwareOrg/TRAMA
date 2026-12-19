use super::*;
use crate::{clone::CloneForm, workspace::Project};
use gpui_kit::component::Disableable;

pub(super) struct CloneDialog {
    pub form: CloneForm,
    pub(super) url: Entity<InputState>,
    pub(super) folder: Entity<InputState>,
}
impl Desktop {
    pub(super) fn clone_dialog(&mut self, window: &mut Window, cx: &mut Context<Self>) {
        self.home.restore = window.focused(cx);
        let form = CloneForm::new(&self.folders.base, self.workspace.english);
        self.terminal = None;
        let url = cx.new(|cx| InputState::new(window, cx).placeholder("https://…"));
        let folder = cx.new(|cx| InputState::new(window, cx).default_value(form.parent.clone()));
        for field in [&url, &folder] {
            cx.subscribe_in(field, window, |this, _, event: &InputEvent, _, cx| {
                if matches!(event, InputEvent::Change)
                    && let Some(dialog) = &mut this.cloning
                    && !dialog.form.busy()
                {
                    dialog.form.url = dialog.url.read(cx).value().to_string();
                    dialog.form.parent = dialog.folder.read(cx).value().to_string();
                    dialog.form.message.clear();
                    cx.notify();
                }
            })
            .detach();
        }
        url.update(cx, |field, cx| field.focus(window, cx));
        self.cloning = Some(CloneDialog { form, url, folder });
        window.set_window_title(self.workspace.tr("Clonar repositorio", "Clone repository"));
        cx.notify();
    }
    pub(super) fn start_clone(&mut self, cx: &mut Context<Self>) {
        if let Some(dialog) = &mut self.cloning
            && !dialog.form.busy()
        {
            dialog.form.url = dialog.url.read(cx).value().to_string();
            dialog.form.parent = dialog.folder.read(cx).value().to_string();
            dialog.form.start();
            cx.notify()
        }
    }
    pub(super) fn clone_view(&self, dialog: &CloneDialog, cx: &mut Context<Self>) -> Div {
        let tr = |es, en| self.workspace.tr(es, en);
        let busy = dialog.form.busy();
        col()
            .size_full()
            .justify_center()
            .items_center()
            .p_4()
            .child(
                col()
                    .max_w(px(580.))
                    .w_full()
                    .p_6()
                    .rounded_xl()
                    .bg(rgb(PANEL))
                    .gap_3()
                    .child(
                        div()
                            .text_xl()
                            .child(tr("Clonar repositorio", "Clone repository")),
                    )
                    .child(kicker("URL"))
                    .child(Input::new(&dialog.url).readonly(busy))
                    .child(kicker(tr("Carpeta de destino", "Parent folder")))
                    .child(Input::new(&dialog.folder).readonly(busy))
                    .when_some(dialog.form.destination(), |s, dest| {
                        s.child(
                            div()
                                .text_sm()
                                .text_color(rgb(self.palette().2))
                                .child(dest.display().to_string()),
                        )
                    })
                    .child(kicker(dialog.form.message.clone()))
                    .child(
                        row()
                            .justify_end()
                            .gap_2()
                            .child(
                                action_button("cancel")
                                    .ghost()
                                    .label(tr("Cancelar", "Cancel"))
                                    .on_click(cx.listener(|this, _, w, cx| {
                                        this.dismiss_to_workspace(w, cx)
                                    })),
                            )
                            .child(
                                action_button("clone")
                                    .primary()
                                    .label(tr("Clonar", "Clone"))
                                    .on_click(cx.listener(|this, _, _, cx| this.start_clone(cx))),
                            ),
                    ),
            )
    }

    pub(super) fn set_files_visible(
        &mut self,
        visible: bool,
        window: &mut Window,
        cx: &mut Context<Self>,
    ) {
        if let Some(i) = self.current {
            if self.terminal.is_some() {
                self.content(window, cx)
            }
            self.desk.tree_focus = visible;
            let mut project = self.workspace.tabs[i].borrow_mut();
            project.files.visible = visible;
            if project.files.visible {
                project.refresh_files()
            }
            self.focus.focus(window, cx);
            cx.notify()
        }
    }
    pub(super) fn file_action(project: &mut Project, key: &str) {
        let files = &mut project.files;
        match key {
            "escape" | "f2" => files.visible = false,
            "up" | "down" => {
                files.index = files
                    .index
                    .saturating_add_signed(if key == "up" { -1 } else { 1 })
                    .min(files.rows.len().saturating_sub(1))
            }
            "branch" | "project" if project.worktree().is_some() => {
                project.files.original = key == "project";
                project.refresh_files()
            }
            "r" => project.refresh_files(),
            _ => (),
        }
    }
    pub(super) fn files_toggle(&self, p: &Project, cx: &mut Context<Self>) -> Button {
        let expanded = self.desk.files_expanded(p);
        let label = if expanded {
            p.tr("Contraer archivos", "Collapse files")
        } else {
            p.tr("Expandir archivos", "Expand files")
        };
        action_button("files")
            .small()
            .ghost()
            .icon(hero(if expanded {
                "chevron-left"
            } else {
                "chevron-right"
            }))
            .accessibility_label(label)
            .tooltip(label)
            .on_click(cx.listener(move |this, _, w, cx| this.set_files_visible(!expanded, w, cx)))
    }
    pub(super) fn explorer(&self, i: usize, p: &Project, cx: &mut Context<Self>) -> Div {
        let tools = row()
            .gap_1()
            .px_1()
            .py_2()
            .child(self.files_toggle(p, cx))
            .child(
                kicker(p.tr("ARCHIVOS", "FILES"))
                    .flex_1()
                    .min_w_0()
                    .truncate(),
            );
        let managed = p.worktree().is_some();
        let original = !managed || p.files.original;
        let side = |label: &'static str, active: bool| {
            div()
                .text_xs()
                .when(!active, |v| v.text_color(rgb(MUTED)))
                .when(active, |v| v.font_weight(FontWeight::SEMIBOLD))
                .child(label)
        };
        let tools = tools
            .child(side(p.tr("Rama", "Branch"), !original))
            .child(
                gpui_kit::component::switch::Switch::new("files-root")
                    .small()
                    .checked(original)
                    .disabled(!managed)
                    .accessibility_label(p.tr("Mostrar proyecto", "Show project"))
                    .on_change(cx.listener(move |this, root: &bool, w, cx| {
                        let mut tab = this.workspace.tabs[i].borrow_mut();
                        if *root || tab.worktree().is_some() {
                            tab.files.original = *root;
                            this.desk.tree_focus = true;
                            tab.refresh_files();
                            this.focus.focus(w, cx);
                            cx.notify();
                        }
                    })),
            )
            .child(side(p.tr("Proyecto", "Project"), original));
        use gpui_kit::component::{
            list::ListItem,
            tree::{TreeItem, tree},
        };
        fn children(
            f: &crate::explorer::Explorer,
            root: &std::path::Path,
            n: &mut usize,
        ) -> Vec<TreeItem> {
            let mut items = vec![];
            while let Some((path, _)) = f.rows.get(*n) {
                if path.parent() != Some(root) {
                    break;
                }
                *n += 1;
                let folder = path.symlink_metadata().is_ok_and(|m| m.is_dir());
                let expanded = folder && f.expanded.contains(path);
                let mut item =
                    TreeItem::new(path.to_string_lossy().to_string(), name(path)).folder(folder);
                if expanded {
                    item = item.children(children(f, path, n)).expanded(true)
                }
                items.push(item)
            }
            items
        }
        let files = &p.files;
        let mut version = self.tree_version.borrow_mut();
        let refresh = version.0 != p.id || version.1 != files.revision;
        if refresh || self.tree.read(cx).selected_index() != Some(files.index) {
            self.tree.update(cx, |state, cx| {
                if refresh {
                    state.set_items(children(files, &files.root, &mut 0), cx);
                    *version = (p.id.clone(), files.revision)
                }
                if !files.rows.is_empty() {
                    state.set_selected_index(Some(files.index), cx);
                    state.scroll_to_item(files.index, ScrollStrategy::Nearest)
                }
            });
        }
        let owner = cx.weak_entity();
        let list = tree(&self.tree, move |ix, e, _, _, _| {
            let owner = owner.clone();
            let label = e.item().label.clone();
            let path = e.item().id.clone();
            let (icon, color) = if e.is_folder() {
                (
                    if e.is_expanded() {
                        "folder-open"
                    } else {
                        "folder"
                    },
                    0xeabb72,
                )
            } else {
                viewer::icon(&label)
            };
            let arrow = if e.is_folder() {
                if e.is_expanded() {
                    "chevron-down"
                } else {
                    "chevron-right"
                }
            } else {
                ""
            };
            ListItem::new(ix)
                .child(
                    row()
                        .w_full()
                        .pl(px(16. * e.depth() as f32))
                        .gap_2()
                        .child(
                            div()
                                .w(px(11.))
                                .text_color(rgb(MUTED))
                                .when(e.is_folder(), |d| d.child(hero(arrow).size(px(11.)))),
                        )
                        .child(
                            svg()
                                .path(format!("hero/{icon}.svg"))
                                .size(px(17.))
                                .text_color(rgb(color)),
                        )
                        .child(div().text_sm().truncate().child(label)),
                )
                .on_click(move |_, w, cx| {
                    let _ = owner.update(cx, |this, cx| {
                        if this.current == Some(i)
                            && this.workspace.tabs[i]
                                .borrow()
                                .files
                                .rows
                                .get(ix)
                                .is_some_and(|(p, _)| p.to_string_lossy() == path.as_ref())
                        {
                            this.open_entry(i, ix, false, w, cx)
                        }
                    });
                })
        });
        col()
            .flex_1()
            .min_h_0()
            .child(tools.id("file-tools").overflow_x_scroll())
            .child(div().flex_1().min_h_0().p_2().child(list.size_full()))
            .when(!files.error.is_empty(), |v| {
                v.child(kicker(files.error.clone()).px_3().py_2())
            })
            .when(!original, |v| v.child(self.branch_footer(i, p, cx)))
    }
    fn branch_footer(&self, i: usize, p: &Project, cx: &mut Context<Self>) -> Div {
        let d = self.desk.current();
        let branch = d
            .map(|d| d.branch.as_str())
            .filter(|s| !s.is_empty())
            .or_else(|| p.catalog.current()?.git.as_ref().map(|g| g.name.as_str()))
            .unwrap_or("Git");
        let status = d.map_or("…", |d| d.status.as_str());
        let busy = d.is_none_or(|d| d.update.is_some());
        let label = p.tr("Sincronizar", "Sync");
        let mut footer = row()
            .flex_shrink_0()
            .border_t_1()
            .border_color(rgb(EDGE))
            .p_1()
            .child(
                action_button("sync-spec")
                    .small()
                    .compact()
                    .ghost()
                    .flex_1()
                    .min_w_0()
                    .accessibility_label(format!("{label} {branch}"))
                    .tooltip(format!("{label} · {branch} · {status}"))
                    .disabled(busy)
                    .child(
                        row()
                            .w_full()
                            .min_w_0()
                            .gap_1()
                            .text_xs()
                            .child(hero("git-branch").small())
                            .child(div().min_w_0().flex_1().truncate().child(branch.to_owned()))
                            .child(div().max_w(px(66.)).truncate().child(status.to_owned())),
                    )
                    .on_click(cx.listener(move |this, _, _, cx| {
                        this.check_spec(i, true);
                        cx.notify()
                    })),
            );
        let diff = p.tr("Diferencias", "Differences");
        footer = footer.child(
            action_button("diff")
                .small()
                .compact()
                .ghost()
                .icon(hero("arrows-right-left"))
                .tooltip(diff)
                .accessibility_label(diff)
                .on_click(cx.listener(|this, _, w, cx| this.document_action("diff", w, cx))),
        );
        footer.when_some(
            p.catalog
                .current()
                .and_then(|e| self.validate_button(p, e, "validate-footer", true, cx)),
            |s, b| s.child(b),
        )
    }
    pub(super) fn open_entry(
        &mut self,
        i: usize,
        index: usize,
        external: bool,
        w: &mut Window,
        cx: &mut Context<Self>,
    ) {
        let mut p = self.workspace.tabs[i].borrow_mut();
        let f = &mut p.files;
        let Some((path, _)) = f.rows.get(index).cloned() else {
            return;
        };
        self.desk.tree_focus = true;
        self.focus.focus(w, cx);
        f.index = index;
        f.error.clear();
        if external || path.symlink_metadata().is_ok_and(|m| m.is_dir()) {
            if let Err(e) = f.activate(external) {
                f.error = e.to_string()
            }
        } else if path.canonicalize().ok().as_ref() != Some(&path)
            || !path.starts_with(&f.root)
            || !path.is_file()
        {
            f.error = self.workspace.tr("Ruta no válida", "Invalid path").into()
        } else if let Some(view) = viewer::View::open(&f.root, &path, w, cx) {
            w.set_window_title(&format!("{} — Trama", name(&path)));
            if !view.editor() {
                self.focus.focus(w, cx)
            }
            let editable = view.editor();
            let field = self.desk.text_file(&p, view);
            self.desk.tree_focus = false;
            if self.desk.compact {
                p.files.visible = false
            }
            if editable && let Some(field) = field {
                field.update(cx, |field, cx| field.focus(w, cx))
            }
        } else if let Err(err) = f.activate(true) {
            f.error = err.to_string()
        }
        cx.notify()
    }
}
