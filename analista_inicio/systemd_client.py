"""Cliente para consultar systemd-analyze y gestionar servicios vía pkexec."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from analista_inicio.i18n import tr
from analista_inicio.knowledge_base import classify_unit
from analista_inicio.models import (
    AnalysisReport,
    ChangeRecord,
    RiskLevel,
    ServiceAnalysis,
    UnitDetails,
)
from analista_inicio.parser import (
    parse_blame_output,
    parse_critical_chain_output,
    parse_systemctl_show,
    parse_time_output,
)

UNIT_NAME_RE = re.compile(r"^[A-Za-z0-9@._:\\-]+$")
_ALLOWED_ACTIONS = {"disable", "enable", "mask", "unmask"}


class SystemdError(RuntimeError):
    """Error base al interactuar con systemd."""


class SystemdUnavailableError(SystemdError):
    """systemd no está activo o accesible en el entorno actual."""


class AuthCancelledError(SystemdError):
    """El usuario canceló o falló la autenticación de PolicyKit (`pkexec`)."""


class ActionFailedError(SystemdError):
    """La acción solicitada sobre la unidad falló."""


def validate_unit_name(unit: str) -> str:
    """Valida que el nombre de unidad sea seguro y sin caracteres de inyección."""
    cleaned = unit.strip()
    if not cleaned or cleaned.startswith("-") or ".." in cleaned:
        raise ValueError(f"Nombre de unidad inválido: {unit!r}")
    if not UNIT_NAME_RE.match(cleaned):
        raise ValueError(f"Nombre de unidad con caracteres no permitidos: {unit!r}")
    return cleaned


def _clean_env() -> dict[str, str]:
    env = os.environ.copy()
    env["LC_ALL"] = "C"
    env["LANG"] = "C"
    env["SYSTEMD_PAGER"] = ""
    env["SYSTEMD_COLORS"] = "0"
    return env


def _is_systemd_unavailable(stderr: str) -> bool:
    lowered = stderr.lower()
    markers = (
        "system has not been booted with systemd",
        "failed to connect to system scope bus",
        "no such file or directory",
    )
    return any(marker in lowered for marker in markers)


class SystemdClient:
    """Encapsula consultas de solo lectura y acciones seguras sobre unidades systemd."""

    def __init__(self, demo: bool = False) -> None:
        self.demo = demo
        self._demo_states: dict[str, str] = {
            "NetworkManager-wait-online.service": "enabled",
            "plymouth-quit-wait.service": "static",
            "akmods.service": "enabled",
            "ModemManager.service": "enabled",
            "sssd.service": "enabled",
            "cups.service": "enabled",
            "firewalld.service": "enabled",
            "bluetooth.service": "enabled",
            "systemd-udevd.service": "static",
            "abrt-journal-core.service": "enabled",
            "avahi-daemon.service": "enabled",
            "dnf5-makecache.service": "static",
            "geoclue.service": "static",
            "gdm.service": "enabled",
            "NetworkManager.service": "enabled",
            "dbus-broker.service": "enabled",
        }
        self._demo_descriptions: dict[str, str] = {
            "NetworkManager-wait-online.service": "Network Manager Wait Online",
            "plymouth-quit-wait.service": "Hold until boot process finishes up",
            "akmods.service": "Builds and install new kmods from akmod packages",
            "ModemManager.service": "Modem Manager",
            "sssd.service": "System Security Services Daemon",
            "cups.service": "CUPS Scheduler",
            "firewalld.service": "firewalld - dynamic firewall daemon",
            "bluetooth.service": "Bluetooth service",
            "systemd-udevd.service": "Rule-based Manager for Device Events and Files",
            "abrt-journal-core.service": "Creates ABRT problems from coredumpctl messages",
            "avahi-daemon.service": "Avahi mDNS/DNS-SD Stack",
            "dnf5-makecache.service": "dnf5 makecache",
            "geoclue.service": "Location Lookup Service",
            "gdm.service": "GNOME Display Manager",
            "NetworkManager.service": "Network Manager",
            "dbus-broker.service": "D-Bus System Message Bus",
        }

    def _run(
        self, args: list[str], *, check: bool = True, timeout: int = 20
    ) -> subprocess.CompletedProcess[str]:
        try:
            proc = subprocess.run(
                args,
                capture_output=True,
                text=True,
                env=_clean_env(),
                timeout=timeout,
            )
        except FileNotFoundError as exc:
            raise SystemdUnavailableError(
                tr("Required binary not found ({cmd}).", cmd=args[0])
            ) from exc
        except subprocess.TimeoutExpired as exc:
            raise SystemdError(
                tr("Command `{cmd}` timed out.", cmd=" ".join(args))
            ) from exc

        if check and proc.returncode != 0:
            err = (proc.stderr or proc.stdout).strip()
            if _is_systemd_unavailable(err):
                raise SystemdUnavailableError(
                    tr(
                        "Could not connect to systemd in this environment.\nTechnical detail: {err}",
                        err=err,
                    )
                )
            raise SystemdError(err or tr("Failed running {cmd}", cmd=" ".join(args)))
        return proc

    def collect_report(self) -> AnalysisReport:
        """Recopila tiempos de arranque, blame, cadena crítica y estados de unidad."""
        if self.demo:
            return self.build_demo_report()

        time_proc = self._run(["systemd-analyze", "--no-pager", "time"])
        blame_proc = self._run(["systemd-analyze", "--no-pager", "blame"])
        chain_proc = self._run(["systemd-analyze", "--no-pager", "critical-chain"])

        summary = parse_time_output(time_proc.stdout)
        blames = parse_blame_output(blame_proc.stdout)
        critical_chain = parse_critical_chain_output(chain_proc.stdout)

        states = self._fetch_unit_file_states()
        descriptions = self._fetch_unit_descriptions()

        services: list[ServiceAnalysis] = []
        for item in blames:
            risk = classify_unit(item.unit)
            services.append(
                ServiceAnalysis(
                    blame=item,
                    risk=risk,
                    unit_file_state=states.get(item.unit),
                    description=descriptions.get(item.unit),
                )
            )

        return AnalysisReport(
            summary=summary,
            services=services,
            critical_chain=critical_chain,
            boot_id=self._read_boot_id(),
            is_demo=False,
        )

    def _read_boot_id(self) -> str:
        boot_id_path = Path("/proc/sys/kernel/random/boot_id")
        try:
            return boot_id_path.read_text(encoding="utf-8").strip()
        except OSError:
            return ""

    def _fetch_unit_file_states(self) -> dict[str, str]:
        proc = self._run(
            ["systemctl", "list-unit-files", "--no-pager", "--no-legend", "--plain"],
            check=False,
        )
        states: dict[str, str] = {}
        if proc.returncode != 0:
            return states
        for line in proc.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 2:
                states[parts[0]] = parts[1]
        return states

    def _fetch_unit_descriptions(self) -> dict[str, str]:
        proc = self._run(
            ["systemctl", "list-units", "--all", "--no-pager", "--no-legend", "--plain"],
            check=False,
        )
        descriptions: dict[str, str] = {}
        if proc.returncode != 0:
            return descriptions
        for line in proc.stdout.splitlines():
            parts = line.split(None, 4)
            if len(parts) == 5:
                descriptions[parts[0]] = parts[4].strip()
        return descriptions

    def get_unit_details(self, unit: str) -> UnitDetails:
        """Obtiene propiedades detalladas de una unidad."""
        safe_unit = validate_unit_name(unit)
        if self.demo:
            state = self._demo_states.get(safe_unit, "enabled")
            active = "inactive" if state in ("disabled", "masked") else "active"
            return UnitDetails(
                unit=safe_unit,
                description=self._demo_descriptions.get(
                    safe_unit, f"Servicio simulado {safe_unit}"
                ),
                load_state="masked" if state == "masked" else "loaded",
                active_state=active,
                sub_state="dead" if active == "inactive" else "running",
                unit_file_state=state,
                fragment_path=f"/usr/lib/systemd/system/{safe_unit}",
                wants=[],
                wanted_by=["multi-user.target"],
            )

        proc = self._run(
            [
                "systemctl",
                "show",
                "--no-pager",
                "--property=Description,LoadState,ActiveState,SubState,UnitFileState,FragmentPath,Wants,WantedBy",
                "--",
                safe_unit,
            ]
        )
        return parse_systemctl_show(safe_unit, proc.stdout)

    def get_unit_file_state(self, unit: str) -> str:
        """Consulta el estado del archivo de unidad (`enabled`, `disabled`, `masked`, `static`, etc.)."""
        safe_unit = validate_unit_name(unit)
        if self.demo:
            return self._demo_states.get(safe_unit, "enabled")

        proc = self._run(["systemctl", "is-enabled", "--", safe_unit], check=False)
        state = proc.stdout.strip().splitlines()[0].strip() if proc.stdout.strip() else ""
        if state:
            return state
        err = proc.stderr.strip()
        if err and _is_systemd_unavailable(err):
            raise SystemdUnavailableError(err)
        return "unknown"

    def run_unit_action(self, unit: str, action: str) -> tuple[str, str]:
        """Ejecuta `disable`, `enable`, `mask` o `unmask` sobre una unidad con salvaguardas."""
        safe_unit = validate_unit_name(unit)
        if action not in _ALLOWED_ACTIONS:
            raise ValueError(f"Acción no permitida: {action!r}")

        risk = classify_unit(safe_unit)
        if action in {"disable", "mask"} and (
            risk.level == RiskLevel.CRITICAL or not risk.can_modify
        ):
            raise ActionFailedError(
                tr(
                    "Operation blocked: '{unit}' is protected as an essential system service.",
                    unit=safe_unit,
                )
            )

        previous_state = self.get_unit_file_state(safe_unit)

        if self.demo:
            mapping = {
                "disable": "disabled",
                "enable": "enabled",
                "mask": "masked",
                "unmask": "disabled",
            }
            new_state = mapping[action]
            self._demo_states[safe_unit] = new_state
            return previous_state, new_state

        proc = self._run(
            ["pkexec", "systemctl", action, "--", safe_unit],
            check=False,
            timeout=120,
        )
        if proc.returncode in (126, 127):
            raise AuthCancelledError(
                tr("Authentication cancelled.")
            )
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip()
            raise ActionFailedError(
                detail or tr("Could not run `{action}` on {unit}.", action=action, unit=safe_unit)
            )

        new_state = self.get_unit_file_state(safe_unit)
        return previous_state, new_state

    def revert_change(self, record: ChangeRecord) -> tuple[str, str]:
        """Revierte un `ChangeRecord` previo restaurando el estado anterior."""
        safe_unit = validate_unit_name(record.unit)
        steps: list[str]
        if record.action == "disable":
            steps = ["enable"] if record.previous_state == "enabled" else []
        elif record.action == "mask":
            steps = ["unmask"]
            if record.previous_state == "enabled":
                steps.append("enable")
        elif record.action == "enable":
            steps = ["disable"]
        elif record.action == "unmask":
            steps = ["mask"]
        else:
            raise ValueError(f"Acción desconocida para revertir: {record.action!r}")

        if not steps:
            current = self.get_unit_file_state(safe_unit)
            return current, current

        first_prev = self.get_unit_file_state(safe_unit)
        final_state = first_prev
        for step in steps:
            _, final_state = self.run_unit_action(safe_unit, step)
        return first_prev, final_state

    def build_demo_report(self) -> AnalysisReport:
        """Genera un informe realista de Fedora Workstation para el modo demostración."""
        demo_time = (
            "Startup finished in 4.120s (firmware) + 1.810s (loader) + "
            "1.640s (kernel) + 3.420s (initrd) + 22.850s (userspace) = 33.840s\n"
            "graphical.target reached after 22.810s in userspace."
        )
        demo_blame = "\n".join(
            [
                "12.430s NetworkManager-wait-online.service",
                "12.110s plymouth-quit-wait.service",
                "4.210s akmods.service",
                "1.920s ModemManager.service",
                "1.650s sssd.service",
                "1.340s cups.service",
                "1.120s firewalld.service",
                "940ms bluetooth.service",
                "820ms systemd-udevd.service",
                "640ms abrt-journal-core.service",
                "510ms avahi-daemon.service",
                "420ms dnf5-makecache.service",
                "310ms geoclue.service",
                "290ms gdm.service",
                "260ms NetworkManager.service",
                "180ms dbus-broker.service",
            ]
        )
        demo_chain = "\n".join(
            [
                "The time when unit became active or started is printed after the \"@\" character.",
                "The time the unit took to start is printed after the \"+\" character.",
                "",
                "graphical.target @22.810s",
                "└─multi-user.target @22.805s",
                "  └─plymouth-quit-wait.service @10.690s +12.110s",
                "    └─network-online.target @19.890s",
                "      └─NetworkManager-wait-online.service @7.460s +12.430s",
                "        └─NetworkManager.service @7.190s +260ms",
                "          └─dbus-broker.service @7.000s +180ms",
            ]
        )

        summary = parse_time_output(demo_time)
        blames = parse_blame_output(demo_blame)
        chain = parse_critical_chain_output(demo_chain)

        services: list[ServiceAnalysis] = []
        for item in blames:
            risk = classify_unit(item.unit)
            services.append(
                ServiceAnalysis(
                    blame=item,
                    risk=risk,
                    unit_file_state=self._demo_states.get(item.unit, "enabled"),
                    description=self._demo_descriptions.get(item.unit),
                )
            )

        return AnalysisReport(
            summary=summary,
            services=services,
            critical_chain=chain,
            boot_id="demo-fedora-workstation",
            is_demo=True,
        )
