use super::Panel;
use gpui_kit::{Pixels, Point};
use std::ops::RangeInclusive;
use vt100::{MouseProtocolEncoding, MouseProtocolMode, Screen};

pub(super) type Cell = (u16, u16);

#[derive(Default)]
pub(super) struct Pointer {
    anchor: Option<Cell>,
    selection: Option<RangeInclusive<Cell>>,
    remainder: f32,
}

impl Pointer {
    pub fn clear(&mut self) {
        self.anchor = None;
        self.selection = None;
    }

    pub fn down(&mut self, cell: Cell) {
        self.anchor = Some(cell);
        self.selection = None;
    }

    pub fn drag(&mut self, cell: Cell) -> bool {
        let Some(start) = self.anchor else {
            return false;
        };
        let next = (start != cell).then(|| start.min(cell)..=start.max(cell));
        if self.selection == next {
            return false;
        }
        self.selection = next;
        true
    }

    pub fn up(&mut self, cell: Cell) -> bool {
        self.drag(cell);
        self.anchor.take() == Some(cell)
    }

    pub fn cancel_drag(&mut self) {
        self.anchor = None;
    }

    pub fn contains(&self, cell: Cell) -> bool {
        self.selection.as_ref().is_some_and(|s| s.contains(&cell))
    }

    pub fn text(&self, screen: &Screen) -> Option<String> {
        let range = self.selection.as_ref()?;
        let &(row, mut col) = range.start();
        let &(end, last) = range.end();
        if screen
            .cell(row, col)
            .is_some_and(|c| c.is_wide_continuation())
        {
            col = col.saturating_sub(1);
        }
        Some(screen.contents_between(row, col, end, last + 1))
    }
}

pub(super) fn hit(pos: Point<Pixels>, advance: f32, height: f32, size: Cell) -> Cell {
    let index = |px: Pixels, step: f32, limit: u16| {
        ((f32::from(px) / step) as u16).min(limit.saturating_sub(1))
    };
    (index(pos.y, height, size.0), index(pos.x, advance, size.1))
}

pub(super) struct Link {
    pub cells: RangeInclusive<Cell>,
    pub url: String,
}

// Relacionar bytes UTF-8 y columnas reales, incluyendo los saltos automáticos de línea.
pub(super) fn links(screen: &Screen) -> Vec<Link> {
    let mut result = vec![];
    let (rows, cols) = screen.size();
    let mut text = String::new();
    let mut positions = Vec::new();
    for row in 0..rows {
        for col in 0..cols {
            let Some(cell) = screen.cell(row, col) else {
                continue;
            };
            if cell.is_wide_continuation() {
                continue;
            }
            let s = if cell.has_contents() {
                cell.contents()
            } else {
                " "
            };
            text.push_str(s);
            positions.resize(text.len(), (row, col));
        }
        if screen.row_wrapped(row) && row + 1 < rows {
            continue;
        }
        let mut offset = 0;
        while let Some(i) = text[offset..].find("http") {
            let start = offset + i;
            let rest = &text[start..];
            offset = start + 4;
            if !rest.starts_with("https://") && !rest.starts_with("http://") {
                continue;
            }
            let token = rest
                .split(|c: char| c.is_whitespace() || "<>\"'`".contains(c))
                .next()
                .unwrap_or_default();
            offset = start + token.len();
            let mut raw = token.trim_end_matches(['.', ',', ';', ':', '!', '?']);
            for (open, close) in [('(', ')'), ('[', ']'), ('{', '}')] {
                if raw.ends_with(close) && raw.matches(close).count() > raw.matches(open).count() {
                    raw = &raw[..raw.len() - 1];
                }
            }
            if let Ok(url) = url::Url::parse(raw)
                && url.has_host()
            {
                result.push(Link {
                    cells: positions[start]..=positions[start + raw.len() - 1],
                    url: url.into(),
                });
            }
        }
        text.clear();
        positions.clear();
    }
    result
}

fn wheel_bytes(screen: &Screen, (row, col): Cell, lines: isize) -> Vec<u8> {
    let up = lines > 0;
    let button = if up { 64 } else { 65 };
    let count = lines.unsigned_abs().min(30);
    if screen.mouse_protocol_mode() == MouseProtocolMode::None {
        return if up {
            b"\x1b[5~".to_vec()
        } else {
            b"\x1b[6~".to_vec()
        };
    }
    let bytes = match screen.mouse_protocol_encoding() {
        MouseProtocolEncoding::Sgr => {
            format!("\x1b[<{button};{};{}M", col + 1, row + 1).into_bytes()
        }
        MouseProtocolEncoding::Utf8 => format!(
            "\x1b[M{}{}{}",
            char::from(button + 32),
            char::from_u32(u32::from(col) + 33).unwrap(),
            char::from_u32(u32::from(row) + 33).unwrap()
        )
        .into_bytes(),
        MouseProtocolEncoding::Default => vec![
            27,
            b'[',
            b'M',
            button + 32,
            col.min(222) as u8 + 33,
            row.min(222) as u8 + 33,
        ],
    };
    bytes.repeat(count)
}

impl Panel {
    pub fn has_selection(&self) -> bool {
        self.pointer.selection.is_some()
    }

    pub fn selected_text(&self) -> Option<String> {
        self.pointer.text(self.screen())
    }

    pub(super) fn wheel(&mut self, delta: f32, cell: Cell, shift: bool) {
        self.pointer.remainder += delta;
        let lines = self.pointer.remainder.trunc() as isize;
        if lines == 0 {
            return;
        }
        self.pointer.remainder -= lines as f32;
        let screen = self.screen();
        if screen.alternate_screen()
            || (!shift
                && screen.scrollback() == 0
                && screen.mouse_protocol_mode() != MouseProtocolMode::None)
        {
            self.send_bytes(wheel_bytes(screen, cell, lines), false);
        } else {
            self.scroll(lines);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn drag_in_both_directions_preserves_unicode_and_real_line_breaks() {
        let mut p = vt100::Parser::new(4, 8, 30);
        p.process("á世界abcd\r\nfin".as_bytes());
        let mut mouse = Pointer::default();
        for (start, end) in [((0, 0), (2, 2)), ((2, 2), (0, 0))] {
            mouse.down(start);
            assert!(!mouse.up(end));
            assert_eq!(mouse.text(p.screen()).as_deref(), Some("á世界abcd\nfin"));
        }
        mouse.down((0, 2));
        assert!(mouse.up((0, 2)));
        assert!(mouse.text(p.screen()).is_none());
    }

    #[test]
    fn visible_web_links_wrap_and_keep_coordinates() {
        let mut p = vt100::Parser::new(6, 18, 30);
        p.process(
            "界 (https://example.org/a(b)?x=1).\r\nfile:///tmp/x\r\nhttp://localhost:3000/"
                .as_bytes(),
        );
        let urls = links(p.screen());
        assert_eq!(urls.len(), 2);
        assert_eq!(urls[0].url, "https://example.org/a(b)?x=1");
        assert_eq!(*urls[0].cells.start(), (0, 4));
        assert!(urls[0].cells.contains(&(1, 1)));
        assert_eq!(urls[1].url, "http://localhost:3000/");
    }

    #[test]
    fn mouse_wheel_uses_one_based_sgr_coordinates() {
        let mut p = vt100::Parser::new(8, 30, 30);
        p.process(b"\x1b[?1049h\x1b[?1000h\x1b[?1006h");
        assert_eq!(wheel_bytes(p.screen(), (3, 5), 1), b"\x1b[<64;6;4M");
        assert_eq!(
            wheel_bytes(p.screen(), (0, 0), -2),
            b"\x1b[<65;1;1M\x1b[<65;1;1M"
        );
    }
}
