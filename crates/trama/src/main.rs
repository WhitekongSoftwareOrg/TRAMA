mod activity;
mod agent;
mod base;
mod branches;
mod clients;
mod clone;
mod completion;
mod connections;
mod deletion;
#[cfg(feature = "gtk-reference")]
mod desktop;
mod differences;
mod explorer;
mod folders;
#[cfg(feature = "gpui")]
mod gpui_view;
mod history;
#[cfg(feature = "gpui")]
mod integration;
mod inventory;
mod jobs;
mod mux;
mod planning;
mod preview;
mod publication;
#[cfg(feature = "gtk-reference")]
mod reader;
mod scenes;
mod services;
mod sessions;
mod settings;
mod shell;
mod status;
mod terminal;
mod web;
mod workspace;

use std::{env, io::IsTerminal};
use trama_storage::{Profile, Result, directory};
use workspace::Workspace;

#[derive(Debug, PartialEq)]
enum Mode {
    Desktop,
    Terminal,
    Version,
    Automation,
}

fn mode(args: &[String], graphical: bool) -> Result<Mode> {
    Ok(match args {
        [] if graphical => Mode::Desktop,
        [] => Mode::Terminal,
        [arg] if arg == "--desktop" => Mode::Desktop,
        [arg] if arg == "--terminal" => Mode::Terminal,
        [arg] if arg == "--version" => Mode::Version,
        [arg, ..] if matches!(arg.as_str(), "agent" | "jobs" | "mcp") => Mode::Automation,
        _ => return Err("Uso: trama [--desktop | --terminal | --version]".into()),
    })
}

fn main() -> Result<()> {
    let graphical = ["DISPLAY", "WAYLAND_DISPLAY"]
        .iter()
        .any(|key| env::var_os(key).is_some_and(|s| !s.is_empty()));
    let args: Vec<_> = env::args().skip(1).collect();
    if let [cmd, name, folder] = args.as_slice()
        && cmd == "--agy-status"
    {
        let _ = sessions::capture(name, folder);
        return Ok(());
    }
    if let [cmd, server] = args.as_slice()
        && cmd == "--mux"
    {
        return mux::serve(server);
    }
    if let [cmd, server, name] = args.as_slice()
        && cmd == "--mux-attach"
    {
        return mux::attach_tty(server, name);
    }
    if args.len() >= 3 && args[0] == "--mux-ctl" {
        return mux::ctl(&args[1], &args[2..]);
    }
    if let [cmd, home] = args.as_slice()
        && cmd == "--scheduler"
        && env::var_os("TRAMA_MUX_SESSION").as_deref() == Some(std::ffi::OsStr::new("scheduler"))
    {
        return jobs::scheduler(std::path::Path::new(home));
    }
    let choice = mode(&args, graphical)?;
    match choice {
        Mode::Version => {
            println!("Trama {}", env!("CARGO_PKG_VERSION"));
            Ok(())
        }
        Mode::Automation if args[0] == "agent" => std::process::exit(agent::run(&args[1..])),
        Mode::Automation => jobs::run(&args),
        Mode::Desktop | Mode::Terminal => {
            if choice == Mode::Desktop {
                if !graphical {
                    return Err("Se necesita una sesión gráfica".into());
                }
            } else if !std::io::stdin().is_terminal() || !std::io::stdout().is_terminal() {
                return Err("Se necesita una terminal interactiva".into());
            }
            let mut profile = Profile::open(&directory()?)?;
            jobs::recover(&mut profile)?;
            let mut app = Workspace::new(profile, env::current_dir()?)?;
            if choice == Mode::Terminal || cfg!(feature = "gpui") {
                app.restore_sessions()?
            }
            if choice == Mode::Desktop {
                #[cfg(feature = "gpui")]
                if !cfg!(feature = "gtk-reference")
                    || env::var("TRAMA_DESKTOP").as_deref() != Ok("gtk")
                {
                    return gpui_view::run(app);
                }
                #[cfg(feature = "gtk-reference")]
                {
                    gtk::init()?;
                    desktop::run(app)
                }
                #[cfg(not(feature = "gtk-reference"))]
                Err("Esta compilación no incluye una interfaz gráfica".into())
            } else {
                terminal::run(app)
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn startup() -> Result<()> {
        for graphical in [false, true] {
            assert_eq!(
                mode(&[], graphical)?,
                if graphical {
                    Mode::Desktop
                } else {
                    Mode::Terminal
                }
            );
            assert_eq!(mode(&["--terminal".into()], graphical)?, Mode::Terminal);
            assert_eq!(mode(&["--desktop".into()], graphical)?, Mode::Desktop);
            for command in ["jobs", "agent", "mcp"] {
                assert_eq!(mode(&[command.into()], graphical)?, Mode::Automation);
            }
        }
        Ok(())
    }
}
