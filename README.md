# Bateria dos Dispositivos (`device-battery-app`)

Aplicativo desktop em Python + GTK 3 para Linux (Ubuntu / GNOME com Ubuntu AppIndicators) que exibe o percentual de bateria dos dispositivos conectados (mouse, teclado, headset, etc.) na barra superior e em um painel visual dedicado.

## Recursos

- **Indicador na barra superior (`StatusNotifierItem` + `DBusMenu`)**: exibe o ícone minimalista do app e os percentuais ao vivo ao lado dos aplicativos em execução no topo direito.
- **Monitoramento em tempo real via UPower, BlueZ e PulseAudio**: detecta automaticamente dispositivos USB/HID++ e Bluetooth (incluindo fones de ouvido via `bluetooth.battery` do PulseAudio e `org.bluez.Battery1`), carregamento (`⚡`) e dispositivos com nível aproximado (`BatteryLevel`).
- **Painel visual em GTK 3**: mostra os dispositivos com ícone, estado e barra de progresso.
- **Notificações de bateria baixa**: alerta via `libnotify` quando algum dispositivo conectado atingir `<= 20%` fora da tomada.
- **Preferências persistidas**:
  - Mostrar ou ocultar o nome do dispositivo na barra superior.
  - Incluir ou não a bateria interna do notebook.
  - Ativar/desativar notificações de bateria baixa.
  - Iniciar automaticamente no login (`--minimized`).

## Requisitos

- Linux com `upower` e ambiente GNOME com suporte a AppIndicators/StatusNotifierItem (padrão no Ubuntu Desktop).
- Python 3 + PyGObject (`python3-gi`), GTK 3 (`gir1.2-gtk-3.0`), `gir1.2-dbusmenu-glib-0.4`, `gir1.2-upowerglib-1.0`, `gir1.2-notify-0.7`.

## Instalação

```bash
./install.sh
```

O script instala o ícone SVG em `~/.local/share/icons/hicolor/scalable/apps/`, o lançador em `~/.local/share/applications/` e configura o autostart em `~/.config/autostart/`.

## Execução

```bash
python3 device_battery_app.py
# ou iniciado minimizado na bandeja:
python3 device_battery_app.py --minimized
```
