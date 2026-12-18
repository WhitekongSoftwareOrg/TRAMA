"""Version 1 of the local control protocol. No imports from the UI."""
from dataclasses import dataclass
import uuid

ERRORS = {
    "local": ("Solo en la interfaz local", "Local interface only"),
    "version": ("Versión incompatible", "Incompatible version"),
    "invalid": ("Comprueba los parámetros", "Check parameters"),
    "action": ("Acción desconocida", "Unknown action"),
    "target": ("Destino ausente o ambiguo", "Missing or ambiguous target"),
    "unavailable": ("Acción no disponible", "Action unavailable"),
    "offline": ("Sin vínculo local. Comprueba Ctrl+G en Trama.", "No local link. Check Ctrl+G in Trama."),
    "denied": ("Fuera del ámbito autorizado", "Outside authorized scope"),
    "project": ("Se necesita un proyecto", "Project required"),
    "dialog": ("Resuelve primero el diálogo abierto", "Finish the open dialog first"),
    "theme": ("Tema desconocido", "Unknown theme"),
    "failed": ("No se pudo completar la operación", "Operation could not be completed"),
    "schedule": ("Acción no programable", "Cannot schedule this action"),
    "time": ("Indica un instante futuro con zona horaria", "Provide a future time with offset"),
    "conflict": ("La clave ya tiene otros datos", "Key already used with different data"),
    "changed": ("Ha cambiado el destino o la solicitud", "Target or request has changed"),
}


class Rejected(Exception):
    def __init__(self, code, field=None):
        self.code, self.field = code, field

    def diagnostic(self, language):
        error = dict(code=self.code, message=ERRORS[self.code][language == "en"])
        if self.field:
            error["field"] = self.field
        return error


def identifier():
    return uuid.uuid4().hex


def response(status, data=None, *, ref=None, target=None, error=None):
    value = {"version": 1, "id": ref or identifier(), "status": status, "target": target}
    if error:
        value["error"] = error
    else:
        value["data"] = data
    return value


def unique(items, key, field="tab"):
    found = [item for item in items if item.id == key]
    if len(found) != 1:
        raise Rejected("target", field)
    return found[0]


SECTIONS = ("files", "services", "progress", "specs", "terminal", "expanded", "sessions",
            "settings", "connections", "diff", "plan", "clone", "folder", "free", "git", "base")
VALUES = {
    "field": ("repo-url", "repo-parent", "path", "description", "session-search", "base-filter", "git-name",
              "git-email", "git-url", "custom-accent", "pr-title", "pr-body", "pr-base"),
    "section": SECTIONS, "filter": ("all", "base", "changes", "pending"),
    "status": ("all", "working", "push", "pr"), "scope": ("branch", "pending"),
    "panel": ("left", "right", "files", "services"), "root": ("project", "branch"),
    "destination": ("project", "trama"), "ports": ("all", "development"),
    "language": ("es", "en"), "shell_layout": ("center", "bottom"),
    "source": ("document", "terminal", "selection"), "area": ("reader", "right", "service-list", "patch-scroll"),
    "decision": ("discard", "save"), "tool": ("codex", "claude", "pi", "opencode", "agy"),
}
for key in ("planning_tool", "development_tool", "conflict_tool"):
    VALUES[key] = VALUES["tool"]
TYPES = {"width": int, "index": int, "lines": int, "font_size": int, "expanded": bool,
         "full_permissions": bool, "attachments": list, "args": dict, "hidden": bool, "ssh": bool}


def validate(args, required, optional=()):
    if type(args) is not dict:
        raise Rejected("invalid", "args")
    for field in required:
        if field not in args:
            raise Rejected("invalid", field)
    for field, value in args.items():
        if field not in required and field not in optional:
            raise Rejected("invalid", "args")
        if (type(value) is not TYPES.get(field, str)
                or field in VALUES and value not in VALUES[field]
                or isinstance(value, str) and ("\0" in value or not value and field not in ("ref", "query", "font", "description"))
                or field == "attachments" and not all(type(p) is str and p and "\0" not in p for p in value)):
            raise Rejected("invalid", field)


@dataclass(frozen=True)
class Action:
    es: str
    en: str
    required: tuple
    optional: tuple
    review: bool
    schedule: bool
    restricted: bool

    def describe(self, language):
        return self.en if language == "en" else self.es

    def schema(self):
        def field(name):
            if name in VALUES:
                return {"enum": list(VALUES[name])}
            return {"type": {int: "integer", bool: "boolean", list: "array", str: "string"}[TYPES.get(name, str)]}
        schema = {"type": "object", "required": list(self.required), "additionalProperties": False,
                  "properties": {k: field(k) for k in self.required + self.optional}}
        if self.optional in (("text", "key"), ("session", "field"), ("path", "index")):
            schema["oneOf"] = [{"required": [k]} for k in self.optional]
        if "source" in self.required:
            schema["oneOf"] = [{"properties": {"source": {"const": key}}, "required": fields}
                               for key, fields in (("selection", []), ("terminal", ["session"]),
                                                   ("document", ["entry", "document"]))]
        return schema


ACTIONS = {}
LOCAL_ONLY = {
    "editor.confirm": ("Editar, guardar o descartar Markdown", "Edit, save or discard Markdown"),
    "change.complete": ("Marcar como completada", "Mark as completed"),
    "jobs.conversation": ("Iniciar conversación de programación", "Start scheduling conversation"),
    "services.stop": ("Confirmar o cancelar la parada", "Confirm or cancel stopping a service"),
}


def register(name, es, en, required="", optional="", *, review=False, schedule=False, restricted=True):
    ACTIONS[name] = Action(es, en, tuple(required.split()), tuple(optional.split()), review, schedule, restricted)


for name, labels in LOCAL_ONLY.items():
    register(name, *labels, review=True)

register("targets.list", "Enumerar pestañas y proyectos", "List tabs and projects", restricted=False)
register("documents.list", "Enumerar documentos", "List documents", "tab", restricted=False)
register("document.open", "Leer documento", "Read document", "tab entry document", "origin", schedule=True, restricted=False)
register("sections.list", "Consultar secciones", "Inspect sections", "tab", restricted=False)
register("section.open", "Mostrar sección", "Show section", "tab section", "entry", schedule=True, restricted=False)
register("section.close", "Ocultar sección", "Hide section", "tab section", "decision", schedule=True, restricted=False)
register("theme.list", "Consultar temas", "List themes", restricted=False)
register("theme.set", "Guardar tema", "Save theme", "theme", schedule=True, restricted=False)
register("home.open", "Volver a Inicio", "Go home")
register("folder.browse", "Explorar carpetas del selector", "Browse folder picker", "tab path hidden", review=True)
register("settings.preview", "Probar tema y acento en Ajustes", "Preview theme and accent in Settings", "tab theme accent", review=True)
register("plan.draft", "Editar descripción de propuesta", "Edit proposal description", "tab description", review=True)
register("project.open", "Abrir carpeta", "Open folder", "path", review=True)
register("project.clone", "Clonar y abrir", "Clone and open", "url parent", review=True)
register("tab.open", "Nueva pestaña", "New tab")
register("tab.select", "Activar pestaña", "Activate tab", "tab", review=True)
register("tab.close", "Cerrar pestaña y terminar su sesión libre", "Close tab and end its free session", "tab", review=True)
register("settings.list", "Consultar preferencias", "Inspect preferences")
register("settings.save", "Guardar preferencias", "Save settings", "",
         "language tool planning_tool development_tool conflict_tool full_permissions font font_size accent shell_layout", review=True)
register("background.show", "Elegir paisaje", "Select scene", "index")
register("app.quit", "Salir de Trama", "Exit Trama", review=True)
register("catalog.filter", "Filtrar catálogo", "Filter catalog", "tab filter", "query status")
register("jobs.open", "Abrir tareas programadas", "Open scheduled tasks", "", "query", review=True)
register("issue.open", "Abrir formulario de incidencia", "Open issue form", "tab", review=True)
register("editor.open", "Abrir editor local", "Open local editor", "tab entry document", "origin", review=True)
register("entry.select", "Seleccionar entrada", "Select entry", "tab entry", review=True)
register("plan.create", "Iniciar propuesta", "Start proposal", "tab description", "attachments", review=True)
register("plan.attach", "Editar adjuntos del borrador", "Edit draft attachments", "tab", "path index", review=True)
register("plan.edit", "Modificar especificación", "Edit specification", "tab entry", review=True)
register("baseline.start", "Revisar proyecto", "Review project", "tab", review=True)
register("development.start", "Iniciar o recuperar desarrollo", "Start or resume development", "tab entry", review=True, schedule=True)
register("progress.jump", "Ir a tarea", "Jump to task", "tab entry index", restricted=False)
register("session.start", "Nueva sesión libre", "New free session", "tab tool destination", review=True)
register("session.resume", "Retomar sesión", "Resume session", "session", review=True)
register("session.close", "Terminar sesión libre o fallida", "End free or failed session", "session", review=True)
register("history.search", "Buscar sesiones", "Search sessions", "", "query", review=True)
register("history.filter", "Filtrar recientes", "Filter recent sessions", "", "tool", review=True)
register("alert.open", "Abrir aviso prioritario", "Open highest priority alert", review=True)
register("terminal.focus", "Enfocar terminal", "Focus terminal", "tab session", review=True)
register("terminal.scroll", "Desplazar terminal", "Scroll terminal", "tab session lines", review=True)
register("terminal.input", "Enviar entrada a terminal", "Send terminal input", "tab session", "text key", review=True)
register("clipboard.copy", "Copiar al portapapeles", "Copy to clipboard", "tab source", "session entry document", review=True)
register("clipboard.paste", "Pegar en terminal o formulario", "Paste into terminal or form", "tab", "session field", review=True)
register("field.select", "Seleccionar texto de campo", "Select field text", "tab field", review=True)
register("view.scroll", "Desplazar vista", "Scroll view", "tab area lines", restricted=False)
register("base.list", "Consultar bases", "List bases", "tab", "query")
register("base.select", "Elegir base", "Select base", "tab ref", review=True)
register("base.update", "Actualizar base", "Update base", "tab ref", review=True)
register("git.configure", "Revisar configuración Git", "Review Git settings", "tab", "name email url ssh", review=True)
register("branch.create", "Crear rama", "Create branch", "tab entry", review=True)
register("diff.show", "Mostrar diferencias", "Show diff", "tab entry scope", "file", restricted=False)
register("git.upload", "Revisar y subir rama", "Review and push branch", "tab entry", review=True)
register("pr.create", "Revisar solicitud de integración", "Review pull request", "tab entry", "base title body", review=True)
register("pr.open", "Abrir enlace de solicitud", "Open pull request link", "tab entry", review=True)
register("conflict.check", "Comprobar conflictos", "Check conflicts", "tab entry", review=True)
register("conflict.resolve", "Abrir agente para conflictos", "Open conflict agent", "tab entry", review=True)
register("files.root", "Elegir raíz", "Select root", "tab root")
register("files.list", "Actualizar árbol", "Refresh file tree", "tab root", restricted=False)
register("files.expand", "Expandir o recoger carpeta", "Expand or collapse folder", "tab root path expanded", restricted=False)
register("file.open", "Abrir externamente", "Open externally", "tab root path", review=True)
register("services.filter", "Filtrar puertos", "Filter ports", "tab ports", restricted=False)
register("services.refresh", "Actualizar servicios", "Refresh services", "tab", restricted=False)
register("layout.resize", "Ajustar ancho", "Resize panel", "tab panel width", restricted=False)
register("connections.generate", "Generar código en pantalla", "Generate code on screen", review=True)


def parse(request):
    if not isinstance(request, dict) or type(request.get("version")) is not int or request["version"] != 1:
        raise Rejected("version")
    command = request.get("command")
    fields = {"actions": (), "context": (), "status": ("id",), "schedule.list": (),
              "schedule.show": ("id",), "schedule.cancel": ("id",),
              "run": ("action", "args"), "schedule.create": ("action", "args", "key", "at")}
    if not isinstance(command, str) or command not in fields:
        raise Rejected("action")
    validate({k: v for k, v in request.items() if k != "version"}, ("command", *fields[command]))
    if "action" in request:
        spec = ACTIONS.get(request["action"])
        if not spec:
            raise Rejected("action")
        args = request["args"]
        validate(args, spec.required, spec.optional)
        if "status" in args and args.get("filter") != "changes":
            raise Rejected("invalid", "status")
        exclusive = {"terminal.input": ("key", "text"), "clipboard.paste": ("session", "field"),
                     "plan.attach": ("path", "index")}.get(request["action"])
        if exclusive and sum(k in args for k in exclusive) != 1:
            raise Rejected("invalid", "/".join(exclusive))
        if request["action"] == "clipboard.copy":
            required = {"selection": set(), "terminal": {"session"}, "document": {"entry", "document"}}
            if set(args) - {"source", "tab"} != required[args["source"]]:
                raise Rejected("invalid", "source")
    return command
