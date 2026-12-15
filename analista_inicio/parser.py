"""Funciones puras para parsear las salidas de `systemd-analyze` y `systemctl`."""

from __future__ import annotations

import re

from analista_inicio.i18n import tr
from analista_inicio.models import (
    BootPhase,
    BootSummary,
    CriticalNode,
    ServiceBlame,
    UnitDetails,
)


class BootNotFinishedError(RuntimeError):
    """El arranque aún no ha finalizado según `systemd-analyze time`."""


class ParseError(ValueError):
    """La salida recibida no coincide con el formato esperado de systemd."""


_DURATION_TOKEN_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(min|ms|us|µs|h|s)")
_PHASE_RE = re.compile(
    r"((?:\d+(?:\.\d+)?\s*(?:h|min|ms|us|µs|s)\s*)+)\((firmware|loader|kernel|initrd|userspace)\)"
)
_TOTAL_RE = re.compile(r"=\s*((?:\d+(?:\.\d+)?\s*(?:h|min|ms|us|µs|s)\s*)+)$")
_GRAPHICAL_RE = re.compile(
    r"graphical\.target\s+reached\s+after\s+((?:\d+(?:\.\d+)?\s*(?:h|min|ms|us|µs|s)\s*)+)",
    re.IGNORECASE,
)
_BLAME_LINE_RE = re.compile(
    r"^\s*((?:\d+(?:\.\d+)?\s*(?:h|min|ms|us|µs|s)\s*)+)\s+(\S+)\s*$"
)
_CHAIN_LINE_RE = re.compile(
    r"^([\s│├└─|`\-]*)"
    r"([A-Za-z0-9@._:\\-]+)"
    r"(?:\s+@((?:\d+(?:\.\d+)?\s*(?:h|min|ms|us|µs|s)\s*)+))?"
    r"(?:\s+\+((?:\d+(?:\.\d+)?\s*(?:h|min|ms|us|µs|s)\s*)+))?"
    r"\s*$"
)

_PHASE_METADATA: list[tuple[str, str, str]] = [
    ("firmware", "UEFI Firmware", "phase-firmware"),
    ("loader", "Boot Loader", "phase-loader"),
    ("kernel", "Linux Kernel", "phase-kernel"),
    ("initrd", "Initrd", "phase-initrd"),
    ("userspace", "Userspace", "phase-userspace"),
]

_UNIT_MULTIPLIERS_MS: dict[str, float] = {
    "h": 3_600_000.0,
    "min": 60_000.0,
    "s": 1_000.0,
    "ms": 1.0,
    "us": 0.001,
    "µs": 0.001,
}


def parse_duration_ms(text: str) -> float:
    """Convierte una cadena de duración de systemd a milisegundos."""
    matches = _DURATION_TOKEN_RE.findall(text.strip())
    if not matches:
        raise ParseError(f"No se pudo interpretar la duración: {text!r}")

    total_ms = 0.0
    for value_str, unit in matches:
        total_ms += float(value_str) * _UNIT_MULTIPLIERS_MS[unit]
    return total_ms


def format_duration(ms: float) -> str:
    """Formatea milisegundos en una cadena legible en español."""
    if ms < 0:
        ms = 0.0
    if ms < 1.0 and ms > 0:
        return f"{ms * 1000:.0f} µs"
    if ms < 1000.0:
        return f"{ms:.0f} ms"
    seconds = ms / 1000.0
    if seconds < 60.0:
        return f"{seconds:.2f} s"
    minutes = int(seconds // 60)
    rem_seconds = seconds % 60.0
    if minutes < 60:
        return f"{minutes} min {rem_seconds:.1f} s"
    hours = minutes // 60
    rem_minutes = minutes % 60
    return f"{hours} h {rem_minutes} min {rem_seconds:.0f} s"


def parse_time_output(output: str) -> BootSummary:
    """Parsea la salida de `systemd-analyze time` en un `BootSummary`."""
    stripped = output.strip()
    if not stripped:
        raise ParseError("La salida de `systemd-analyze time` está vacía.")

    if "Bootup is not yet finished" in stripped:
        raise BootNotFinishedError(
            tr("The system is still finishing boot tasks. Try again in a few seconds.")
        )

    startup_line = ""
    for line in stripped.splitlines():
        if "Startup finished in" in line:
            startup_line = line.strip()
            break

    if not startup_line:
        raise ParseError("No se encontró la línea 'Startup finished in' en `systemd-analyze time`.")

    phase_values: dict[str, float] = {}
    for duration_text, phase_name in _PHASE_RE.findall(startup_line):
        phase_values[phase_name] = parse_duration_ms(duration_text)

    total_match = _TOTAL_RE.search(startup_line)
    if total_match:
        total_ms = parse_duration_ms(total_match.group(1))
    elif phase_values:
        total_ms = sum(phase_values.values())
    else:
        raise ParseError("No se pudo extraer el tiempo total de arranque.")

    graphical_target_ms: float | None = None
    graphical_match = _GRAPHICAL_RE.search(stripped)
    if graphical_match:
        graphical_target_ms = parse_duration_ms(graphical_match.group(1))

    phases: list[BootPhase] = []
    for key, label, css_class in _PHASE_METADATA:
        if key in phase_values:
            phases.append(
                BootPhase(
                    name=key,
                    label=tr(label),
                    duration_ms=phase_values[key],
                    color_class=css_class,
                )
            )

    return BootSummary(
        firmware_ms=phase_values.get("firmware"),
        loader_ms=phase_values.get("loader"),
        kernel_ms=phase_values.get("kernel"),
        initrd_ms=phase_values.get("initrd"),
        userspace_ms=phase_values.get("userspace"),
        total_ms=total_ms,
        graphical_target_ms=graphical_target_ms,
        raw_output=stripped,
        phases=phases,
    )


def parse_blame_output(output: str) -> list[ServiceBlame]:
    """Parsea la salida de `systemd-analyze blame` ordenada de mayor a menor duración."""
    items: list[ServiceBlame] = []
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = _BLAME_LINE_RE.match(line)
        if not match:
            continue
        duration_text = " ".join(match.group(1).split())
        unit = match.group(2)
        items.append(
            ServiceBlame(
                unit=unit,
                duration_ms=parse_duration_ms(duration_text),
                duration_text=duration_text,
            )
        )

    items.sort(key=lambda item: item.duration_ms, reverse=True)
    return items


def parse_critical_chain_output(output: str) -> list[CriticalNode]:
    """Parsea el árbol de `systemd-analyze critical-chain`."""
    nodes: list[CriticalNode] = []
    for raw_line in output.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        if stripped.startswith("The time ") or stripped.startswith("graphical.target") and "@" not in stripped and "+" not in stripped and len(stripped.split()) > 1:
            continue
        if stripped.startswith("The time when") or stripped.startswith("The time the"):
            continue

        match = _CHAIN_LINE_RE.match(raw_line.rstrip())
        if not match:
            continue

        prefix, unit, at_text, delta_text = match.groups()
        depth = len(prefix) // 2
        at_ms = parse_duration_ms(at_text) if at_text else None
        delta_ms = parse_duration_ms(delta_text) if delta_text else None
        nodes.append(
            CriticalNode(
                unit=unit,
                depth=depth,
                at_ms=at_ms,
                delta_ms=delta_ms,
                raw_line=raw_line.rstrip(),
            )
        )
    return nodes


def parse_systemctl_show(unit: str, output: str) -> UnitDetails:
    """Parsea las propiedades devueltas por `systemctl show`."""
    props: dict[str, str] = {}
    for line in output.splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        props[key.strip()] = value.strip()

    wants = [item for item in props.get("Wants", "").split() if item]
    wanted_by = [item for item in props.get("WantedBy", "").split() if item]

    return UnitDetails(
        unit=unit,
        description=props.get("Description", ""),
        load_state=props.get("LoadState", ""),
        active_state=props.get("ActiveState", ""),
        sub_state=props.get("SubState", ""),
        unit_file_state=props.get("UnitFileState", ""),
        fragment_path=props.get("FragmentPath", ""),
        wants=wants,
        wanted_by=wanted_by,
    )
