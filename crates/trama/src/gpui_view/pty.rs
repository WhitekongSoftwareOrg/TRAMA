//! El cliente adjunto vive lo que el panel. El demonio nativo de Trama conserva la shell.
mod interaction;
use super::{Desktop, col};
use crate::{
    mux::{self, AttachEvent},
    shell::Shell,
};
use gpui_kit::{prelude::*, *};
use interaction::Pointer;
use std::{
    sync::mpsc::{self, Receiver, SyncSender, TryRecvError},
    thread,
};
use trama_storage::Result;

enum PanelCmd {
    Input { data: Vec<u8>, paste: bool },
    Resize { rows: u16, cols: u16 },
    Close,
}

pub struct Panel {
    pub name: String,
    cmds: SyncSender<PanelCmd>,
    output: Receiver<Vec<u8>>,
    parser: vt100::Parser,
    pointer: Pointer,
}

impl Panel {
    pub fn attach(shell: &Shell) -> Result<Self> {
        let attached = mux::attach(&shell.server, &shell.name, 0, 0)?;
        let rows = attached.rows;
        let cols = attached.cols;
        let (mut reader, mut writer) = attached.split();
        let (tx, output) = mpsc::sync_channel(64);
        let (cmds, rx) = mpsc::sync_channel::<PanelCmd>(256);
        let panel = Self {
            name: shell.name.clone(),
            cmds,
            output,
            pointer: Pointer::default(),
            parser: vt100::Parser::new(rows, cols, 2000),
        };
        thread::Builder::new()
            .name("trama-pty-out".into())
            .spawn(move || {
                while let Ok(Some(event)) = reader.next_event() {
                    match event {
                        AttachEvent::Data(bytes) => {
                            if !bytes.is_empty() && tx.send(bytes).is_err() {
                                break;
                            }
                        }
                        AttachEvent::Exit(_) => {
                            // Si la sesión se mantiene por fallo, el servidor deja abierto el stream;
                            // si termina con éxito, el servidor cerrará el stream a continuación.
                        }
                    }
                }
            })?;
        thread::Builder::new()
            .name("trama-pty-in".into())
            .spawn(move || {
                for cmd in rx {
                    let res = match cmd {
                        PanelCmd::Input { data, paste } => writer.input(&data, paste),
                        PanelCmd::Resize { rows, cols } => writer.resize(rows, cols),
                        PanelCmd::Close => {
                            writer.close();
                            break;
                        }
                    };
                    if res.is_err() {
                        break;
                    }
                }
                writer.close();
            })?;
        Ok(panel)
    }

    pub fn poll(&mut self) -> Option<bool> {
        let mut changed = false;
        for _ in 0..64 {
            match self.output.try_recv() {
                Ok(bytes) => {
                    self.parser.process(&bytes);
                    changed = true;
                }
                Err(TryRecvError::Empty) => break,
                Err(TryRecvError::Disconnected) => return None,
            }
        }
        Some(changed)
    }

    pub fn screen(&self) -> &vt100::Screen {
        self.parser.screen()
    }

    pub fn resize(&mut self, rows: u16, cols: u16) {
        if self.screen().size() != (rows, cols)
            && self.cmds.try_send(PanelCmd::Resize { rows, cols }).is_ok()
        {
            self.pointer.clear();
            self.parser.screen_mut().set_size(rows, cols);
        }
    }

    pub fn send(&mut self, text: &str, paste: bool) -> bool {
        self.send_bytes(text.as_bytes().to_vec(), paste)
    }

    fn send_bytes(&mut self, data: Vec<u8>, paste: bool) -> bool {
        self.pointer.clear();
        self.parser.screen_mut().set_scrollback(0);
        self.cmds.try_send(PanelCmd::Input { data, paste }).is_ok()
    }

    pub fn scroll(&mut self, amount: isize) {
        self.pointer.clear();
        let offset = self.screen().scrollback().saturating_add_signed(amount);
        self.parser.screen_mut().set_scrollback(offset);
    }
}

impl Drop for Panel {
    fn drop(&mut self) {
        let _ = self.cmds.try_send(PanelCmd::Close);
    }
}

fn palette(color: vt100::Color, fallback: u32) -> gpui_kit::Hsla {
    use vt100::Color::*;
    let hex = match color {
        Default => fallback,
        Rgb(r, g, b) => u32::from_be_bytes([0, r, g, b]),
        Idx(n @ 0..=15) => [
            0x1b2028, 0xe06c75, 0x98c379, 0xe5c07b, 0x61afef, 0xc678dd, 0x56b6c2, 0xd7dce4,
            0x667382, 0xff8590, 0xb6df98, 0xffd68c, 0x85cbff, 0xdca0f2, 0x7adddf, 0xffffff,
        ][n as usize],
        Idx(n @ 16..=231) => {
            let v = n - 16;
            let scale = |x: u8| [0, 95, 135, 175, 215, 255][x as usize];
            u32::from_be_bytes([0, scale(v / 36), scale(v / 6 % 6), scale(v % 6)])
        }
        Idx(n) => u32::from(n - 232) * 0x0a0a0a + 0x080808,
    };
    gpui_kit::rgb(hex).into()
}

fn line(
    screen: &vt100::Screen,
    row: u16,
    pointer: &Pointer,
    links: &[interaction::Link],
) -> gpui_kit::StyledText {
    use gpui_kit::{FontWeight, HighlightStyle, StyledText};
    let mut text = String::new();
    let mut runs = Vec::new();
    let mut active = HighlightStyle::default();
    let mut start = 0;
    for x in 0..screen.size().1 {
        let Some(cell) = screen.cell(row, x) else {
            continue;
        };
        if cell.is_wide_continuation() {
            continue;
        }
        let mut fg = palette(cell.fgcolor(), 0xe4e9ef);
        let mut bg = palette(cell.bgcolor(), 0x0b0f13);
        if cell.inverse() {
            std::mem::swap(&mut fg, &mut bg)
        }
        let linked = links.iter().any(|link| link.cells.contains(&(row, x)));
        if linked {
            fg = gpui_kit::rgb(0x74c7ff).into();
        }
        if pointer.contains((row, x)) {
            fg = gpui_kit::rgb(0xffffff).into();
            bg = gpui_kit::rgb(0x315e89).into();
        }
        let style = HighlightStyle {
            underline: linked.then(|| gpui_kit::UnderlineStyle {
                thickness: gpui_kit::px(1.),
                ..Default::default()
            }),
            color: Some(fg),
            background_color: Some(bg),
            font_weight: cell.bold().then_some(FontWeight::BOLD),
            ..Default::default()
        };
        if style != active {
            if start < text.len() {
                runs.push((start..text.len(), active))
            }
            start = text.len();
            active = style;
        }
        if cell.has_contents() {
            text.push_str(cell.contents())
        } else {
            text.push(' ')
        }
    }
    if start < text.len() {
        runs.push((start..text.len(), active))
    }
    StyledText::new(text).with_highlights(runs)
}

pub(super) fn grid_size(
    width: f32,
    height: f32,
    advance: f32,
    line_height: f32,
) -> Option<(u16, u16)> {
    let rows = (height / line_height) as u16;
    let cols = (width / advance) as u16;
    (rows > 0 && cols > 0).then_some((rows.min(60), cols.min(350)))
}

#[cfg(test)]
mod grid_tests {
    use super::grid_size;

    #[test]
    fn only_complete_cells_fit_above_the_status_bar() {
        assert_eq!(grid_size(801., 540., 8., 18.), Some((30, 100)));
        assert_eq!(grid_size(799., 539., 8., 18.), Some((29, 99)));
        // La barra de sesiones ocupa 39 píxeles.
        assert_eq!(grid_size(801., 540. - 39., 8., 18.), Some((27, 100)));
        assert_eq!(grid_size(801., 501., 9.5, 22.), Some((22, 84)));
    }

    #[test]
    fn tiny_panels_do_not_force_three_rows_or_send_zero_sizes() {
        assert_eq!(grid_size(200., 35., 8., 18.), Some((1, 25)));
        assert_eq!(grid_size(200., 17., 8., 18.), None);
        assert_eq!(grid_size(0., 180., 8., 18.), None);
    }
}

impl Desktop {
    pub(super) fn paste_terminal(&mut self, cx: &mut Context<Self>) {
        let Some(panel) = &mut self.terminal else {
            return;
        };
        let Some(item) = cx.read_from_clipboard() else {
            return;
        };
        match self.clipboard.desktop(item) {
            Ok(text) if !text.is_empty() && !panel.send(&text, true) => {
                self.notice = "terminal · busy".into();
            }
            Err(err) => self.notice = format!("Ctrl+V · {err}"),
            _ => {}
        }
    }

    pub(super) fn copy_terminal(&self, whole_view: bool, cx: &mut Context<Self>) -> bool {
        let Some(panel) = &self.terminal else {
            return false;
        };
        let Some(text) = panel
            .selected_text()
            .or_else(|| whole_view.then(|| panel.screen().contents()))
        else {
            return false;
        };
        if !text.is_empty() {
            cx.write_to_clipboard(ClipboardItem::new_string(text));
        }
        true
    }

    pub(super) fn terminal_grid(
        &self,
        panel: &Panel,
        family: String,
        font_size: f32,
        advance: f32,
        line_height: f32,
        accent: u32,
        cx: &mut Context<Self>,
    ) -> Div {
        use std::{cell::Cell, rc::Rc};
        let screen = panel.screen();
        let (rows, cols) = screen.size();
        let (y, x) = screen.cursor_position();
        let links = interaction::links(screen);
        let mut grid = col().relative().size_full().overflow_hidden();
        for index in 0..rows {
            grid = grid.child(
                div()
                    .h(px(line_height))
                    .flex_shrink_0()
                    .font_family(family.clone())
                    .text_size(px(font_size))
                    .line_height(px(line_height))
                    .whitespace_nowrap()
                    .child(line(screen, index, &panel.pointer, &links)),
            );
        }
        if !screen.hide_cursor() && screen.scrollback() == 0 {
            grid = grid.child(
                div()
                    .absolute()
                    .left(px(advance * f32::from(x)))
                    .top(px(line_height * f32::from(y)))
                    .w(px(2.))
                    .h(px(line_height - 1.))
                    .bg(rgb(accent)),
            )
        }
        let origin = Rc::new(Cell::new(Point::<Pixels>::default()));
        let at = {
            let origin = origin.clone();
            move |pos: Point<Pixels>| {
                interaction::hit(pos - origin.get(), advance, line_height, (rows, cols))
            }
        };
        let down = at.clone();
        let drag = at.clone();
        let up = at.clone();
        let view = cx.weak_entity();
        let name = panel.name.clone();
        div()
            .flex_1()
            .min_h_0()
            .cursor_text()
            .child(grid)
            .on_mouse_down(
                MouseButton::Left,
                cx.listener(move |this, e: &MouseDownEvent, w, cx| {
                    this.focus.focus(w, cx);
                    this.desk.tree_focus = false;
                    if let Some(panel) = &mut this.terminal {
                        panel.pointer.down(down(e.position));
                    }
                    w.prevent_default();
                    cx.stop_propagation();
                    cx.notify();
                }),
            )
            .on_mouse_move(cx.listener(move |this, e: &MouseMoveEvent, _, cx| {
                if e.dragging()
                    && let Some(panel) = &mut this.terminal
                    && panel.pointer.drag(drag(e.position))
                {
                    cx.notify();
                }
            }))
            .on_mouse_up(
                MouseButton::Left,
                cx.listener(move |this, e: &MouseUpEvent, _, cx| {
                    let cell = up(e.position);
                    if let Some(panel) = &mut this.terminal
                        && panel.pointer.up(cell)
                        && let Some(link) = links.iter().find(|l| l.cells.contains(&cell))
                    {
                        cx.open_url(&link.url);
                    }
                    cx.notify();
                }),
            )
            .on_mouse_up_out(
                MouseButton::Left,
                cx.listener(|this, _, _, _| {
                    if let Some(panel) = &mut this.terminal {
                        panel.pointer.cancel_drag();
                    }
                }),
            )
            .on_scroll(cx.listener(move |this, e: &ScrollEvent, _, cx| {
                if let Some(panel) = &mut this.terminal {
                    let delta = f32::from(e.delta.pixel_delta(px(line_height)).y) / line_height;
                    panel.wheel(delta, at(e.position), e.modifiers.shift);
                    cx.stop_propagation();
                    cx.notify();
                }
            }))
            .on_children_prepainted(move |bounds, _, cx| {
                let Some(area) = bounds.first() else { return };
                origin.set(area.origin);
                let Some((new_rows, new_cols)) = grid_size(
                    area.size.width.into(),
                    area.size.height.into(),
                    advance,
                    line_height,
                ) else {
                    return;
                };
                if (new_rows, new_cols) != (rows, cols) {
                    let view = view.clone();
                    let name = name.clone();
                    cx.defer(move |cx| {
                        let _ = view.update(cx, |this, cx| {
                            if let Some(panel) = &mut this.terminal
                                && panel.name == name
                            {
                                panel.resize(new_rows, new_cols);
                                cx.notify();
                            }
                        });
                    });
                }
            })
    }
}
