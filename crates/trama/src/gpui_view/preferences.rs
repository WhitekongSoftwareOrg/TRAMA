use super::*;
use crate::scenes::Scene;
use crate::settings::Settings;
use crate::settings::{ACCENTS, FONTS, PALETTES};
use gpui_kit::component::setting::{
    SettingField, SettingGroup, SettingItem, SettingPage, Settings as KitSettings, SettingsState,
};
use gpui_kit::component::{
    Disableable,
    menu::{DropdownMenu, PopupMenuItem},
};
use std::{sync::Arc, time::Instant};

pub(super) struct Landscape {
    scene: Scene,
    image: Arc<RenderImage>,
    start: Instant,
}
impl Landscape {
    pub fn from_scene(scene: Scene) -> Self {
        Self {
            image: scene.image(),
            scene,
            start: Instant::now(),
        }
    }
    pub fn replace(&mut self, scene: Scene, cx: &mut App) {
        let old = std::mem::replace(self, Self::from_scene(scene));
        cx.drop_image(old.image, None);
    }
    pub fn tick(&mut self, cx: &mut App) -> bool {
        if self.start.elapsed() < Duration::from_secs(10) {
            return false;
        }
        self.start = Instant::now();
        if self.scene.next_landscape().is_err() {
            return false;
        }
        cx.drop_image(std::mem::replace(&mut self.image, self.scene.image()), None);
        true
    }
    pub fn banner(&self) -> Div {
        div()
            .relative()
            .h(px(124.))
            .w_full()
            .flex_shrink_0()
            .rounded_lg()
            .overflow_hidden()
            .child(
                img(self.image.clone())
                    .size_full()
                    .object_fit(ObjectFit::Cover),
            )
            .child(
                div()
                    .absolute()
                    .bottom_1()
                    .right_1()
                    .rounded_md()
                    .bg(rgba(0x000000cc))
                    .px_2()
                    .text_xs()
                    .text_color(rgb(0xffffff))
                    .child(self.scene.credit()),
            )
    }
}
pub(super) struct Preferences {
    pub values: Settings,
    state: Entity<SettingsState>,
    pub row: usize,
    pub typing: bool,
}
fn color(s: &str) -> u32 {
    u32::from_str_radix(&s[1..], 16).unwrap_or_default()
}
impl Desktop {
    pub(super) fn selection(&self) -> Rgba {
        rgb(PANEL).blend(rgb(self.palette().2).opacity(0.24))
    }
    pub(super) fn apply_accent(&self, cx: &mut App) {
        let color = rgb(self.palette().2);
        let primary: Hsla = color.into();
        if Theme::global(cx).colors.primary == primary {
            return;
        }
        let selection = self.selection();
        Theme::update(cx, |theme| {
            let c = &mut theme.colors;
            c.primary = primary;
            c.button_primary = primary;
            c.button_primary_hover = color.blend(rgb(0xffffff).opacity(0.12)).into();
            c.button_primary_active = color.blend(rgb(0).opacity(0.12)).into();
            c.button_primary_foreground = rgb(
                if color.r * 0.299 + color.g * 0.587 + color.b * 0.114 > 0.56 {
                    0x09111a
                } else {
                    0xffffff
                },
            )
            .into();
            c.primary_foreground = c.button_primary_foreground;
            c.ring = primary;
            c.selection = color.opacity(0.32).into();
            c.list_active = selection.into();
            c.list_active_border = primary;
            c.accent = selection.into();
            c.tab_active = selection.into();
            c.tab_active_foreground = primary;
            c.tab_bar = rgb(PANEL).into();
        });
    }
    pub(super) fn palette(&self) -> (u32, u32, u32) {
        let s = self
            .prefs
            .as_ref()
            .map(|p| &p.values)
            .unwrap_or(&self.saved);

        let (bg, fg, accent) = s.colors();
        (color(bg), color(fg), color(accent))
    }
    pub(super) fn preferences(&mut self, w: &mut Window, cx: &mut Context<Self>) {
        self.notice.clear();
        self.prefs = Some(Preferences {
            values: self.saved.clone(),
            state: cx.new(|cx| SettingsState::new(w, cx)),
            row: 0,
            typing: false,
        });
        self.focus.focus(w, cx);
        self.pref_key("", false, w, cx)
    }
    pub(super) fn pref_key(&mut self, k: &str, ctrl: bool, w: &mut Window, cx: &mut Context<Self>) {
        let Some(p) = self.prefs.as_mut() else { return };
        let page = p.state.read(cx).selected_index().page_ix;
        if !k.is_empty()
            && page
                != match p.row {
                    0..=2 => 0,
                    3..=5 => 1,
                    _ => 2,
                }
        {
            p.row = [0, 3, 6][page];
            p.typing = false;
        }
        match k {
            "escape" | "f10" | "s" if k != "s" || ctrl => {
                if k == "s" {
                    if let Err(e) = p.values.save(&mut self.workspace) {
                        self.notice = e.to_string();
                        cx.notify();
                        return;
                    }
                    self.saved = p.values.clone();
                    self.home.refresh_projects(&self.workspace);
                    self.input.update(cx, |f, cx| {
                        f.set_placeholder(
                            self.workspace.tr(
                                "Buscar una carpeta o pegar una ruta",
                                "Find a folder or paste a path",
                            ),
                            w,
                            cx,
                        )
                    });
                    self.home.input.update(cx, |f, cx| {
                        f.set_placeholder(
                            self.workspace
                                .tr("Buscar conversaciones", "Search conversations"),
                            w,
                            cx,
                        )
                    });
                }
                self.prefs = None;
                self.notice.clear();
                if let Some(i) = self.current {
                    w.set_window_title(&format!(
                        "{} — Trama",
                        name(&self.workspace.tabs[i].borrow().path)
                    ));
                    self.focus.focus(w, cx);
                } else {
                    w.set_window_title("Trama");
                    self.input.update(cx, |field, cx| field.focus(w, cx));
                }
                cx.notify();
                return;
            }
            "down" | "tab" | "up" => {
                p.row = (p.row + if k == "up" { 10 } else { 1 }) % 11;
                p.typing = false
            }
            "left" | "right" | "space" | "enter" => {
                p.values.cycle(p.row, if k == "left" { -1 } else { 1 });
                p.typing = false
            }
            "v" if ctrl && p.row == 1 => {
                if let Some(value) = cx.read_from_clipboard().and_then(|item| item.text()) {
                    p.values.accent = value.trim().to_owned();
                    p.typing = false
                }
            }
            "backspace" if p.row == 1 => {
                p.values.accent.pop();
                p.typing = true
            }
            "#" if p.row == 1 => {
                p.values.accent = "#".into();
                p.typing = true
            }
            _ if p.row == 1 && k.len() == 1 && k.as_bytes()[0].is_ascii_hexdigit() => {
                if !p.typing {
                    p.values.accent = "#".into();
                    p.typing = true
                }
                if p.values.accent.len() < 7 {
                    p.values.accent.push_str(k)
                }
            }
            _ => (),
        }
        if !k.is_empty() {
            p.state
                .update(cx, |state, cx| state.reveal_item(("pref", p.row), cx));
        }
        w.set_window_title(if p.values.english {
            "Settings"
        } else {
            "Ajustes"
        });
        cx.notify()
    }
    pub(super) fn pref_view(&self, p: &Preferences, cx: &mut Context<Self>) -> Div {
        let s = &p.values;
        let en = s.english;
        let tr = |es: &'static str, english: &'static str| if en { english } else { es };
        let labels = s.labels();
        let values = s.values();
        let field = |i: usize| {
            let view = cx.weak_entity();
            let current = SharedString::from(values[i].clone());
            let choices: Vec<String> = match i {
                0 => PALETTES.keys().cloned().collect(),
                2 => vec!["Español".into(), "English".into()],
                3 | 10 => {
                    let mut alt = s.clone();
                    alt.cycle(i, 1);
                    vec![values[i].clone(), alt.values()[i].clone()]
                }
                4 => FONTS
                    .iter()
                    .map(|f| {
                        if f.is_empty() {
                            "Terminal".to_owned()
                        } else {
                            f.clone()
                        }
                    })
                    .collect(),
                5 => std::iter::once("auto".to_owned())
                    .chain((6..=48).map(|n| format!("{n} pt")))
                    .collect(),
                _ => unreachable!("agent fields use their own menu"),
            };
            let disabled = choices.is_empty();
            let options = choices
                .into_iter()
                .map(|label| (label.clone().into(), label.into()))
                .collect();
            let dropdown = SettingField::scrollable_dropdown(
                options,
                move |_| current.clone(),
                move |v, cx| {
                    let _ = view.update(cx, |this, cx| {
                        let Some(p) = &mut this.prefs else { return };
                        p.row = i;
                        p.typing = false;
                        let s = &mut p.values;
                        match i {
                            0 => s.theme = v.to_string(),
                            2 => s.english = v == "English",
                            3 | 10 => {
                                if s.values()[i] != v.as_ref() {
                                    s.cycle(i, 1)
                                }
                            }
                            4 => {
                                s.font = if v == "Terminal" {
                                    String::new()
                                } else {
                                    v.to_string()
                                }
                            }
                            5 => s.size = v.trim_end_matches(" pt").parse().unwrap_or_default(),
                            _ => unreachable!("agent fields use their own menu"),
                        }
                        cx.notify()
                    });
                },
            );
            SettingItem::new(labels[i], dropdown)
                .disabled(disabled)
                .id(("pref", i))
        };
        let view = cx.weak_entity();
        let hex = s.accent.clone();
        let colors = SettingField::render(move |_, _, _| {
            let mut swatches = row().gap_1();
            for (i, c) in ACCENTS.into_iter().enumerate() {
                let view = view.clone();
                swatches = swatches.child(
                    div()
                        .id(("accent", i))
                        .size(px(19.))
                        .rounded_full()
                        .bg(rgb(color(c)))
                        .cursor_pointer()
                        .when(hex.eq_ignore_ascii_case(c), |d| {
                            d.border_2().border_color(rgb(0xffffff))
                        })
                        .on_click(move |_, w, cx| {
                            let _ = view.update(cx, |this, cx| {
                                if let Some(p) = &mut this.prefs {
                                    p.values.accent = c.into();
                                    p.row = 1;
                                    p.typing = false;
                                    this.focus.focus(w, cx);
                                    cx.notify()
                                }
                            });
                        }),
                );
            }
            let view = view.clone();
            swatches.child(action_button("hex").small().label(hex.clone()).on_click(
                move |_, w, cx| {
                    let _ = view.update(cx, |this, cx| {
                        if let Some(p) = &mut this.prefs {
                            p.row = 1;
                            p.typing = false;
                            this.focus.focus(w, cx);
                            this.pref_key("", false, w, cx);
                            cx.notify()
                        }
                    });
                },
            ))
        });
        let family = s.family().unwrap_or("DejaVu Sans Mono").to_owned();
        let size = if s.size == 0 {
            14.
        } else {
            f32::from(s.size) * 4. / 3.
        };
        let (bg, fg, _) = self.palette();
        let appearance = SettingGroup::new()
            .item(field(0))
            .item(SettingItem::new(labels[1], colors).id(("pref", 1usize)))
            .item(field(2));
        let preview = SettingItem::render(move |_, _, _| {
            div()
                .rounded_md()
                .p_3()
                .w_full()
                .truncate()
                .font_family(family.clone())
                .text_size(px(size))
                .text_color(rgb(fg))
                .bg(rgb(bg))
                .child("Trama  Aa  0123  ñ")
        });
        let terminal = SettingGroup::new().items((3..=5).map(field)).item(preview);
        let warning = tr(
            "Los permisos totales permiten a nuevos agentes interactivos de todos los proyectos ejecutar comandos y modificar archivos fuera del proyecto sin confirmación.",
            "Full permissions allow new interactive agents across all projects to run commands and modify files outside the project without confirmation.",
        );
        let agent_field = |i: usize| {
            let view = cx.weak_entity();
            let available = s.agents.available.clone();
            let selected = s.agents.selected[i - 6];
            let label = values[i].clone();
            let field = SettingField::render(move |_, _, _| {
                let view = view.clone();
                let available = available.clone();
                action_button(("agent-picker", i))
                    .outline()
                    .disabled(available.is_empty())
                    .accessibility_label(label.clone())
                    .child(
                        row()
                            .gap_2()
                            .children(icons::agent(selected))
                            .child(label.clone())
                            .child(hero("chevron-down").small()),
                    )
                    .dropdown_menu_with_anchor(Anchor::TopRight, move |mut menu, _, _| {
                        for &tool in &available {
                            let name = crate::clients::name(tool);
                            let view = view.clone();
                            menu = menu.item(
                                PopupMenuItem::element(move |_, _| {
                                    row().gap_2().children(icons::agent(tool)).child(name)
                                })
                                .accessibility_label(name)
                                .checked(tool == selected)
                                .on_click(move |_, _, cx| {
                                    let _ = view.update(cx, |this, cx| {
                                        let Some(p) = &mut this.prefs else { return };
                                        p.row = i;
                                        p.typing = false;
                                        p.values.agents.selected[i - 6] = tool;
                                        cx.notify();
                                    });
                                }),
                            );
                        }
                        menu
                    })
            });
            SettingItem::new(labels[i], field)
                .id(("pref", i))
                .disabled(s.agents.available.is_empty())
        };
        let agents = SettingGroup::new()
            .items((6..10).map(agent_field))
            .item(field(10).description(warning));
        let settings = KitSettings::new("preferences")
            .state(&p.state)
            .searchable(false)
            .sidebar_width(px(170.))
            .page(SettingPage::new(tr("Apariencia", "Appearance")).group(appearance))
            .page(SettingPage::new("Terminal").group(terminal))
            .page(SettingPage::new(tr("Agentes", "Agents")).group(agents));
        let footer = row()
            .p_3()
            .gap_2()
            .border_t_1()
            .border_color(rgb(EDGE))
            .child(div().flex_1().text_xs().text_color(rgb(MUTED)).child(
                if self.notice.is_empty() {
                    tr("Acento #RRGGBB", "Accent #RRGGBB").to_owned()
                } else {
                    self.notice.clone()
                },
            ))
            .when(self.current.is_some(), |s| {
                s.child(
                    action_button("git")
                        .icon(hero("share"))
                        .label("Git")
                        .on_click(cx.listener(|this, _, w, cx| this.document_action("git", w, cx))),
                )
            })
            .child(
                action_button("cancel")
                    .label(if en { "Cancel" } else { "Cancelar" })
                    .on_click(cx.listener(|this, _, w, cx| this.pref_key("escape", false, w, cx))),
            )
            .child(
                action_button("save")
                    .primary()
                    .label(if en { "Save" } else { "Guardar" })
                    .on_click(cx.listener(|this, _, w, cx| this.pref_key("s", true, w, cx))),
            );
        col()
            .size_full()
            .bg(rgb(PANEL))
            .child(
                row()
                    .px_4()
                    .py_3()
                    .font_weight(FontWeight::BOLD)
                    .child(tr("Ajustes", "Settings")),
            )
            .child(div().flex_1().min_h_0().child(settings))
            .child(footer)
    }
}
