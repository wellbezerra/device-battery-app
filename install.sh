#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_ICON_SRC="${SCRIPT_DIR}/icons/hicolor/scalable/apps/device-battery-app.svg"
ICON_TARGET_DIR="${HOME}/.local/share/icons/hicolor/scalable/apps"
APPS_DIR="${HOME}/.local/share/applications"
AUTOSTART_DIR="${HOME}/.config/autostart"

echo "Instalando ícone em ${ICON_TARGET_DIR}..."
mkdir -p "${ICON_TARGET_DIR}"
cp "${APP_ICON_SRC}" "${ICON_TARGET_DIR}/device-battery-app.svg"
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t "${HOME}/.local/share/icons/hicolor" 2>/dev/null || true
fi

echo "Instalando lançador .desktop em ${APPS_DIR}..."
mkdir -p "${APPS_DIR}"
cat > "${APPS_DIR}/device-battery-app.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Bateria dos Dispositivos
Comment=Mostra o percentual da bateria dos dispositivos conectados
Exec=python3 ${SCRIPT_DIR}/device_battery_app.py
Icon=device-battery-app
Terminal=false
Categories=Utility;System;
StartupWMClass=device_battery_app.py
EOF

echo "Configurando autostart em ${AUTOSTART_DIR}..."
mkdir -p "${AUTOSTART_DIR}"
cat > "${AUTOSTART_DIR}/device-battery-app.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Bateria dos Dispositivos
Comment=Mostra o percentual da bateria dos dispositivos conectados
Exec=python3 ${SCRIPT_DIR}/device_battery_app.py --minimized
Icon=device-battery-app
Terminal=false
Categories=Utility;System;
X-GNOME-Autostart-enabled=true
EOF

# Remove extensão GNOME anterior se instalada para evitar duplicidade
OLD_EXT_UUID="device-battery-widget@local"
OLD_EXT_DIR="${HOME}/.local/share/gnome-shell/extensions/${OLD_EXT_UUID}"
if [ -e "${OLD_EXT_DIR}" ] || [ -L "${OLD_EXT_DIR}" ]; then
  echo "Removendo extensão GNOME anterior (${OLD_EXT_UUID})..."
  gnome-extensions disable "${OLD_EXT_UUID}" 2>/dev/null || true
  rm -rf "${OLD_EXT_DIR}"
fi
python3 -c '
import subprocess, ast
uuid = "device-battery-widget@local"
try:
    cur = subprocess.check_output(["gsettings", "get", "org.gnome.shell", "enabled-extensions"], text=True).strip()
    if cur.startswith("@as "):
        cur = cur[4:]
    lst = ast.literal_eval(cur) if cur else []
    if uuid in lst:
        lst.remove(uuid)
        subprocess.check_call(["gsettings", "set", "org.gnome.shell", "enabled-extensions", repr(lst)])
except Exception:
    pass
'

echo "Concluído!"
