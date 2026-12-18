//! El cliente adjunto vive lo que el panel. El demonio nativo de Trama conserva la shell.
use crate::{
    mux::{self, AttachEvent},
    shell::Shell,
};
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
            self.parser.set_size(rows, cols);
        }
    }

    pub fn send(&mut self, text: &str, paste: bool) -> bool {
        self.parser.set_scrollback(0);
        self.cmds
            .try_send(PanelCmd::Input {
                data: text.as_bytes().to_vec(),
                paste,
            })
            .is_ok()
    }

    pub fn scroll(&mut self, amount: isize) {
        self.parser
            .set_scrollback(self.screen().scrollback().saturating_add_signed(amount));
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

pub fn line(screen: &vt100::Screen, row: u16) -> gpui_kit::StyledText {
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
        let style = HighlightStyle {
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
            text.push_str(&cell.contents())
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
