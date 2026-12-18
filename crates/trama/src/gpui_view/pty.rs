//! El cliente de tmux vive lo que el panel. El servidor conserva la shell.
use crate::shell::{Shell, allowed};
use portable_pty::{Child, CommandBuilder, MasterPty, PtySize, native_pty_system};
use std::{
    io::{Read, Write},
    sync::mpsc::{self, Receiver, SyncSender, TryRecvError},
    thread,
};
use trama_storage::Result;

pub struct Panel {
    pub name: String,
    client: Box<dyn Child + Send + Sync>,
    master: Box<dyn MasterPty + Send>,
    keys: SyncSender<Vec<u8>>,
    output: Receiver<Vec<u8>>,
    parser: vt100::Parser,
}

impl Panel {
    pub fn attach(shell: &Shell) -> Result<Self> {
        let pair = native_pty_system().openpty(PtySize {
            rows: 12,
            cols: 90,
            pixel_width: 0,
            pixel_height: 0,
        })?;
        let mut cmd = CommandBuilder::new("tmux");
        cmd.env_clear();
        for (k, v) in std::env::vars_os().filter(|(k, _)| allowed(&k.to_string_lossy())) {
            cmd.env(k, v)
        }
        cmd.env("TERM", "xterm-256color");
        cmd.args([
            "-L",
            &shell.server,
            "-f",
            "/dev/null",
            "attach-session",
            "-t",
            &format!("={}", shell.name),
        ]);
        let mut reader = pair.master.try_clone_reader()?;
        let mut writer = pair.master.take_writer()?;
        let (tx, output) = mpsc::sync_channel(64);
        let (keys, rx) = mpsc::sync_channel::<Vec<u8>>(256);
        let client = pair.slave.spawn_command(cmd)?;
        let panel = Self {
            name: shell.name.clone(),
            client,
            master: pair.master,
            keys,
            output,
            parser: vt100::Parser::new(12, 90, 2000),
        };
        thread::Builder::new()
            .name("trama-pty-out".into())
            .spawn(move || {
                let mut buf = [0; 8192];
                loop {
                    match reader.read(&mut buf) {
                        Ok(0) => break,
                        Ok(n) => {
                            if tx.send(buf[..n].to_vec()).is_err() {
                                break;
                            }
                        }
                        Err(e) if e.kind() == std::io::ErrorKind::Interrupted => continue,
                        Err(_) => break,
                    }
                }
            })?;
        thread::Builder::new()
            .name("trama-pty-in".into())
            .spawn(move || {
                for data in rx {
                    if writer.write_all(&data).is_err() {
                        break;
                    }
                }
            })?;
        Ok(panel)
    }
    pub fn poll(&mut self) -> Option<bool> {
        let mut changed = false;
        for _ in 0..64 {
            match self.output.try_recv() {
                Ok(bytes) => {
                    self.parser.process(&bytes);
                    changed = true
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
            && self
                .master
                .resize(PtySize {
                    rows,
                    cols,
                    pixel_width: 0,
                    pixel_height: 0,
                })
                .is_ok()
        {
            self.parser.set_size(rows, cols);
        }
    }
    pub fn send(&mut self, text: &str, paste: bool) -> bool {
        let data = if paste && self.screen().bracketed_paste() {
            format!("\x1b[200~{}\x1b[201~", text.replace('\x1b', ""))
        } else {
            text.to_owned()
        };
        self.parser.set_scrollback(0);
        self.keys.try_send(data.into_bytes()).is_ok()
    }
    pub fn scroll(&mut self, amount: isize) {
        self.parser
            .set_scrollback(self.screen().scrollback().saturating_add_signed(amount));
    }
}
impl Drop for Panel {
    fn drop(&mut self) {
        if matches!(self.client.try_wait(), Ok(None)) {
            let _ = self.client.kill();
            let _ = self.client.wait();
        }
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
