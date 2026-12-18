use crate::{deletion::Request, workspace::Project};
use crossterm::event::{Event, KeyCode, MouseButton, MouseEventKind};
use ratatui::{
    prelude::*,
    widgets::{Block, Paragraph, Wrap},
};

pub struct Prompt {
    request: Option<Request>,
    confirm: bool,
    buttons: [Rect; 2],
    offset: u16,
}
impl Prompt {
    pub fn new(p: &mut Project) -> Option<Self> {
        match Request::prepare(p) {
            Ok(request) => Some(Self {
                request: Some(request),
                confirm: false,
                buttons: [Rect::default(); 2],
                offset: 0,
            }),
            Err(e) => {
                p.outcome = Some(format!(
                    "{} · {e}",
                    p.tr("Revisa el destino", "Review the target")
                ));
                None
            }
        }
    }
    pub fn render(&mut self, frame: &mut Frame) {
        let Some(request) = &self.request else { return };
        let [body, buttons] =
            Layout::vertical([Constraint::Min(1), Constraint::Length(1)]).areas(frame.area());
        let title = if request.en {
            "Confirm deletion"
        } else {
            "Confirmar borrado"
        };
        frame.render_widget(
            Paragraph::new(request.detail.as_str())
                .wrap(Wrap { trim: false })
                .scroll((self.offset, 0))
                .block(Block::bordered().title(title)),
            body,
        );
        self.buttons = Layout::horizontal([Constraint::Percentage(50); 2]).areas(buttons);
        let labels = if request.en {
            ["Cancel", request.label()]
        } else {
            ["Cancelar", request.label()]
        };
        for (i, label) in labels.iter().enumerate() {
            let button = Paragraph::new(*label).centered();
            frame.render_widget(
                if i == usize::from(self.confirm) {
                    button.reversed()
                } else {
                    button
                },
                self.buttons[i],
            )
        }
    }
    pub fn input(&mut self, event: Event, project: &mut Project) -> bool {
        match event {
            Event::Key(key) => match key.code {
                KeyCode::Esc | KeyCode::F(10) => return true,
                KeyCode::Tab | KeyCode::BackTab => {
                    self.confirm = !self.confirm;
                    return false;
                }
                KeyCode::Up => {
                    self.offset = self.offset.saturating_sub(1);
                    return false;
                }
                KeyCode::Down => {
                    self.offset = self.offset.saturating_add(1);
                    return false;
                }
                KeyCode::Enter => (),
                _ => return false,
            },
            Event::Mouse(m) if m.kind == MouseEventKind::Down(MouseButton::Left) => {
                let point = Position::new(m.column, m.row);
                if self.buttons[0].contains(point) {
                    return true;
                }
                if !self.buttons[1].contains(point) {
                    return false;
                }
                self.confirm = true
            }
            _ => return false,
        }
        if self.confirm
            && let Some(req) = self.request.take()
        {
            req.confirm(project)
        }
        true
    }
}

#[test]
fn cancel_is_default_and_escape_always_cancels() -> trama_storage::Result<()> {
    use crossterm::event::{KeyEvent, KeyModifiers};
    let temp = tempfile::tempdir()?;
    let path = temp.path().join("app");
    let dir = path.join("openspec/changes/azul");
    std::fs::create_dir_all(&dir)?;
    std::fs::write(dir.join("proposal.md"), "keep")?;
    let mut app = crate::Workspace::new(
        trama_storage::Profile::open(&temp.path().join("data"))?,
        path.clone(),
    )?;
    app.open(path)?;
    let mut p = app.tabs[0].borrow_mut();
    let key = |code| Event::Key(KeyEvent::new(code, KeyModifiers::NONE));
    let mut prompt = Prompt::new(&mut p).unwrap();
    assert!(prompt.input(key(KeyCode::Enter), &mut p));
    let mut prompt = Prompt::new(&mut p).unwrap();
    assert!(!prompt.input(key(KeyCode::Tab), &mut p));
    assert!(prompt.input(key(KeyCode::Esc), &mut p));
    assert_eq!(std::fs::read_to_string(dir.join("proposal.md"))?, "keep");
    Ok(())
}
