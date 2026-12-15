"""Ventana principal de El Analista."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk

from analista_inicio import (
    APP_ICON,
    APP_NAME,
    APP_VERSION,
    COPR_URL,
    DEVELOPER_NAME,
    GITHUB_URL,
)
from analista_inicio.history import HistoryStore
from analista_inicio.i18n import tr
from analista_inicio.models import AnalysisReport, ChangeRecord, RiskInfo, RiskLevel
from analista_inicio.parser import BootNotFinishedError
from analista_inicio.systemd_client import (
    AuthCancelledError,
    SystemdClient,
    SystemdError,
    SystemdUnavailableError,
)
from analista_inicio.ui.chain_view import ChainView
from analista_inicio.ui.history_view import HistoryView
from analista_inicio.ui.services_view import ServicesView
from analista_inicio.ui.summary_view import SummaryView

_ACTION_DESCRIPTIONS: dict[str, tuple[str, str]] = {
    "disable": (
        "Disable service",
        "Stops starting automatically at boot, though another unit may still activate it on demand.",
    ),
    "mask": (
        "Mask service",
        "Completely blocks the service from starting (links the unit to /dev/null) to prevent indirect activation.",
    ),
    "enable": (
        "Enable service",
        "Will start automatically again on upcoming Fedora boots.",
    ),
    "unmask": (
        "Unmask service",
        "Removes the mask lock so the service can be managed normally again.",
    ),
}


class MainWindow(Adw.ApplicationWindow):
    """Ventana principal con cabecera Libadwaita, pestañas y acciones asíncronas."""

    def __init__(self, app: Adw.Application, demo: bool = False) -> None:
        super().__init__(application=app, title=APP_NAME)
        self.set_default_size(980, 700)
        self.set_size_request(760, 540)

        self._demo = demo
        self._client = SystemdClient(demo=demo)
        self._history = HistoryStore()
        self._current_report: AnalysisReport | None = None

        self._toast_overlay = Adw.ToastOverlay()
        self.set_content(self._toast_overlay)

        toolbar_view = Adw.ToolbarView()
        self._toast_overlay.set_child(toolbar_view)

        # HeaderBar
        header = Adw.HeaderBar()
        toolbar_view.add_top_bar(header)

        refresh_btn = Gtk.Button(icon_name="view-refresh-symbolic")
        refresh_btn.set_tooltip_text(tr("Refresh boot analysis"))
        refresh_btn.connect("clicked", lambda _b: self.load_report())
        header.pack_start(refresh_btn)

        # Menú principal
        menu = Gio.Menu()
        menu.append(tr("Export JSON report..."), "win.export-json")
        menu.append(tr("Toggle demo mode"), "win.toggle-demo")
        menu.append(tr("About {app_name}", app_name=APP_NAME), "win.about")

        menu_btn = Gtk.MenuButton(icon_name="open-menu-symbolic")
        menu_btn.set_menu_model(menu)
        menu_btn.set_tooltip_text(tr("Options"))
        header.pack_end(menu_btn)

        # Acciones de ventana
        self._register_actions()

        # Banner de modo demostración
        self._demo_banner = Adw.Banner(
            title=tr("Demo mode active: showing simulated Fedora Workstation data.")
        )
        self._demo_banner.set_button_label(tr("Use real system"))
        self._demo_banner.connect("button-clicked", lambda _b: self._set_demo(False))
        self._demo_banner.set_revealed(self._demo)
        toolbar_view.add_top_bar(self._demo_banner)

        # Stack de contenido principal (loading / error / app_views)
        self._root_stack = Gtk.Stack()
        self._root_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        toolbar_view.set_content(self._root_stack)

        # Vista de carga
        loading_page = Adw.StatusPage(
            title=tr("Analyzing Fedora boot..."),
            description=tr("Querying systemd timings and services."),
        )
        spinner = Adw.Spinner()
        spinner.set_size_request(42, 42)
        loading_page.set_child(spinner)
        self._root_stack.add_named(loading_page, "loading")

        # Vista de error
        self._error_page = Adw.StatusPage(
            icon_name="dialog-warning-symbolic",
            title=tr("Could not read systemd boot data"),
            description="",
        )
        err_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        err_actions.set_halign(Gtk.Align.CENTER)
        retry_btn = Gtk.Button(label=tr("Retry"))
        retry_btn.add_css_class("suggested-action")
        retry_btn.add_css_class("pill")
        retry_btn.connect("clicked", lambda _b: self.load_report())
        demo_btn = Gtk.Button(label=tr("Try demo mode"))
        demo_btn.add_css_class("pill")
        demo_btn.connect("clicked", lambda _b: self._set_demo(True))
        err_actions.append(retry_btn)
        err_actions.append(demo_btn)
        self._error_page.set_child(err_actions)
        self._root_stack.add_named(self._error_page, "error")

        # Pestañas reales
        self._view_stack = Adw.ViewStack()
        self._switcher = Adw.ViewSwitcher()
        self._switcher.set_stack(self._view_stack)
        self._switcher.set_policy(Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(self._switcher)

        self._summary_view = SummaryView(on_inspect_unit=self._inspect_unit)
        self._services_view = ServicesView(
            client_getter=lambda: self._client,
            on_request_action=self.request_unit_action,
        )
        self._chain_view = ChainView(on_inspect_unit=self._inspect_unit)
        self._history_view = HistoryView(on_revert=self.request_revert_change)

        self._add_tab(
            self._summary_view, "resumen", tr("Summary"), "utilities-system-monitor-symbolic"
        )
        self._add_tab(
            self._services_view, "servicios", tr("Services"), "system-run-symbolic"
        )
        self._add_tab(
            self._chain_view,
            "cadena",
            tr("Critical Chain"),
            "network-transmit-receive-symbolic",
        )
        self._add_tab(
            self._history_view,
            "historial",
            tr("History"),
            "document-open-recent-symbolic",
        )

        self._root_stack.add_named(self._view_stack, "ready")
        self.load_report()

    def _add_tab(
        self, widget: Gtk.Widget, name: str, title: str, icon_name: str
    ) -> None:
        page = self._view_stack.add_titled(widget, name, title)
        page.set_icon_name(icon_name)

    def _register_actions(self) -> None:
        export_act = Gio.SimpleAction.new("export-json", None)
        export_act.connect("activate", lambda _a, _p: self._export_report_dialog())
        self.add_action(export_act)

        demo_act = Gio.SimpleAction.new("toggle-demo", None)
        demo_act.connect("activate", lambda _a, _p: self._set_demo(not self._demo))
        self.add_action(demo_act)

        about_act = Gio.SimpleAction.new("about", None)
        about_act.connect("activate", lambda _a, _p: self._show_about())
        self.add_action(about_act)

    def _set_demo(self, enabled: bool) -> None:
        self._demo = enabled
        self._client = SystemdClient(demo=enabled)
        self._demo_banner.set_revealed(enabled)
        self.load_report()

    def show_toast(self, message: str) -> None:
        """Muestra una notificación temporal no intrusiva."""
        toast = Adw.Toast.new(message)
        toast.set_timeout(4)
        self._toast_overlay.add_toast(toast)

    def _inspect_unit(self, unit: str) -> None:
        self._services_view.focus_unit(unit)
        self._view_stack.set_visible_child_name("servicios")

    def load_report(self) -> None:
        """Ejecuta el diagnóstico de arranque en un hilo secundario."""
        self._root_stack.set_visible_child_name("loading")

        def worker() -> None:
            try:
                report = self._client.collect_report()
                self._history.record_boot(report)
                snapshots = self._history.get_boot_snapshots()
                changes = self._history.get_changes()
                GLib.idle_add(self._on_report_loaded, report, snapshots, changes)
            except (SystemdUnavailableError, BootNotFinishedError, SystemdError, ValueError) as exc:
                GLib.idle_add(self._on_report_error, str(exc))

        threading.Thread(target=worker, daemon=True).start()

    def _on_report_loaded(
        self,
        report: AnalysisReport,
        snapshots: list,
        changes: list,
    ) -> bool:
        self._current_report = report
        self._summary_view.update_report(report, snapshots)
        self._services_view.set_services(report.services)
        blame_units = {s.blame.unit for s in report.services}
        self._chain_view.set_chain(report.critical_chain, blame_units)
        self._history_view.update_history(changes, snapshots)
        self._root_stack.set_visible_child_name("ready")
        return False

    def _on_report_error(self, message: str) -> bool:
        self._error_page.set_description(message)
        self._root_stack.set_visible_child_name("error")
        return False

    def request_unit_action(
        self, unit: str, action: str, risk_info: RiskInfo
    ) -> None:
        """Muestra confirmación con contexto de riesgo antes de ejecutar systemctl."""
        action_title_raw, action_desc_raw = _ACTION_DESCRIPTIONS.get(
            action, (action, "")
        )
        action_title = tr(action_title_raw)
        action_desc = tr(action_desc_raw)
        body_lines = [
            tr("Unit: {unit}", unit=unit),
            action_desc,
            "",
            tr("Estimated impact: {summary}", summary=risk_info.summary),
        ]
        if risk_info.level == RiskLevel.CAUTION and action in {"disable", "mask"}:
            body_lines.append("\n" + tr("Warning: {advice}", advice=risk_info.advice))
        if not self._demo:
            body_lines.append(
                "\n"
                + tr(
                    "Administrator authentication will be requested via PolicyKit (pkexec)."
                )
            )

        dialog = Adw.AlertDialog(
            heading=f"{action_title}?",
            body="\n".join(body_lines),
        )
        dialog.add_response("cancel", tr("Cancel"))
        dialog.add_response("confirm", action_title)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")
        if action in {"disable", "mask"}:
            dialog.set_response_appearance(
                "confirm", Adw.ResponseAppearance.DESTRUCTIVE
            )
        else:
            dialog.set_response_appearance(
                "confirm", Adw.ResponseAppearance.SUGGESTED
            )

        dialog.choose(self, None, self._on_action_dialog_done, unit, action)

    def _on_action_dialog_done(
        self,
        dialog: Adw.AlertDialog,
        result: Gio.AsyncResult,
        unit: str,
        action: str,
    ) -> None:
        if dialog.choose_finish(result) != "confirm":
            return

        def worker() -> None:
            try:
                prev_state, new_state = self._client.run_unit_action(unit, action)
                self._history.record_change(unit, action, prev_state, new_state)
                changes = self._history.get_changes()
                snapshots = self._history.get_boot_snapshots()
                GLib.idle_add(
                    self._on_action_success, unit, action, new_state, changes, snapshots
                )
            except AuthCancelledError:
                GLib.idle_add(
                    self.show_toast,
                    tr("Authentication cancelled. No changes were made."),
                )
            except (SystemdError, ValueError) as exc:
                GLib.idle_add(self.show_toast, tr("Error: {err}", err=exc))

        threading.Thread(target=worker, daemon=True).start()

    def _on_action_success(
        self,
        unit: str,
        action: str,
        new_state: str,
        changes: list,
        snapshots: list,
    ) -> bool:
        self._services_view.update_unit_state(unit, new_state)
        self._history_view.update_history(changes, snapshots)
        self.show_toast(
            tr(
                "{unit}: state updated to '{state}' ({action}).",
                unit=unit,
                state=new_state,
                action=action,
            )
        )
        return False

    def request_revert_change(self, record: ChangeRecord) -> None:
        """Confirma y revierte un cambio registrado en el historial."""
        dialog = Adw.AlertDialog(
            heading=tr("Revert applied change?"),
            body=tr(
                "{unit} will be restored from '{new_state}' back to its previous state '{prev_state}'.",
                unit=record.unit,
                new_state=record.new_state,
                prev_state=record.previous_state,
            ),
        )
        dialog.add_response("cancel", tr("Cancel"))
        dialog.add_response("revert", tr("Revert"))
        dialog.set_default_response("revert")
        dialog.set_close_response("cancel")
        dialog.set_response_appearance("revert", Adw.ResponseAppearance.SUGGESTED)
        dialog.choose(self, None, self._on_revert_dialog_done, record)

    def _on_revert_dialog_done(
        self,
        dialog: Adw.AlertDialog,
        result: Gio.AsyncResult,
        record: ChangeRecord,
    ) -> None:
        if dialog.choose_finish(result) != "revert":
            return

        def worker() -> None:
            try:
                _, final_state = self._client.revert_change(record)
                self._history.mark_reverted(record.id)
                changes = self._history.get_changes()
                snapshots = self._history.get_boot_snapshots()
                GLib.idle_add(
                    self._on_revert_success, record.unit, final_state, changes, snapshots
                )
            except AuthCancelledError:
                GLib.idle_add(self.show_toast, tr("Authentication cancelled."))
            except (SystemdError, ValueError) as exc:
                GLib.idle_add(self.show_toast, tr("Could not revert: {err}", err=exc))

        threading.Thread(target=worker, daemon=True).start()

    def _on_revert_success(
        self, unit: str, final_state: str, changes: list, snapshots: list
    ) -> bool:
        self._services_view.update_unit_state(unit, final_state)
        self._history_view.update_history(changes, snapshots)
        self.show_toast(
            tr("Change reverted: {unit} is now '{state}'.", unit=unit, state=final_state)
        )
        return False

    def _export_report_dialog(self) -> None:
        if self._current_report is None:
            self.show_toast(tr("No report loaded yet."))
            return

        file_dialog = Gtk.FileDialog(title=tr("Export boot report"))
        file_dialog.set_initial_name(tr("fedora-boot-report.json"))
        file_dialog.save(self, None, self._on_export_saved)

    def _on_export_saved(
        self, dialog: Gtk.FileDialog, result: Gio.AsyncResult
    ) -> None:
        try:
            gfile = dialog.save_finish(result)
        except GLib.Error:
            return
        if gfile is None or self._current_report is None:
            return

        path = gfile.get_path()
        if not path:
            return

        report = self._current_report
        payload = {
            "boot_id": report.boot_id,
            "is_demo": report.is_demo,
            "summary": {
                "total_ms": report.summary.total_ms,
                "firmware_ms": report.summary.firmware_ms,
                "loader_ms": report.summary.loader_ms,
                "kernel_ms": report.summary.kernel_ms,
                "initrd_ms": report.summary.initrd_ms,
                "userspace_ms": report.summary.userspace_ms,
                "graphical_target_ms": report.summary.graphical_target_ms,
                "raw_output": report.summary.raw_output,
            },
            "services": [
                {
                    "unit": s.blame.unit,
                    "duration_ms": s.blame.duration_ms,
                    "state": s.unit_file_state,
                    "risk": s.risk.level.value,
                    "advice": s.risk.advice,
                }
                for s in report.services
            ],
            "critical_chain": [
                {
                    "unit": c.unit,
                    "depth": c.depth,
                    "at_ms": c.at_ms,
                    "delta_ms": c.delta_ms,
                }
                for c in report.critical_chain
            ],
        }
        try:
            Path(path).write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            self.show_toast(tr("Report saved to {name}.", name=Path(path).name))
        except OSError as exc:
            self.show_toast(tr("Could not save report: {err}", err=exc))

    def _show_about(self) -> None:
        about = Adw.AboutDialog(
            application_name=APP_NAME,
            application_icon=APP_ICON,
            developer_name=DEVELOPER_NAME,
            version=APP_VERSION,
            comments=tr(
                "Safe boot time diagnostics and optimization for Fedora Linux with systemd."
            ),
            website=GITHUB_URL,
            developers=[f"{DEVELOPER_NAME} {GITHUB_URL}"],
            copyright=f"© 2026 {DEVELOPER_NAME}",
            license_type=Gtk.License.MIT_X11,
        )
        about.add_link("GitHub (icapoc)", GITHUB_URL)
        about.add_link("Fedora Copr (icapoc)", COPR_URL)
        about.add_credit_section(
            tr("Repositories"),
            [
                f"GitHub (icapoc) {GITHUB_URL}",
                f"Fedora Copr (icapoc) {COPR_URL}",
            ],
        )
        about.present(self)
