"""Contratos que se pueden contrastar directamente entre los dos ejecutables."""
import argparse
from contextlib import contextmanager
import traceback
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from migration.matrix import MIGRATION, VIEWS, matrix
from migration.reference import ROOT


def compare(command, language):
    args = command.split()
    payload = ""
    if args[0] == "mcp":
        payload = json.dumps(dict(id=1, jsonrpc="2.0", method=args[1], params={})) + "\n"
        args = ["mcp"]
    records = []
    for program in ([sys.executable, "-m", "panel"], [ROOT / "target/debug/trama"]):
        with tempfile.TemporaryDirectory(dir=ROOT) as home:
            env = dict(HOME=home, XDG_DATA_HOME=str(Path(home) / "data"), PYTHONPATH=str(ROOT),
                       TRAMA_AGENT_LANGUAGE=language, LD_LIBRARY_PATH=os.getenv("LD_LIBRARY_PATH", ""))
            p = subprocess.run([*program, *args], input=payload, text=True, capture_output=True,
                               cwd=home, env=env, timeout=5)
            if args[0] == "--version":
                output = p.stdout
            else:
                output = json.loads(p.stdout)
                if args[0] == "agent":
                    identifier = output.pop("id")
                    if len(identifier) != 32 or int(identifier, 16) < 0:
                        raise ValueError("Identificador de petición no válido")
            records.append(dict(stdout=output, stderr=p.stderr, code=p.returncode,
                                files=sorted(str(f.relative_to(home)) for f in Path(home).rglob("*"))))
    return records


@contextmanager
def record(cases, test):
    """Conservar el resto del informe si falla una ruta independiente."""
    for row in cases:
        row["test"] = test
    try:
        yield
    except Exception as error:
        traceback.print_exc(file=sys.stderr)
        for row in cases:
            row.update(result="failed", evidence={"error": type(error).__name__, "detail": str(error)})


def collect():
    rows = matrix()
    commands = {"--version", "agent help", "mcp initialize", "mcp tools/list", "mcp ping"}
    for row in rows.values():
        command = row["key"][0]
        if row["source"] != "cli" or command not in commands:
            continue
        with record([row], "migration.compare.compare"):
            before, after = compare(command, row["language"])
            row["result"] = "ok" if before == after and not after["code"] else "failed"
            row["evidence"] = {"reference": before, "rust": after}
    return rows


def check_routes(rows, method, keys, source="vigente"):
    from migration.test_tabs import Tabs

    for view in VIEWS:
        for language in ("es", "en"):
            cases = [row for row in rows.values() if row["source"] == source
                     and tuple(row["key"]) in keys and row["language"] == language
                     and row["view"] == view]
            if len(cases) != len(keys):
                raise ValueError("Revisar los escenarios de navegación")
            with record(cases, f"migration.test_tabs.Tabs.{method}"):
                route = Tabs()
                try:
                    route.setUp()
                    evidence = getattr(route, method)(view, language)
                finally:
                    route.doCleanups()
                for row in cases:
                    row.update(test=f"migration.test_tabs.Tabs.{method}", evidence=evidence,
                               result="ok")


def navigation(rows):
    check_routes(rows, "project_route", {
        ("catalogo-openspec", "Localizar la raíz", "Selección desde una propuesta"),
        ("espacio-de-trabajo", "Cambiar de pestaña", "Reapertura de la misma ruta"),
    })


def desktop_files(rows):
    """El editor y los visores nuevos solo se acreditan en la interfaz GPUI."""
    from migration.gpui import Projects

    for language in ("es", "en"):
        for scenario, source, method, checks in (
            ("Apertura de un archivo local", "vigente", "test_integrated_viewer",
             ["tree", "editor", "image-pixels", "video-frames", "pause", "external-binary"]),
            ("Edición segura desde el árbol", MIGRATION, "test_files",
             ["worktree", "project", "saved-bytes", "explicit-external"]),
            ("Explorar sin sustituir el editor", MIGRATION, "test_inner_tabs_and_panels",
             ["python-colors", "resize-files", "drag-tab", "close-tab"]),
            ("Conservar archivos por especificación", MIGRATION, "test_file_tabs_by_spec",
             ["two-code-tabs", "different-roots", "retained-drafts", "saved-bytes"]),
        ):
            key = ["archivos", "Navegar por carpetas", scenario]
            case, = (r for r in rows.values() if r["source"] == source and r["key"] == key
                     and r["language"] == language and r["view"] == "escritorio")
            with record([case], f"migration.gpui.Projects.{method}"):
                route = Projects(method)
                try:
                    route.setUp()
                    settings = route.route.home / "data/trama/settings.json"
                    settings.parent.mkdir(parents=True)
                    settings.write_text(json.dumps({"language": language}))
                    getattr(route, method)()
                finally:
                    route.doCleanups()
                case.update(test=f"migration.gpui.Projects.{method}", result="ok",
                            evidence=dict(language=language, view="escritorio", checks=checks))
                if method == "test_files":
                    checks.extend(["conflict", "discard"])
                    case["evidence"]["conflict_test"] = "migration.gpui.Projects.test_integrated_viewer"


def desktop_tabs(rows):
    from migration.gpui import Projects
    for language in ("es","en"):
        for method,scenarios,checks in [
            ("test_shortcuts",["Consultar atajos en el idioma activo"],
             ["localized-dialog","scroll","escape","focus","draft-saved","close"]),
            ("test_kit_controls",["Configurar desde un diálogo"],
             ["dim-background","settings-bounds","accent-swatch","language-dropdown","save"]),
            ("test_header_and_forms",["Selecciones y botones con el acento de la persona",
                                      "Consulta compacta de conexiones","Redactar en Markdown"],
             ["logo","header","accent-change","pointer","connections-bounds","markdown-headings","cancel"]),
            ("test_tab_menus",["Gestionar las pestañas de trabajo","Localizar la carpeta de una pestaña"],
             ["drag-project","middle-click","close-others","dirty-tab","xdg-open-folders"]),
            ("test_compact_free_dialog",["Selector compacto de sesión libre"],
             ["dialog-bounds","dim-background","cancel","resume-editor"]),
        ]:
            cases = [r for r in rows.values() if r["source"] == MIGRATION and r["key"][-1] in scenarios
                     and r["language"] == language and r["view"] == "escritorio"]
            if len(cases) != len(scenarios):
                raise ValueError(scenarios)
            with record(cases, f"migration.gpui.Projects.{method}"):
                route = Projects(method)
                try:
                    route.setUp()
                    route.language = language
                    if method == "test_tab_menus":
                        settings = route.route.home / "data/trama/settings.json"
                        settings.parent.mkdir(parents=True)
                        settings.write_text(json.dumps({"language": language}))
                    getattr(route, method)()
                finally:
                    route.doCleanups()
                for case in cases:
                    case.update(result="ok", evidence=dict(language=language, view="escritorio", checks=checks))


def desktop_git(rows):
    from migration.gpui import Projects

    for language in ("es", "en"):
        for key, method, checks in [
            (["ramas-git", "Actualizar únicamente la base elegida", "Actualización de la especificación"],
             "test_spec_update", ["spec-only-fetch", "divergence", "dirty-files", "fast-forward", "base-selector"]),
            (["diferencias-git", "Inspeccionar archivos", "Decorar el parche en GPUI"],
             "test_branch_diff_scopes", ["full-branch", "uncommitted", "refresh", "line-colors", "branch-only"]),
        ]:
            case, = (r for r in rows.values() if r["source"] == MIGRATION and r["key"] == key
                     and r["language"] == language and r["view"] == "escritorio")
            with record([case], f"migration.gpui.Projects.{method}"):
                route = Projects(method)
                try:
                    route.setUp()
                    route.language = language
                    getattr(route, method)()
                finally:
                    route.doCleanups()
                case.update(test=f"migration.gpui.Projects.{method}", result="ok",
                            evidence=dict(language=language, view="escritorio", git="fixture", checks=checks))


def agent_routes(rows):
    from migration.gpui import Projects

    checks = {
        "folder.browse": ["folder-list", "home"],
        "history.filter": ["claude", "live-session"],
        "history.search": ["session-id", "provider"],
        "session.resume": ["unknown-session", "same-tab"],
        "git.configure": ["local-name", "local-email"],
        "settings.preview": ["accent", "cancel", "unchanged-settings"],
        "field.select": ["description"],
        "clipboard.paste": ["description", "read-back"],
        "terminal.focus": ["active-session"],
        "terminal.scroll": ["active-session", "negative-lines"],
        "terminal.input": ["active-session", "reject-other"],
        "clipboard.copy": ["terminal"],
        "view.scroll": ["service-list", "position"],
        "issue.open": ["form-title"],
        "base.select": ["HEAD"],
        "files.expand": ["children", "reject-parent"],
        "settings.save": ["accent", "persist"],
        "session.start": ["project", "pi"],
        "tab.close": ["return-project"],
        "services.stop": ["local-only"],
        "editor.open": ["document", "cancel"],
        "jobs.open": ["query", "title"],
        "layout.resize": ["resize-services", "query-width", "persist-width"],
        "services.filter": ["all", "query-filter"],
        "background.show": ["home", "outside-home", "invalid-index"],
        "project.clone": ["deny", "local-clone", "open", "occupied-destination"],
        "app.quit": ["deny", "accept", "exit", "revoke-link"],
        "plan.draft": ["requires-form", "editor-text"],
        "plan.attach": ["add", "invalid-index", "remove"],
        "plan.create": ["empty", "relative-path", "proposal", "isolated-worktree", "attachment"],
        "progress.jump": ["out-of-bounds", "checked-task", "progress-dialog"],
        "services.request_stop": ["missing", "reject", "identity-change", "approve-once", "verify"],
    }
    for language in ("es", "en"):
        cases = [r for r in rows.values() if r["source"] == "cli" and r["language"] == language
                 and r["key"][0] == "agent run" and r["key"][1] in checks]
        if len(cases) != len(checks):
            raise ValueError("Revisar el catálogo de acciones")
        resize, = (r for r in rows.values() if r["source"] == "vigente" and r["view"] == "escritorio"
                   and r["language"] == language and r["key"] == ["control-por-agentes",
                   "Ejecutar con los mismos efectos que la interfaz", "Acción sin atajo propio"])
        cases.append(resize)
        for scenario in ("Decisión pendiente de la persona", "Cambio del responsable durante la revisión"):
            decision, = (r for r in rows.values() if r["source"] == MIGRATION and r["view"] == "escritorio"
                         and r["language"] == language and r["key"][-1] == scenario)
            cases.append(decision)
        with record(cases, "migration.gpui.Projects.test_control"):
            route = Projects("test_control")
            route.language = language
            try:
                route.setUp()
                route.test_control()
            finally:
                route.doCleanups()
            for case in cases:
                action = "services.request_stop" if case["source"] == MIGRATION else case["key"][1]
                verified = checks["services.filter"] + checks["layout.resize"] if case is resize else checks[action]
                case.update(result="ok", evidence=dict(language=language, view="escritorio",
                                                       checks=verified))


def project_routes(rows):
    navigation(rows)
    if os.getenv("TRAMA_DESKTOP","gpui") == "gpui":
        desktop_files(rows)
        desktop_git(rows)
        desktop_tabs(rows)
        agent_routes(rows)
        check_routes(rows, "web_route", {
            ("acceso-web-local", "Reservar la vista para el equipo local", "Visita manual desde un navegador nuevo"),
            ("acceso-web-local", "Reservar la vista para el equipo local", "Intento desde otra red u otro sitio"),
            ("acceso-web-local", "Compartir la interfaz en curso", "Continuar una lectura"),
        })
    check_routes(rows, "catalog_route", {
        ("catalogo-openspec", "Buscar en la lista de especificaciones", "Cambio del filtro con una consulta activa"),
    }, source="ocultar-archivados-en-cambios")
    check_routes(rows, "history_route", {
        ("catalogo-openspec", "Representar ramas y especificaciones en el historial", "Consulta sin efectos sobre Git"),
    })
    check_routes(rows, "delete_route", {
        ("catalogo-openspec", "Proteger el destino y el trabajo en curso", "Cambio externo durante el diálogo"),
    })
    check_routes(rows, "editor_route", {
        ("catalogo-openspec", "Guardar o descartar la edición manual", "Salida accidental con cambios pendientes"),
        ("catalogo-openspec", "Proteger la edición ante cambios externos y errores", "Escritura de otro proceso"),
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    routes = parser.add_mutually_exclusive_group()
    routes.add_argument("--ui", action="store_true")
    routes.add_argument("--navigation", action="store_true", help="Solo CLI y navegación entre proyectos")
    args = parser.parse_args()
    result = collect()
    if args.ui:
        project_routes(result)
    elif args.navigation:
        navigation(result)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if any(row["result"] == "failed" for row in result.values()):
        raise SystemExit(1)
