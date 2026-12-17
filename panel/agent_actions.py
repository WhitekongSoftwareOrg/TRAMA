"""Domain adapters for the explicit control catalog. No key or method dispatch."""
import asyncio
from dataclasses import asdict, replace
from pathlib import Path
from urllib.parse import urlsplit

from textual.widgets import Input, TextArea, OptionList

from . import clone, preferences, scenery, specs
from .agent_protocol import Rejected
from .attachments import Attachment
from .progress import TaskPoint
from .widgets import Folder, NewSpec, terminal_key


def require(condition, field=None):
    if not condition:
        raise Rejected("unavailable", field)


def local_path(value, directory=False):
    path = Path(value)
    require(path.is_absolute() and (path.is_dir() if directory else path.is_file()), "path")
    return path.resolve(strict=True)


class Actions:
    async def action(self, link, name, args, tab):
        app = self.app
        if name == "folder.browse":
            screen = app.screen
            require(isinstance(screen, Folder))
            screen.path = local_path(args["path"], directory=True)
            screen.hidden_dirs = args["hidden"]
            screen.refresh_dirs()
            return {"paths": [str(p) for p in screen.paths]}
        if name == "plan.draft":
            require(isinstance(app.screen, NewSpec))
            app.screen.query_one(TextArea).load_text(args["description"])
            app.screen.update_submit()
            return {"edited": True}
        if name == "settings.preview":
            screen = app.screen
            require(isinstance(screen, preferences.Settings))
            require(args["theme"] in preferences.PALETTES and preferences.HEX_COLOR.fullmatch(args["accent"]))
            screen.query_one("#pick-theme").value = args["theme"]
            screen.query_one("#pick-accent").value = "custom"
            screen.query_one("#custom-accent").value = args["accent"]
            screen.preview_colors()
            return {"preview": True}
        if name == "project.open":
            path = local_path(args["path"], directory=True)
            app.open_project(path)
            require(app.project == specs.project_root(path))
        elif name == "project.clone":
            url = args["url"]
            clone.repo_name(url)
            require(not (url.startswith(("http:", "https:")) and urlsplit(url).username), "url")
            folder = await clone.clone_repo(url, local_path(args["parent"], directory=True))
            self.verify(link)
            require(len(app.screen_stack) == 1)
            app.open_project(folder)
            require(app.project == folder)
        elif name == "jobs.open":
            app.action_jobs()
            require(app.active_page.jobs)
            if "query" in args:
                app.w("job-search").value = args["query"]
                app.render_jobs()
        elif name == "home.open":
            app.action_home()
            require(app.at_home)
        elif name == "tab.open":
            app.action_new_tab()
            require(app.at_home)
        elif name == "tab.close":
            app.close_tab(app.pages.index(tab))
            require(tab not in app.pages)
        elif name == "settings.list":
            return dict(settings=asdict(app.prefs), tools=[k for k, v in preferences.installed().items() if v],
                        fonts=["", "auto", *preferences.fonts()], backgrounds=[p.stem for p in scenery.SCENES])
        elif name == "settings.save":
            if "accent" in args:
                require(preferences.HEX_COLOR.fullmatch(args["accent"]), "accent")
            for key in preferences.TOOL_FIELDS.keys() & args.keys():
                require(preferences.installed().get(args[key]), key)
            if "font" in args:
                require(args["font"] in ("", "auto", *preferences.fonts()), "font")
            require(args.get("font_size", 0) in (0, *range(6, 49)), "font_size")
            prefs = replace(app.prefs, **args)
            if prefs.tool != app.prefs.tool:
                prefs.free_tool = prefs.tool
            require(app.save_settings(prefs) is not False)
            return {k: getattr(app.prefs, k) for k in args}
        elif name == "background.show":
            require(app.at_home and 0 <= args["index"] < len(scenery.SCENES), "index")
            app.scenery.choose(args["index"])
            return dict(index=app.scenery.scene)
        elif name == "app.quit":
            app.call_after_refresh(app.exit)
            return {"exiting": True}
        else:
            if tab:
                self.activate(tab)
            if name == "issue.open":
                app.action_issue()
                require(isinstance(app.screen, NewSpec) and app.screen.issue_project == app.project)
                return {"tab": tab.id}
            if name in {"catalog.filter", "entry.select", "plan.create", "plan.attach", "plan.edit",
                        "development.start", "baseline.start", "progress.jump"}:
                return await self.planning(name, args)
            if name.startswith(("history.", "session.", "alert.", "terminal.", "clipboard.", "field.")):
                return await self.sessions(name, args)
            if name.startswith(("base.", "git.", "branch.", "diff.", "pr.", "conflict.")):
                return await self.git_action(link, name, args)
            return await self.panel_action(name, args)
        return {"tab": app.active_page.id}

    def select_entry(self, args, resume=False):
        app = self.app
        if app.key != args["entry"] or resume:
            app.select(args["entry"], resume=resume)
        require(app.current and app.current.key == args["entry"], "entry")

    async def planning(self, name, args):
        app = self.app
        if name == "catalog.filter":
            app.filter_catalog(args["filter"], args.get("status", "all"), args.get("query"))
            return {"filter": app.category}
        if name == "entry.select":
            self.select_entry(args, resume=True)
            return {"entry": app.current.key}
        if name == "progress.jump":
            item = next(i for i in app.items if i.key == args["entry"])
            index = args["index"]
            require(0 <= index < len(item.tasks), "index")
            self.select_entry(args)
            await app.set_section("progress", True)
            await asyncio.sleep(0)
            point = list(app.w("trail-tasks").query(TaskPoint))[index]
            point.jump()
            require(app.focused is point.detail)
            return {"index": index, "checked": item.tasks[index][0]}
        if name == "plan.attach":
            editor = app.screen
            require(isinstance(editor, NewSpec))
            require(("path" in args) != ("index" in args))
            if "path" in args:
                path = local_path(args["path"])
                editor.attachments.append(Attachment(path.name, path))
            else:
                require(0 <= args["index"] < len(editor.attachments), "index")
                editor.attachments.pop(args["index"])
            editor.render_files()
            return {"count": len(editor.attachments)}
        require(not app.busy and not specs.read_only(app.project, app.items))
        if "entry" in args:
            self.select_entry(args)
        mode = {"development.start": "develop", "plan.create": "create", "plan.edit": "edit",
                "baseline.start": "baseline"}[name]
        if mode == "baseline":
            app.action_baseline()
        else:
            paths = [local_path(p) for p in args.get("attachments", [])]
            if mode == "create":
                require(args["description"].strip() or paths, "description")
            session = await app.launch(mode, args.get("description", ""), [Attachment(p.name, p) for p in paths])
            require(session)
            return {"session": session, "phase": mode}
        require(app.agent and app.agent.mode == mode)
        return {"session": app.agent.name, "phase": mode}

    async def sessions(self, name, args):
        from .recent import SessionHistory, Entry
        app = self.app
        session = args.get("session")
        if name == "session.start":
            tool = args["tool"]
            folder = app.project if args["destination"] == "project" else app.free_root
            require(folder and preferences.installed()[tool])
            previous = app.agent
            app.open_independent("free", folder, tool)
            require(app.agent and app.agent != previous and app.agent.mode == "free")
            return dict(session=app.agent.name, tab=app.active_page.id)
        if name == "session.close":
            tab = next((t for t in app.pages if t.free and t.session == session), None)
            if tab:
                app.close_tab(app.pages.index(tab))
                require(tab not in app.pages)
            else:
                require(app.agent and app.agent.name == session and app.terminal.dead)
                app.mux.close(session)
                app.poll()
            require(session not in app.mux.sessions())
            return dict(closed=True)
        if name == "alert.open":
            pending = app.pending_alerts()
            require(pending)
            app.action_alert()
            require(pending[0].name in (app.terminal.name_id, app.bottom.name_id))
            return {"session": pending[0].name}
        if name == "history.filter":
            if not app.at_home:
                app.action_home()
            tool = args.get("tool", "")
            require(tool in app.history_tools, "tool")
            app.history_filter = tool
            app.render_history()
            app.action_recent()
            return {"sessions": [e.key for e in app.recent]}
        if name == "history.search":
            if not isinstance(app.screen, SessionHistory):
                app.action_agents()
                await app.screen._mounted_event.wait()
            screen = app.screen
            require(isinstance(screen, SessionHistory))
            if screen.scan:
                await asyncio.wrap_future(screen.scan)
                require(app.screen is screen)
                screen.check_scan()
            screen.query_one(Input).value = args.get("query", "")
            screen.filter_results()
            return {"sessions": [{"id": e.key, "tool": e.tool} for e in screen.matches]}
        if name == "session.resume":
            if isinstance(app.screen, SessionHistory):
                matches = app.screen.matches
            else:
                matches = [Entry(a, None) for a in app.agents] + app.recent
            entry = next((e for e in matches if e.key == session), None)
            require(entry, "session")
            if isinstance(app.screen, SessionHistory):
                app.screen.dismiss()
            app.resume_recent(entry)
            require((app.agent and session in (app.agent.name, app.agent.native)) or app.bottom.name_id == session)
            return {"tab": app.active_page.id}
        if name == "clipboard.copy" and args["source"] != "terminal":
            if args["source"] == "document":
                require(app.current and app.current.key == args.get("entry") and not app.agent)
                require(dict(app.current.available(app.branches[app.current.branch].folder
                        if app.current.branch else app.project)).get(args.get("document")) == app.doc)
                app.copy_to_clipboard(app.w("body").source)
            else:
                app.action_copy_selection()
            return {"copied": True}
        if name == "field.select" or name == "clipboard.paste" and not session:
            field = args.get("field")
            require(field in ("repo-url", "repo-parent", "path", "description", "session-search",
                              "base-filter", "git-name", "git-email", "git-url", "custom-accent",
                              "pr-title", "pr-body", "pr-base"), "field")
            widget = app.screen.query_one("#" + field)
            require(not widget.disabled)
            app.screen.set_focus(widget)
            if name == "field.select":
                app.action_select_field()
            else:
                await app.action_system_paste()
            return {"field": field}
        require(session and len(app.screen_stack) == 1 and app.w("center").display)
        console = app.bottom if app.bottom.name_id == session else app.terminal
        require(console.name_id == session and (console is app.bottom or app.agent and app.agent.name == session)
                and session in app.mux.sessions(), "session")
        if name == "terminal.input":
            require(("text" in args) != ("key" in args))
            if "key" in args:
                key = terminal_key(args["key"])
                require(key, "key")
                app.mux.send(session, key)
            else:
                app.mux.paste(session, args["text"])
        elif name == "terminal.scroll":
            console.scroll_history(args["lines"])
        elif name == "clipboard.copy":
            app.copy_to_clipboard(str(console.content).rstrip())
        else:
            app.screen.set_focus(console)
            if name == "clipboard.paste":
                await app.action_system_paste()
        return dict(session=session)

    async def publication(self, link, name, args, target, ref):
        from .pulls import PullRequest
        from .git_ui import ReviewPush
        app = self.app
        require(not app.busy and app.access.remote)
        self.select_entry(args)
        review = PublicationReview(self, link, ref, target, app.active_page)
        if name == "git.upload":
            mounted = await app.action_upload(review=review)
            require(isinstance(app.screen, ReviewPush))
        else:
            mounted = await app.action_pull_request(review=review)
            require(isinstance(app.screen, PullRequest))
        dialog = app.screen
        await mounted
        if name == "pr.create":
            for key in ("base", "title"):
                if key in args:
                    dialog.query_one("#pr-" + key).value = args[key]
            if "body" in args:
                dialog.query_one(TextArea).load_text(args["body"])
        require(app.screen is dialog)
        review.entry = app.key
        return self.finish(link, ref, "awaiting_user", {"step": "git"}, target)

    async def git_action(self, link, name, args):
        from . import repository as git
        from .conflicts import ConflictDialog
        from .diffs import DiffViewer, Comparison
        from .pulls import PullRequest
        app = self.app
        require(not specs.read_only(app.project, app.items) and not app.busy)
        if name in ("base.list", "base.select"):
            options = ["", *git.base_options(app.project)]
            if name == "base.select":
                require(args["ref"] in options and not app.active_page.updating_base, "ref")
                app.choose_base(args["ref"])
            return dict(ref=app.base_ref, options=[r for r in options if args.get("query", "").casefold()
                                                   in (git.base_name(r) or app.checkout).casefold()])
        if name == "base.update":
            require(args["ref"] == app.base_ref and not app.active_page.checking_base, "ref")
            tab = app.active_page
            await app.action_update_base().wait()
            result = tab.base_status
            require(result and not result.error and not (result.ahead and result.behind))
            return {"ref": args["ref"]}
        if name == "git.configure":
            identity = git.identity(app.project)
            option = git.github_ssh_option(app.project, app.access.remote)
            change = None
            if "ssh" in args:
                require(option, "ssh")
                if option.enabled != args["ssh"]:
                    change = option
            require("url" not in args or not app.access.remote, "url")
            project = app.project
            await asyncio.to_thread(git.configure, project, args.get("name", identity[0]),
                                    args.get("email", identity[1]), args.get("url", ""), ssh_change=change)
            if app.project == project:
                app.inspect_git()
                app.poll()
            return {"configured": True}
        if name == "diff.show":
            item = next(i for i in app.items if i.key == args["entry"])
            branch = app.branches.get(item.branch)
            pending = args["scope"] == "pending"
            require(pending or branch, "scope")
            comparison = Comparison.load(app.project, branch, pending)
            paths = [path for path, _ in comparison.files]
            require("file" not in args or args["file"] in paths, "file")
            if len(app.screen_stack) == 1:
                self.select_entry(args)
                await app.push_screen(DiffViewer(app.project, branch, item.title))
            screen = app.screen
            require(isinstance(screen, DiffViewer) and screen.branch == branch and app.key == item.key)
            screen.pending = pending
            screen.reload()
            require(screen.comparison and screen.comparison.files == comparison.files)
            if "file" in args:
                index = paths.index(args["file"])
                screen.query_one(OptionList).highlighted = index
                screen.show_file(index)
            return {"files": paths, "scope": args["scope"], "file": args.get("file")}
        if len(app.screen_stack) != 1:
            require(app.key == args["entry"])
        else:
            self.select_entry(args)
        if name == "branch.create":
            require(not app.current.branch)
            await app.action_branch()
            require(app.current and app.current.branch)
            return {"entry": app.current.key}
        if name == "pr.open":
            url = app.store.review(app.forge, app.current.branch) if app.forge else ""
            if isinstance(app.screen, PullRequest):
                url = app.screen.query_one("#pr-link").url
            require(url and url.startswith(("https://", "http://")))
            app.open_url(url)
            return {"opened": True}
        if name == "conflict.check":
            app.action_check_conflicts()
            screen = app.screen
            require(isinstance(screen, ConflictDialog))
            await screen._mounted_event.wait()
            await screen.comparison_worker.wait()
            require(screen.result_check)
            return {"conflicts": len(screen.result_check.files)}
        if name == "conflict.resolve":
            screen = app.screen
            require(isinstance(screen, ConflictDialog) and screen.result_check and screen.result_check.files
                    and app.checkable_review(app.current) == screen.result_check.url)
            screen.dismiss()
            session = await app.launch("resolve", screen.result_check.context(screen.remote))
            require(session)
            return {"session": session}
        raise Rejected("action")


    async def panel_action(self, name, args):
        from .connection_ui import ConnectionPanel
        from .diffs import DiffViewer
        app = self.app
        if name == "view.scroll":
            area = args["area"]
            if area == "patch-scroll":
                require(isinstance(app.screen, DiffViewer))
            else:
                require(len(app.screen_stack) == 1)
            widget = app.screen.query_one("#" + area)
            require(widget.is_on_screen)
            widget.scroll_relative(y=args["lines"], animate=False, immediate=True)
            return {"position": widget.scroll_y}
        if name == "connections.generate":
            if len(app.screen_stack) == 1:
                app.action_connections()
            require(isinstance(app.screen, ConnectionPanel) and not app.connections.busy)
            app.connections.generate()
            while app.connections.busy:
                await asyncio.sleep(.05)
            require(app.connections.invitation.code)
            return {"generated": True}
        if name == "layout.resize":
            panel = args["panel"]
            require(app.w("split-" + panel).display and args["width"] > 0, "width")
            app.resize_columns(panel, args["width"])
            app.prefs.save(app.store.home)
            return {"width": getattr(app.prefs, panel)}
        if name.startswith("services."):
            await app.set_section("services", True)
            widget = app.w("service-list")
            if name == "services.refresh":
                widget.check(force=True)
            else:
                widget.filter_ports(args["ports"] == "all")
            return {"ports": "all" if widget.all_ports else "development", "reading": widget.reading}
        if name in ("files.root", "files.list", "files.expand", "file.open"):
            branch = app.branches.get(app.current.branch) if app.current else None
            original = args["root"] == "project"
            require(original or branch and not (app.agent and app.agent.independent), "root")
            root = app.project if original else branch.folder
            require(root.is_dir(), "root")
            if "path" in args:
                relative = Path(args["path"])
                require(not relative.is_absolute() and ".." not in relative.parts and ".git" not in relative.parts, "path")
                path = root / relative
                require(path != root and path.resolve(strict=True).is_relative_to(root.resolve()), "path")
                if name == "files.expand":
                    require(path.is_dir() and not path.is_symlink(), "path")
            app.active_page.original = original
            await app.set_section("files", True)
            app.arrange_sidebars()
            tree = app.w("tree")
            require(tree.folder == root)
            if name == "file.open":
                require(await tree.open_external(path).wait())
                return {"opened": True}
            if name == "files.expand":
                if args["expanded"]:
                    tree.expanded.add(path)
                else:
                    tree.expanded.discard(path)
            tree.action_refresh_tree()
            return dict(root=args["root"], paths=[str(p.relative_to(root)) for p in tree.paths],
                        expanded=[str(p.relative_to(root)) for p in tree.paths if p in tree.expanded])
        raise Rejected("action")


class PublicationReview:
    """Track the original Git dialog through its final local decision."""
    def __init__(self, control, link, ref, target, tab):
        self.control, self.link, self.ref = control, link, ref
        self.target, self.tab = target, tab
        self.entry = None
        self.done = False

    def valid(self):
        try:
            self.control.verify(self.link)
        except Rejected:
            return False
        app = self.control.app
        return not self.done and self.tab is app.active_page and app.key == self.entry

    def complete(self, status, data=None):
        if not self.done:
            self.done = True
            error = Rejected("changed").diagnostic(self.control.app.prefs.language) if status == "failed" else None
            self.control.finish(self.link, self.ref, status, data, self.target, error)
