"""Ejecuta la referencia anterior sin heredar credenciales ni sockets."""
from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROVIDERS = ("codex", "claude", "pi", "opencode", "agy", "tailscale", "gh", "glab", "docker")


@contextmanager
def profile(*, rust_agent=False):
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".ref-") as directory:
        home = Path(directory)
        tools = home / "bin"
        tools.mkdir()
        for tool in PROVIDERS:
            fake = tools / tool
            fake.write_text('#!/bin/sh\nprintf "%s\\n" "${0##*/}" "$@"\n')
            fake.chmod(0o700)
        env = dict(HOME=directory, XDG_DATA_HOME=str(home / "data"), TMUX_TMPDIR=directory,
                   TMPDIR=directory, PATH=f"{tools}:/usr/bin", PYTHONPATH=f"{ROOT}:{ROOT}/tests",
                   TRAMA_TEST_TMUX="1", GIT_CONFIG_NOSYSTEM="1", LANG="C.UTF-8", TERM="xterm-256color")
        # No dejar que Git descubra el remoto del clon desde un proyecto de prueba.
        env["GIT_CEILING_DIRECTORIES"] = directory
        if rust_agent:
            # La referencia invoca ROOT/trama, incluso con PATH=/usr/bin.
            # Probar el binario sin pasar por el compilador ni el lanzador del clon.
            for name in ("panel", "tests", "docs"):
                shutil.copytree(ROOT / name, home / name, ignore=shutil.ignore_patterns("__pycache__"))
            (home / "trama").symlink_to(ROOT / "target/debug/trama")
            env["PYTHONPATH"] = f"{home}:{home}/tests"

        def run(*cmd, **kwargs):
            return subprocess.check_output(cmd, cwd=home, env=env, text=True, **kwargs)
        run("git", "config", "--global", "user.name", "Referencia")
        run("git", "config", "--global", "user.email", "test@example.invalid")
        for repo in ("alpha", "beta"):
            run("git", "init", "-q", "-b", "main", repo)
        tmux = ("tmux", "-L", "ref", "-f", "/dev/null")
        run(*tmux, "new-session", "-ds", "reference", "sleep 600")
        try:
            yield home, run
        finally:
            run(*tmux, "kill-server")


def snapshot():
    with profile() as (home, run):
        settings = run(sys.executable, "-c", """
from pathlib import Path
import json, os
from panel.preferences import Preferences
from panel.agents import Store
home = Path(os.environ["XDG_DATA_HOME"]) / "trama"
store = Store(home)
for project in ("alpha", "beta"):
    store.add(Path.cwd() / project)
    store.set_base_ref(Path.cwd() / project, "main")
Preferences(language="en", tool="pi").save(home)
print(json.dumps([[(str(p), store.base_ref(p)) for p in store.projects()],
                  vars(Preferences.load(home)), store.db.execute("PRAGMA integrity_check").fetchone()]))
store.db.close()
""")
        guide = json.loads(run(sys.executable, "-m", "panel", "agent", "help"))
        return dict(version=run(sys.executable, "-m", "panel", "--version").strip(),
                    profile=json.loads(settings.replace(str(home), "$HOME")), guide=guide["data"],
                    sessions=run("tmux", "-L", "ref", "ls", "-F", "#{session_name}").splitlines(),
                    providers=[run(tool, "--version").splitlines() for tool in PROVIDERS])


if __name__ == "__main__":
    if sys.argv[1:] == ["--rust-agent"]:
        with profile(rust_agent=True) as (_, run):
            print(run(sys.executable, "-m", "unittest", "test_agent_control"))
    elif sys.argv[1:]:
        with profile() as (_, run):
            print(run(sys.executable, "-m", "unittest", *sys.argv[1:]))
    else:
        first = snapshot()
        if first != snapshot():
            raise SystemExit("Resultados de referencia distintos")
        print(json.dumps(first, ensure_ascii=False))
