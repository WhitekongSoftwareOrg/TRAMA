"""Control requests run on the Textual event loop."""
import asyncio
import json
import subprocess
from dataclasses import replace
from pathlib import Path

from .preferences import PALETTES, Settings
from .agent_actions import Actions
from .agent_cli import ROOT, guide
from .agent_channel import Channel, process
from .agent_protocol import ACTIONS, LOCAL_ONLY, SECTIONS, Rejected, response, identifier, parse, unique
from .agent_review import Links, Review
from .agent_schedule import Schedule
from . import specs
from .agents import MODES

PROJECT = {"issue.open", "editor.open", "documents.list", "document.open", "catalog.filter", "entry.select", "plan.create", "plan.edit",
           "plan.attach", "baseline.start", "development.start", "progress.jump", "base.select", "base.update",
           "base.list", "git.configure", "branch.create", "diff.show", "git.upload", "pr.create", "pr.open",
           "conflict.check", "conflict.resolve", "files.list", "files.expand", "files.root", "file.open",
           "services.filter", "services.refresh", "layout.resize"}
WRITE = {"editor.open", "plan.create", "plan.edit", "baseline.start", "development.start", "git.configure", "branch.create",
         "git.upload", "pr.create", "base.update", "base.select", "conflict.resolve"}
GLOBAL = {"connections", "sessions", "settings", "clone", "folder", "free"}
SAFE = {"files", "services", "progress", "specs", "expanded", "connections", "settings", "diff"}
QUERIES = {"targets.list", "sections.list", "documents.list", "theme.list", "settings.list", "base.list"}


class Control(Actions):
    def __init__(self, app):
        self.app = app
        self.results = {}
        self.jobs = set()
        self.channel = Channel(self.request, lambda: app.prefs.language, self.revoked)
        self.schedule = Schedule(self)

    async def open(self):
        try:
            await self.channel.open()
            self.schedule.recover()
            self.app.set_interval(.5, self.schedule.tick)
        except (OSError, Rejected):
            self.app.notify(Rejected("offline").diagnostic(self.app.prefs.language)["message"], severity="warning")

    async def close(self):
        await self.channel.close()
        for job in self.jobs:
            job.cancel()
        await asyncio.gather(*self.jobs, return_exceptions=True)

    def revoked(self, link, reason):
        self.schedule.retire("instance=? AND generation=?", (self.channel.instance, link.generation), reason)
        self.results.pop(link.generation, None)

    def verify(self, link):
        if not self.channel.current(link) or self.scope(link.session) != (
                link.phase, link.project, link.folder, link.key, link.pid, link.started):
            raise Rejected("denied")

    def tabs(self, link):
        return [t for t in self.app.pages if link.phase == "free" or t.path == link.project]

    def catalog(self, link, tab):
        if not tab.path or not tab.path.is_dir():
            raise Rejected("project")
        store = self.app.store
        entries = store.catalog(tab.path, store.branches(tab.path),
                                active_keys={a.key for a in self.app.agents if a.project == tab.path})
        return [item for item in entries if not link.key or item.key == link.key]

    def prepare(self, link, name, args):
        app = self.app
        if name in LOCAL_ONLY:
            raise Rejected("local")
        spec = ACTIONS[name]
        section = args.get("section")
        if link.phase != "free" and (spec.restricted or section and section not in SAFE
                or "decision" in args or args.get("root") == "project"
                or "entry" in args and args["entry"] != link.key):
            raise Rejected("denied")
        tab = unique(self.tabs(link), args["tab"]) if "tab" in args else None
        review = spec.review or "decision" in args
        if name == "section.open" and "entry" in args and section != "progress":
            raise Rejected("invalid", "entry")
        if "decision" in args and (section not in ("settings", "plan", "git", "clone", "folder", "free")
                                   or args["decision"] == "save" and section != "settings"):
            raise Rejected("invalid", "decision")
        if tab:
            if tab.path and not tab.path.is_dir():
                raise Rejected("target", "tab")
            if not tab.path and (name in PROJECT or section and section not in GLOBAL):
                raise Rejected("project")
            if tab.path and tab.path != link.project or tab.free and tab.session != link.session:
                review = True
            if link.key and (args.get("root") or section in ("files", "diff")
                             or name == "view.scroll" and args.get("area") in ("patch-scroll", "reader")):
                key = app.key if tab is app.active_page else tab.key
                if (key != link.key or tab.original and (args.get("root") or section == "files")
                        or tab is app.active_page and app.agent and app.agent.independent):
                    raise Rejected("denied")
        if section in {"terminal", "sessions", "git", "free", "clone", "folder"} and name == "section.open":
            review = True
        if name == "targets.list" and link.phase == "free":
            review = any(p != link.project for p in app.store.projects())
        if "entry" in args:
            items = [i for i in self.catalog(link, tab) if i.key == args["entry"]]
            if len(items) != 1:
                raise Rejected("target", "entry")
            item = items[0]
            if item.source and name in WRITE:
                raise Rejected("unavailable")
            if item.kind in ("archive", "draft") and name in ("plan.edit", "development.start"):
                raise Rejected("unavailable", "entry")
        if len(app.screen_stack) > 1 and name not in QUERIES:
            if name in ("session.resume", "history.search") and type(app.screen).__name__ != "SessionHistory":
                raise Rejected("dialog")
            if (isinstance(app.screen, (Review, Links)) or tab and tab is not app.active_page or name not in {
                    "folder.browse", "settings.preview", "plan.draft", "section.open", "section.close", "diff.show", "plan.attach", "clipboard.paste",
                    "field.select", "session.resume", "history.search", "connections.generate", "conflict.resolve", "view.scroll", "pr.open"}):
                raise Rejected("dialog")
        return tab, bool(review)

    def review_target(self, name, tab, args):
        app = self.app
        destination = str(tab.path or tab.session or app.tr("Proyectos")) if tab else app.TITLE
        if name == "alert.open":
            pending = app.pending_alerts()
            if not pending:
                raise Rejected("unavailable")
            destination = pending[0].name
        elif name == "targets.list":
            destination = "\n".join(map(str, app.store.projects()))
        elif name in ("file.open", "files.list", "files.expand", "files.root") and args["root"] == "branch":
            key = app.key if tab is app.active_page else tab.key
            branch = app.store.branches(tab.path).get(key.removeprefix("branch/"))
            if not branch:
                raise Rejected("target", "root")
            destination = str(branch.folder)
        elif name == "section.close" and args.get("decision") == "save":
            if not isinstance(app.screen, Settings):
                raise Rejected("dialog")
            destination += "\n" + str(app.screen.values())
        return destination

    def finish(self, link, ref, status, data=None, target=None, error=None):
        value = response(status, data, ref=ref, target=target, error=error)
        if self.channel.current(link):
            self.results.setdefault(link.generation, {})[ref] = value
            self.schedule.record(link, value)
        return value

    async def request(self, link, request):
        try:
            self.verify(link)
            command = parse(request)
            if command == "status":
                result = self.results.get(link.generation, {}).get(request["id"])
                if not result:
                    raise Rejected("target", "id")
                return result
            if command in ("context", "actions"):
                return response("succeeded", self.discovery(link, command), target={"instance": self.channel.instance})
            if command.startswith("schedule."):
                return self.schedule.command(link, command, request)
            return await self.dispatch(link, request["action"], request["args"], identifier())
        except Rejected as exc:
            return response("failed", error=exc.diagnostic(self.app.prefs.language))
        except Exception:
            return response("failed", error=Rejected("failed").diagnostic(self.app.prefs.language))

    def background(self, coroutine):
        job = asyncio.create_task(coroutine)
        self.jobs.add(job)
        job.add_done_callback(self.jobs.discard)

    async def dispatch(self, link, name, args, ref):
        app = self.app
        target = {"instance": self.channel.instance}
        try:
            self.verify(link)
            tab, review = self.prepare(link, name, args)
            target.update({k: args[k] for k in ("tab", "section", "entry", "document") if k in args})
            if review:
                snapshot = json.dumps(args, sort_keys=True, ensure_ascii=False)
                effect = ACTIONS[name].describe(app.prefs.language)
                origin = f"{link.session} · {app.tr(MODES[link.phase])} · {link.folder}"
                destination = self.review_target(name, tab, args)
                dialog = Review(origin, effect, destination + "\n" + snapshot)
                previous = app.screen

                def decide(allowed):
                    pending = self.results.get(link.generation, {}).get(ref)
                    if not pending or pending["status"] != "awaiting_user":
                        return
                    if not allowed:
                        self.finish(link, ref, "cancelled", target=target)
                        return
                    self.finish(link, ref, "pending", target=target)
                    self.background(self.execute(link, name, args, target, ref,
                                                 (snapshot, previous, destination)))

                app.push_screen(dialog, decide)
                return self.finish(link, ref, "awaiting_user", target=target)
            return await self.execute(link, name, args, target, ref)
        except Rejected as exc:
            return self.finish(link, ref, "failed", target=target, error=exc.diagnostic(app.prefs.language))

    async def execute(self, link, name, args, target, ref, approval=None):
        app = self.app
        try:
            self.verify(link)
            tab, review = self.prepare(link, name, args)
            if approval:
                snapshot, previous, destination = approval
                if (json.loads(snapshot) != args or previous is not app.screen or
                        destination != self.review_target(name, tab, args)):
                    raise Rejected("changed")
            elif review:
                raise Rejected("denied")
            if name in ("git.upload", "pr.create"):
                self.activate(tab)
                return await self.publication(link, name, args, target, ref)
            data = await self.perform(link, name, args, tab)
            return self.finish(link, ref, "succeeded", data, target)
        except Rejected as exc:
            error = exc
        except Exception:
            error = Rejected("failed")
        return self.finish(link, ref, "failed", target=target, error=error.diagnostic(app.prefs.language))

    async def perform(self, link, name, args, tab):
        app = self.app
        if name == "targets.list":
            projects = app.store.projects() if link.phase == "free" else [link.project]
            return dict(projects=[str(p) for p in projects],
                        tabs=[dict(id=t.id, project=str(t.path) if t.path else None,
                                   kind="jobs" if t.jobs else "project" if t.path else "free" if t.free else "home",
                                   active=t is app.active_page) for t in self.tabs(link)])
        if name in ("documents.list", "document.open", "editor.open"):
            branches = app.store.branches(tab.path)
            entries = []
            for item in self.catalog(link, tab):
                root = branches[item.branch].folder if item.branch else tab.path
                documents = dict(item.available(root))
                if name != "documents.list" and item.key == args["entry"]:
                    if args["document"] not in documents or args.get("origin", item.origin(root)) != item.origin(root):
                        raise Rejected("target", "document")
                    self.activate(tab)
                    result = app.open_document(item, root, args["document"], args.get("origin"))
                    if name == "editor.open":
                        from .widgets import MarkdownEditor
                        app.edit_document()
                        if not isinstance(app.screen, MarkdownEditor):
                            raise Rejected("unavailable")
                    return result
                entries.append(dict(entry=item.key, origin=item.origin(root), documents=list(documents),
                                    tasks=len(item.tasks), read_only=bool(item.source)))
            if name != "documents.list":
                raise Rejected("target", "entry")
            return entries
        if name == "theme.list":
            return {"theme": app.prefs.theme, "themes": sorted(PALETTES)}
        if name == "theme.set":
            if args["theme"] not in PALETTES:
                raise Rejected("theme", "theme")
            if app.save_settings(replace(app.prefs, theme=args["theme"])) is False:
                raise Rejected("failed")
            return {"theme": app.prefs.theme}
        if name.startswith("section.") or name == "sections.list":
            if name == "sections.list" and tab is not app.active_page:
                return dict(active=False, view=tab.view, sections=tab.sections or dict.fromkeys(SECTIONS, False))
            self.activate(tab)
            if name == "sections.list":
                return dict(active=True, view=app.view, sections=app.section_states(),
                            ports="all" if app.w("service-list").all_ports else "development",
                            widths={k: getattr(app.prefs, k) for k in ("left", "right", "files", "services")})
            section = args["section"]
            if "entry" in args and app.key != args["entry"]:
                if section != "progress" or len(app.screen_stack) != 1:
                    raise Rejected("target", "entry")
                app.select(args["entry"], resume=False)
            await app.set_section(section, name == "section.open", args.get("decision"))
            return dict(section=section, visible=app.section_states()[section], view=app.view)
        if name == "tab.select":
            self.activate(tab)
            return {"tab": app.active_page.id}
        return await self.action(link, name, args, tab)

    def environment(self, name):
        lang = self.app.prefs.language
        env = [f"TRAMA_CLI={ROOT / 'trama'}", f"TRAMA_AGENT_GUIDE={guide(lang)}", f"TRAMA_AGENT_LANGUAGE={lang}"]
        if self.channel.server:
            env.append(f"TRAMA_AGENT_LINK={self.channel.root / name}")
        return env

    def associate(self, name, phase, folder):
        if not self.channel.server:
            return
        try:
            pid = self.app.mux.pane_pid(name)
            if type(pid) is not int or pid <= 0:
                return
            stamp = process(pid)[1]
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
            # A client that exited on launch has no live pane to authorize.
            # Preserve the client's original diagnostic.
            return
        try:
            self.app.store.db.execute("INSERT INTO agent_origins VALUES (?,?,?,?,?)",
                                      (name, phase, str(folder), pid, stamp))
            if phase:
                self.renew(name)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError, Rejected):
            self.app.notify(Rejected("offline").diagnostic(self.app.prefs.language)["message"], severity="warning")

    def scope(self, name):
        store = self.app.store
        records = store.active({name})
        origin = store.origin(name)
        if not origin or not records or records[0].mode in ("shell", "baseline"):
            raise Rejected("denied")
        agent = records[0]
        phase, folder, pid, stamp = origin
        folder = Path(folder)
        project = agent.project
        if phase not in ("free", "create", "edit", "develop", "resolve") or agent.mode not in (phase, "resume"):
            raise Rejected("denied")
        if not folder.is_dir() or not project.is_dir():
            raise Rejected("denied")
        if agent.key:
            branch = store.branches(project).get(agent.key.removeprefix("branch/"))
            if not branch or branch.key != agent.key or branch.folder != folder or phase == "free":
                raise Rejected("denied")
        elif folder != project or phase != "free":
            raise Rejected("denied")
        if phase == "free" and project == self.app.free_root:
            project = None
        return phase, project, folder, agent.key, pid, stamp

    def renew(self, name):
        phase, project, folder, key, pid, stamp = self.scope(name)
        if self.app.mux.pane_pid(name) != pid or process(pid)[1] != stamp:
            raise Rejected("denied")
        return self.channel.bind(name, phase, project, folder, key, pid, self.channel.root / name)

    def prune(self, sessions):
        for name, (_, link) in tuple(self.channel.links.items()):
            if name not in sessions or not self.channel.current(link):
                self.channel.revoke(name)

    def local_renew(self, name):
        store = self.app.store
        origin = store.origin(name)
        if origin and not origin[0]:
            agent, = store.active({name})
            phase = "edit" if agent.key else "free"
            if not agent.key and store.db.execute("SELECT 1 FROM branches WHERE folder=?", (origin[1],)).fetchone():
                raise Rejected("denied")
            store.db.execute("UPDATE agent_origins SET phase=? WHERE name=?", (phase, name))
        return self.renew(name)

    def discovery(self, link, command):
        app = self.app
        tabs = self.tabs(link)
        if command == "context":
            tab = next((t for t in tabs if t.session == link.session or link.project and t.path == link.project), None)
            if not tab and app.active_page in tabs and app.at_home:
                tab = app.active_page
            selected = (app.key if tab is app.active_page else tab.key) if tab else ""
            if link.key and selected != link.key:
                selected = ""
            return dict(instance=self.channel.instance, session=link.session, phase=link.phase,
                        scope="application" if link.phase == "free" else "worktree",
                        project=str(link.project) if link.project else None, folder=str(link.folder),
                        tab=tab.id if tab else None, entry=selected or None, language=app.prefs.language)
        result = []
        lang = app.prefs.language
        for name, spec in ACTIONS.items():
            code = None
            if name in LOCAL_ONLY:
                code = "local"
            elif spec.restricted and link.phase != "free":
                code = "denied"
            elif name in PROJECT and (not app.project or app.active_page not in tabs):
                code = "project"
            elif name in ("plan.draft", "plan.attach", "folder.browse", "settings.preview", "conflict.resolve") and len(app.screen_stack) == 1:
                code = "dialog"
            elif name in WRITE and app.project and specs.read_only(app.project, app.items):
                code = "unavailable"
            elif name in WRITE and app.busy:
                code = "unavailable"
            elif len(app.screen_stack) > 1 and name not in QUERIES and name not in (
                    "folder.browse", "settings.preview", "plan.draft", "section.open", "section.close", "view.scroll", "field.select", "plan.attach",
                    "diff.show", "clipboard.paste", "connections.generate", "conflict.resolve", "pr.open"):
                code = "dialog"
            result.append(dict(id=name, description=spec.describe(lang), effect=spec.describe(lang),
                               schema=spec.schema(), available=not code,
                               reason=Rejected(code).diagnostic(lang) if code else None,
                               review=spec.review or ("conditional" if "tab" in spec.required or name == "targets.list" else False),
                               schedulable=spec.schedule))
        return result

    def activate(self, tab):
        if self.app.active_page is not tab:
            self.app.switch_tab(self.app.pages.index(tab))
        if self.app.active_page is not tab:
            raise Rejected("target", "tab")
