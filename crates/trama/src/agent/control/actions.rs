use super::*;

pub(super) fn save(app: &mut Workspace, args: &Value) -> std::result::Result<Value, &'static str> {
    let mut data = app.profile.settings().clone();
    let fields = args.as_object().ok_or("invalid")?;
    let choices = crate::clients::Choices::load(&data);
    for (key, value) in fields {
        let raw = value.as_str().unwrap_or_default();
        let valid = match key.as_str() {
            "accent" => crate::settings::valid(raw),
            "font" => crate::settings::FONTS.iter().any(|f| f == raw),
            "font_size" => matches!(value.as_u64(), Some(0 | 6..=48)),
            "tool" | "planning_tool" | "development_tool" | "conflict_tool" => {
                choices.available.contains(&raw)
            }
            "language" | "shell_layout" | "full_permissions" => true,
            _ => false,
        };
        if !valid {
            return Err("invalid");
        }
        if key == "tool" && data.get(key) != Some(value) {
            data.insert("free_tool".into(), value.clone());
        }
        data.insert(key.clone(), value.clone());
    }
    app.profile.save(data).map_err(|_| "failed")?;
    app.english = app
        .profile
        .settings()
        .get("language")
        .is_some_and(|s| s == "en");
    for t in &app.tabs {
        t.borrow_mut().english = app.english
    }
    Ok(args.clone())
}

pub(super) fn files(
    p: &mut crate::workspace::Project,
    name: &str,
    args: &Value,
) -> std::result::Result<Value, &'static str> {
    let original = args["root"] == "project";
    let root = if original {
        &p.path
    } else {
        p.worktree().ok_or("target")?
    }
    .to_owned();
    if root.canonicalize().ok().as_ref() != Some(&root) {
        return Err("target");
    }
    let mut path = None;
    if let Some(raw) = args["path"].as_str() {
        let rel = Path::new(raw);
        if rel
            .components()
            .any(|c| !matches!(c,std::path::Component::Normal(n) if n!=".git"))
        {
            return Err("invalid");
        }
        let file = root.join(rel);
        if file.canonicalize().ok().as_ref() != Some(&file) || file == root {
            return Err("target");
        }
        if name == "files.expand" && !file.is_dir() {
            return Err("target");
        }
        path = Some(file);
    }
    p.files.original = original;
    p.files.visible = true;
    p.refresh_files();
    let tree = &mut p.files;
    if let Some(path) = path {
        if name == "file.open" {
            let mut child = std::process::Command::new("xdg-open")
                .arg(path)
                .spawn()
                .map_err(|_| "failed")?;
            thread::spawn(move || {
                let _ = child.wait();
            });
            return Ok(json!({"opened":true}));
        }
        if args["expanded"] == true {
            tree.expanded.insert(path);
        } else {
            tree.expanded.remove(&path);
        }
        tree.load(&root)
    }
    let relative = |path: &PathBuf| {
        path.strip_prefix(&root)
            .unwrap()
            .to_string_lossy()
            .to_string()
    };
    let paths = tree
        .rows
        .iter()
        .map(|(p, _)| relative(p))
        .collect::<Vec<_>>();
    let expanded = tree
        .rows
        .iter()
        .filter(|(p, _)| tree.expanded.contains(p))
        .map(|(p, _)| relative(p))
        .collect::<Vec<_>>();
    Ok(json!({"root":args["root"],"paths":paths,"expanded":expanded}))
}
