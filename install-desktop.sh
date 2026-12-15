#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_ID="io.github.icapoc.ElAnalista"
APP_DIR="${HOME}/.local/share/applications"
ICON_DIR="${HOME}/.local/share/icons/hicolor/scalable/apps"
ICON_THEME_DIR="${HOME}/.local/share/icons/hicolor"
DESKTOP_FILE="${APP_DIR}/${APP_ID}.desktop"
OLD_DESKTOP_FILE="${APP_DIR}/analista-inicio.desktop"
ICON_SRC="${PROJECT_DIR}/analista_inicio/icons/hicolor/scalable/apps/${APP_ID}.svg"
ICON_DEST="${ICON_DIR}/${APP_ID}.svg"

if [[ "${1:-}" == "--uninstall" ]]; then
    rm -f "${DESKTOP_FILE}" "${OLD_DESKTOP_FILE}" "${ICON_DEST}"
    if command -v gtk-update-icon-cache >/dev/null 2>&1 && [[ -d "${ICON_THEME_DIR}" ]]; then
        gtk-update-icon-cache -f -t "${ICON_THEME_DIR}" >/dev/null 2>&1 || true
    fi
    if command -v update-desktop-database >/dev/null 2>&1; then
        update-desktop-database "${APP_DIR}" >/dev/null 2>&1 || true
    fi
    echo "Acceso directo e ícono eliminados: ${DESKTOP_FILE}"
    exit 0
fi

mkdir -p "${APP_DIR}" "${ICON_DIR}"
chmod +x "${PROJECT_DIR}/run.py"

rm -f "${OLD_DESKTOP_FILE}"
cp "${ICON_SRC}" "${ICON_DEST}"

cat > "${DESKTOP_FILE}" <<EOF
[Desktop Entry]
Type=Application
Name=El Analista
Comment=Diagnostica y optimiza el tiempo de arranque de Fedora Linux (systemd)
Exec="${PROJECT_DIR}/run.py"
Icon=${APP_ID}
StartupWMClass=${APP_ID}
Terminal=false
Categories=System;Settings;GTK;
Keywords=systemd;boot;arranque;fedora;servicios;inicio;analista;
StartupNotify=true
EOF

if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "${ICON_THEME_DIR}" >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APP_DIR}" >/dev/null 2>&1 || true
fi

echo "Acceso directo instalado en: ${DESKTOP_FILE}"
echo "Ícono instalado en: ${ICON_DEST}"
echo "Ya puedes buscar 'El Analista' en el menú de aplicaciones de GNOME."
