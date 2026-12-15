"""Modelos de datos para el análisis de arranque de systemd."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class RiskLevel(str, Enum):
    """Nivel de riesgo al deshabilitar o enmascarar una unidad."""

    SAFE = "safe"
    CAUTION = "caution"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


@dataclass(slots=True)
class BootPhase:
    """Fase individual del arranque del sistema."""

    name: str
    label: str
    duration_ms: float
    color_class: str


@dataclass(slots=True)
class BootSummary:
    """Resumen general de tiempos de `systemd-analyze time`."""

    firmware_ms: float | None
    loader_ms: float | None
    kernel_ms: float | None
    initrd_ms: float | None
    userspace_ms: float | None
    total_ms: float
    graphical_target_ms: float | None
    raw_output: str
    phases: list[BootPhase] = field(default_factory=list)


@dataclass(slots=True)
class ServiceBlame:
    """Tiempo de inicialización reportado por `systemd-analyze blame`."""

    unit: str
    duration_ms: float
    duration_text: str


@dataclass(slots=True)
class CriticalNode:
    """Nodo dentro del árbol de `systemd-analyze critical-chain`."""

    unit: str
    depth: int
    at_ms: float | None
    delta_ms: float | None
    raw_line: str


@dataclass(slots=True)
class UnitDetails:
    """Propiedades detalladas de una unidad obtenidas con `systemctl show`."""

    unit: str
    description: str
    load_state: str
    active_state: str
    sub_state: str
    unit_file_state: str
    fragment_path: str
    wants: list[str] = field(default_factory=list)
    wanted_by: list[str] = field(default_factory=list)


@dataclass(slots=True)
class RiskInfo:
    """Evaluación de riesgo y consejo para una unidad en Fedora Linux."""

    level: RiskLevel
    title: str
    summary: str
    advice: str
    can_modify: bool


@dataclass(slots=True)
class ServiceAnalysis:
    """Resultado combinado de tiempo, riesgo y estado actual de una unidad."""

    blame: ServiceBlame
    risk: RiskInfo
    unit_file_state: str | None = None
    description: str | None = None


@dataclass(slots=True)
class ChangeRecord:
    """Registro persistente de un cambio aplicado a una unidad."""

    id: str
    timestamp: str
    unit: str
    action: str
    previous_state: str
    new_state: str
    reverted: bool = False


@dataclass(slots=True)
class BootSnapshot:
    """Instantánea histórica de un arranque real para medir evolución."""

    boot_id: str
    timestamp: str
    total_ms: float
    userspace_ms: float | None
    kernel_ms: float | None
    initrd_ms: float | None
    top_unit: str | None
    top_unit_ms: float | None


@dataclass(slots=True)
class AnalysisReport:
    """Informe completo de diagnóstico del arranque."""

    summary: BootSummary
    services: list[ServiceAnalysis]
    critical_chain: list[CriticalNode]
    boot_id: str
    is_demo: bool = False
