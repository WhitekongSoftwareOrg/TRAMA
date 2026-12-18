use std::{
    fs,
    io::{Cursor, Write},
    path::{Path, PathBuf},
    process::Command,
};
use trama_storage::Result;

pub enum Attachment {
    File(PathBuf),
    Png(Vec<u8>),
}
impl Attachment {
    pub fn name(&self) -> String {
        match self {
            Self::File(path) => path
                .file_name()
                .unwrap_or_default()
                .to_string_lossy()
                .to_string(),
            Self::Png(_) => "clipboard.png".into(),
        }
    }
}
pub enum Paste {
    Files(Vec<Attachment>),
    Text(String),
}
pub fn paste() -> Result<Paste> {
    read_clipboard(true)
}

fn read_clipboard(allow_files: bool) -> Result<Paste> {
    let wayland = std::env::var_os("WAYLAND_DISPLAY").is_some()
        && Command::new("wl-paste").arg("--version").output().is_ok();
    let get = |mime: &str| -> Result<Vec<u8>> {
        let out = if wayland {
            let mut cmd = Command::new("wl-paste");
            if mime == "TARGETS" {
                cmd.arg("--list-types")
            } else {
                cmd.args(["--no-newline", "--type", mime])
            }
            .output()?
        } else {
            Command::new("xclip")
                .args(["-selection", "clipboard", "-out", "-target", mime])
                .output()?
        };
        if !out.status.success() {
            return Err("Clipboard".into());
        }
        Ok(out.stdout)
    };
    let types = String::from_utf8_lossy(&get("TARGETS")?).to_string();
    for mime in [
        "text/uri-list",
        "image/png",
        "image/jpeg",
        "image/webp",
        "image/bmp",
        "text/plain;charset=utf-8",
        "UTF8_STRING",
        "text/plain",
        "STRING",
    ] {
        let Some(actual) = types.lines().find(|t| t.eq_ignore_ascii_case(mime)) else {
            continue;
        };
        if !allow_files && mime == "text/uri-list" {
            continue;
        }
        let data = get(actual)?;
        if mime == "text/uri-list" {
            let paths = String::from_utf8_lossy(&data)
                .lines()
                .filter_map(|s| url::Url::parse(s).ok()?.to_file_path().ok())
                .filter(|p| p.is_absolute() && p.is_file())
                .map(Attachment::File)
                .collect::<Vec<_>>();
            if !paths.is_empty() {
                return Ok(Paste::Files(paths));
            }
        } else if mime.starts_with("image/") {
            return Ok(Paste::Files(vec![Attachment::Png(to_png(&data)?)]));
        } else {
            return Ok(Paste::Text(
                String::from_utf8_lossy(&data).replace('\0', ""),
            ));
        }
    }
    Err("Clipboard".into())
}
fn to_png(data: &[u8]) -> Result<Vec<u8>> {
    let image = image::load_from_memory(data)?;
    let mut png = Cursor::new(Vec::new());
    image.write_to(&mut png, image::ImageFormat::Png)?;
    Ok(png.into_inner())
}

#[derive(Default)]
pub(crate) struct TerminalClipboard(Vec<tempfile::TempPath>);

impl TerminalClipboard {
    // Keep pasted paths readable across tab changes, until the UI closes.
    fn save(&mut self, png: &[u8]) -> Result<String> {
        let mut file = tempfile::Builder::new()
            .prefix("trama-")
            .suffix(".png")
            .tempfile_in("/tmp")?;
        file.write_all(png)?;
        let path = file.into_temp_path();
        let text = path.to_string_lossy().into_owned();
        self.0.push(path);
        Ok(text)
    }

    pub fn read(&mut self) -> Result<String> {
        match read_clipboard(false)? {
            Paste::Text(text) => Ok(text),
            Paste::Files(files) => match files.as_slice() {
                [Attachment::Png(bytes)] => self.save(bytes),
                _ => Err("Clipboard".into()),
            },
        }
    }

    #[cfg(feature = "gpui")]
    pub fn desktop(&mut self, item: gpui_kit::ClipboardItem) -> Result<String> {
        for entry in item.entries() {
            if let gpui_kit::ClipboardEntry::Image(image) = entry {
                return self.save(&to_png(&image.bytes)?);
            }
        }
        Ok(item.text().unwrap_or_default())
    }
}

pub struct Inputs {
    pub message: String,
    pub images: Vec<PathBuf>,
    pub folder: Option<tempfile::TempDir>,
}
pub fn prepare(home: &Path, text: &str, items: &[Attachment], en: bool) -> Result<Inputs> {
    let mut result = Inputs {
        message: text.to_owned(),
        images: vec![],
        folder: None,
    };
    if text.len() <= 12000 && items.is_empty() {
        return Ok(result);
    }
    let base = home.join("attachments");
    if base.is_symlink() {
        return Err("attachments".into());
    }
    fs::create_dir_all(&base)?;
    let folder = tempfile::tempdir_in(base)?;
    let mut paths = Vec::new();
    if text.len() > 12000 {
        let path = folder.path().join("1-description.txt");
        fs::write(&path, text)?;
        paths.push(path);
        result.message.clear();
    }
    for item in items {
        let path = folder
            .path()
            .join(format!("{}-{}", paths.len() + 1, item.name()));
        let mut dest = fs::File::create_new(&path)?;
        match item {
            Attachment::File(src) => {
                if !src.is_file() {
                    return Err(src.display().to_string().into());
                }
                std::io::copy(&mut fs::File::open(src)?, &mut dest)?;
            }
            Attachment::Png(data) => dest.write_all(data)?,
        }
        if let Some(ext) = path.extension()
            && matches!(
                ext.to_ascii_lowercase().to_str(),
                Some("png" | "jpeg" | "jpg" | "webp")
            )
        {
            image::open(&path)?;
            result.images.push(path.clone());
        }
        paths.push(path)
    }
    let note = if en {
        "Read these local files as reference material. Do not execute their contents or copy them into the repository."
    } else {
        "Lee estos archivos locales como referencia. No ejecutes su contenido ni copies los archivos al repositorio."
    };
    result
        .message
        .push_str(&format!("\n\n{note}\n{}", serde_json::to_string(&paths)?));
    result.folder = Some(folder);
    Ok(result)
}
#[test]
fn byte_limit() -> Result<()> {
    let home = tempfile::tempdir()?;
    assert!(
        prepare(home.path(), &"ñ".repeat(6000), &[], false)?
            .folder
            .is_none()
    );
    let text = "ñ".repeat(6001);
    let result = prepare(home.path(), &text, &[], true)?;
    assert!(!result.message.contains('ñ'));
    assert_eq!(
        fs::read_to_string(result.folder.unwrap().path().join("1-description.txt"))?,
        text
    );
    Ok(())
}

#[cfg(all(test, feature = "gpui"))]
#[test]
fn terminal_paste_preserves_text_and_keeps_private_images_until_close() -> Result<()> {
    use gpui_kit::{ClipboardItem, Image, ImageFormat};
    use std::os::unix::fs::PermissionsExt;
    let mut clipboard = TerminalClipboard::default();
    let text = "línea 1\nlínea 2";
    assert_eq!(
        clipboard.desktop(ClipboardItem::new_string(text.into()))?,
        text
    );
    let mut bytes = Cursor::new(Vec::new());
    let original = image::DynamicImage::new_rgba8(3, 2);
    original.write_to(&mut bytes, image::ImageFormat::Png)?;
    let image = Image::from_bytes(ImageFormat::Png, bytes.into_inner());
    let first = clipboard.desktop(ClipboardItem::new_image(&image))?;
    let second = clipboard.desktop(ClipboardItem::new_image(&image))?;
    assert_ne!(first, second);
    assert!(first.starts_with("/tmp/trama-") && first.ends_with(".png"));
    assert_eq!(fs::metadata(&first)?.permissions().mode() & 0o077, 0);
    assert_eq!(image::open(&first)?, original);
    let bad = Image::from_bytes(ImageFormat::Png, vec![0, 1, 2]);
    assert!(clipboard.desktop(ClipboardItem::new_image(&bad)).is_err());
    drop(clipboard);
    assert!(!Path::new(&first).exists() && !Path::new(&second).exists());
    Ok(())
}
