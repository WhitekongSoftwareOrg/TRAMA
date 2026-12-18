use crate::{Workspace, settings::Settings};
use crossterm::event::{Event, KeyCode, MouseButton, MouseEventKind};
use ratatui::{
    prelude::*,
    widgets::{Block, Paragraph},
};

pub struct Form {
    pub draft: Settings,
    row: usize,
    pub(super) error: String,
    area: Rect,
}
impl Form {
    pub fn new(prefs: &Settings) -> Self {
        Self {
            draft: prefs.clone(),
            row: 0,
            error: String::new(),
            area: Rect::default(),
        }
    }
    pub fn render(&mut self, frame: &mut Frame) {
        let area = frame.area();
        let width = area.width.min(64);
        let height = area.height.min(20);
        self.area = Rect::new(
            (area.width - width) / 2,
            (area.height - height) / 2,
            width,
            height,
        );
        let en = self.draft.english;
        let mut lines = vec![];
        for (i, (field, value)) in self
            .draft
            .labels()
            .iter()
            .zip(self.draft.values())
            .enumerate()
        {
            let line = Line::from(format!(" {field:10} ‹ {value} ›"));
            lines.push(if i == self.row {
                line.cyan().reversed()
            } else {
                line
            });
        }
        lines.push(Line::from(" [Enter]  OK    [Esc]  ×    G Git").bold());
        lines.push(Line::from(if en {
            "Full permissions affect new agents in every project."
        } else {
            "Permisos totales para nuevos agentes en todo proyecto."
        }));
        lines.push(Line::from(if en {
            "May run commands and edit files outside the project"
        } else {
            "Pueden ejecutar comandos y modificar archivos fuera"
        }));
        lines.push(Line::from(if en {
            "without confirmation."
        } else {
            "del proyecto sin confirmación."
        }));
        lines.push(Line::from(self.error.as_str()).red());
        lines.push(Line::from(if en {
            "↑ ↓ Select    ← → Change    #RRGGBB Custom accent"
        } else {
            "↑ ↓ Elegir    ← → Cambiar    #RRGGBB Acento personalizado"
        }));
        frame.render_widget(
            Paragraph::new(lines).block(Block::bordered().title(if en {
                " F9 Settings "
            } else {
                " F9 Ajustes "
            })),
            self.area,
        );
    }
    pub fn input(&mut self, event: Event, app: &mut Workspace) -> bool {
        self.error.clear();
        let code = match event {
            Event::Key(k) => k.code,
            Event::Paste(value) if self.row == 1 => {
                self.draft.accent = value.trim().chars().take(7).collect();
                return false;
            }
            Event::Mouse(m)
                if m.kind == MouseEventKind::Down(MouseButton::Left)
                    && self.area.contains(Position::new(m.column, m.row)) =>
            {
                let x = m.column - self.area.x;
                match m.row - self.area.y {
                    y @ 1..=11 => {
                        self.row = usize::from(y - 1);
                        if x < 15 {
                            KeyCode::Left
                        } else {
                            KeyCode::Right
                        }
                    }
                    12 if x < 14 => KeyCode::Enter,
                    12 => KeyCode::Esc,
                    _ => return false,
                }
            }
            _ => return false,
        };
        match code {
            KeyCode::Esc | KeyCode::F(9) => return true,
            KeyCode::Enter => match self.draft.save(app) {
                Ok(()) => return true,
                Err(e) => self.error = e.to_string(),
            },
            KeyCode::Up | KeyCode::BackTab => self.row = (self.row + 10) % 11,
            KeyCode::Down | KeyCode::Tab => self.row = (self.row + 1) % 11,
            KeyCode::Left => self.draft.cycle(self.row, -1),
            KeyCode::Right => self.draft.cycle(self.row, 1),
            KeyCode::Char('#') if self.row == 1 => self.draft.accent = "#".into(),
            KeyCode::Char(ch)
                if self.row == 1 && ch.is_ascii_hexdigit() && self.draft.accent.len() < 7 =>
            {
                self.draft.accent.push(ch)
            }
            KeyCode::Backspace if self.row == 1 => {
                self.draft.accent.pop();
            }
            _ => (),
        }
        false
    }
}
pub fn paint(frame: &mut Frame, settings: &Settings) {
    let (bg, fg, accent) = settings.colors();
    let (bg, fg, accent) = (
        bg.parse::<Color>().unwrap(),
        fg.parse::<Color>().unwrap(),
        accent.parse::<Color>().unwrap(),
    );
    for cell in &mut frame.buffer_mut().content {
        if cell.bg == Color::Reset {
            cell.bg = bg
        }
        match cell.fg {
            Color::Reset => cell.fg = fg,
            Color::Cyan => cell.fg = accent,
            _ => (),
        }
    }
}

#[test]
fn cancel_preview() -> trama_storage::Result<()> {
    use crossterm::event::{KeyEvent, KeyModifiers};
    let root = tempfile::tempdir()?;
    let profile = trama_storage::Profile::open(root.path())?;
    let mut app = Workspace::new(profile, root.path().into())?;
    let saved = Settings::load(app.profile.settings());
    let mut form = Form::new(&saved);
    let mut terminal = Terminal::new(ratatui::backend::TestBackend::new(80, 24))?;
    let mut sample = |s: &Settings| -> std::io::Result<(Color, Color)> {
        let rendered = terminal.draw(|frame| {
            frame.render_widget(Paragraph::new("Trama").cyan(), frame.area());
            paint(frame, s)
        })?;
        let cell = &rendered.buffer[(0, 0)];
        Ok((cell.bg, cell.fg))
    };
    let event = |key| Event::Key(KeyEvent::new(key, KeyModifiers::NONE));
    let before = sample(&saved)?;
    assert_eq!(before, (Color::Rgb(1, 4, 9), Color::Rgb(96, 173, 255)));
    form.input(event(KeyCode::Down), &mut app);
    form.input(event(KeyCode::Right), &mut app);
    assert_ne!(before, sample(&form.draft)?);
    assert!(form.input(event(KeyCode::Esc), &mut app));
    assert_eq!(before, sample(&Settings::load(app.profile.settings()))?);
    assert!(!root.path().join("settings.json").exists());
    Ok(())
}
