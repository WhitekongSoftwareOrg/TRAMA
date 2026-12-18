use crate::workspace::Project;
use crossterm::event::{Event, KeyCode, KeyModifiers, MouseButton, MouseEventKind};
use ratatui::{
    prelude::*,
    widgets::{Block, Paragraph, Wrap},
};
use trama_core::edit::Draft;
use tui_textarea::TextArea;

pub struct Editor {
    draft: Draft,
    field: TextArea<'static>,
    en: bool,
    asking: bool,
    notice: &'static str,
    buttons: [Rect; 2],
}

impl Editor {
    pub fn open(project: &Project) -> Result<Self, &'static str> {
        let draft = Draft::open(&project.catalog, project.editor_root())
            .map_err(|e| e.message(project.english))?;
        Self::from_draft(draft, project.english)
    }
    pub fn from_draft(draft: Draft, en: bool) -> Result<Self, &'static str> {
        let mut field = TextArea::from(draft.original.split('\n'));
        field.set_block(Block::bordered().title(" Markdown "));
        Ok(Self {
            draft,
            field,
            en,
            asking: false,
            notice: "",
            buttons: [Rect::default(); 2],
        })
    }
    fn tr(&self, es: &'static str, en: &'static str) -> &'static str {
        if self.en { en } else { es }
    }
    pub fn render(&mut self, frame: &mut Frame) {
        let [path, body, message, buttons] = Layout::vertical([
            Constraint::Length(2),
            Constraint::Min(1),
            Constraint::Length(2),
            Constraint::Length(1),
        ])
        .areas(frame.area());
        frame.render_widget(
            Paragraph::new(self.draft.path.display().to_string()).wrap(Wrap { trim: false }),
            path,
        );
        frame.render_widget(&self.field, body);
        let (msg, first, second) = if self.asking {
            (
                self.tr("Hay cambios sin guardar.", "Unsaved changes."),
                self.tr("Esc Seguir editando", "Esc Keep editing"),
                self.tr("Ctrl+D Descartar", "Ctrl+D Discard"),
            )
        } else {
            (
                self.notice,
                self.tr("Esc Cancelar", "Esc Cancel"),
                self.tr("Ctrl+S Guardar", "Ctrl+S Save"),
            )
        };
        frame.render_widget(Paragraph::new(msg).wrap(Wrap { trim: false }), message);
        self.buttons = Layout::horizontal([Constraint::Percentage(50); 2]).areas(buttons);
        for (area, label) in self.buttons.into_iter().zip([first, second]) {
            frame.render_widget(Paragraph::new(label).cyan().centered().reversed(), area)
        }
    }
    pub fn input(&mut self, event: Event) -> bool {
        let (key, ctrl) = match event {
            Event::Key(key) => (key.code, key.modifiers.contains(KeyModifiers::CONTROL)),
            Event::Mouse(m) if m.kind == MouseEventKind::Down(MouseButton::Left) => {
                let point = Position::new(m.column, m.row);
                if self.buttons[0].contains(point) {
                    (KeyCode::Esc, false)
                } else if self.buttons[1].contains(point) {
                    (KeyCode::Char(if self.asking { 'd' } else { 's' }), true)
                } else {
                    return false;
                }
            }
            Event::Paste(text) if !self.asking => {
                self.field.insert_str(text);
                return false;
            }
            _ => return false,
        };
        if self.asking {
            if key == KeyCode::Esc {
                self.asking = false
            }
            return ctrl && key == KeyCode::Char('d');
        }
        match (key, ctrl) {
            (KeyCode::Esc | KeyCode::F(10), _) | (KeyCode::Char('w'), true) => {
                if self.field.lines().join("\n") == self.draft.original {
                    return true;
                }
                self.asking = true
            }
            (KeyCode::Char('s'), true) => match self.draft.save(&self.field.lines().join("\n")) {
                Ok(()) => return true,
                Err(e) => self.notice = e.message(self.en),
            },
            (KeyCode::Char('a'), true) => self.field.select_all(),
            (KeyCode::Char('v'), true) => {
                if let Some(text) = super::clipboard() {
                    self.field.insert_str(text);
                }
            }
            (KeyCode::Char('c'), true) => {
                self.field.copy();
                if super::copy_source(&self.field.yank_text()).is_err() {
                    self.notice = self.tr("No se pudo copiar", "Could not copy")
                }
            }
            (KeyCode::Char('t' | 'o'), true) => (),
            _ => {
                self.field.input(event);
            }
        }
        false
    }
}
