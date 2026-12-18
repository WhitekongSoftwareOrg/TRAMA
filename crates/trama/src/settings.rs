use crate::Workspace;
use serde_json::{Map, Value, json};
use std::{collections::BTreeMap, sync::LazyLock};
#[cfg(feature = "gpui")]
use trama_storage::Profile;
use trama_storage::Result;

#[cfg(feature = "gpui")]
const ACTIVITY_MAP_COLLAPSED: &str = "activity_map_collapsed";

#[cfg(feature = "gpui")]
pub fn activity_map_collapsed(profile: &Profile) -> bool {
    profile.settings().get(ACTIVITY_MAP_COLLAPSED) == Some(&Value::Bool(true))
}

#[cfg(feature = "gpui")]
pub fn toggle_activity_map(profile: &mut Profile) -> Result<()> {
    let mut data = profile.settings().clone();
    data.insert(
        ACTIVITY_MAP_COLLAPSED.into(),
        json!(!activity_map_collapsed(profile)),
    );
    profile.save(data)
}

pub static PALETTES: LazyLock<BTreeMap<String, Vec<String>>> =
    LazyLock::new(|| serde_json::from_str(include_str!("../../../panel/palettes.json")).unwrap());
pub const ACCENTS: [&str; 9] = [
    "#60ADFF", "#6BDDF5", "#B59BFF", "#F98BC4", "#FF8080", "#FFA563", "#F5D76A", "#8DD889",
    "#7FDBCA",
];
pub(crate) static FONTS: LazyLock<Vec<String>> = LazyLock::new(|| {
    let mut list = vec!["auto".to_string(), String::new()];
    if let Ok(out) = std::process::Command::new("fc-list")
        .args([":spacing=100:charset=41-5a", "-f", "%{family[0]}\\n"])
        .output()
    {
        let mut names = String::from_utf8_lossy(&out.stdout)
            .lines()
            .filter(|n| {
                !n.is_empty() && n.chars().all(|c| c.is_alphanumeric() || " -_.".contains(c))
            })
            .map(str::to_string)
            .collect::<Vec<_>>();
        names.sort_by_cached_key(|n| n.to_lowercase());
        names.dedup();
        list.extend(names)
    }
    list
});

pub fn valid(color: &str) -> bool {
    color.len() == 7 && color.starts_with('#') && color[1..].bytes().all(|b| b.is_ascii_hexdigit())
}

#[derive(Clone, Debug, PartialEq)]
pub struct Settings {
    pub agents: crate::clients::Choices,
    pub theme: String,
    pub accent: String,
    pub english: bool,
    pub bottom: bool,
    pub font: String,
    pub size: u8,
}

impl Settings {
    pub fn load(map: &Map<String, Value>) -> Self {
        let get = |key: &str| map.get(key).and_then(Value::as_str);
        Self {
            agents: crate::clients::Choices::load(map),
            theme: get("theme")
                .filter(|s| PALETTES.contains_key(*s))
                .unwrap_or("GitHub Dark")
                .into(),
            accent: get("accent")
                .filter(|s| valid(s))
                .unwrap_or(ACCENTS[0])
                .into(),
            english: get("language") == Some("en"),
            bottom: get("shell_layout") == Some("bottom"),
            font: get("font").unwrap_or("auto").into(),
            size: map
                .get("font_size")
                .and_then(Value::as_u64)
                .filter(|n| (6..=48).contains(n))
                .unwrap_or(0) as u8,
        }
    }
    pub fn save(&self, app: &mut Workspace) -> Result<()> {
        if !valid(&self.accent) {
            return Err("Use #RRGGBB".into());
        }
        let mut data = app.profile.settings().clone();
        for (k, v) in [
            ("theme", json!(self.theme)),
            ("accent", json!(self.accent)),
            ("language", json!(if self.english { "en" } else { "es" })),
            (
                "shell_layout",
                json!(if self.bottom { "bottom" } else { "center" }),
            ),
            ("font", json!(self.font)),
            ("font_size", json!(self.size)),
        ] {
            data.insert(k.into(), v);
        }
        self.agents.save(&mut data);
        app.profile.save(data)?;
        app.english = self.english;
        for tab in &app.tabs {
            tab.borrow_mut().english = self.english
        }
        Ok(())
    }
    pub fn colors(&self) -> (&str, &str, &str) {
        let colors = &PALETTES[&self.theme];
        (
            &colors[0],
            &colors[1],
            if valid(&self.accent) {
                &self.accent
            } else {
                ACCENTS[0]
            },
        )
    }
    pub fn family(&self) -> Option<&str> {
        if self.font == "auto" {
            return [
                "JetBrains Mono",
                "JetBrainsMono Nerd Font",
                "JetBrainsMono Nerd Font Mono",
            ]
            .into_iter()
            .find(|f| FONTS.iter().any(|name| name == f));
        }
        (!self.font.is_empty() && FONTS.contains(&self.font)).then_some(&self.font)
    }
    pub fn labels(&self) -> [&'static str; 11] {
        if self.english {
            [
                "Theme",
                "Accent",
                "Language",
                "Terminal",
                "Font",
                "Size",
                "Free",
                "Planning",
                "Development",
                "Conflicts",
                "Permissions",
            ]
        } else {
            [
                "Tema",
                "Acento",
                "Idioma",
                "Terminal",
                "Fuente",
                "Tamaño",
                "Libres",
                "Planificación",
                "Desarrollo",
                "Conflictos",
                "Permisos",
            ]
        }
    }
    pub fn values(&self) -> [String; 11] {
        let layout = match (self.bottom, self.english) {
            (true, true) => "Bottom panel",
            (true, false) => "Panel inferior",
            (false, true) => "Center view",
            (false, false) => "Vista central",
        };
        [
            self.theme.clone(),
            self.accent.clone(),
            if self.english { "English" } else { "Español" }.into(),
            layout.into(),
            if self.font.is_empty() {
                "Terminal".into()
            } else {
                self.font.clone()
            },
            if self.size == 0 {
                "auto".into()
            } else {
                format!("{} pt", self.size)
            },
            self.agents.value(0, self.english),
            self.agents.value(1, self.english),
            self.agents.value(2, self.english),
            self.agents.value(3, self.english),
            self.agents.value(4, self.english),
        ]
    }
    pub fn cycle(&mut self, row: usize, delta: isize) {
        let next = |value: &str, items: Vec<&str>| {
            let i = items.iter().position(|s| *s == value).unwrap_or_default();
            items[(i as isize + delta).rem_euclid(items.len() as isize) as usize].to_owned()
        };
        match row {
            0 => self.theme = next(&self.theme, PALETTES.keys().map(String::as_str).collect()),
            1 => self.accent = next(&self.accent, ACCENTS.to_vec()),
            2 => self.english = !self.english,
            3 => self.bottom = !self.bottom,
            4 => self.font = next(&self.font, FONTS.iter().map(String::as_str).collect()),
            5 => {
                self.size = match (self.size, delta) {
                    (0, 1) => 6,
                    (0, -1) => 48,
                    (48, 1) | (6, -1) => 0,
                    (n, d) => n.saturating_add_signed(d as i8),
                }
            }
            6..=10 => self.agents.cycle(row - 6, delta),
            _ => (),
        }
    }
}

#[test]
fn roundtrip() -> Result<()> {
    let root = tempfile::tempdir()?;
    let mut profile = trama_storage::Profile::open(root.path())?;
    let data =
        json!({"shell_layout":"other","theme":"custom","font_size":49,"accent":"blue","tool":"pi"});
    profile.save(data.as_object().unwrap().clone())?;
    let mut app = Workspace::new(profile, root.path().into())?;
    let mut prefs = Settings::load(app.profile.settings());
    let mut expected = Settings::load(&Map::new());
    if expected.agents.available.contains(&"pi") {
        expected.agents.selected = ["pi"; 4]
    }
    assert_eq!(prefs, expected);
    for i in 0..6 {
        prefs.cycle(i, 1)
    }
    assert_eq!(prefs.size, 6);
    prefs.accent = "#12AB34".into();
    prefs.save(&mut app)?;
    drop(app);
    let profile = trama_storage::Profile::open(root.path())?;
    assert_eq!(profile.settings()["tool"], "pi");
    assert_eq!(Settings::load(profile.settings()), prefs);
    Ok(())
}

#[cfg(feature = "gpui")]
#[test]
fn activity_map_remembers_both_states() -> Result<()> {
    let root = tempfile::tempdir()?;
    let mut profile = Profile::open(root.path())?;
    assert!(!activity_map_collapsed(&profile));
    toggle_activity_map(&mut profile)?;
    drop(profile);

    let mut profile = Profile::open(root.path())?;
    assert!(activity_map_collapsed(&profile));
    toggle_activity_map(&mut profile)?;
    drop(profile);

    assert!(!activity_map_collapsed(&Profile::open(root.path())?));
    Ok(())
}
