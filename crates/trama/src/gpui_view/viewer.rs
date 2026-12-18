use super::*;
use gpui_kit::component::input::{Editor, EditorState};
use std::{
    fs::File,
    io::Read,
    path::Path,
    process::{Child, Command, Stdio},
    sync::{Arc, mpsc},
    thread,
};
use trama_core::edit::Draft;

pub(super) fn markdown(
    text: String,
    w: &mut Window,
    cx: &mut Context<Desktop>,
) -> Entity<EditorState> {
    cx.new(|cx| {
        EditorState::new(w, cx)
            .language("markdown")
            .line_number(true)
            .default_value(text)
    })
}

fn format(path: &Path) -> &'static str {
    match path
        .extension()
        .and_then(|x| x.to_str())
        .unwrap_or_default()
        .to_ascii_lowercase()
        .as_str()
    {
        "png" | "jpg" | "jpeg" | "bmp" | "webp" | "gif" | "avif" | "tif" | "tiff" => "image",
        "mp4" | "webm" | "mov" | "mkv" | "avi" | "m4v" | "mpg" | "mpeg" | "ogv" | "flv" => "video",
        "rs" => "rust",
        "py" | "pyi" | "pyw" => "python",
        "go" => "go",
        "c" | "h" => "c",
        "hpp" | "cc" | "cpp" => "cpp",
        "rb" => "ruby",
        "cs" => "cs",
        "java" => "java",
        "php" => "php",
        "sql" => "sql",
        "xml" => "xml",
        "kt" => "kotlin",
        "swift" => "swift",
        "lua" => "lua",
        "scala" => "scala",
        "dart" => "dart",
        "diff" | "patch" => "diff",
        "js" | "jsx" | "mjs" | "cjs" => "javascript",
        "ts" | "tsx" => "typescript",
        "sh" => "bash",
        "md" => "markdown",
        "html" => "html",
        "css" => "css",
        "json" => "json",
        "toml" => "toml",
        "yml" | "yaml" => "yaml",
        _ => "text",
    }
}
pub(super) fn icon(label: &str) -> (&'static str, u32) {
    match format(Path::new(label)) {
        "image" => ("photo", 0x71d6ad),
        "video" => ("film", 0xc8a5fc),
        "text" | "markdown" => ("document-text", 0xabbccc),
        _ => ("code-bracket", 0x80bfff),
    }
}
type Frame = Arc<RenderImage>;
fn frame(data: image::RgbaImage) -> Frame {
    Arc::new(RenderImage::new([image::Frame::new(data)]))
}
const W: u32 = 960;
const H: u32 = 540;

struct Playback {
    video: Child,
    audio: Option<Child>,
    frames: mpsc::Receiver<Frame>,
    paused: bool,
    ended: bool,
}
impl Drop for Playback {
    fn drop(&mut self) {
        for child in std::iter::once(&mut self.video).chain(self.audio.iter_mut()) {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}
impl Playback {
    fn start(path: &Path) -> Option<Self> {
        // Solo se expone el descriptor ya abierto. Los manifiestos no pueden cargar URLs o rutas adicionales.
        let filters = format!(
            "fps=24,scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1"
        );
        let mut video = Command::new("ffmpeg")
            .stdin(File::open(path).ok()?)
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .args([
                "-nostdin",
                "-loglevel",
                "error",
                "-protocol_whitelist",
                "fd",
                "-threads",
                "2",
                "-re",
                "-i",
                "fd:",
                "-an",
                "-vf",
                &filters,
                "-pix_fmt",
                "bgra",
                "-f",
                "rawvideo",
                "pipe:1",
            ])
            .spawn()
            .ok()?;
        let mut out = video.stdout.take()?;
        let (tx, frames) = mpsc::sync_channel(2);
        thread::spawn(move || {
            loop {
                let mut data = image::RgbaImage::new(W, H);
                if out.read_exact(data.as_mut()).is_err() || tx.send(frame(data)).is_err() {
                    break;
                }
            }
        });
        let audio = File::open(path).ok().and_then(|f| {
            Command::new("ffplay")
                .stdin(f)
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .args([
                    "-nodisp",
                    "-autoexit",
                    "-vn",
                    "-protocol_whitelist",
                    "fd",
                    "-i",
                    "fd:",
                ])
                .spawn()
                .ok()
        });
        Some(Self {
            video,
            audio,
            frames,
            paused: false,
            ended: false,
        })
    }
    fn toggle(&mut self) {
        use rustix::process::{Pid, Signal, kill_process};
        self.paused = !self.paused;
        for child in std::iter::once(&mut self.video).chain(self.audio.iter_mut()) {
            if let Ok(None) = child.try_wait()
                && let Some(pid) = Pid::from_raw(child.id() as i32)
            {
                let _ = kill_process(
                    pid,
                    if self.paused {
                        Signal::STOP
                    } else {
                        Signal::CONT
                    },
                );
            }
        }
    }
}
pub(super) struct View {
    pub(super) path: PathBuf,
    pub(super) source: String,
    pub(super) field: Option<Entity<EditorState>>,
    draft: Option<Draft>,
    pub(super) asking: bool,
    picture: Option<Frame>,
    player: Option<Playback>,
    pub(super) error: String,
}
impl View {
    pub fn saved(&mut self, root: &Path, cx: &App) {
        self.asking = false;
        self.error.clear();
        let text = self.field.as_ref().unwrap().read(cx).value().to_string();
        self.draft = Draft::local(root, &self.path, text).ok();
    }
    pub fn dirty(&self, cx: &App) -> bool {
        self.draft
            .as_ref()
            .is_some_and(|d| self.field.as_ref().unwrap().read(cx).value().as_ref() != d.original)
    }
    pub fn document(
        doc: &trama_core::catalog::Document,
        draft: Option<Draft>,
        w: &mut Window,
        cx: &mut Context<Desktop>,
    ) -> Self {
        let text = draft
            .as_ref()
            .map_or_else(|| doc.text.clone(), |d| d.original.clone());
        let field = markdown(text, w, cx);
        Self {
            path: doc.path.clone(),
            source: doc.text.clone(),
            field: Some(field),
            draft,
            asking: false,
            picture: None,
            player: None,
            error: String::new(),
        }
    }
    pub fn open(
        root: &Path,
        path: &Path,
        w: &mut Window,
        cx: &mut Context<Desktop>,
    ) -> Option<Self> {
        let mut view = Self {
            path: path.to_owned(),
            source: String::new(),
            field: None,
            draft: None,
            asking: false,
            picture: None,
            player: None,
            error: String::new(),
        };
        match format(path) {
            "video" => view.player = Some(Playback::start(path)?),
            "image" => {
                let reader = image::ImageReader::open(path)
                    .ok()?
                    .with_guessed_format()
                    .ok()?;
                let (x, y) = reader.into_dimensions().ok()?;
                if x.saturating_mul(y) > 32_000_000 {
                    return None;
                }
                let mut data = image::ImageReader::open(path)
                    .ok()?
                    .with_guessed_format()
                    .ok()?
                    .decode()
                    .ok()?
                    .into_rgba8();
                for px in data.pixels_mut() {
                    px.0.swap(0, 2)
                }
                view.picture = Some(frame(data))
            }
            lang => {
                const LIMIT: u64 = 4 * 1024 * 1024;
                let file = File::open(path).ok()?;
                if file.metadata().ok()?.len() > LIMIT {
                    return None;
                }
                let mut text = String::new();
                file.take(LIMIT + 1).read_to_string(&mut text).ok()?;
                if text.len() as u64 > LIMIT
                    || text
                        .bytes()
                        .any(|b| b.is_ascii_control() && !matches!(b, b'\n' | b'\r' | b'\t' | 12))
                {
                    return None;
                }
                view.draft = Draft::local(root, path, text.clone()).ok();
                let field = cx.new(|cx| {
                    EditorState::new(w, cx)
                        .language(lang)
                        .line_number(true)
                        .default_value(text)
                });
                if view.draft.is_some() {
                    field.update(cx, |field, cx| field.focus(w, cx))
                }
                view.field = Some(field);
            }
        }
        Some(view)
    }
    pub fn editor(&self) -> bool {
        self.draft.is_some()
    }
    fn external(&mut self) {
        if self.path.canonicalize().ok().as_ref() != Some(&self.path) {
            self.error = "⚠".into();
            return;
        }
        match Command::new("xdg-open").arg(&self.path).spawn() {
            Ok(mut child) => {
                thread::spawn(move || {
                    let _ = child.wait();
                });
            }
            Err(e) => self.error = e.to_string(),
        }
    }
    pub fn pause(&mut self) {
        if let Some(p) = &mut self.player
            && !p.ended
            && !p.paused
        {
            p.toggle()
        }
    }
    pub fn tick(&mut self, cx: &mut Context<Desktop>) -> bool {
        let Some(p) = &mut self.player else {
            return false;
        };
        if p.paused || p.ended {
            return false;
        }
        match p.frames.try_recv() {
            Ok(image) => {
                if let Some(old) = self.picture.replace(image) {
                    cx.drop_image(old, None)
                }
                true
            }
            Err(mpsc::TryRecvError::Disconnected) => {
                p.ended = true;
                if self.picture.is_none() {
                    self.external()
                }
                true
            }
            _ => false,
        }
    }
    pub fn key(
        &mut self,
        k: &str,
        ctrl: bool,
        w: &mut Window,
        cx: &mut Context<Desktop>,
        en: bool,
    ) -> Option<bool> {
        if k == "external" {
            self.external();
            return Some(false);
        }
        if let (Some(field), Some(draft)) = (&self.field, &self.draft) {
            if ctrl && k == "s" {
                return Some(match draft.save(&field.read(cx).value()) {
                    Ok(()) => true,
                    Err(e) => {
                        self.error = e.message(en).into();
                        self.asking = false;
                        false
                    }
                });
            }
            if self.asking {
                if k == "escape" {
                    self.asking = false;
                    field.update(cx, |f, cx| f.focus(w, cx))
                }
                return Some(k == "d" && ctrl);
            }
            if k == "escape" || ctrl && k == "w" {
                self.asking = field.read(cx).value().as_ref() != draft.original;
                return Some(!self.asking);
            }
            return None;
        }
        if let Some(player) = &mut self.player
            && matches!(k, "space" | "play")
        {
            if player.ended {
                self.player = Playback::start(&self.path)
            } else {
                player.toggle()
            }
        }
        Some(k == "escape" || ctrl && k == "w")
    }
    pub fn render(&self, body: Div, en: bool, cx: &mut Context<Desktop>) -> Div {
        let tr = |a: &'static str, b: &'static str| if en { b } else { a };
        let button = |key: &'static str, label: &'static str| {
            action_button(key)
                .compact()
                .label(label)
                .on_click(cx.listener(move |this, _, w, cx| {
                    if this.dialog.is_some() {
                        this.dialog_key(key, true, w, cx);
                    } else {
                        this.edit_key(key, true, w, cx);
                    }
                }))
        };
        let mut bar = row().gap_2().child(
            div()
                .truncate()
                .flex_1()
                .font_weight(FontWeight::SEMIBOLD)
                .child(name(&self.path)),
        );
        if self.editor() {
            bar = bar.child(button("s", tr("Guardar", "Save")));
            if self.asking {
                bar = bar.child(button("d", tr("Descartar", "Discard")))
            }
        } else if self.field.is_some() {
            bar = bar.child(kicker(tr("Solo lectura", "Read only")))
        }
        if let Some(p) = &self.player {
            bar = bar.child(button(
                "play",
                if p.ended {
                    tr("Repetir", "Replay")
                } else if p.paused {
                    tr("Continuar", "Resume")
                } else {
                    tr("Pausa", "Pause")
                },
            ))
        }
        bar = bar
            .child(button(
                "external",
                tr("Abrir con el sistema", "Open externally"),
            ))
            .child(button(
                "escape",
                if self.asking {
                    tr("Volver", "Back")
                } else {
                    tr("Cerrar", "Close")
                },
            ));
        let mut body = body.child(bar.id("file-controls").overflow_x_scroll());
        if self.asking {
            body = body.child(tr("Hay cambios sin guardar.", "There are unsaved changes."))
        }
        if !self.error.is_empty() {
            body = body.child(self.error.clone())
        }
        if let Some(field) = &self.field {
            return body.child(
                div()
                    .flex_1()
                    .min_h_0()
                    .child(Editor::new(field).readonly(!self.editor()).size_full()),
            );
        }
        if let Some(picture) = &self.picture {
            body.child(
                div().flex_1().min_h_0().child(
                    img(picture.clone())
                        .size_full()
                        .object_fit(ObjectFit::Contain),
                ),
            )
        } else if self.player.as_ref().is_some_and(|p| p.ended) {
            body.child(tr(
                "No se pudo reproducir aquí.",
                "Cannot play this video here.",
            ))
        } else {
            body.child(tr("Cargando…", "Loading…"))
        }
    }
}
