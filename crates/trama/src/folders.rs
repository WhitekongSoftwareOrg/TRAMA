use std::{
    io,
    path::{Path, PathBuf},
};

/// La búsqueda solo enumera el directorio visible. Una ruta pegada puede cambiar la raíz.
pub struct Folders {
    pub base: PathBuf,
    pub hidden: bool,
    pub query: String,
    pub matches: Vec<PathBuf>,
    pub selected: usize,
    listed: Option<PathBuf>,
    children: Vec<PathBuf>,
}

impl Folders {
    pub fn new(base: PathBuf) -> Self {
        Self {
            base,
            hidden: false,
            query: String::new(),
            matches: vec![],
            selected: 0,
            listed: None,
            children: vec![],
        }
    }

    pub fn navigate(&mut self, path: &Path) -> io::Result<()> {
        let path = path.canonicalize()?;
        path.read_dir()?;
        self.base = path;
        self.query.clear();
        self.listed = None;
        self.filter()
    }

    pub fn invalidate(&mut self) {
        self.listed = None;
    }
    pub fn filter(&mut self) -> io::Result<()> {
        self.matches.clear();
        self.selected = 0;
        let query = self.query.trim();
        let path = if query == "~" || query.starts_with("~/") {
            std::env::home_dir()
                .unwrap_or_else(|| self.base.clone())
                .join(query.strip_prefix("~/").unwrap_or(""))
        } else {
            self.base.join(query)
        };
        let (dir, needle) = if query.is_empty()
            || query.ends_with('/')
            || matches!(query.rsplit('/').next(), Some("." | ".."))
            || query == "~"
        {
            (path.as_path(), String::new())
        } else {
            (
                path.parent().unwrap_or(&self.base),
                path.file_name()
                    .unwrap_or_default()
                    .to_string_lossy()
                    .to_lowercase(),
            )
        };
        if self.listed.as_deref() != Some(dir) {
            self.children = dir
                .read_dir()?
                .flatten()
                .map(|e| e.path())
                .filter(|p| p.is_dir())
                .collect();
            self.children.sort_by_cached_key(|p| name(p).to_lowercase());
            self.listed = Some(dir.to_owned());
        }
        if needle.is_empty() {
            self.matches.push(dir.to_owned())
        }
        let mut partial = Vec::new();
        for path in &self.children {
            let label = name(path).to_lowercase();
            if !self.hidden && label.starts_with('.') && !needle.starts_with('.') {
                continue;
            }
            if label == needle {
                self.matches.insert(0, path.clone())
            } else if label.starts_with(&needle) {
                self.matches.push(path.clone())
            } else if label.contains(&needle) {
                partial.push(path.clone())
            }
        }
        self.matches.extend(partial);
        Ok(())
    }

    pub fn step(&mut self, delta: isize) {
        self.selected = self
            .selected
            .saturating_add_signed(delta)
            .min(self.matches.len().saturating_sub(1));
    }

    pub fn choice(&self) -> Option<PathBuf> {
        self.matches.get(self.selected).cloned()
    }
}
pub fn name(path: &Path) -> String {
    path.file_name()
        .unwrap_or(path.as_os_str())
        .to_string_lossy()
        .into_owned()
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn search_and_navigate() -> io::Result<()> {
        let root = tempfile::tempdir()?;
        for dir in ["Mi Proyecto", "otros", "proyecto viejo", ".oculta"] {
            std::fs::create_dir(root.path().join(dir))?;
        }
        std::fs::write(root.path().join("archivo"), "")?;
        let mut folders = Folders::new(root.path().into());
        folders.filter()?;
        assert_eq!(folders.matches.len(), 4);
        folders.query = "PROY".into();
        folders.filter()?;
        assert_eq!(name(&folders.choice().unwrap()), "proyecto viejo");
        folders.step(1);
        folders.navigate(&folders.choice().unwrap())?;
        assert_eq!(name(&folders.base), "Mi Proyecto");
        folders.query = "../.ocu".into();
        folders.filter()?;
        assert_eq!(name(&folders.choice().unwrap()), ".oculta");
        folders.query = root.path().join("otros").display().to_string();
        folders.filter()?;
        assert_eq!(name(&folders.choice().unwrap()), "otros");
        std::fs::create_dir(root.path().join("Lumbre"))?;
        std::fs::write(root.path().join("Lumbre.txt"), "")?;
        folders.navigate(root.path())?;
        folders.query = "lumbre".into();
        folders.filter()?;
        assert_eq!(folders.matches, [root.path().join("Lumbre")]);
        folders.query = "missing".into();
        folders.filter()?;
        assert!(folders.choice().is_none());
        Ok(())
    }
}
