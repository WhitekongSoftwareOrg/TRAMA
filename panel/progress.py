"""Selected change milestones in the shared activity and progress scroller."""
from rich.text import Text
from textual.widgets import Static

from . import repository as git, specs


class TaskDetail(Static, can_focus=True):
    """A full task, highlighted when reached from the graph."""


class TaskPoint(Static, can_focus=True):
    BINDINGS = [("enter", "jump", " ")]

    def __init__(self, version, detail, text):
        super().__init__("├ " + text, markup=False, classes="task-point")
        self.version = version
        self.detail = detail

    def on_click(self):
        self.action_jump()

    def action_jump(self):
        self.call_after_refresh(self.jump)

    def jump(self):
        if (self.app.last.get("plan") is self.version and self.detail.is_attached
                and self.app.w("trail").display and self.app.w("right").display):
            self.screen.set_focus(self.detail, scroll_visible=False)
            self.detail.scroll_visible(animate=False, top=True, immediate=True)


class Progress:
    def render_trail(self, item):
        visible = bool(item and item.kind in ("changes", "archive"))
        self.show(trail=visible)
        link = self.w("trail-link")
        branch = self.branches.get(item.branch) if visible else None
        review = self.review
        url = self.store.review(self.forge, branch.name) if branch and self.forge else ""
        linked = bool(url)
        create = bool(branch and not specs.read_only(self.project, self.items)
                      and self.can_request(branch.name) and not review.number)
        self.show(trail_link=linked, trail_create=create, trail_pr=not linked)
        link.url = url
        if create:
            button = self.w("trail-create")
            button.label = "│ " + self.tr("Crear pull request")
            button.disabled = self.busy
        if not visible:
            return
        tr = self.tr
        self.change("trail-heading", tr("Sigue la trama"))
        start = Text("✓ " + tr("Especificación creada") + "\n│ " + item.title + "\n")
        if branch:
            origin = (tr("desde") + " " + git.base_name(branch.base_ref) if branch.base_ref
                      else tr("Origen desconocido") + (" · " + branch.base[:8] if branch.base else ""))
            start.append("✓ " + tr("Rama creada") + "\n│ " + branch.name + " · " + origin + "\n")
        else:
            start.append("○ " + tr("Sin rama propia") + "\n")
        state = self.development_state(item)
        if state == "Pendiente":
            label = "○ " + tr("Desarrollar especificación")
        else:
            marker = {"En curso": "●", "En revisión": "◐", "Hecha": "✓"}[state]
            label = marker + " " + tr("Desarrollo") + " · " + tr(state)
        start.append(label, self.state_colors[state])
        if not item.tasks:
            start.append("\n│ " + tr(item.empty_plan), self.tones["muted"])
        self.change("trail-start", start)
        if not branch:
            for widget, title in (("push", "Subir"), ("pr", "Pull request"), ("base", "En rama base")):
                self.change("trail-" + widget, Text("○ " + tr(title) + " · " + tr("Sin rama propia")))
            return

        status = self.branch_details.get(branch.name, git.BranchState())
        marker, message = {
            "local": ("○", "Solo local"),
            "unknown": ("?", "Remoto sin comprobar"),
            "unpublished": ("○", "Sin publicar"),
            "different": ("◐", "Remoto distinto"),
            "matching": ("◐", "Remoto con cambios locales") if status.dirty else ("✓", "Sincronizada"),
        }[status.publication]
        push = marker + " " + tr(message)
        if status.dirty and status.publication != "matching":
            push += " · " + tr("Modificada")
        self.change("trail-push", Text(push))

        if linked and review.number and url == self.forge.link(review.number):
            label = {"open": "PR abierta", "merged": "PR fusionada", "closed": "PR cerrada"}[review.state]
            pr = tr(label) + f" #{review.number} → {review.base}"
            if self.review_verified:
                pr = "✓ " + pr
            else:
                pr = "? " + tr("Sin comprobar") + "\n│ " + tr("Último dato") + " · " + pr
        elif linked:
            pr = "? PR #" + url.rsplit("/", 1)[-1] + " · " + tr("Sin comprobar")
        elif self.review_verified:
            pr = "○ " + tr("Sin solicitud")
        else:
            pr = "? PR · " + tr("Sin comprobar")
        if linked:
            link.text = pr + " ↗"
        else:
            self.change("trail-pr", Text(pr))
        base = review.base if review.number else git.base_name(branch.base_ref)
        marker = {True: "✓", False: "○", None: "?"}[self.integrated]
        end = marker + " " + tr("En rama base")
        if base:
            end += " · " + base
        if self.integrated is None:
            end += " · " + tr("Sin comprobar")
        self.change("trail-base", Text(end))

    def render_tasks(self, item):
        tasks = item.tasks if item else ()
        version = (self.project, item.key if item else "", tasks)
        self.change("empty-plan", item.empty_plan if item else "")
        self.show(empty_plan=bool(item and not tasks))
        if self.last.get("plan") == version:
            return
        self.last["plan"] = version
        points, details = self.w("trail-tasks"), self.w("tasks")
        points.remove_children()
        details.remove_children()
        if tasks:
            links, rows = [], []
            for checked, title in tasks:
                text = ("✓ " if checked else "○ ") + title
                row = TaskDetail(text, markup=False, classes="task-detail done" if checked else "task-detail")
                rows.append(row)
                links.append(TaskPoint(version, row, text))
            points.mount(*links)
            details.mount(*rows)
