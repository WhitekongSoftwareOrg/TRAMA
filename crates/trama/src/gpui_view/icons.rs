//! Heroicons 2.2.0, 24/outline (MIT). https://heroicons.com
use gpui_kit::{AssetSource, SharedString, assets::AllAssets, component::Icon};
use std::borrow::Cow;

pub(super) struct Assets;
macro_rules! heroicons {
    ($($name:literal),* $(,)?) => {
        const ICONS: &[(&str, &[u8])] = &[$((
            concat!("hero/", $name, ".svg"),
            include_bytes!(concat!("heroicons/", $name, ".svg")),
        )),*];
    };
}
heroicons!(
    "plus",
    "minus",
    "bell",
    "share",
    "git-branch",
    "arrow-path",
    "x-mark",
    "folder",
    "folder-open",
    "chevron-right",
    "chevron-down",
    "chevron-left",
    "chevron-up",
    "photo",
    "film",
    "document-text",
    "code-bracket",
    "arrow-top-right-on-square",
    "arrow-up",
    "cog-6-tooth",
    "key",
    "calendar-days",
    "link",
    "command-line",
    "arrows-right-left",
    "bug-ant",
    "cloud-arrow-up",
    "play",
    "pencil-square",
    "trash",
    "clock",
    "check-circle",
    "chat-bubble-left-right",
    "bars-3",
    "arrows-pointing-out",
    "paper-clip",
    "check",
    "magnifying-glass",
    "document-plus"
);

impl AssetSource for Assets {
    fn load(&self, path: &str) -> gpui_kit::Result<Option<Cow<'static, [u8]>>> {
        if let Some((_, data)) = ICONS.iter().find(|(key, _)| *key == path) {
            return Ok(Some(Cow::Borrowed(data)));
        }
        AllAssets.load(path)
    }
    fn list(&self, path: &str) -> gpui_kit::Result<Vec<SharedString>> {
        let mut names = AllAssets.list(path)?;
        names.extend(
            ICONS
                .iter()
                .filter(|(k, _)| k.starts_with(path))
                .map(|(key, _)| SharedString::from(*key)),
        );
        Ok(names)
    }
}
pub(super) fn hero(name: &str) -> Icon {
    Icon::default().path(format!("hero/{name}.svg"))
}

pub(super) fn progress(line: &str) -> gpui_kit::Div {
    use super::*;
    let line = line.trim_start_matches([' ', '│', '└']);
    let (name, label) = if let Some(label) = line.strip_prefix("✓  ") {
        ("check-circle", label)
    } else if let Some(label) = line.strip_prefix("○  ") {
        ("clock", label)
    } else if let Some(label) = line.strip_prefix("P  ") {
        ("share", label)
    } else {
        return div().child(line.to_owned());
    };
    row()
        .gap_1()
        .child(hero(name).small())
        .child(div().flex_1().child(label.to_owned()))
}

// Conservar el color original de las marcas y compartir la imagen entre filas.
pub(super) fn agent(tool: &str) -> Option<gpui_kit::Div> {
    use super::*;
    use std::sync::{Arc, LazyLock};
    macro_rules! asset {
        ($format:ident, $file:literal) => {{
            static ICON: LazyLock<Arc<Image>> = LazyLock::new(|| {
                Arc::new(Image::from_bytes(
                    ImageFormat::$format,
                    include_bytes!(concat!("agents/", $file)).to_vec(),
                ))
            });
            ICON.clone()
        }};
    }
    let image = match tool {
        "codex" => asset!(Png, "codex.png"),
        "claude" => asset!(Svg, "claude.svg"),
        "pi" => asset!(Svg, "pi.svg"),
        "opencode" => asset!(Svg, "opencode.svg"),
        "agy" => asset!(Svg, "agy.svg"),
        _ => return None,
    };
    // El SVG de Pi incluye un margen transparente del 20 % a cada lado.
    let side = if tool == "pi" { 26. } else { 16. };
    Some(
        div()
            .flex()
            .items_center()
            .justify_center()
            .size(px(16.))
            .flex_shrink_0()
            .child(img(image).size(px(side)).flex_shrink_0()),
    )
}

#[test]
fn every_client_has_an_icon() {
    for tool in crate::clients::TOOLS {
        assert!(agent(tool).is_some(), "{tool}");
    }
    assert!(agent("shell").is_none());
}
