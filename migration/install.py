"""Ensayo explícito de actualización del paquete, en un HOME desechable."""
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import time
from contextlib import closing
from migration.reference import ROOT


def main():
    with tempfile.TemporaryDirectory(dir=ROOT,prefix=".pkg-") as directory:
        home=Path(directory)
        data=home/"data"
        profile=data/"trama"
        profile.mkdir(parents=True)
        env={k:os.environ[k] for k in ("PATH","CARGO_HOME","RUSTUP_HOME","LD_LIBRARY_PATH","PKG_CONFIG_PATH","DISPLAY","XAUTHORITY","CARGO_BUILD_JOBS") if k in os.environ}
        env.update(HOME=directory, XDG_DATA_HOME=str(data), TRAMA_MUX_DIR=directory,
                   OPENSPEC_TELEMETRY="0",LANG="C.UTF-8",npm_config_cache=str(ROOT/"target/npm-cache"))
        installer=ROOT/"scripts/install.sh"
        def run(*args,code=0,environment=env):
            result=subprocess.run(args,env=environment,cwd=home,capture_output=True,text=True,timeout=240)
            assert result.returncode==code,(args,result.stdout[-300:],result.stderr[-1100:])
            return result
        no_cargo=env|{"PATH":"/usr/bin"}
        assert "Cargo" in run(ROOT/"trama","--rust","--version",code=1,environment=no_cargo).stderr
        app=home/".local/opt/trama"
        app.mkdir(parents=True)
        unrelated=app/"trama"
        unrelated.write_text("#!/bin/sh\necho previous\n")
        unrelated.chmod(0o755)
        run(installer,"--rust",code=1)
        assert not (app/".trama-install").exists()
        (app/".trama-install").touch()
        bin=home/".local/bin/trama"
        bin.parent.mkdir()
        bin.symlink_to(home/"foreign")
        run(installer,"--rust",code=1)
        assert bin.readlink()==home/"foreign"
        bin.unlink()
        bin.symlink_to(app/"trama")
        entry=data/"applications/trama.desktop"
        entry.parent.mkdir()
        desktop=(ROOT/"desktop/trama.desktop").read_text().replace("Exec=trama --desktop",f'Exec="{bin}" --desktop')
        entry.write_text(desktop)
        profile.joinpath("settings.json").write_text('{"language":"es","tool":"pi"}')
        tree=profile/"worktrees/spec"
        tree.mkdir(parents=True)
        run("git","init","-q",tree)
        (tree/"file").write_text("staged")
        run("git","-C",tree,"add","file")
        (tree/"file").write_text("work in progress")
        with closing(sqlite3.connect(profile/"trama.db")) as db,db:
            db.executescript((ROOT/"crates/storage/src/schema.sql").read_text()+(ROOT/"crates/storage/src/jobs.sql").read_text())
            db.execute("INSERT INTO projects VALUES(?)",(str(tree),))
            db.execute("INSERT INTO jobs VALUES('job','once','example',?,'pi','2020',NULL,NULL)",(str(tree),))
            db.execute("INSERT INTO job_attempts VALUES('job','2020','2020','2020',42,NULL,NULL)")
        def snapshot():
            with closing(sqlite3.connect(profile/"trama.db")) as db:
                return (list(db.iterdump()),[(str(p),p.stat().st_mode,p.read_bytes()) for p in (tree/".git/index",tree/"file",profile/"settings.json")])
        before=snapshot()
        assert run(ROOT/"trama","--version").stdout.strip()=="Trama 1.0.13"
        run(installer)
        run("desktop-file-validate",entry)
        assert "TryExec=foot" not in entry.read_text()
        assert (data/"icons/hicolor/512x512/apps/trama.png").stat().st_size>100
        assert not (app/".venv").exists()
        with bin.open("rb") as installed:
            assert installed.read(4) == b"\x7fELF"
        assert (app/"heroicons/LICENSE").is_file()
        assert "Terminal=false" in entry.read_text()
        assert run(bin,"--version",environment=no_cargo).stdout.startswith("Trama ")
        assert run(bin,"agent","help",environment=no_cargo).stdout.startswith("{")
        for args in (["--desktop"], []):
            proc=subprocess.Popen([bin,*args],env=no_cargo,cwd=home)
            try:
                win=run(shutil.which("xdotool"),"search","--sync","--onlyvisible","--name","^Trama$").stdout.strip()
                run(shutil.which("xdotool"),"windowfocus",win)
                time.sleep(.45)
                run(shutil.which("xdotool"),"key","F10")
                assert proc.wait(timeout=6)==0
            finally:
                proc.kill()
                proc.wait()
            assert before==snapshot()
        if os.environ.get("TRAMA_CLEAN_TEST") == "1":
            from migration.clean import check
            check(app,home)
        run(installer,"--rollback-rust")
        assert run(bin).stdout=="previous\n"
        assert entry.read_text()==desktop
        assert before==snapshot()
        print("OK · actualización, dos aperturas y reversión")


if __name__=="__main__":
    main()
