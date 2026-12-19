"""Pruebas nativas adicionales para el ejecutable construido solo con GPUI."""
import os
import shutil
import sqlite3
import subprocess
import time
import unittest
from contextlib import closing

from migration import test_tabs


class Projects(unittest.TestCase):
    def setUp(self):
        self.route = test_tabs.Tabs()
        self.addCleanup(self.route.doCleanups)
        self.route.setUp()
        libraries = subprocess.check_output(["ldd", self.route.command], text=True)
        for lib in ("libgtk-4", "libvte", "not found"):
            self.assertNotIn(lib, libraries)

    def test_existing_destination(self):
        t = self.route
        occupied = t.second / "original"
        occupied.write_text("conservar")
        source = t.home / "Brisa.git"
        subprocess.run(["git", "init", "--bare", "-q", source], check=True, env=t.env)
        child, xdo, win, title = t.desktop()
        xdo("key", "ctrl+shift+o")
        title("Clonar repositorio")
        subprocess.run([shutil.which("xclip"), "-selection", "clipboard"],
                       input=source.as_uri().encode(), env=t.env, check=True)
        xdo("key", "ctrl+v", "Return")
        time.sleep(.35)
        title("Clonar repositorio")
        self.assertEqual(occupied.read_text(), "conservar")
        self.assertFalse((t.second / ".git").exists())
        xdo("key", "Escape")
        title("Trama")
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_files(self):
        t = self.route
        opener = t.home / "xdg-open"
        opener.write_text('#!/bin/sh\nprintf "%s\\n" "$1" >> "$HOME/links"\n')
        opener.chmod(0o700)
        t.env["PATH"] = str(t.home) + os.pathsep + t.env["PATH"]
        for path in (t.first, t.second):
            (path / "local.md").write_text("archivo")
        child, xdo, win, title = t.desktop()
        with closing(sqlite3.connect(t.home / "data/trama/trama.db")) as db, db:
            db.execute("INSERT INTO branches(name, project, origin, folder) VALUES('spec/azul',?,'changes/azul',?)",
                       (str(t.second), str(t.first)))
        xdo("type", "brisa")
        xdo("key", "Return")
        title("Brisa — Trama")
        xdo("windowsize", win, "490", "360")
        result = t.home / "links"
        expected = []
        for keys, folder in [(("F7",), t.first), (("alt+2", "alt+2"), t.second), (("alt+1",), t.first)]:
            xdo("key", *keys, "Down", "Return")
            title("local.md — Trama")
            self.assertEqual(result.read_text().splitlines() if result.exists() else [],expected)
            xdo("key","ctrl+a")
            xdo("type","guardado")
            xdo("key","ctrl+s","ctrl+w")
            title("Brisa — Trama")
            self.assertEqual((folder/"local.md").read_text(),"guardado")
            xdo("key","alt+Return")
            expected.append(str(folder / "local.md"))
            for _ in range(60):
                if result.exists() and result.read_text().splitlines() == expected:
                    break
                time.sleep(.05)
            self.assertEqual(result.read_text().splitlines(), expected)
        xdo("key", "F2", "Right", "ctrl+y")
        self.assertEqual(subprocess.check_output([shutil.which("xclip"), "-selection", "clipboard", "-o"],
                                                 env=t.env, timeout=3), b"XXXXX")
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_integrated_viewer(self):
        t = self.route
        opener = t.home / "xdg-open"
        opener.write_text('#!/bin/sh\nprintf "%s\\n" "$1" >> "$HOME/links"\n')
        opener.chmod(0o700)
        t.env["PATH"] = str(t.home) + os.pathsep + t.env["PATH"]
        text = t.second / "a.rs"
        text.write_text("fn main() {}")
        subprocess.run(["convert", "-size", "48x32", "xc:red", t.second/"b.png"],check=True)
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=320x200:r=20:d=6","-c:v","mpeg4",t.second/"c.mp4"],check=True)
        (t.second/"d.bin").write_bytes(b"\x00\xff")
        child,xdo,win,title=t.desktop()
        xdo("type","brisa")
        xdo("key","Return")
        title("Brisa — Trama")
        xdo("windowsize",win,"900","540")
        xdo("key","F7")
        def wait_for_folder(expanded):
            # El icono de changes aparece al expandir openspec y desaparece al contraerlo.
            for _ in range(45):
                rgb = subprocess.check_output(["import", "-window", win, "-crop",
                                               "70x62+342+177", "-depth", "8", "rgb:-"])
                colors = list(zip(*[iter(rgb)]*3))
                def folder(row):
                    return sum(r > 195 and g > 120 and b < 140
                               for r, g, b in colors[row*70:(row+28)*70]) > 8
                if folder(0) and folder(34) == expanded:
                    return
                time.sleep(.08)
            self.fail(f"Estado inesperado del árbol de archivos, expansión esperada {expanded}")

        def click(y):
            xdo("mousemove","--window",win,"406",str(y),"click","1")

        wait_for_folder(False)
        click(192)
        wait_for_folder(True)
        click(192)
        wait_for_folder(False)
        click(226)
        title("a.rs — Trama")
        xdo("key","ctrl+a")
        xdo("type","draft")
        text.write_text("external")
        xdo("key","ctrl+s","F10")
        title("a.rs — Trama")
        xdo("key","ctrl+d")
        title("Brisa — Trama")
        self.assertEqual(text.read_text(),"external")
        def pixels():
            return subprocess.check_output(["import","-window",win,"-crop","120x80+675+285","-depth","8","rgb:-"])
        xdo("key","Down","Return")
        title("b.png — Trama")
        time.sleep(.3)
        self.assertGreater(pixels().count(bytes([255,0,0])),5000)
        xdo("key","Escape","Down","Return")
        title("c.mp4 — Trama")
        time.sleep(.8)
        first=pixels()
        time.sleep(.4)
        self.assertTrue(first!=pixels())
        xdo("key","space")
        time.sleep(.3)
        paused=pixels()
        time.sleep(.3)
        self.assertTrue(pixels()==paused)
        self.assertFalse((t.home/"links").exists())
        xdo("key","Escape","Down","Return")
        time.sleep(.3)
        self.assertEqual((t.home/"links").read_text().splitlines(),[str(t.second/"d.bin")])
        xdo("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_tab_menus(self):
        t=self.route
        opener=t.home/"xdg-open"
        opener.write_text('#!/bin/sh\nprintf "%s\\n" "$1" >> "$HOME/opened"\n')
        opener.chmod(0o700)
        t.env["PATH"]=str(t.home)+os.pathsep+t.env["PATH"]
        folder=t.second/"src"
        folder.mkdir()
        (folder/"a.rs").write_text("one")
        (folder/"b.rs").write_text("two")
        child,x,win,title=t.desktop()
        x("windowsize",win,"1160","740")
        def click(a,b,button=1):
            x("mousemove","--window",win,str(a),str(b),"click",str(button))
            time.sleep(.32)
        x("type","gru")
        x("key","Right")
        x("type","umb")
        x("key","Return")
        title("Lumbre — Trama")
        t.wait_for_tabs(win)
        x("key","ctrl+t")
        title("Trama")
        x("type","../bri")
        x("key","Return")
        title("Brisa — Trama")
        t.wait_for_tabs(win)
        x("mousemove","--window",win,"251","22","mousedown","1")
        for a in (233,148):
            x("mousemove","--window",win,str(a),"22")
            time.sleep(.25)
        x("mouseup","1")
        time.sleep(.3)
        click(148,22,3)
        click(219,102)
        self.assertEqual((t.home/"opened").read_text().splitlines(),[str(t.second)])
        click(148,22,3)
        click(201,68)
        x("key","ctrl+Next")
        title("Brisa — Trama")
        x("key","F7","Down","Return","Down","Return")
        title("a.rs — Trama")
        time.sleep(.4)
        click(395,68,3)
        click(450,148)
        self.assertEqual((t.home/"opened").read_text().splitlines(),[str(t.second),str(folder)])
        x("key","F7","Down","Return")
        title("b.rs — Trama")
        x("key","ctrl+a")
        x("type","draft")
        click(395,68,3)
        click(450,113)
        title("a.rs — Trama")
        click(465,68)
        title("b.rs — Trama")
        x("key","ctrl+s")
        time.sleep(.3)
        self.assertEqual((folder/"b.rs").read_text(),"draft")
        click(395,68,3)
        click(450,113)
        title("a.rs — Trama")
        click(395,68,2)
        title("Brisa — Trama")
        click(148,22,2)
        title("Trama")
        x("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_inner_tabs_and_panels(self):
        t = self.route
        (t.second/"app.py").write_text("import sys\n\ndef hello(name: str):\n    # Example\n    print('Hello', name, 245)\n\nhello('Trama')\n")
        child,x,win,title = t.desktop()
        x("windowsize",win,"1160","740")
        x("type","brisa")
        x("key","Return")
        title("Brisa — Trama")
        t.wait_for_tabs(win)

        def crop(area):
            return subprocess.check_output(["import","-window",win,"-crop",area,"-depth","8","rgb:-"])

        def drag(a,b,y):
            x("mousemove","--window",win,str(a),str(y),"mousedown","1")
            for pos in (a+(13 if b>a else -13),b):
                x("mousemove","--window",win,str(pos),str(y))
                time.sleep(.2)
            x("mouseup","1")
            time.sleep(.25)

        before = crop("20x20+12+283")
        x("mousemove","--window",win,"157","189","click","1")
        time.sleep(.35)
        self.assertLess(sum(crop("20x20+12+283")),sum(before)*.75)
        self.assertEqual(crop("1x100+240+310"),crop("1x100+919+310"))
        x("key","Escape","F7","Down","Return")
        title("app.py — Trama")
        for _ in range(45):
            rgb = crop("300x65+630+255")
            green = sum(g>140 and r<.86*g and b<.8*g for r,g,b in zip(*[iter(rgb)]*3))
            if green>60:
                break
            time.sleep(.08)
        self.assertGreater(green,60)
        active = bytes.fromhex("60adff")
        self.assertEqual(crop("1x1+425+52"),active)
        editor=crop("1x40+599+340")
        drag(566,639,350)
        self.assertNotEqual(crop("1x40+599+340"),editor)
        drag(410,340,68)
        self.assertEqual(crop("1x1+340+52"),active)
        x("mousemove","--window",win,"394","70","click","1")
        title("Brisa — Trama")
        x("key","F7")
        time.sleep(.4)
        left,right = crop("1x40+338+340"),crop("1x40+869+340")
        drag(313,385,350)
        drag(914,850,350)
        self.assertNotEqual(crop("1x40+338+340"),left)
        self.assertNotEqual(crop("1x40+869+340"),right)
        x("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_file_tabs_by_spec(self):
        t = self.route
        other = t.second / "openspec/changes/verde"
        other.mkdir()
        (other / "proposal.md").write_text("Verde")
        for root in (t.first, t.second):
            (root/"a.rs").write_text("one")
            (root/"b.rs").write_text("two")
        child,xdo,win,title = t.desktop()
        with closing(sqlite3.connect(t.home / "data/trama/trama.db")) as db, db:
            db.execute("INSERT INTO branches(name, project, origin, folder, tree, base) VALUES('spec/azul',?,'changes/azul',?,?,?)",
                       (str(t.second), str(t.first), str(t.first), "0"*40))
        xdo("type","brisa")
        xdo("key","Return")
        title("Brisa — Trama")
        xdo("windowsize",win,"1160","740")
        t.wait_for_tabs(win)
        def click(x,y):
            xdo("mousemove","--window",win,str(x),str(y),"click","1")
            time.sleep(.25)
        xdo("key","F7","Down","Return")
        title("a.rs — Trama")
        xdo("key","ctrl+a")
        xdo("type","first draft")
        xdo("key","F7","Down","Return")
        title("b.rs — Trama")
        xdo("key","ctrl+a")
        xdo("type","second draft")
        click(123,330)
        title("Brisa — Trama")
        xdo("key","F7","Down","Return")
        title("a.rs — Trama")
        xdo("key","ctrl+a")
        xdo("type","green")
        xdo("key","ctrl+s")
        time.sleep(.3)
        self.assertEqual((t.second/"a.rs").read_text(),"green")
        self.assertEqual((t.first/"a.rs").read_text(),"one")
        click(123,250)
        title("b.rs — Trama")
        xdo("key","ctrl+s")
        time.sleep(.25)
        self.assertEqual((t.first/"b.rs").read_text(),"second draft")
        click(439,67)
        title("a.rs — Trama")
        xdo("key","ctrl+s")
        time.sleep(.25)
        self.assertEqual((t.first/"a.rs").read_text(),"first draft")
        self.assertEqual((t.second/"b.rs").read_text(),"two")
        xdo("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_activity_panels(self):
        t=self.route
        for n in range(20):
            path=t.second/"openspec/changes"/f"diseno-{n:02}"
            path.mkdir()
            (path/"proposal.md").write_text(f"proposal-{n}")
            (path/"tasks.md").write_text("- [x] Preparar\n- [ ] Verificar")
        child,xdo,win,title=t.desktop()
        xdo("type","brisa")
        xdo("key","Return")
        title("Brisa — Trama")
        xdo("windowsize",win,"1160","740")
        time.sleep(.5)
        def crop(region):
            return subprocess.check_output(["import","-window",win,"-crop",region,"rgb:-"])
        def click(x,y,button=1):
            xdo("mousemove","--window",win,str(x),str(y),"click",str(button))
            time.sleep(.2)
        t.wait_for_tabs(win)
        original=crop("215x40+30+695")
        before=crop("260x240+20+265")
        state=crop("210x290+930+145")
        click(145,410,5)
        self.assertTrue(before!=crop("260x240+20+265"))
        self.assertTrue(original==crop("215x40+30+695"))
        click(57,675)
        xdo("key","ctrl+y")
        self.assertEqual(subprocess.check_output(["xclip","-selection","clipboard","-o"]),b"proposal-0")
        self.assertTrue(state!=crop("210x290+930+145"))
        click(683,270)
        xdo("key","ctrl+a")
        xdo("type","inline")
        click(39,675)
        click(57,675)
        click(683,270)
        xdo("key","ctrl+s")
        time.sleep(.35)
        self.assertEqual((t.second/"openspec/changes/diseno-00/proposal.md").read_text(),"inline")
        xdo("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_shortcuts(self):
        import json
        t = self.route
        settings = t.home / "data/trama/settings.json"
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text(json.dumps({"language": getattr(self, "language", "es")}))
        child, x, win, title = t.desktop()
        x("windowsize", win, "1160", "740")
        x("type", "brisa")
        x("key", "Return")
        title("Brisa — Trama")
        t.wait_for_tabs(win)

        def click(a,b):
            x("mousemove","--window",win,str(a),str(b),"click","1")
            time.sleep(.5)

        def crop(area):
            return subprocess.check_output(["import","-window",win,"-crop",area,"-depth","8","rgb:-"])

        click(430, 270)
        x("key","ctrl+a")
        x("type","draft")
        original = crop("1x1+150+6")
        click(1110, 727)
        self.assertLess(sum(crop("1x1+150+6")),sum(original)/2)
        first = crop("450x210+300+190")
        x("mousemove","--window",win,"510","310","click","--repeat","6","5")
        time.sleep(.6)
        self.assertNotEqual(first, crop("450x210+300+190"))
        x("key","Escape")
        time.sleep(.35)
        self.assertEqual(original,crop("1x1+150+6"))
        x("type","more")
        x("key","ctrl+s")
        time.sleep(.4)
        self.assertEqual((t.second/"openspec/changes/azul/proposal.md").read_text(),"draftmore")
        click(1110, 727)
        click(868, 105)
        self.assertEqual(original,crop("1x1+150+6"))
        x("key","F10")
        self.assertEqual(child.wait(timeout=6),0)

    def test_kit_controls(self):
        import json
        t = self.route
        en = getattr(self, "language", "es") == "en"
        settings = t.home / "data/trama/settings.json"
        if en:
            settings.parent.mkdir(parents=True, exist_ok=True)
            settings.write_text(json.dumps({"language": "en"}))
        child, x, win, title = t.desktop()
        x("windowsize", win, "1160", "740")
        x("type", "brisa")
        x("key", "Return")
        title("Brisa — Trama")
        t.wait_for_tabs(win)

        def click(a, b):
            x("mousemove", "--window", win, str(a), str(b), "click", "1")
            time.sleep(.35)

        def pixel(a, b):
            return subprocess.check_output(["import", "-window", win, "-crop",
                                            f"1x1+{a}+{b}", "-depth", "8", "rgb:-"])

        click(70, 151)  # Cambios
        selected = pixel(47 if en else 66, 151)
        click(81, 259)  # Trabajando
        self.assertEqual(pixel(47 if en else 66, 259), selected)
        self.assertNotEqual(pixel(15, 259), selected)
        click(32, 151)
        click(477, 202)  # design.md
        x("key", "ctrl+y")
        self.assertEqual(subprocess.check_output(
            [shutil.which("xclip"), "-selection", "clipboard", "-o"], env=t.env, timeout=3), b"YYYYY")
        before = pixel(150, 6)
        x("key", "F9")
        title("Settings" if en else "Ajustes")
        time.sleep(.35)
        self.assertLess(sum(pixel(150, 6)), sum(before) / 2)
        self.assertEqual(pixel(190, 310), pixel(969, 310))
        click(766, 282)  # coral
        click(912, 325)
        click(874, 365 if en else 393)
        click(914, 612)  # Save
        title("Brisa — Trama")
        saved = json.loads((t.home / "data/trama/settings.json").read_text())
        self.assertEqual(saved["language"], "es" if en else "en")
        self.assertEqual(saved["accent"], "#FF8080")
        x("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_landscape_preferences(self):
        import json
        t = self.route
        child, xdo, win, title = t.desktop()

        def banner():
            return subprocess.check_output(
                ["import", "-window", win, "-crop", "500x80+60+90", "rgb:-"],
                env=t.env, timeout=4)

        # X11 announces the window before the first frame reaches the display.
        deadline = time.monotonic() + 4
        first = banner()
        while len(set(first)) <= 20 and time.monotonic() < deadline:
            time.sleep(.08)
            first = banner()
        self.assertGreater(len(set(first)), 20)
        time.sleep(10.2)
        self.assertNotEqual(first, banner())
        xdo("key", "F9", "Right", "Down")
        xdo("type", "123abc")
        xdo("key", "Down", "Right", "Down", "Right", "Down", "Right", "Down", "Right", "ctrl+s")
        title("Trama")
        data = json.loads((t.home / "data/trama/settings.json").read_text())
        self.assertEqual(data["accent"], "#123abc")
        self.assertEqual(data["language"], "en")
        self.assertEqual(data["shell_layout"], "bottom")
        self.assertEqual(data["font_size"], 6)
        self.assertNotEqual(data["theme"], "GitHub Dark")
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_pagination(self):
        t = self.route
        for n in range(103):
            folder = t.second / f"openspec/specs/item-{n:03}"
            folder.mkdir(parents=True)
            (folder / "spec.md").write_text(f"doc {n}")
        child, xdo, win, title = t.desktop()
        xdo("type", "brisa")
        xdo("key", "Return")
        title("Brisa — Trama")
        t.wait_for_tabs(win)
        xdo("key", "alt+3")
        for key, expected in [("Next", b"doc 100"), ("Prior", b"doc 0")]:
            xdo("key", key, "ctrl+y")
            time.sleep(.25)
            self.assertEqual(subprocess.check_output([shutil.which("xclip"), "-selection", "clipboard", "-o"],
                                                     env=t.env, timeout=3), expected)
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_completion(self):
        from tests.test_trama import imported_change
        from migration.reference import ROOT
        t = self.route
        isolated = t.cwd / "Ensayo"
        folder, current = imported_change(isolated)
        t.env.update(PATH=f"{ROOT}/node_modules/.bin:/usr/bin", TMPDIR=str(t.home))
        child, xdo, win, title = t.desktop()
        xdo("type", "ensayo")
        xdo("key", "Return")
        title("Ensayo — Trama")
        xdo("key", "alt+2", "ctrl+k", "ctrl+k")
        for _ in range(250):
            if not folder.exists():
                break
            time.sleep(.08)
        self.assertFalse(folder.exists())
        self.assertEqual(len(list((folder.parent / "archive").glob("*-exportar"))), 1)
        self.assertIn("JSON", current.read_text())
        self.assertIn("Histórico", current.read_text())
        time.sleep(.5)
        xdo("key", "alt+3", "ctrl+f")
        xdo("type", "datos/lista")
        time.sleep(.3)
        xdo("key", "ctrl+y")
        self.assertEqual(subprocess.check_output([shutil.which("xclip"), "-selection", "clipboard", "-o"],
                                                 env=t.env, timeout=3),
                         (isolated / "openspec/specs/datos/lista/spec.md").read_bytes())
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_inventory(self):
        import json
        from migration.reference import ROOT
        from tests.test_baseline import capability
        t = self.route
        fake = t.home / "codex"
        fake.write_text("""#!/bin/sh
set -eu
test "$1 $2 $3 $4 $5" = "--no-daemon exec --sandbox read-only --ephemeral"
test "$7" = --output-schema
test -s "$8"
test "$9" = --output-last-message
cp "$HOME/report.json" "${10}"
""")
        fake.chmod(0o700)
        t.env.update(PATH=f"{t.home}:{ROOT}/node_modules/.bin:/usr/bin", TMPDIR=str(t.home))
        source = t.second / "main.py"
        source.write_text("pass")
        cap = capability("perfil")
        case = cap["requirements"][0]["scenarios"][0]
        case.update(when="WHEN entra THEN ve el perfil", then="")
        report = t.home / "report.json"
        report.write_text(json.dumps({"capabilities": [cap, capability("futuro", "planned"),
                                                      capability("falso", path="../main.py")]}))
        child, xdo, win, title = t.desktop()
        xdo("type", "brisa")
        xdo("key", "Return")
        title("Brisa — Trama")
        xdo("key", "r")
        specs = t.second / "openspec/specs"
        target = specs / "perfil/spec.md"
        for _ in range(120):
            if target.is_file():
                break
            time.sleep(.05)
        self.assertEqual(list(specs.rglob("spec.md")), [target])
        self.assertIn("**WHEN** entra\n- **THEN** ve el perfil", target.read_text())
        self.assertEqual(source.read_text(), "pass")
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

        bad = capability("incompleto")
        bad["requirements"][0]["scenarios"][0]["then"] = ""
        report.write_text(json.dumps({"capabilities": [cap, bad]}))
        (t.first / "main.py").write_text("pass")
        master, _, child, expect = t.terminal()
        os.write(master, b"\x14grupo/Lum\r")
        expect(b"Revisar")
        os.write(master, b"r")
        expect(b"THEN")
        self.assertFalse((t.first / "openspec/specs").exists())
        os.write(master, b"\x1b[21~")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_agent_preparation_failure(self):
        t=self.route
        self.agents()
        tools=t.home/"bin"
        self.fake_worktree(tools)
        (tools/"git").chmod(0o700)
        cli=tools/"openspec"
        cli.write_text("#!/bin/sh\necho 'fixture failure' >&2\nexit 1\n")
        cli.chmod(0o700)
        child,x,win,title=t.desktop()
        x("type","brisa")
        x("key","Return")
        title("Brisa — Trama")
        t.wait_for_tabs(win)
        x("key","d")
        time.sleep(.5)
        rgb=subprocess.check_output(["import","-window",win,"-crop","650x70+316+125","-depth","8","rgb:-"])
        self.assertGreater(rgb.count(bytes.fromhex("49252e")),500)
        self.assertFalse(any((t.home/"data/trama/worktrees").iterdir()))
        self.assertFalse((t.home/"starts").exists())
        x("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_agent_first_branch(self):
        # Direct executable, without an OpenSpec launcher or a pre-existing association.
        t=self.route
        self.agents()
        tools=t.home/"bin"
        self.fake_worktree(tools)
        (tools/"git").chmod(0o700)
        child,x,win,title=t.desktop()
        x("windowsize",win,"1160","740")
        x("type","brisa")
        x("key","Return")
        title("Brisa — Trama")
        t.wait_for_tabs(win)
        x("mousemove","--window",win,"383","155","click","1")
        name,args,folder,*_=self.starts(1)
        self.assertEqual(name,"opencode")
        self.assertIn("--prompt",args)
        self.assertNotEqual(folder,str(t.second))
        with closing(sqlite3.connect(t.home/"data/trama/trama.db")) as db:
            self.assertEqual(db.execute("SELECT folder FROM branches").fetchall(),[(folder,)])
        time.sleep(.45)
        def active():
            return subprocess.check_output(["import","-window",win,"-crop","580x2+369+52","-depth","8","rgb:-"]).count(bytes.fromhex("60adff"))
        self.assertGreater(active(),50)
        x("key","F2")
        time.sleep(.3)
        x("mousemove","--window",win,"753","155","click","1")
        self.assertEqual(self.starts(2)[:3],["opencode",["--auto"],folder])
        time.sleep(.45)
        self.assertGreater(active(),50)
        x("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    @staticmethod
    def fake_worktree(tools):
        (tools / "git").write_text("""#!/bin/sh
set -eu
test "$3" = -C
root=$4
shift 4
case "$1 $2" in
 "config --get") echo example ;;
 "rev-parse --show-toplevel") echo "$root" ;;
 "rev-parse --verify") printf '%040d' 1 ;;
 "symbolic-ref -q") echo refs/heads/main ;;
 "worktree add") mkdir "$7"; echo "$6" > "$7/.branch" ;;
 "branch --show-current") cat "$root/.branch" ;;
 *) exit 1 ;;
esac
""")

    def test_planning(self):
        import hashlib
        from migration.reference import ROOT
        t = self.route
        tools = t.home / "bin"
        tools.mkdir()
        t.env.update(PATH=f"{tools}:{ROOT}/node_modules/.bin:/usr/bin", TMPDIR=str(t.home), TRAMA_MUX_DIR=str(t.home))
        server = "trama-" + hashlib.sha256(os.fsencode(t.home / "data/trama")).hexdigest()[:12]
        self.addCleanup(subprocess.run, [t.command, "--mux-ctl", server, "kill-server"], env=t.env, stderr=subprocess.DEVNULL)
        (tools / "codex").write_text("""#!/bin/sh
pwd > "$HOME/location"
printf '%s\\n' "$@" > "$HOME/arguments"
sleep 25
""")
        self.fake_worktree(tools)
        (tools / "xclip").write_text("""#!/bin/sh
case "$5" in
 TARGETS) echo text/uri-list ;;
 text/uri-list) cat "$HOME/uris" ;;
esac
""")
        for tool in tools.iterdir():
            tool.chmod(0o700)
        one, two = t.home / "uno.txt", t.home / "dos.txt"
        one.write_text("uno")
        two.write_text("dos")
        (t.home / "uris").write_text(f"{two.as_uri()}\n{one.as_uri()}\n")
        index = t.second / ".git/index"
        index.parent.mkdir()
        index.write_bytes(b"staged")
        local = t.second / "local.md"
        local.write_text("original")
        (t.second / "openspec/config.yaml").write_text("schema: spec-driven\n# original\n")
        child, xdo, win, title = t.desktop()
        xdo("type", "brisa")
        xdo("key", "Return")
        title("Brisa — Trama")
        xdo("key", "n")
        title("Nueva propuesta")
        xdo("type", "Reservas")
        xdo("key", "Return")
        xdo("type", "Sala")
        xdo("key", "ctrl+v", "ctrl+d")
        self.assertFalse((t.home / "arguments").exists())
        xdo("key", "ctrl+s")
        title("Brisa — Trama")
        args = t.home / "arguments"
        for _ in range(60):
            if args.is_file():
                break
            time.sleep(.05)
        prompt = args.read_text()
        self.assertIn("Reservas\nSala", prompt)
        self.assertIn("No implementes", prompt)
        self.assertIn("$openspec-propose", prompt)
        self.assertIn("dos.txt", prompt)
        self.assertNotIn("uno.txt", prompt)
        self.assertIn("workspace-write", prompt)
        from pathlib import Path
        location = Path((t.home / "location").read_text().strip())
        self.assertTrue(location.is_relative_to(t.home / "data/trama/worktrees"))
        self.assertIn("# original", (location / "openspec/config.yaml").read_text())
        self.assertTrue((location / ".agents/skills/openspec-propose/SKILL.md").is_file())
        self.assertFalse((t.second / ".agents").exists())
        # Incluso tras un refresco con el agente inactivo, B en el borrador
        # sin documentos no debe aislar la propuesta que estaba abierta.
        time.sleep(1.4)
        xdo("key", "F2", "b")
        time.sleep(.6)
        with closing(sqlite3.connect(t.home / "data/trama/trama.db")) as db:
            self.assertEqual(db.execute("SELECT folder FROM branches WHERE project=?",
                                        (str(t.second),)).fetchall(), [(str(location),)])
        xdo("key", "alt+2", "ctrl+f")
        xdo("type", "azul")
        xdo("key", "Return", "b")
        for _ in range(120):
            with closing(sqlite3.connect(t.home / "data/trama/trama.db")) as db:
                row = db.execute("SELECT folder FROM branches WHERE project=? AND origin='changes/azul'",
                                 [str(t.second)]).fetchone()
            if row:
                break
            time.sleep(.05)
        self.assertIsNotNone(row)
        parallel = Path(row[0])
        self.assertNotEqual(parallel, location)
        self.assertEqual((parallel / "openspec/changes/azul/proposal.md").read_text(), "BBBBB")
        args.unlink()
        xdo("key","d")
        for _ in range(70):
            if args.is_file():
                break
            time.sleep(.05)
        self.assertIn("$openspec-apply-change",args.read_text())
        self.assertEqual((t.home/"location").read_text().strip(),str(parallel))
        xdo("key","F2","d")
        time.sleep(.3)
        with closing(sqlite3.connect(t.home / "data/trama/trama.db")) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM agents WHERE mode='develop'").fetchone(),(1,))
        xdo("key","F2","F4")
        title("Progreso")
        xdo("key","Down","Escape")
        title("Brisa — Trama")
        xdo("key","F1")
        title("Trama")
        archive=parallel / "openspec/changes/archive/2026-12-18-azul"
        archive.parent.mkdir(exist_ok=True)
        (parallel / "openspec/changes/azul").rename(archive)
        time.sleep(2.0)
        with closing(sqlite3.connect(t.home / "data/trama/trama.db")) as db:
            self.assertEqual(db.execute("SELECT finished FROM developments").fetchall(),[("azul",)])
        xdo("key","F11")
        title("Brisa — Trama")
        (parallel / "local.md").write_text("paralelo")
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

        # Segunda copia, modo de terminal, un requisito vigente y una imagen.
        args.unlink()
        (tools / "xclip").write_text("""#!/bin/sh
case "$5" in
 TARGETS) echo image/png ;;
 image/png) cat "$HOME/image.png" ;;
esac
""")
        from PIL import Image
        Image.new("RGB", (4, 3), "navy").save(t.home / "image.png")
        spec = t.first / "openspec/specs/ventas"
        spec.mkdir(parents=True)
        (spec / "spec.md").write_text("VENTAS")
        master, _, child, expect = t.terminal()
        os.write(master, b"\x14grupo/Lum\r\t\t")
        expect(b"VENTAS")
        os.write(master, b"m")
        expect(b"Modificar")
        os.write(master, b"Cambio\rSegunda\x16")
        expect(b"clipboard.png")
        self.assertFalse(args.exists())
        os.write(master, b"\x13")
        for _ in range(150):
            if args.is_file():
                break
            time.sleep(.05)
        prompt = args.read_text()
        self.assertIn("Cambio\nSegunda", prompt)
        self.assertIn("$openspec-propose specs/ventas", prompt)
        self.assertIn("--image=", prompt)
        image = Path(next(s.removeprefix("--image=") for s in prompt.splitlines() if s.startswith("--image=")))
        self.assertTrue(image.is_relative_to(t.home / "data/trama/attachments"))
        with Image.open(image) as saved:
            self.assertEqual(saved.size, (4, 3))
        other = Path((t.home / "location").read_text().strip())
        self.assertNotEqual(location, other)
        (location / "local.md").write_text("uno")
        (other / "local.md").write_text("dos")
        self.assertEqual((location / "local.md").read_text(), "uno")
        self.assertEqual((parallel / "local.md").read_text(), "paralelo")
        self.assertEqual(local.read_text(), "original")
        self.assertEqual(index.read_bytes(), b"staged")
        self.assertEqual((other / "openspec/specs/ventas/spec.md").read_text(), "VENTAS")
        os.write(master, b"\x1b[21~")
        self.assertEqual(child.wait(timeout=5), 0)

    def managed_desktop(self, git_script, tool="opencode"):
        import json
        t = self.route
        settings = self.agents() / "settings.json"
        values = json.loads(settings.read_text())
        values["development_tool"] = tool
        values["language"] = getattr(self, "language", "es")
        settings.write_text(json.dumps(values))
        from migration.reference import ROOT
        t.env["PATH"] += f":{ROOT}/node_modules/.bin"
        t.env.update(SHELL="/bin/sh", HISTFILE="/dev/null")
        git = t.home/"bin/git"
        git.write_text("""#!/bin/sh
set -eu
test "$3" = -C
root=$4
shift 4
if test "$1" = --literal-pathspecs; then shift; fi
echo "$root $*" >>"$HOME/calls"
case "$*" in
 'branch --show-current') echo spec/azul;;
 'rev-parse --show-toplevel') echo "$root";;
""" + git_script + """
 *) exit 1;;
esac
""")
        git.chmod(0o700)
        child, xdo, win, title = t.desktop()
        with closing(sqlite3.connect(t.home / "data/trama/trama.db")) as db, db:
            db.execute("INSERT INTO branches(name, project, origin, folder, tree, base) VALUES('spec/azul',?,'changes/azul',?,?,?)",
                       (str(t.second), str(t.first), str(t.first), "0"*40))
        xdo("type", "brisa")
        xdo("key", "Return")
        title("Brisa — Trama")
        xdo("windowsize", win, "1160", "740")
        time.sleep(.5)

        def click(x, y):
            xdo("mousemove","--window",win,str(x),str(y),"click","1")
            time.sleep(.3)

        return child, xdo, click, title

    def wait_for_patch(self, expected):
        for _ in range(35):
            time.sleep(.08)
            result = subprocess.run([shutil.which("xclip"), "-selection", "clipboard", "-o"],
                                    env=self.route.env, capture_output=True, text=True, timeout=3)
            if result.returncode == 0 and expected in result.stdout:
                return result.stdout
        self.fail(f"No se copió el parche esperado {expected!r}, resultado {result.stdout!r}")

    def test_branch_diff_scopes(self):
        t = self.route
        child, xdo, click, title = self.managed_desktop(r"""
 'rev-parse --verify HEAD') printf '%040d' 1;;
 'diff --no-ext-diff --no-textconv --no-renames --name-status -z '*) printf 'M\0a.rs\0';;
 'ls-files -z --others --exclude-standard') exit 0;;
 'cat-file -s '*) echo 40;;
 'diff --no-color --no-ext-diff --no-textconv --no-renames '*)
    printf '%s\n' '--- a/a.rs' '+++ b/a.rs' '@@ -1 +1 @@' "-$6" '+new';;
""")
        (t.first / "a.rs").write_text("new")
        xdo("key","F8")
        title("Differences" if getattr(self,"language","es")=="en" else "Diferencias")
        for keys, revision in [((),0),(("Right",),1),(("r",),1),(("Left",),0)]:
            xdo("key",*keys,"ctrl+c")
            self.wait_for_patch("-"+str(revision).zfill(40)+"\n+new")
        win = xdo("getwindowfocus")
        def patch_colors():
            pixels = subprocess.check_output(["import","-window",win,"-crop","90x240+850+155","-depth","8","rgb:-"])
            return [pixels.count(bytes.fromhex(c)) for c in ("16412f", "49252e")]

        def resize(start, end):
            xdo("mousemove","--window",win,str(start),"392","mousedown","1","sleep",".1",
                "mousemove","--window",win,str(start+10),"392","sleep",".15",
                "mousemove","--window",win,str(end),"392","sleep",".15","mouseup","1")
            time.sleep(.25)

        self.assertGreater(min(patch_colors()),500)
        resize(833,960)
        self.assertEqual(patch_colors(),[0,0])
        resize(957,760)
        self.assertGreater(min(patch_colors()),500)
        calls = (t.home/"calls").read_text().splitlines()
        self.assertTrue(all(call.startswith(str(t.first)+" ") for call in calls if " diff " in call))
        xdo("key","Escape","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_diff_reveals_nested_file(self):
        t = self.route
        child, xdo, click, title = self.managed_desktop(r"""
 'rev-parse --verify HEAD') printf '%040d' 1;;
 'diff --no-ext-diff --no-textconv --no-renames --name-status -z '*) printf 'M\0a.rs\0M\0src/nested/example.rs\0';;
 'ls-files -z --others --exclude-standard') exit 0;;
 'cat-file -s '*) echo 40;;
 'diff --no-color --no-ext-diff --no-textconv --no-renames '*) echo '+new';;
""")
        (t.first / "a.rs").write_text("new")
        nested = t.first / "src/nested/example.rs"
        nested.parent.mkdir(parents=True)
        nested.write_text("new")
        for i in range(50):
            (t.first / f"folder-{i:02}").mkdir()
        xdo("key", "F8")
        diff_title = "Differences" if getattr(self, "language", "es") == "en" else "Diferencias"
        title(diff_title)
        click(495, 109)  # Project
        click(692, 212)  # Second diff entry, outside the visible tree
        title(diff_title)
        click(465, 655)  # The tree now shows the branch and its last file
        title("example.rs — Trama")
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_spec_update(self):
        t = self.route
        (t.home/"count").write_text("0 1")
        (t.home/"status").write_text("")
        child, xdo, click, title = self.managed_desktop(r"""
 'symbolic-ref -q HEAD') echo refs/heads/spec/azul;;
 'remote') echo origin;;
 'remote get-url origin') echo https://example.invalid/app.git;;
 'show-ref --verify --hash -- refs/trama/fetch/'*) printf '%040d' 2;;
 'show-ref --verify --hash -- refs/heads/spec/azul'|'rev-parse HEAD') printf '%040d' 1;;
 'rev-parse --absolute-git-dir') echo "$root/.git";;
 'check-ref-format --normalize '*) echo "$3";;
 'fetch --no-tags --no-prune --no-write-fetch-head --no-recurse-submodules --refmap= -- origin refs/heads/spec/azul:'*) exit 0;;
 'update-ref -d refs/trama/fetch/'*) exit 0;;
 'rev-list --left-right --count '*) cat "$HOME/count";;
 'status --porcelain=v1 '*) exit 0;;
 'status --porcelain '*) cat "$HOME/status";;
 '-c submodule.recurse=false merge --ff-only --no-squash --no-autostash --no-overwrite-ignore '*) echo "$root $*" >>"$HOME/merge";;
 'for-each-ref '*) printf 'refs/heads/main\t\nrefs/heads/develop\t\n';;
""")
        # Wait for the background check before clicking the disabled sync control.
        for _ in range(50):
            if f"{t.first} status --porcelain=v1 --no-renames" in (t.home/"calls").read_text():
                time.sleep(.25)
                break
            time.sleep(.08)
        else:
            self.fail("La rama no terminó la comprobación inicial")
        result = t.home/"merge"
        for count, status in [("1 1",""),("0 1"," M local.md"),("0 1","")]:
            (t.home/"count").write_text(count)
            (t.home/"status").write_text(status)
            click(385,696)
            time.sleep(.45)
            if count=="1 1" or status:
                self.assertFalse(result.exists())
            else:
                for _ in range(60):
                    if result.exists():
                        break
                    time.sleep(.05)
        self.assertEqual(result.read_text().splitlines(),[f"{t.first} -c submodule.recurse=false merge --ff-only --no-squash --no-autostash --no-overwrite-ignore " + "2".zfill(40)])
        calls = (t.home/"calls").read_text().splitlines()
        fetches = [line for line in calls if " fetch " in line]
        self.assertEqual(len(fetches),4)  # Initial background fetch and three clicks
        self.assertTrue(all(line.startswith(str(t.first)+" ") and "refs/heads/spec/azul:" in line for line in fetches))
        self.assertFalse(any("refs/heads/main" in line for line in calls))
        win=xdo("getwindowfocus")
        def activity_row():
            # La sombra del menú cambia el fondo, pero el título debe seguir en su sitio.
            data=subprocess.check_output(["import","-window",win,"-crop","95x22+12+220","-depth","8","rgb:-"])
            return [n for n,channel in enumerate(data[1::3]) if channel>150]
        original=activity_row()
        def footer():
            return subprocess.check_output(["import","-window",win,"-crop","223x22+326+685","-depth","8","rgb:-"])
        xdo("mousemove","--window",win,"495","109")
        time.sleep(.25)
        branch = footer()
        click(495,109)
        self.assertNotEqual(branch,footer())
        click(495,109)
        self.assertEqual(branch,footer())
        click(55,726)
        self.assertGreater(len(original),15)
        after=activity_row()
        self.assertGreater(len(after),15)
        self.assertAlmostEqual(sum(after)/len(after),sum(original)/len(original),delta=45)
        click(150,698)
        with closing(sqlite3.connect(t.home/"data/trama/trama.db")) as db:
            self.assertEqual(db.execute("SELECT ref FROM project_bases WHERE project=?",[str(t.second)]).fetchone(),("refs/heads/develop",))
        xdo("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_configured_agents(self):
        for tool in ("codex","claude","pi","opencode","agy"):
            with self.subTest(tool=tool):
                case = Projects()
                case.setUp()
                try:
                    child,x,click,title = case.managed_desktop("",tool)
                    case.route.wait_for_tabs(x("getwindowfocus"))
                    click(753,155)
                    name,args,folder,*_ = case.starts(1)
                    self.assertEqual((name,folder),(tool,str(case.route.first)))
                    self.assertFalse(any("apply-change" in arg for arg in args))
                    x("key","F10")
                    self.assertEqual(child.wait(timeout=5),0)
                finally:
                    case.doCleanups()

    def test_spec_sessions(self):
        t=self.route
        child,xdo,click,title=self.managed_desktop("")
        xdo("key","d")
        first=self.starts(1)
        self.assertEqual((first[0],first[2]),("opencode",str(t.first)))
        xdo("key","F2","d","F2")
        time.sleep(.3)
        self.starts(1)
        click(526,117)
        second=self.starts(2)
        self.assertEqual(second[:3],["opencode",["--auto"],str(t.first)])
        click(419,117)
        time.sleep(.3)
        self.starts(2)
        xdo("key","F2","F5")
        time.sleep(.5)
        xdo("type",'pwd > "$HOME/where"')
        xdo("key","Return")
        time.sleep(.4)
        self.assertEqual((t.home/"where").read_text().strip(),str(t.first))
        xdo("key","F2","m")
        time.sleep(.3)
        xdo("type","Ajustar el plan")
        xdo("key","ctrl+s")
        third=self.starts(3)
        self.assertEqual(third[2],str(t.first))
        with closing(sqlite3.connect(t.home/"data/trama/trama.db")) as db:
            self.assertEqual(db.execute("SELECT mode, spec FROM agents WHERE mode!='shell' ORDER BY rowid").fetchall(),
                             [(mode,"branch/spec/azul") for mode in ("develop","develop","edit")])
        xdo("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_base(self):
        # El doble nunca llama a Git. Las referencias y el remoto solo existen en este perfil.
        t = self.route
        tools = t.home / "bin"
        tools.mkdir()
        t.env.update(PATH=f"{tools}:/usr/bin", TMPDIR=str(t.home))
        repo = t.second / ".git"
        repo.mkdir()
        index = repo / "index"
        index.write_bytes(b"staged")
        local = t.second / "local.md"
        local.write_text("untracked")
        git = tools / "git"
        git.write_text(r"""#!/bin/sh
set -eu
test "$3" = -C
root=$4
shift 4
echo "$*" >>"$HOME/calls"
case "$*" in
 'rev-parse --show-toplevel') echo "$root";;
 'rev-parse --absolute-git-dir') echo "$root/.git";;
 'symbolic-ref -q HEAD') echo refs/heads/main;;
 'symbolic-ref -q refs/'*) exit 1;;
 'remote') echo origin;;
 'remote get-url --push --all origin'|'config --get-all remote.origin.pushurl')
   if test -f "$HOME/push"; then cat "$HOME/push"
   elif test "$1" = remote; then echo https://github.com/demo/app.git; else exit 1; fi;;
 'remote get-url --all origin'|'remote get-url origin') echo https://github.com/demo/app.git;;
 'config --get user.name') echo Test;;
 'config --get user.email') echo test@example.org;;
 'config --local --add remote.origin.pushurl '*) echo "$5" >"$HOME/push";;
 'config --local --fixed-value --unset '*) rm "$HOME/push";;
 'config --local user.'*) echo "$4" >> "$HOME/author";;
 'config '*) exit 1;;
 'for-each-ref '*) printf 'refs/heads/main\t\nrefs/heads/otra\t\n';;
 'push --dry-run --no-verify --no-follow-tags --recurse-submodules=no -- git@github.com:demo/app.git HEAD:refs/heads/spec/trama-access-check-'*) test ! -f "$HOME/deny";;
 'show-ref --verify --hash -- refs/trama/fetch/'*) printf '%040d' 2;;
 'show-ref --verify --hash -- refs/heads/'*|'rev-parse HEAD') printf '%040d' 1;;
 'check-ref-format --normalize '*) echo "$3";;
 'fetch --no-tags --no-prune --no-write-fetch-head --no-recurse-submodules --refmap= -- origin refs/heads/'*) exit 0;;
 'update-ref -d refs/trama/fetch/'*) exit 0;;
 'rev-list --left-right --count '*) echo "0 1";;
 'status --porcelain '*) echo ' M local.md';;
 'worktree list --porcelain -z') printf 'branch refs/heads/main\0';;
 'update-ref --no-deref refs/heads/otra '*) echo "$*" > "$HOME/advance";;
 *) echo "$*" >> "$HOME/forbidden"; exit 1;;
esac
""")
        git.chmod(0o700)
        child, xdo, win, title = t.desktop()
        xdo("type", "brisa")
        xdo("key", "Return")
        title("Brisa — Trama")

        def wait(path):
            for _ in range(90):
                if path.is_file():
                    return
                time.sleep(.04)
            self.fail((t.home / "calls").read_text()[-650:])

        wait(t.home / "calls")
        xdo("key", "ctrl+u")
        for _ in range(90):
            if "status --porcelain" in (t.home / "calls").read_text():
                break
            time.sleep(.04)
        self.assertIn("status --porcelain", (t.home / "calls").read_text())
        time.sleep(.2)
        xdo("key", "F9", "g")
        title("Git")
        deny = t.home / "deny"
        deny.touch()
        xdo("key", "ctrl+a")
        xdo("type", "Ana")
        xdo("key", "ctrl+b", "ctrl+b", "ctrl+h", "ctrl+s")
        time.sleep(.3)
        title("Git")
        self.assertFalse((t.home / "push").exists())
        deny.unlink()
        xdo("key", "ctrl+s")
        title("Ajustes")
        self.assertEqual((t.home / "push").read_text().strip(), "git@github.com:demo/app.git")
        self.assertEqual((t.home / "author").read_text().splitlines(), ["Ana", "test@example.org"])
        xdo("key", "Escape", "ctrl+u")
        wait(t.home / "advance")
        self.assertIn("refs/heads/otra", (t.home / "advance").read_text())
        time.sleep(.2)
        xdo("key", "F9", "g")
        title("Git")
        xdo("key", "ctrl+h", "ctrl+s")
        title("Ajustes")
        self.assertFalse((t.home / "push").exists())
        self.assertEqual(index.read_bytes(), b"staged")
        self.assertEqual(local.read_text(), "untracked")
        self.assertFalse((t.home / "forbidden").exists(), (t.home / "calls").read_text()[-800:])
        xdo("key", "Escape", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_differences(self):
        t = self.route
        subprocess.run(["git", "init", "-q", t.second], check=True, env=t.env)
        (t.second / ".env").write_text("PRIVATE")
        (t.second / "a.txt").write_text("primera")
        index = t.second / ".git/index"
        self.assertFalse(index.exists())
        child, xdo, win, title = t.desktop()
        xdo("type", "brisa")
        xdo("key", "Return")
        title("Brisa — Trama")
        xdo("key", "F8")
        title("Diferencias")
        for text in ("primera", "segunda"):
            (t.second / "a.txt").write_text(text)
            xdo("key", "Left", "r", "ctrl+c")
            patch = self.wait_for_patch("+" + text)
            self.assertNotIn("PRIVATE", patch)
        xdo("key", "Escape", "F10")
        self.assertEqual(child.wait(timeout=5), 0)
        master, _, child, expect = t.terminal()
        os.write(master, b"\x14bri\r")
        expect(b"BBBBB")
        os.write(master, b"\x1b[19~")
        expect(b"entero")
        os.write(master, b"\x1b")
        expect(b"BBBBB")
        os.write(master, b"\x1b[21~")
        self.assertEqual(child.wait(timeout=5), 0)
        self.assertFalse(index.exists())

    def test_publication(self):
        import json
        t = self.route
        tools = t.home / "bin"
        tools.mkdir()
        t.env.update(PATH=f"{tools}:/usr/bin", TMPDIR=str(t.home))
        file = t.first / "local.md"
        file.write_text("before")
        git = tools / "git"
        git.write_text(r"""#!/bin/sh
set -eu
test "$3" = -C
root=$4
shift 4
if test "$1" = --literal-pathspecs; then shift; fi
echo "$*" >>"$HOME/calls"
case "$*" in
 'rev-parse --show-toplevel') echo "$root";;
 'rev-parse HEAD') printf '%040d' 1;;
 'branch --show-current') echo spec/azul;;
 'symbolic-ref -q HEAD') echo refs/heads/main;;
 'remote') echo origin;;
 'remote get-url --push --all origin'|'remote get-url origin') echo https://github.com/demo/app.git;;
 'config --get user.'*) echo demo;;
 'config --bool --get remote.origin.mirror') exit 1;;
 'status --porcelain=v1 --no-renames -z -uall') printf '?? local.md\0?? .env\0';;
 'add -A -- local.md') touch "$HOME/stage";;
 'commit --only -m OpenSpec · spec/azul -- local.md') touch "$HOME/commit";;
 'push --no-follow-tags --recurse-submodules=no -u -- origin refs/heads/spec/azul:refs/heads/spec/azul') echo rejected >>"$HOME/rejected"; exit 1;;
 'ls-remote --heads -- https://github.com/demo/app.git refs/heads/spec/azul') printf '%040d\trefs/heads/spec/azul\n' 1;;
 'ls-remote --heads -- https://github.com/demo/app.git refs/heads/main') printf '%040d\trefs/heads/main\n' 2;;
 'cat-file -e '*) exit 0;;
 'merge-tree --write-tree --name-only -z '*) printf 'tree\0local.md\0\0'; exit 1;;
 *) exit 1;;
esac
""")
        gh = tools / "gh"
        gh.write_text("""#!/bin/sh
set -eu
case "$*" in
 *POST*) touch "$HOME/forbidden"; exit 1;;
 *state=all*) cat "$HOME/rows";;
 *) exit 1;;
esac
""")
        for tool in (git, gh):
            tool.chmod(0o700)
        rows = t.home / "rows"
        rows.write_text("[]")
        child, xdo, win, title = t.desktop()
        with closing(sqlite3.connect(t.home / "data/trama/trama.db")) as db, db:
            db.execute("INSERT INTO branches(name, project, origin, folder, tree, base) VALUES('spec/azul',?,'changes/azul',?,?,?)",
                       (str(t.second), str(t.first), str(t.first), "0"*40))
        xdo("type", "brisa")
        xdo("key", "Return")
        title("Brisa — Trama")

        def copy():
            xdo("key", "ctrl+c")
            time.sleep(.15)
            return subprocess.check_output([shutil.which("xclip"), "-selection", "clipboard", "-o"],
                                           env=t.env, text=True, timeout=3)

        xdo("key", "u")
        title("Revisar subida")
        preview = copy()
        self.assertIn("local.md", preview)
        self.assertNotIn(".env", preview)
        xdo("key", "Escape", "u")
        title("Revisar subida")
        file.write_text("after")
        xdo("key", "ctrl+s")
        self.assertIn("Cambió", copy())
        self.assertFalse((t.home / "stage").exists())
        xdo("key", "Escape", "p")
        time.sleep(.25)
        title("Brisa — Trama")
        self.assertFalse((t.home / "forbidden").exists())
        self.assertFalse((t.home / "stage").exists())
        xdo("key", "u")
        title("Revisar subida")
        xdo("key", "ctrl+s", "ctrl+s")
        self.assertIn("Git · push", copy())
        self.assertTrue((t.home / "commit").exists())
        self.assertEqual((t.home / "rejected").read_text(), "rejected\n")
        self.assertNotIn("--force", (t.home / "calls").read_text())
        xdo("key", "Escape", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def agents(self):
        import hashlib
        t = self.route
        tools = t.home / "bin"
        tools.mkdir()
        t.env.update(PATH=f"{tools}:/usr/bin", TMPDIR=str(t.home), TRAMA_MUX_DIR=str(t.home))
        server = "trama-" + hashlib.sha256(os.fsencode(t.home / "data/trama")).hexdigest()[:12]
        self.addCleanup(subprocess.run, [t.command, "--mux-ctl", server, "kill-server"], env=t.env, stderr=subprocess.DEVNULL)
        for name in ("codex", "claude", "pi", "opencode", "agy"):
            tool = tools / name
            tool.write_text("""#!/usr/bin/python3
import sys,json,os,time
if '--help' in sys.argv:
    print('--resume\\n--conversation\\n--session\\n--dangerously-skip-permissions\\n--dangerously-bypass-approvals-and-sandbox\\n--auto')
elif '--version' in sys.argv:
    print("1.10.0")
else:
    with open(os.path.expanduser("~/starts"),"a") as f:
        print(json.dumps([os.path.basename(sys.argv[0]),sys.argv[1:],os.getcwd(),os.environ['TRAMA_AGENT_LANGUAGE'],os.path.isfile(os.environ['TRAMA_AGENT_GUIDE']),os.environ["TRAMA_CLI"]]),file=f)
    time.sleep(60)
""")
            tool.chmod(0o700)
        profile = t.home / "data/trama"
        profile.mkdir(parents=True)
        (profile / "settings.json").write_text('{"tool":"claude","planning_tool":"codex","conflict_tool":"agy","development_tool":"opencode","full_permissions":true}')
        return profile

    def starts(self, count):
        import json
        log = self.route.home / "starts"
        for _ in range(60):
            if log.exists() and len(log.read_text().splitlines()) >= count:
                break
            time.sleep(.05)
        records = [json.loads(s) for s in log.read_text().splitlines()]
        self.assertEqual(len(records), count)
        return records[-1]

    def test_compact_free_dialog(self):
        import json
        t=self.route
        profile=self.agents()
        settings=profile/"settings.json"
        lang=getattr(self,"language","es")
        settings.write_text(json.dumps({**json.loads(settings.read_text()),"language":lang}))
        (t.second/"a.rs").write_text("one")
        child,x,win,title=t.desktop()
        x("windowsize",win,"1160","740")
        x("type","brisa")
        x("key","Return")
        title("Brisa — Trama")
        t.wait_for_tabs(win)
        x("key","F7","Down","Return")
        title("a.rs — Trama")
        x("key","ctrl+a")
        x("type","draft")
        def crop(region):
            return subprocess.check_output(["import","-window",win,"-crop",region,"-depth","8","rgb:-"])
        original=crop("20x20+12+283")
        x("key","ctrl+n")
        title("Free session" if lang=="en" else "Sesión libre")
        for _ in range(35):
            if crop("1x1+340+360")==bytes.fromhex("2a343e"):
                break
            time.sleep(.08)
        self.assertLess(sum(crop("20x20+12+283")),sum(original)*.75)
        for edge in (340,819):
            self.assertEqual(crop(f"1x1+{edge}+360"),bytes.fromhex("2a343e"))
        x("key","Right","Escape")
        title("a.rs — Trama")
        x("type","!")
        x("key","ctrl+s")
        time.sleep(.4)
        self.assertEqual((t.second/"a.rs").read_text(),"draft!")
        self.assertFalse((t.home/"starts").exists())
        x("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_free_project_scope(self):
        t = self.route
        self.agents()
        other = t.second / "openspec/changes/verde"
        other.mkdir()
        (other/"proposal.md").write_text("Verde")
        child,x,win,title=t.desktop()
        x("windowsize",win,"1160","740")
        x("type","brisa")
        x("key","Return")
        title("Brisa — Trama")
        time.sleep(.4)
        x("key","ctrl+n","Return")
        self.assertEqual(self.starts(1)[2],str(t.second))
        def click(a,b):
            x("mousemove","--window",win,str(a),str(b),"click","1")
            time.sleep(.35)
        def spec_visible():
            strip = subprocess.check_output(["import", "-window", win, "-crop",
                                             "30x3+330+92", "-depth", "8", "rgb:-"])
            return bytes.fromhex("60adff") in strip
        # Reabrir la misma entrada también debe sacar el foco de la sesión.
        for _ in range(2):
            click(123,366)
            title("Brisa — Trama")
            self.assertTrue(spec_visible())
            click(50,67)
            self.assertIn("Claude Code",x("getwindowname",win))
            self.assertFalse(spec_visible())
        # La primera sesión sigue activa al abrir la segunda en el mismo proyecto.
        x("key","ctrl+n")
        title("Sesión libre")
        x("key","Return")
        self.assertEqual(self.starts(2)[2],str(t.second))
        x("key","ctrl+w")
        title("Brisa — Trama")
        click(50,67)
        self.assertIn("Claude Code",x("getwindowname",win))
        x("key","ctrl+w")
        title("Brisa — Trama")
        with closing(sqlite3.connect(t.home/"data/trama/trama.db")) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM free_tabs").fetchone(),(0,))
        x("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_sessions(self):
        import json
        from migration.reference import ROOT
        t = self.route
        profile = self.agents()
        child, xdo, win, title = t.desktop()
        xdo("type", "brisa")
        xdo("key", "Return")
        title("Brisa — Trama")
        xdo("key", "ctrl+n")
        title("Sesión libre")
        xdo("key", "Right", "Escape")
        title("Brisa — Trama")
        self.assertNotIn("free_tool", json.loads((profile/"settings.json").read_text()))
        for i, (name, args) in enumerate([
            ("claude", ["--dangerously-skip-permissions"]), ("pi", []),
            ("opencode", ["--auto"]), ("agy", ["--dangerously-skip-permissions"]),
            ("codex", ["--no-daemon","-C", str(ROOT),"--dangerously-bypass-approvals-and-sandbox"]),
        ]):
            xdo("key", "ctrl+n")
            title("Sesión libre")
            if i:
                xdo("key", "Right")
            if i == 1:
                xdo("key", "Down")  # Pasar del proyecto a la carpeta global.
            xdo("key", "Return")
            self.assertEqual(self.starts(i+1), [name,args,str(ROOT if i else t.second),"es",True,str(t.command)])
        # The child can write its startup record before the parent saves the chosen tool.
        for _ in range(60):
            if "Codex" in xdo("getwindowname",win):
                break
            time.sleep(.05)
        self.assertIn("Codex",xdo("getwindowname",win))
        self.assertEqual(json.loads((profile/"settings.json").read_text())["free_tool"], "codex")
        xdo("key", "ctrl+w", "ctrl+Page_Down")
        title("Brisa — Trama")
        xdo("key", "ctrl+i")
        title("Resolver incidencia")
        xdo("type","Error del visor")
        xdo("key","ctrl+s")
        name, args, folder, *_ = self.starts(6)
        self.assertEqual((name,folder), ("claude",str(t.second)))
        self.assertIn("Error del visor",args[-1])
        xdo("key","F10")
        self.assertEqual(child.wait(timeout=5),0)
        child, xdo, win, title = t.desktop()
        xdo("key","ctrl+Page_Down")
        time.sleep(.2)
        self.assertIn("Pi",xdo("getwindowname",win))
        self.assertEqual(len(json.loads((profile/"settings.json").read_text())["project_free_sessions"]),1)
        with closing(sqlite3.connect(profile/"trama.db")) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM free_tabs").fetchone(),(5,))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM projects").fetchone(),(1,))
        xdo("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_home_history(self):
        t = self.route
        profile = self.agents()
        child, xdo, win, title = t.desktop()
        xdo("windowsize", win, "1280", "800")
        with closing(sqlite3.connect(profile / "trama.db")) as db, db:
            db.executemany("INSERT INTO agy_history VALUES(?,?,?,?)", [
                (f"recent-{n}", str(t.second), "Actual", 100 + n) for n in range(6)
            ] + [("old-agy", str(t.first), "Revisión", 1)])
        xdo("type", "brisa")
        xdo("key", "Return")
        title("Brisa — Trama")
        xdo("key", "F1")
        title("Trama")
        xdo("type", "bri")
        xdo("windowsize", win, "640", "480")
        time.sleep(.4)
        # Una carpeta coincidente, el botón de F3 y el campo de sesiones.
        xdo("key", "--delay", "120", "Tab", "Tab", "Tab")
        xdo("type", "inexistente")
        xdo("key", "Return")
        time.sleep(.3)
        title("Trama")
        self.assertFalse((t.home / "starts").exists())
        xdo("key", "ctrl+a", "BackSpace")
        xdo("type", "revision LUMBRE")
        xdo("key", "F3")
        title("Sesiones")
        xdo("key", "F4", "Escape")
        title("Trama")
        xdo("key", "Return")
        tool, args, folder, *_ = self.starts(1)
        self.assertEqual((tool, args[-2:], folder),
                         ("agy", ["--conversation", "old-agy"], str(t.first)))
        xdo("key", "F1")
        title("Trama")
        xdo("windowsize", win, "1280", "800")
        time.sleep(.7)
        # El hilo vivo y su registro guardado comparten una fila.
        xdo("mousemove", "--window", win, "450", "515", "click", "1")
        time.sleep(.6)
        self.assertNotEqual(xdo("getwindowname", win), "Trama")
        self.starts(1)
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_native_history(self):
        import json
        from migration.reference import ROOT
        t = self.route
        profile = self.agents()
        child, xdo, win, title = t.desktop()
        for tool, directory, entry in [
            ("codex",".codex/sessions/2026",{"type":"session_meta","payload":{"cwd":str(t.second),"id":"old-codex"}}),
            ("claude",".claude/projects/demo",{"cwd":str(t.second),"sessionId":"old-claude"}),
            ("pi",".pi/agent/sessions",{"type":"session","cwd":str(t.second),"id":"old-pi"}),
            ("opencode","data/opencode/storage/session/demo",{"directory":str(t.second),"id":"old-opencode"}),
        ]:
            folder = t.home / directory
            folder.mkdir(parents=True)
            file = folder / ("entry.json" if tool=="opencode" else "entry.jsonl")
            file.write_text(json.dumps(entry))
            if tool=="pi":
                pi = file
        with closing(sqlite3.connect(profile/"trama.db")) as db,db:
            db.executemany("INSERT INTO agy_history VALUES(?,?,?,?)",[
                ("other",str(t.second),"Distinta",900),
                ("old-agy",str(t.second),"Revisión de reservas",1),
                ("gone",str(t.home/"missing"),"Perdida",2),
                ("--invalid",str(t.second),"Revisión de reservas",9999)])
            db.executemany("INSERT INTO agy_history VALUES(?,?,?,?)",[(f"recent-{n}",str(t.second),"Actual",100+n) for n in range(90)])
        for i,(query, tool, args) in enumerate([
            ("brisa revision","agy",["--conversation","old-agy"]),
            ("old-codex","codex",["resume","-C",str(t.second),"--dangerously-bypass-approvals-and-sandbox","old-codex"]),
            ("old-claude","claude",["--resume","old-claude"]),
            ("old-pi","pi",["--session",str(pi)]),
            ("old-opencode","opencode",["--session","old-opencode"]),
            ("perdida","agy",["--conversation","gone"])]):
            xdo("key","F3")
            title("Sesiones")
            xdo("type",query)
            time.sleep(.2)
            xdo("key","Return")
            name, actual, folder, *_ = self.starts(i+1)
            self.assertEqual(name,tool)
            self.assertEqual(actual[-len(args):],args)
            self.assertEqual(folder,str(ROOT if query=="perdida" else t.second))
            xdo("key","F3")
            title("Sesiones")
            xdo("type",query)
            time.sleep(.25)
            xdo("key","Return")
            time.sleep(.2)
            self.starts(i+1)
            self.assertNotEqual(xdo("getwindowname",win),"Sesiones")
        with closing(sqlite3.connect(profile/"trama.db")) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM projects").fetchone(),(0,))
        xdo("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_services(self):
        t = self.route
        tools = t.home/"bin"
        tools.mkdir()
        t.env["PATH"]=f"{tools}:/usr/bin"
        children = [subprocess.Popen(["sleep","45"]) for _ in range(2)]
        for proc in children:
            self.addCleanup(proc.wait)
            self.addCleanup(proc.kill)
        owner = t.home/"owner"
        owner.write_text(str(children[0].pid))
        (tools/"ss").write_text("""#!/bin/sh
pid=$(cat "$HOME/owner")
if kill -0 "$pid" 2>/dev/null; then
 for port in 3000 12521; do
    echo "tcp LISTEN 0 128 127.0.0.1:$port 0.0.0.0:* users:((\\"sleep\\",pid=$pid,fd=3))"
 done
fi
""")
        (tools/"ss").chmod(0o700)
        docker=tools/"docker"
        docker.write_text("""#!/bin/sh
test -f "$HOME/id" || exit 1
id=$(cat "$HOME/id")
case "$1" in
 context) if [ "$2" = show ]; then echo test; else echo unix:///test; fi ;;
 --context) case "$3" in
  info) echo "engine" ;;
  ps) if [ ! -f "$HOME/stopped" ]; then printf '%s\\tdemo\\timage\\tUp\\t\\n' "$id"; fi ;;
  inspect) printf '%s\\tdate\\ttrue\\t{}\\n' "$id" ;;
  stop) echo "$4" >> "$HOME/stopped" ;;
  *) exit 1 ;;
 esac ;;
 *) exit 1 ;;
esac
""")
        docker.chmod(0o700)
        child,xdo,win,title=t.desktop()
        xdo("key","F12")
        title("Servicios")
        time.sleep(.35)
        import json
        icons = subprocess.check_output(["import", "-window", win, "-crop", "30x380+709+100",
                                         "-depth", "8", "rgb:-"])
        self.assertIn(bytes.fromhex("61d6b3"), icons)
        self.assertIn(bytes.fromhex("58baff"), icons)
        xdo("mousemove","--window",win,"698","330","mousedown","1")
        for pos in ("670", "636"):
            xdo("mousemove","--window",win,pos,"330")
            time.sleep(.2)
        xdo("mouseup","1")
        time.sleep(.25)
        settings = json.loads((t.home/"data/trama/settings.json").read_text())
        self.assertEqual(settings["services"],37)
        xdo("key","Return","Escape")
        title("Servicios")
        self.assertIsNone(children[0].poll())
        xdo("key","Return")
        owner.write_text(str(children[1].pid))
        xdo("key","ctrl+s")
        time.sleep(.5)
        for proc in children:
            self.assertIsNone(proc.poll())
        xdo("key","Return","ctrl+s","ctrl+s")
        self.assertEqual(children[1].wait(timeout=3),-15)
        self.assertIsNone(children[0].poll())
        time.sleep(.45)
        identity=t.home/"id"
        identity.write_text("a"*64)
        xdo("key","r")
        time.sleep(.45)
        xdo("key","Return")
        identity.write_text("b"*64)
        xdo("key","ctrl+s")
        time.sleep(.5)
        stopped=t.home/"stopped"
        self.assertFalse(stopped.exists())
        xdo("key","Right","Return","ctrl+s","ctrl+s")
        time.sleep(.6)
        self.assertEqual(stopped.read_text().splitlines(),["b"*64])
        xdo("key","Escape","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_alerts(self):
        t=self.route
        self.agents()
        for tool in ("claude","pi"):
            (t.home/"bin"/tool).write_text('''#!/bin/sh
case "$1" in --help|--version) exit 0 ;; esac
while :; do
 printf '\\033[2J\\033[H'
 cat "$HOME/$(basename "$0").state" 2>/dev/null
 sleep .15
done
''')
        child,xdo,win,title=t.desktop()
        xdo("key","ctrl+n")
        title("Sesión libre")
        xdo("key","Return")
        def wait_session(label):
            deadline=time.monotonic()+5
            while time.monotonic()<deadline:
                current=xdo("getwindowname",win)
                if label in current:
                    return current
                time.sleep(.05)
            self.fail(f"{label} · {current}")

        one=wait_session("Claude Code")
        xdo("key","ctrl+n")
        title("Sesión libre")
        xdo("key","Right","Return")
        two=wait_session("Pi")
        xdo("key","F1")
        title("Trama")
        (t.home/"claude.state").write_text("Waiting for approval")
        (t.home/"pi.state").write_text("Working...")
        time.sleep(1.7)
        (t.home/"pi.state").write_text("Ready")
        time.sleep(2.4)
        xdo("key","shift+F11")
        title("Avisos")
        xdo("key","Escape")
        title("Trama")
        xdo("key","F11")
        title(one)
        xdo("key","F11")
        title(two)
        xdo("key","shift+F11")
        title("Avisos")
        xdo("type","claude pregunta")
        xdo("key","Return")
        title(one)
        xdo("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_jobs_view(self):
        self.agents()
        child, xdo, win, title = self.route.desktop()
        xdo("key", "alt+j")
        title("Tareas programadas — Trama")
        xdo("type", "zz")
        xdo("key", "ctrl+s")
        name, args, *_ = self.starts(1)
        self.assertEqual(name, "claude")
        self.assertIn("trama-schedule", str(args))
        self.assertIn("jobs create", str(args))
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def check_stop_review(self, call, xdo):
        t = self.route
        children = [subprocess.Popen(["sleep", "120"]) for _ in range(2)]
        for proc in children:
            self.addCleanup(proc.wait)
            self.addCleanup(proc.kill)
        owner = t.home / "service-owner"
        owner.write_text(str(children[0].pid))
        for tool, script in {
            "docker": "exit 1",
            "ss": r'''pid=$(cat "$HOME/service-owner")
if kill -0 "$pid" 2>/dev/null; then
    printf 'tcp LISTEN 0 128 127.0.0.1:3000 0.0.0.0:* users:(("sleep",pid=%s,fd=3))\n' "$pid"
fi''',
        }.items():
            path = t.home / "bin" / tool
            path.write_text("#!/bin/sh\n" + script + "\n")
            path.chmod(0o700)

        def wait(request, expected):
            for _ in range(60):
                if request["status"] != "pending":
                    break
                time.sleep(.05)
                request = call("status", request["id"])
            self.assertEqual(request["status"], expected, request)
            return request["id"]

        def request():
            reply = call("run", "services.request_stop", body={"service": "127.0.0.1:3000 TCP"})
            ref = wait(reply, "awaiting_user")
            time.sleep(.15)
            return ref

        invalid = call("run", "services.request_stop", body={"service": "127.0.0.1:3001 TCP"})
        wait(invalid, "failed")
        rejected = request()
        xdo("key", "Escape")
        self.assertEqual(wait(call("status", rejected), "cancelled"), rejected)
        self.assertIsNone(children[0].poll())
        changed = request()
        self.assertNotEqual(changed, rejected)
        owner.write_text(str(children[1].pid))
        xdo("key", "ctrl+Return")
        wait(call("status", changed), "failed")
        for proc in children:
            self.assertIsNone(proc.poll())
        accepted = request()
        self.assertEqual(call("status", rejected)["status"], "cancelled")
        xdo("key", "ctrl+Return")
        self.assertEqual(children[1].wait(timeout=4), -15)
        wait(call("status", accepted), "succeeded")
        self.assertIsNone(children[0].poll())
        owner.write_text(str(children[0].pid))

    def test_control(self):
        from pathlib import Path
        import json
        import datetime
        t=self.route
        profile=self.agents()
        from migration.reference import ROOT
        t.env["PATH"] += f":{ROOT}/node_modules/.bin"
        en = getattr(self, "language", "es") == "en"
        settings = profile / "settings.json"
        settings.write_text(json.dumps({**json.loads(settings.read_text()), "language": "en" if en else "es"}))
        (t.second/"openspec/changes/azul/tasks.md").write_text("- [ ] A\n- [x] B\n")
        (t.home/"bin"/"claude").write_text("""#!/usr/bin/python3
import time,os,json,subprocess,sys
from pathlib import Path
if "--help" in sys.argv:
 print("--dangerously-skip-permissions")
 raise SystemExit
root=Path.home()
link=Path(os.environ["TRAMA_AGENT_LINK"])
(root/"link").write_text(str(link))
while True:
 if link.exists() and (root/"request").exists():
  args,data=json.loads((root/"request").read_text())
  (root/"request").unlink()
  r=subprocess.run([os.environ["TRAMA_CLI"],"agent",*args],input=json.dumps(data),capture_output=True,text=True)
  (root/"temp").write_text(r.stdout or r.stderr)
  (root/"temp").rename(root/"reply")
 time.sleep(.04)
""")
        def call(*args,body=None):
            path=t.home/"request"
            tmp=t.home/"temp-in"
            tmp.write_text(json.dumps((args,body or {})))
            tmp.rename(path)
            reply=t.home/"reply"
            for _ in range(120):
                if reply.exists():
                    break
                time.sleep(.04)
            self.assertTrue(reply.exists(),args)
            data=json.loads(reply.read_text())
            reply.unlink()
            return data
        child,xdo,win,title=t.desktop()
        xdo("key","ctrl+n")
        title("Free session" if en else "Sesión libre")
        xdo("key","Return")
        first=call("context")["data"]
        self.assertEqual(first["phase"], "free")
        self.assertIsNone(first["project"])
        self.assertTrue(call("actions")["data"])
        self.assertEqual(call("run","services.stop")["error"]["code"],"local")
        self.check_stop_review(call, xdo)
        self.assertEqual(call("run","background.show",body={"index":0})["error"]["code"],"unavailable")
        link=(t.home/"link").read_text()
        other=subprocess.run([t.command,"agent","context"],env=t.env|{"TRAMA_AGENT_LINK":link},capture_output=True,text=True)
        self.assertEqual(other.returncode,1)
        self.assertEqual(json.loads(other.stdout)["error"]["code"],"denied")
        now=datetime.datetime.now(datetime.timezone.utc)
        data=dict(action="theme.set",args=dict(theme="GitHub Dark"),key="sample",at=(now+datetime.timedelta(seconds=3)).isoformat())
        ref=call("schedule","create",body=data)["data"]["id"]
        self.assertEqual(call("schedule","create",body=data)["data"]["id"],ref)
        cancel=call("schedule","create",body=data|dict(key="cancel"))["data"]["id"]
        self.assertEqual(call("schedule","cancel",cancel)["data"]["status"],"cancelled")
        time.sleep(4)
        self.assertEqual(call("schedule","show",ref)["data"]["status"],"succeeded")
        for key,status in [("Escape","cancelled"),("ctrl+Return","succeeded")]:
            result=call("run","project.open",body=dict(path=str(t.second)))
            self.assertEqual(result["status"],"awaiting_user")
            time.sleep(.15)
            xdo("key",key)
            self.assertEqual(call("status",result["id"])["status"],status)
        title("Brisa — Trama")
        project=call("status",result["id"])["data"]["tab"]
        def allow(action, **body):
            req=call("run",action,body=body)
            self.assertEqual(req["status"],"awaiting_user",req)
            time.sleep(.15)
            xdo("key","ctrl+Return")
            for _ in range(25):
                state=call("status",req["id"])
                if state["status"]!="pending":
                    return state
                time.sleep(.04)
            self.fail(state)
        subprocess.run(["git","init","-q",t.second],env=t.env,check=True)
        self.assertEqual(allow("git.configure",tab=project,name="Trama Test",email="test@example.org")["data"],{"configured":True})
        self.assertEqual(subprocess.check_output(["git","-C",t.second,"config","--local","user.name"],env=t.env,text=True).strip(),"Trama Test")
        xdo("key","F9")
        title("Settings" if en else "Ajustes")
        before=settings.read_text()
        self.assertEqual(allow("settings.preview",tab=project,theme="GitHub Dark",accent="#124ABC")["data"],{"preview":True})
        xdo("key","Escape")
        title("Brisa — Trama")
        self.assertEqual(before,settings.read_text())
        self.assertIn("",allow("base.list",tab=project)["data"]["options"])
        self.assertEqual(allow("base.select",tab=project,ref="")["status"],"succeeded")
        self.assertEqual(allow("base.update",tab=project,ref="refs/heads/foreign")["status"],"failed")
        time.sleep(.5)
        update=allow("base.update",tab=project,ref="")
        for _ in range(20):
            if update["status"]!="pending":
                break
            time.sleep(.05)
            update=call("status",update["id"])
        self.assertEqual(update["status"],"failed")
        self.assertEqual(call("run","plan.draft",body={"tab":project,"description":"X"})["error"]["code"], "unavailable")
        self.assertEqual(allow("issue.open",tab=project)["status"], "succeeded")
        title("Resolve issue" if en else "Resolver incidencia")
        self.assertEqual(allow("plan.draft",tab=project,description="Review ABC")["data"], {"edited":True})
        self.assertEqual(allow("field.select",tab=project,field="description")["data"],{"field":"description"})
        subprocess.run([shutil.which("xclip"),"-selection","clipboard"],input=b"Review ABC",env=t.env,check=True)
        self.assertEqual(allow("clipboard.paste",tab=project,field="description")["data"],{"field":"description"})
        attachment = t.home / "note.md"
        attachment.write_text("test")
        self.assertEqual(allow("plan.attach",tab=project,path=str(attachment))["data"], {"count":1})
        self.assertEqual(allow("plan.attach",tab=project,index=2)["status"], "failed")
        self.assertEqual(allow("plan.attach",tab=project,index=0)["data"], {"count":0})
        xdo("key","ctrl+a","ctrl+c")
        for _ in range(50):
            clip = subprocess.run([shutil.which("xclip"),"-selection","clipboard","-o"],
                                  capture_output=True,text=True,env=t.env,timeout=3)
            if clip.stdout=="Review ABC":
                break
            time.sleep(.04)
        self.assertEqual(clip.stdout, "Review ABC")
        # La ventana de incidencia protege el borrador frente a Escape.
        xdo("mousemove","--window",win,"715","632","click","1")
        title("Brisa — Trama")
        docs=allow("documents.list",tab=project)["data"]
        doc=docs[0]
        self.assertEqual(allow("progress.jump",tab=project,entry=doc["entry"],index=2)["status"],"failed")
        jump=allow("progress.jump",tab=project,entry=doc["entry"],index=1)
        self.assertEqual(jump["data"],{"index":1,"checked":True})
        title("Progress" if en else "Progreso")
        xdo("key","Escape")
        title("Brisa — Trama")
        self.assertEqual(allow("editor.open",tab=project,entry=doc["entry"],document=doc["documents"][0])["status"],"succeeded")
        title("Edit Markdown" if en else "Editar Markdown")
        xdo("key","Escape")
        title("Brisa — Trama")
        self.assertEqual(allow("services.filter",tab=project,ports="all")["status"],"succeeded")
        title("Services" if en else "Servicios")
        self.assertIn("position",allow("view.scroll",tab=project,area="service-list",lines=1)["data"])
        resized=allow("layout.resize",tab=project,panel="services",width=33)
        self.assertEqual(resized["data"]["width"],33)
        state=allow("sections.list",tab=project)["data"]
        self.assertEqual(state["ports"],"all")
        self.assertEqual(state["widths"]["services"],33)
        self.assertEqual(json.loads((profile/"settings.json").read_text())["services"],33)
        xdo("key","Escape")
        title("Brisa — Trama")
        files=allow("files.expand",tab=project,root="project",path="openspec",expanded=True)
        self.assertIn("openspec/changes",files["data"]["paths"])
        state=allow("sections.list",tab=project)["data"]
        self.assertTrue(state["active"])
        self.assertTrue(state["sections"]["files"])
        self.assertEqual(allow("files.expand",tab=project,root="project",path="..",expanded=True)["status"],"failed")
        self.assertEqual(allow("settings.save",accent="#223344")["status"],"succeeded")
        self.assertEqual(json.loads((profile/"settings.json").read_text())["accent"],"#223344")
        self.assertEqual(allow("plan.create",tab=project,description="  ")["status"],"failed")
        self.assertEqual(allow("plan.create",tab=project,description="ABC",attachments=["note.md"])["status"],"failed")
        tools = t.home/"bin"
        self.fake_worktree(tools)
        (tools/"git").chmod(0o700)
        try:
            created=allow("plan.create",tab=project,description="ABC",attachments=[str(attachment)])
            self.assertEqual(created["status"],"succeeded",created)
            self.assertEqual(created["data"]["phase"],"create")
            self.assertTrue(created["data"]["session"])
            tool,argv,folder,*_=self.starts(1)
            self.assertEqual(tool,"codex")
            self.assertTrue(Path(folder).is_relative_to(profile/"worktrees"))
            self.assertIn("$openspec-propose",str(argv))
            self.assertIn("note.md",str(argv))
            self.assertIn("ABC",str(argv))
        finally:
            (tools/"git").unlink()
        xdo("key","F2")
        session=allow("session.start",tab=project,tool="pi",destination="project")
        self.assertEqual(session["status"],"succeeded")
        dest=session["data"]
        for action,args in [("terminal.focus",{}),("terminal.scroll",{"lines":-1}),("terminal.input",{"text":"prueba"}),("clipboard.copy",{"source":"terminal"})]:
            self.assertEqual(allow(action,**dest,**args)["data"],{"session":dest["session"]})
        self.assertEqual(allow("terminal.input",tab=dest["tab"],session="another",text="x")["status"],"failed")
        self.assertEqual(allow("tab.close",tab=session["data"]["tab"])["status"],"succeeded")
        title("Brisa — Trama")
        req=call("run","jobs.open",body=dict(query="test"))
        self.assertEqual(req["status"],"awaiting_user")
        xdo("key","ctrl+Return")
        title("Scheduled tasks — Trama" if en else "Tareas programadas — Trama")
        self.assertEqual(call("status",req["id"])["status"],"succeeded")
        primary,_=self.authorize_web(child,xdo)
        other_child,xdo2,win2,title2=t.desktop()
        secondary,_=self.authorize_web(other_child,xdo2)
        self.assertEqual(call("context")["data"]["instance"],first["instance"])
        # Simula la X del gestor de ventanas en Xvfb, sin matar al cliente.
        import ctypes as ct
        x11 = ct.CDLL("libX11.so.6")
        x11.XOpenDisplay.restype = ct.c_void_p
        display = ct.c_void_p(x11.XOpenDisplay(None))
        self.assertTrue(display)
        try:
            event = (ct.c_long * 24)()
            event[0], event[3], event[4] = 33, display.value, int(win2)
            event[5] = x11.XInternAtom(display, b"WM_PROTOCOLS", 0)
            event[6] = 32
            event[7] = x11.XInternAtom(display, b"WM_DELETE_WINDOW", 0)
            self.assertTrue(x11.XSendEvent(display, ct.c_ulong(int(win2)), 0, 0, event))
            x11.XSync(display, 0)
        finally:
            x11.XCloseDisplay(display)
        self.assertEqual(other_child.wait(timeout=5),0)
        for _ in range(50):
            if secondary.close_code is not None:
                break
            time.sleep(.02)
        self.assertIsNotNone(secondary.close_code)
        primary.send('{"key":"f1"}')
        title("Trama")
        self.assertEqual(call("context")["data"]["instance"],first["instance"])
        xdo("windowfocus",win)
        self.assertEqual(call("run","background.show",body={"index":0})["data"],{"index":0})
        for index in (-1, 999999):
            self.assertEqual(call("run","background.show",body={"index":index})["error"]["code"],"unavailable")
        source=t.home/"Lago.git"
        subprocess.run(["git","init","-q","--bare",source],env=t.env,check=True)
        args=dict(url=source.as_uri(),parent=str(t.cwd))
        bad = args | {"url": "https://secret@example.org/Lago.git"}
        self.assertEqual(call("run","project.clone",body=bad)["error"]["code"], "unavailable")
        request=call("run","project.clone",body=args)
        self.assertEqual(request["status"],"awaiting_user")
        time.sleep(.15)
        xdo("key","Escape")
        self.assertEqual(call("status",request["id"])["status"],"cancelled")
        self.assertFalse((t.cwd/"Lago").exists())
        clone=allow("project.clone",**args)
        for _ in range(50):
            if clone["status"]!="pending":
                break
            time.sleep(.05)
            clone=call("status",clone["id"])
        self.assertEqual(clone["status"],"succeeded",clone)
        title("Lago — Trama")
        self.assertTrue((t.cwd/"Lago/.git").is_dir())
        self.assertEqual(allow("project.clone",**args)["status"],"failed")
        paths=allow("folder.browse",tab=clone["data"]["tab"],path=str(t.cwd),hidden=False)
        self.assertIn(str(t.second),paths["data"]["paths"])
        title("Trama")
        time.sleep(.5)
        recent=allow("history.filter",tool="claude")
        self.assertIn(first["session"],recent["data"]["sessions"])
        found=allow("history.search",query="")
        self.assertIn({"id":first["session"],"tool":"claude"},found["data"]["sessions"])
        self.assertEqual(allow("session.resume",session="missing")["status"],"failed")
        resumed=allow("session.resume",session=first["session"])
        self.assertEqual(resumed["data"]["tab"],first["tab"])
        request=call("run","app.quit")
        self.assertEqual(request["status"],"awaiting_user")
        time.sleep(.15)
        xdo("key","Escape")
        self.assertEqual(call("status",request["id"])["status"],"cancelled")
        self.assertEqual(call("run","app.quit")["status"],"awaiting_user")
        time.sleep(.15)
        xdo("key","ctrl+Return")
        self.assertEqual(child.wait(timeout=5),0)
        self.assertFalse(os.path.exists(link))
        # Dejar solo la sesión inicial para comprobar su revocación tras reiniciar.
        import hashlib
        server = "trama-" + hashlib.sha256(os.fsencode(profile)).hexdigest()[:12]
        subprocess.run([t.command, "--mux-ctl", server, "kill-session", created["data"]["session"]],
                       env=t.env, check=True)
        child,xdo,win,title=t.desktop()
        self.assertFalse(os.path.exists(link))
        xdo("key","ctrl+g")
        title("Agent access" if en else "Acceso de agentes")
        xdo("key","Return")
        time.sleep(.25)
        self.assertTrue(os.path.exists(link))
        xdo("key","Return")
        time.sleep(.25)
        self.assertFalse(os.path.exists(link))
        xdo("key","Return","Escape")
        second=call("context")["data"]
        self.assertEqual(first["session"],second["session"])
        self.assertNotEqual(first["instance"],second["instance"])
        xdo("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def authorize_web(self,child,xdo):
        import json
        from websockets.sync.client import connect
        _,origin,url=self.route.web_endpoint(child)
        ws=self.enterContext(connect(url,origin=origin,proxy=None,close_timeout=1,open_timeout=2))
        ws.send('{"request":true}')
        self.assertIn("request",json.loads(ws.recv(timeout=2)))
        win=xdo("getwindowfocus")
        for _ in range(50):
            pixel=subprocess.check_output(["import","-window",win,"-crop","1x1+400+290","-depth","8","rgb:-"])
            if pixel==bytes.fromhex("171d24"):
                break
            time.sleep(.08)
        time.sleep(.25)
        xdo("key","ctrl+Return")
        token=json.loads(ws.recv(timeout=3))
        self.assertIn("resume",token)
        ws.recv(timeout=3)
        return ws,token

    def test_browser_session(self):
        import json
        from websockets.sync.client import connect
        t=self.route
        self.agents()
        t.env["HISTFILE"]="/dev/null"
        child,xdo,win,title=t.desktop()
        xdo("type","brisa")
        xdo("key","Return")
        title("Brisa — Trama")
        t.wait_for_tabs(win)
        xdo("key","F5")
        ws,token=self.authorize_web(child,xdo)
        for key in [*"echo web>>once","enter"]:
            ws.send(json.dumps(dict(key=key)))
        for _ in range(100):
            if (t.second/"once").exists():
                break
            time.sleep(.05)
        self.assertEqual((t.second/"once").read_text(),"web\n")
        ws.close()
        _,origin,url=self.route.web_endpoint(child)
        with connect(url,origin=origin,proxy=None,close_timeout=1,open_timeout=2) as again:
            again.send(json.dumps(token))
            self.assertNotEqual(json.loads(again.recv(timeout=3)),token)
            self.assertIn("once",again.recv(timeout=3))
            time.sleep(.4)
            self.assertEqual((t.second/"once").read_text(),"web\n")
        xdo("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_browser(self):
        import json
        import http.client
        from pathlib import Path
        from websockets.sync.client import connect
        from websockets.exceptions import ConnectionClosed,InvalidHandshake
        t=self.route
        child,xdo,win,title=t.desktop()
        host,origin,url=self.route.web_endpoint(child)
        port=int(host.split(":")[1])
        conn=http.client.HTTPConnection("127.0.0.1",port,timeout=2)
        conn.request("GET","/client.wasm",headers={"Host":host})
        wasm=conn.getresponse()
        self.assertEqual(wasm.getheader("Content-Type"),"application/wasm")
        module=wasm.read()
        self.assertEqual(module[:4],b"\0asm")
        subprocess.run(["node",Path(__file__).with_name("web.mjs")],input=module,check=True,timeout=10)
        conn.close()
        for target,expected in [(host,200),("elsewhere",403)]:
            conn=http.client.HTTPConnection("127.0.0.1",port,timeout=2)
            conn.request("GET","/",headers={"Host":target})
            res=conn.getresponse()
            self.assertEqual(expected,res.status)
            self.assertNotIn(b"Brisa",res.read())
            conn.close()
        with self.assertRaises((InvalidHandshake,ConnectionClosed)):
            with connect(url,origin="https://elsewhere",proxy=None,open_timeout=2):
                pass
        def browser():
            return connect(url,origin=origin,proxy=None,close_timeout=1,open_timeout=2)
        with browser() as ws:
            ws.send('{"request":true}')
            self.assertIn("request",json.loads(ws.recv(timeout=2)))
            ws.send('{"key":"enter"}')
            with self.assertRaises(ConnectionClosed):
                ws.recv(timeout=2)
        with browser() as ws:
            ws.send('{"request":true}')
            self.assertIn("request",json.loads(ws.recv(timeout=2)))
            time.sleep(.65)
            xdo("key","ctrl+Return")
            resume=json.loads(ws.recv(timeout=3))
            self.assertIn("resume",resume)
            frame=json.loads(ws.recv(timeout=3))
            y=next(int(i) for i,row in frame["rows"].items() if "Brisa" in row[0][0])
            ws.send(json.dumps(dict(mouse="down",size=frame["size"],x=1,y=y)))
            title("Brisa — Trama")
            self.assertIn("BBBBB",ws.recv(timeout=3))
        with browser() as ws:
            ws.send(json.dumps(resume))
            self.assertNotEqual(json.loads(ws.recv(timeout=3)),resume)
            self.assertIn("BBBBB",ws.recv(timeout=3))
            with browser() as other:
                other.send(json.dumps(resume))
                with self.assertRaises(ConnectionClosed):
                    other.recv(timeout=3)
            ws.send('{"key":"f1"}')
            title("Trama")
            xdo("key","F10")
            self.assertEqual(child.wait(timeout=5),0)

    def test_header_and_forms(self):
        import json
        t=self.route
        en=getattr(self,"language","es")=="en"
        profile=self.agents()
        settings=profile/"settings.json"
        settings.write_text(json.dumps({**json.loads(settings.read_text()),"language":"en" if en else "es"}))
        child,x,win,title=t.desktop()
        x("windowsize",win,"1160","740")
        x("type","brisa")
        x("key","Return")
        title("Brisa — Trama")
        t.wait_for_tabs(win)
        def crop(area):
            return subprocess.check_output(["import","-window",win,"-crop",area,"-depth","8","rgb:-"])
        def click(a,b):
            x("mousemove","--window",win,str(a),str(b),"click","1")
            time.sleep(.28)
        # La primera textura SVG se carga después del dibujo de las pestañas.
        for _ in range(45):
            colors = len(set(crop("26x26+14+11")))
            if colors > 45:
                break
            time.sleep(.08)
        self.assertGreater(colors, 45)
        def selection():
            return [crop(f"1x1+{a}+{b}") for a,b in [(120,31),(333,79),(225,282)]]
        original=selection()
        self.assertEqual(len(set(original)),1)
        self.assertGreater(original[0][2],original[0][1])
        x("key","F9","Down")
        x("type","ff8040")
        x("key","ctrl+s")
        title("Brisa — Trama")
        time.sleep(.4)
        after=selection()
        self.assertEqual(len(set(after)),1)
        self.assertGreater(after[0][0],after[0][2])
        self.assertEqual(crop("1x1+339+52"),bytes.fromhex("ff8040"))
        self.assertEqual(crop("1x1+150+6"),bytes.fromhex("ff8040"))

        import ctypes as ct
        class Cursor(ct.Structure):
            _fields_=[("x",ct.c_short),("y",ct.c_short),("width",ct.c_ushort),("height",ct.c_ushort),("xh",ct.c_ushort),("yh",ct.c_ushort),("serial",ct.c_ulong),("pixels",ct.c_void_p),("atom",ct.c_ulong),("name",ct.c_char_p)]
        lib=ct.CDLL("libX11.so.6")
        fix=ct.CDLL("libXfixes.so.3")
        lib.XOpenDisplay.restype=ct.c_void_p
        display=ct.c_void_p(lib.XOpenDisplay(None))
        fix.XFixesGetCursorImage.restype=ct.POINTER(Cursor)
        def cursor(a,b):
            x("mousemove","--window",win,str(a),str(b))
            time.sleep(.16)
            c=fix.XFixesGetCursorImage(display)
            try:
                return c.contents.name or (c.contents.xh,c.contents.yh)
            finally:
                lib.XFree(c)
        try:
            hand=cursor(145,24)
            arrow=cursor(175,80)
            self.assertNotEqual(hand,arrow)
            for a,b in [(180,188),(294,116),(1038,107),(1107,23),(149,280)]:
                self.assertEqual(cursor(a,b),hand)
            self.assertEqual(cursor(379,105),arrow)
        finally:
            lib.XCloseDisplay(display)
        click(1107,23)
        title("Connections" if en else "Conexiones")
        self.assertEqual(crop("1x1+345+375"),bytes.fromhex("2a343e"))
        self.assertEqual(crop("1x1+814+375"),bytes.fromhex("2a343e"))
        self.assertLess(sum(crop("1x1+225+282")),sum(after[0])*.76)
        x("key","Escape")
        title("Brisa — Trama")
        for issue in (False,True):
            if issue:
                x("key","ctrl+i")
                title("Resolve issue" if en else "Resolver incidencia")
            else:
                click(157,188)
                title("New proposal" if en else "Nueva propuesta")
            x("type","# Markdown")
            x("key","Return")
            x("type","**Nota**")
            for _ in range(25):
                rgb=crop("270x52+268+225")
                if sum(r>150 and g>100 and b<90 for r,g,b in zip(*[iter(rgb)]*3))>25:
                    break
                time.sleep(.08)
            else:
                self.fail("Markdown sin encabezado resaltado")
            x("key","Escape")
            title("Brisa — Trama")
        self.assertFalse((t.home/"starts").exists())
        x("key","F10")
        self.assertEqual(child.wait(timeout=5),0)

    def test_connections(self):
        t=self.route
        tools=t.home/"bin"
        tools.mkdir()
        t.env["PATH"]=f"{tools}:/usr/bin"
        cmd=tools/"tailscale"
        cmd.write_text("""#!/bin/sh
echo "$@" >> "$HOME/queries"
exit 1
""")
        cmd.chmod(0o700)
        child,xdo,win,title=t.desktop()
        xdo("key","alt+c")
        title("Conexiones")
        self.assertFalse((t.home/"queries").exists())
        xdo("key","g")
        time.sleep(.45)
        self.assertEqual((t.home/"queries").read_text(),"status --json\n")
        xdo("key","Escape")
        title("Trama")
        xdo("key","F10")
        self.assertEqual(child.wait(timeout=5),0)
