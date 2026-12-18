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
            let mut png = Cursor::new(Vec::new());
            image::load_from_memory(&data)?.write_to(&mut png, image::ImageFormat::Png)?;
            return Ok(Paste::Files(vec![Attachment::Png(png.into_inner())]));
        } else {
            return Ok(Paste::Text(
                String::from_utf8_lossy(&data).replace('\0', ""),
            ));
        }
    }
    Err("Clipboard".into())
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
