"""Ligero sistema de internacionalización (EN/ES) basado en el locale del sistema."""

from __future__ import annotations

import locale
import os

_ES_TRANSLATIONS: dict[str, str] = {
    # App & CLI
    "Start in demo mode with simulated Fedora data": "Iniciar en modo demostración con datos simulados de Fedora",
    # Window & Menu
    "Refresh boot analysis": "Volver a analizar el arranque",
    "Options": "Opciones",
    "Export JSON report...": "Exportar informe JSON...",
    "Toggle demo mode": "Alternar modo demostración",
    "About {app_name}": "Acerca de {app_name}",
    "Demo mode active: showing simulated Fedora Workstation data.": "Modo demostración activo: mostrando datos simulados de Fedora Workstation.",
    "Use real system": "Usar sistema real",
    "Analyzing Fedora boot...": "Analizando el arranque de Fedora...",
    "Querying systemd timings and services.": "Consultando tiempos y servicios de systemd.",
    "Could not read systemd boot data": "No se pudo leer el arranque de systemd",
    "Retry": "Reintentar",
    "Try demo mode": "Probar en modo demostración",
    "Summary": "Resumen",
    "Services": "Servicios",
    "Critical Chain": "Cadena crítica",
    "History": "Historial",
    "Authentication cancelled. No changes were made.": "Autenticación cancelada. No se realizaron cambios.",
    "Authentication cancelled.": "Autenticación cancelada.",
    "Error: {err}": "Error: {err}",
    "Could not revert: {err}": "No se pudo revertir: {err}",
    "{unit}: state updated to '{state}' ({action}).": "{unit}: estado actualizado a '{state}' ({action}).",
    "Change reverted: {unit} is now '{state}'.": "Cambio revertido: {unit} ahora está '{state}'.",
    "No report loaded yet.": "Todavía no hay ningún informe cargado.",
    "Export boot report": "Exportar informe de arranque",
    "fedora-boot-report.json": "informe-arranque-fedora.json",
    "Report saved to {name}.": "Informe guardado en {name}.",
    "Could not save report: {err}": "No se pudo guardar el informe: {err}",
    "Safe boot time diagnostics and optimization for Fedora Linux with systemd.": "Diagnóstico y optimización segura del tiempo de arranque en Fedora Linux con systemd.",
    "Repositories": "Repositorios",
    # Action dialogs
    "Disable service": "Deshabilitar servicio",
    "Stops starting automatically at boot, though another unit may still activate it on demand.": "Dejará de iniciarse automáticamente al arrancar Fedora, aunque podrá activarse manualmente si otro componente lo necesita.",
    "Mask service": "Enmascarar servicio",
    "Completely blocks the service from starting (links the unit to /dev/null) to prevent indirect activation.": "Bloquea por completo el inicio del servicio (enlaza la unidad a /dev/null) para impedir incluso su activación indirecta.",
    "Enable service": "Habilitar servicio",
    "Will start automatically again on upcoming Fedora boots.": "Volverá a iniciarse automáticamente en los próximos arranques de Fedora.",
    "Unmask service": "Desenmascarar servicio",
    "Removes the mask lock so the service can be managed normally again.": "Elimina el bloqueo de enmascaramiento para permitir que el servicio vuelva a gestionarse normalmente.",
    "Unit: {unit}": "Unidad: {unit}",
    "Estimated impact: {summary}": "Impacto estimado: {summary}",
    "Warning: {advice}": "Advertencia: {advice}",
    "Administrator authentication will be requested via PolicyKit (pkexec).": "Se solicitará contraseña de administrador mediante PolicyKit (pkexec).",
    "Cancel": "Cancelar",
    "Revert applied change?": "¿Revertir cambio aplicado?",
    "{unit} will be restored from '{new_state}' back to its previous state '{prev_state}'.": "Se restaurará {unit} desde '{new_state}' hacia su estado previo '{prev_state}'.",
    "Revert": "Revertir",
    # Risk badges & states
    "Safe to optimize": "Seguro optimizar",
    "Caution": "Precaución",
    "Critical": "Crítico",
    "Unclassified": "Sin clasificar",
    "unknown": "desconocido",
    # Summary View
    "Total boot time": "Tiempo total de arranque",
    "Userspace": "Espacio de usuario",
    "Slowest service": "Servicio más lento",
    "Comparison": "Comparativa",
    "Boot phase breakdown": "Desglose de fases de arranque",
    "Safe optimization opportunities": "Oportunidades de optimización segura",
    "Non-essential services detected in this boot that can usually be disabled without affecting your desktop.": "Servicios no esenciales detectados en este arranque que suelen poder deshabilitarse sin afectar el escritorio.",
    "Top 5 slowest units": "Los 5 procesos más lentos",
    "Sorted by individual duration reported by systemd-analyze blame.": "Ordenados por duración individual reportada por systemd-analyze blame.",
    "Desktop ready in {time}": "Escritorio listo en {time}",
    "{count} measured units": "{count} unidades medidas",
    "{pct:.0f}% of total boot": "{pct:.0f}% del arranque total",
    "Unavailable": "No disponible",
    "No services": "Sin servicios",
    "No obvious slow non-essential services detected": "No se detectaron servicios lentos obvios por deshabilitar",
    "Current top times belong to essential services or require manual review.": "Los principales tiempos actuales pertenecen a servicios esenciales o que requieren revisión manual.",
    "Review": "Revisar",
    "View details in Services tab": "Ver detalle en la pestaña Servicios",
    "Demo mode": "Modo demo",
    "No real history compared": "Sin historial real comparado",
    "1st record": "1.er registro",
    "Reboot after optimizing to compare": "Reinicia tras optimizar para comparar",
    "No change": "Sin cambios",
    "Previous: {time}": "Anterior: {time}",
    "Faster than previous boot": "Más rápido que el arranque anterior",
    "Slower than previous boot": "Más lento que el arranque anterior",
    # Phases
    "UEFI Firmware": "Firmware UEFI",
    "Boot Loader": "Gestor de arranque",
    "Linux Kernel": "Kernel Linux",
    "Initrd": "Initrd",
    # Services View
    "systemd starts many services in parallel, so individual times add up to more than total boot time. Focus on the top items or the Critical Chain.": "systemd inicia servicios en paralelo: la suma de tiempos supera el arranque total. Prioriza los de arriba o los de la Cadena crítica.",
    "Got it": "Entendido",
    "Search service by name or description (e.g. NetworkManager, cups, bluetooth)...": "Buscar servicio por nombre o descripción (ej. NetworkManager, cups, bluetooth)...",
    "0 services": "0 servicios",
    "All": "Todos",
    "Safe": "Seguros",
    "Showing {shown} of {total} units": "Mostrando {shown} de {total} unidades",
    "No services match the current filter": "No hay servicios que coincidan con el filtro",
    "Try clearing the search text or selecting 'All'.": "Prueba borrando el texto de búsqueda o seleccionando 'Todos'.",
    "Duration in this boot: {time}": "Duración en este arranque: {time}",
    "Fedora Recommendation": "Recomendación para Fedora",
    "Loading systemd technical details...": "Cargando detalles técnicos de systemd...",
    "Protected service.": "Servicio protegido.",
    "Unmask": "Desenmascarar",
    "Enable": "Habilitar",
    "Mask": "Enmascarar",
    "Blocks even indirect activation by other services or sockets": "Impide incluso la activación automática por otros servicios o sockets",
    "Disable": "Deshabilitar",
    "Could not read properties: {err}": "No se pudieron leer propiedades: {err}",
    "State: {active} ({sub}) · Unit file: {file_state}": "Estado: {active} ({sub}) · Archivo: {file_state}",
    "Definition: {path}": "Definición: {path}",
    "Wanted by: {units}": "Requerido por: {units}",
    # Chain View
    "How to read the critical chain": "Cómo leer la cadena crítica",
    "Shows only the sequential dependencies that actually blocked boot. @time marks when a unit started; +delta shows how much time it added.": "Muestra únicamente las dependencias que bloquearon el arranque en secuencia. @tiempo indica en qué segundo comenzó a activarse la unidad; +delta indica cuánto tiempo añadió.",
    "No critical chain data available": "No hay datos de cadena crítica disponibles",
    "Run the analysis on a system with active systemd or try demo mode.": "Ejecuta el análisis en un sistema con systemd activo o prueba el modo demostración.",
    "Inspect service": "Inspeccionar servicio",
    # History View
    "Applied service changes": "Cambios aplicados a servicios",
    "Every modification is recorded here so you can revert it in one click.": "Cada modificación queda registrada aquí para que puedas revertirla en un clic.",
    "Boot time evolution": "Evolución de tiempos de arranque",
    "Snapshots saved automatically per real boot (excludes demo mode).": "Instantáneas guardadas automáticamente por arranque real (excluye el modo demostración).",
    "No services modified yet": "Aún no has modificado ningún servicio",
    "When you disable or mask a unit in the Services tab, it will appear here.": "Cuando deshabilites o enmascares una unidad desde la pestaña Servicios aparecerá aquí.",
    "{date} · Action: {action} ({prev} → {new})": "{date} · Acción: {action} ({prev} → {new})",
    "Reverted": "Revertido",
    "Restore {unit} to its previous state ({prev})": "Restaurar {unit} a su estado anterior ({prev})",
    "No real boot snapshots yet": "Sin instantáneas de arranque reales",
    "Each boot will be recorded by its boot_id when running on your Fedora system.": "Al ejecutar la app en tu sistema Fedora se registrará cada arranque por su boot_id.",
    "Total: {time}": "Total: {time}",
    "Userspace: {time}": "Espacio de usuario: {time}",
    "Slowest: {unit} ({time})": "Más lento: {unit} ({time})",
    "Baseline": "Base",
    # Parser & Client errors
    "The system is still finishing boot tasks. Try again in a few seconds.": "El sistema aún está completando tareas de arranque. Inténtalo de nuevo en unos segundos.",
    "Could not connect to systemd in this environment.\nTechnical detail: {err}": "No se pudo conectar con systemd en este entorno.\nDetalle técnico: {err}",
    "Operation blocked: '{unit}' is protected as an essential system service.": "Operación bloqueada: '{unit}' está protegido como servicio esencial.",
    "Required binary not found ({cmd}).": "No se encontró el binario requerido ({cmd}).",
    "Command `{cmd}` timed out.": "El comando `{cmd}` excedió el tiempo de espera.",
    "Failed running {cmd}": "Error ejecutando {cmd}",
    "Could not run `{action}` on {unit}.": "No se pudo ejecutar `{action}` en {unit}.",
    # Knowledge base generic
    "Protected: essential system service.": "Protegido: servicio esencial del sistema.",
    "Only services, timers, or sockets can be modified.": "Solo se modifican servicios, temporizadores o sockets.",
    "Unit in '{state}' state: cannot be disabled, only masked at your own risk.": "Unidad en estado '{state}': no admite `disable`, solo `mask` bajo tu responsabilidad.",
    "Structural or mount unit": "Unidad estructural o de montaje",
    "Represents a mount point, device, target, or system slice.": "Representa un punto de montaje, dispositivo, objetivo o slice del sistema.",
    "Not a traditional service; managed via fstab, parent units, or the kernel.": "No es un servicio tradicional; se gestiona mediante fstab, unidades padre o el kernel.",
    "Unclassified unit": "Unidad sin ficha específica",
    "This service is not in the curated Fedora Workstation catalog.": "Este servicio no forma parte del catálogo curado de Fedora Workstation.",
    "Expand details to inspect its description and unit path before disabling.": "Expande el detalle para revisar su descripción y ruta antes de deshabilitarlo.",
}


def detect_language() -> str:
    """Detecta si el entorno del usuario está en español ('es') o inglés ('en')."""
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(var, "").strip().lower()
        if val and val != "c" and val != "posix":
            return "es" if val.startswith("es") else "en"

    try:
        loc, _ = locale.getlocale()
        if loc and loc.lower().startswith("es"):
            return "es"
    except ValueError:
        pass
    return "en"


def tr(english_text: str, **kwargs: object) -> str:
    """Traduce `english_text` al idioma activo del sistema (inglés por defecto, español si locale es es_*)."""
    lang = detect_language()
    template = _ES_TRANSLATIONS.get(english_text, english_text) if lang == "es" else english_text
    if kwargs:
        return template.format(**kwargs)
    return template
