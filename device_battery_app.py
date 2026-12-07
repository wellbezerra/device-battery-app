#!/usr/bin/env python3
import argparse
import json
import os
import re
import sys
from pathlib import Path

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('Dbusmenu', '0.4')
gi.require_version('UPowerGlib', '1.0')
gi.require_version('Notify', '0.7')

from gi.repository import Dbusmenu, Gdk, Gio, GLib, Gtk, Notify, UPowerGlib as UPower

APP_ID = 'local.DeviceBatteryApp'
APP_NAME = 'Bateria dos Dispositivos'
ICON_NAME = 'device-battery-app'

BASE_DIR = Path(__file__).resolve().parent
TRAY_ICON_DIR = BASE_DIR / 'icons' / 'tray'
APP_ICON_SVG = BASE_DIR / 'icons' / 'hicolor' / 'scalable' / 'apps' / f'{ICON_NAME}.svg'

CONFIG_DIR = Path.home() / '.config' / 'device-battery-app'
CONFIG_FILE = CONFIG_DIR / 'config.json'
AUTOSTART_DIR = Path.home() / '.config' / 'autostart'
AUTOSTART_FILE = AUTOSTART_DIR / f'{ICON_NAME}.desktop'

UPOWER_BUS = 'org.freedesktop.UPower'
UPOWER_PATH = '/org/freedesktop/UPower'
DISPLAY_DEVICE_PATH = '/org/freedesktop/UPower/devices/DisplayDevice'

SNI_PATH = '/StatusNotifierItem'
MENU_PATH = '/MenuBar'
SNW_BUS = 'org.kde.StatusNotifierWatcher'
SNW_PATH = '/StatusNotifierWatcher'

SNI_XML = """
<node>
  <interface name="org.kde.StatusNotifierItem">
    <property name="Category" type="s" access="read"/>
    <property name="Id" type="s" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="WindowId" type="i" access="read"/>
    <property name="IconThemePath" type="s" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <property name="IconName" type="s" access="read"/>
    <property name="IconPixmap" type="a(iiay)" access="read"/>
    <property name="OverlayIconName" type="s" access="read"/>
    <property name="OverlayIconPixmap" type="a(iiay)" access="read"/>
    <property name="AttentionIconName" type="s" access="read"/>
    <property name="AttentionIconPixmap" type="a(iiay)" access="read"/>
    <property name="AttentionMovieName" type="s" access="read"/>
    <property name="IconAccessibleDesc" type="s" access="read"/>
    <property name="AttentionAccessibleDesc" type="s" access="read"/>
    <property name="XAyatanaLabel" type="s" access="read"/>
    <property name="XAyatanaLabelGuide" type="s" access="read"/>
    <method name="ContextMenu">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="Activate">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="SecondaryActivate">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="XAyatanaSecondaryActivate">
      <arg name="timestamp" type="u" direction="in"/>
    </method>
    <method name="Scroll">
      <arg name="delta" type="i" direction="in"/>
      <arg name="orientation" type="s" direction="in"/>
    </method>
    <signal name="NewTitle"/>
    <signal name="NewIcon"/>
    <signal name="NewAttentionIcon"/>
    <signal name="NewOverlayIcon"/>
    <signal name="NewStatus">
      <arg name="status" type="s"/>
    </signal>
    <signal name="NewIconThemePath">
      <arg name="icon_theme_path" type="s"/>
    </signal>
    <signal name="NewMenu"/>
    <signal name="XAyatanaNewLabel">
      <arg name="label" type="s"/>
      <arg name="guide" type="s"/>
    </signal>
  </interface>
</node>
"""

DEVICE_KIND_ICON = {
    int(UPower.DeviceKind.MOUSE): 'input-mouse-symbolic',
    int(UPower.DeviceKind.KEYBOARD): 'input-keyboard-symbolic',
    int(UPower.DeviceKind.GAMING_INPUT): 'input-gaming-symbolic',
    int(UPower.DeviceKind.TABLET): 'input-tablet-symbolic',
    int(UPower.DeviceKind.PEN): 'input-tablet-symbolic',
    int(UPower.DeviceKind.TOUCHPAD): 'input-touchpad-symbolic',
    int(UPower.DeviceKind.HEADSET): 'audio-headset-symbolic',
    int(UPower.DeviceKind.HEADPHONES): 'audio-headphones-symbolic',
    int(UPower.DeviceKind.SPEAKERS): 'audio-speakers-symbolic',
    int(UPower.DeviceKind.OTHER_AUDIO): 'audio-headphones-symbolic',
    int(UPower.DeviceKind.PHONE): 'phone-symbolic',
    int(UPower.DeviceKind.BLUETOOTH_GENERIC): 'bluetooth-symbolic',
    int(UPower.DeviceKind.BATTERY): 'battery-symbolic',
    int(UPower.DeviceKind.UPS): 'battery-symbolic',
}

COARSE_LEVEL_PERCENT = {
    int(UPower.DeviceLevel.CRITICAL): 5,
    int(UPower.DeviceLevel.ACTION): 5,
    int(UPower.DeviceLevel.LOW): 15,
    int(UPower.DeviceLevel.NORMAL): 50,
    int(UPower.DeviceLevel.HIGH): 75,
    int(UPower.DeviceLevel.FULL): 100,
}

DEFAULT_CONFIG = {
    'show_device_name_in_tray': False,
    'include_internal_battery': False,
    'notify_low_battery': True,
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        if CONFIG_FILE.exists():
            data = json.loads(CONFIG_FILE.read_text(encoding='utf-8'))
            if isinstance(data, dict):
                cfg.update(data)
    except Exception as exc:
        print(f'Erro ao ler config: {exc}', file=sys.stderr)
    return cfg


def save_config(cfg):
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding='utf-8')
    except Exception as exc:
        print(f'Erro ao salvar config: {exc}', file=sys.stderr)


def is_autostart_enabled():
    return AUTOSTART_FILE.exists()


def set_autostart_enabled(enabled):
    if enabled:
        AUTOSTART_DIR.mkdir(parents=True, exist_ok=True)
        desktop_content = (
            '[Desktop Entry]\n'
            'Type=Application\n'
            f'Name={APP_NAME}\n'
            'Comment=Mostra o percentual da bateria dos dispositivos conectados\n'
            f'Exec={sys.executable} {Path(__file__).resolve()} --minimized\n'
            f'Icon={ICON_NAME}\n'
            'Terminal=false\n'
            'Categories=Utility;System;\n'
            'X-GNOME-Autostart-enabled=true\n'
        )
        AUTOSTART_FILE.write_text(desktop_content, encoding='utf-8')
    elif AUTOSTART_FILE.exists():
        AUTOSTART_FILE.unlink()


def get_prop_str(proxy, name, default=''):
    val = proxy.get_cached_property(name)
    return val.unpack() if val is not None else default


def get_prop_num(proxy, name, default=0):
    val = proxy.get_cached_property(name)
    return val.unpack() if val is not None else default


def get_prop_bool(proxy, name, default=False):
    val = proxy.get_cached_property(name)
    return bool(val.unpack()) if val is not None else default


def get_device_state_label(state):
    mapping = {
        int(UPower.DeviceState.CHARGING): 'Carregando',
        int(UPower.DeviceState.DISCHARGING): 'Em uso',
        int(UPower.DeviceState.FULLY_CHARGED): 'Carga completa',
        int(UPower.DeviceState.EMPTY): 'Vazia',
        int(UPower.DeviceState.PENDING_CHARGE): 'Aguardando carga',
        int(UPower.DeviceState.PENDING_DISCHARGE): 'Aguardando descarga',
    }
    return mapping.get(state, 'Conectado')


def extract_mac_key(text):
    if not text:
        return ''
    match = re.search(r'(?:[0-9a-fA-F]{2}[:_-]){5}[0-9a-fA-F]{2}', text)
    if match:
        return re.sub(r'[:_-]', '', match.group(0)).lower()
    return ''


def map_form_factor_icon(form_factor, icon_hint=''):
    ff = (form_factor or '').lower()
    hint = (icon_hint or '').lower()
    if 'headset' in ff or 'headset' in hint:
        return 'audio-headset-symbolic'
    if 'headphone' in ff or 'headphone' in hint:
        return 'audio-headphones-symbolic'
    if 'speaker' in ff or 'speaker' in hint:
        return 'audio-speakers-symbolic'
    if 'mouse' in ff or 'mouse' in hint:
        return 'input-mouse-symbolic'
    if 'keyboard' in ff or 'keyboard' in hint:
        return 'input-keyboard-symbolic'
    return 'audio-headphones-symbolic'


class DeviceInfo:
    def __init__(self, path, proxy):
        self.path = path
        self.proxy = proxy

    @property
    def kind(self):
        return int(get_prop_num(self.proxy, 'Type', 0))

    @property
    def power_supply(self):
        return get_prop_bool(self.proxy, 'PowerSupply', False)

    @property
    def is_present(self):
        return get_prop_bool(self.proxy, 'IsPresent', False)

    @property
    def state(self):
        return int(get_prop_num(self.proxy, 'State', 0))

    @property
    def is_charging(self):
        return self.state == int(UPower.DeviceState.CHARGING)

    @property
    def percentage(self):
        pct = round(float(get_prop_num(self.proxy, 'Percentage', 0.0)))
        if pct > 0:
            return pct, f'{pct}%'
        level = int(get_prop_num(self.proxy, 'BatteryLevel', 0))
        if level in COARSE_LEVEL_PERCENT:
            approx = COARSE_LEVEL_PERCENT[level]
            return approx, f'~{approx}%'
        return pct, f'{pct}%'

    @property
    def name(self):
        model = get_prop_str(self.proxy, 'Model').strip()
        vendor = get_prop_str(self.proxy, 'Vendor').strip()
        if model and vendor and not model.lower().startswith(vendor.lower()):
            return f'{vendor} {model}'
        if model:
            return model
        if vendor:
            return vendor
        native = get_prop_str(self.proxy, 'NativePath').split('/')[-1]
        return native or self.path.split('/')[-1] or 'Dispositivo'

    @property
    def icon_name(self):
        if self.kind in DEVICE_KIND_ICON:
            return DEVICE_KIND_ICON[self.kind]
        icon = get_prop_str(self.proxy, 'IconName').strip()
        return icon or 'battery-symbolic'

    @property
    def mac_key(self):
        return extract_mac_key(get_prop_str(self.proxy, 'NativePath')) or extract_mac_key(self.path)


class ExternalBatteryDevice:
    def __init__(self, path, name, pct, icon_name, state=int(UPower.DeviceState.DISCHARGING), mac_key=''):
        self.path = path
        self.name = name
        self._pct = max(0, min(100, int(round(pct))))
        self.icon_name = icon_name
        self.state = state
        self.power_supply = False
        self.mac_key = mac_key or extract_mac_key(path)

    @property
    def is_charging(self):
        return self.state == int(UPower.DeviceState.CHARGING)

    @property
    def percentage(self):
        return self._pct, f'{self._pct}%'


class UPowerMonitor:
    def __init__(self, on_change):
        self._on_change = on_change
        self._devices = {}
        self._upower_proxy = None
        self._init_upower()

    def _init_upower(self):
        Gio.DBusProxy.new_for_bus(
            Gio.BusType.SYSTEM,
            Gio.DBusProxyFlags.NONE,
            None,
            UPOWER_BUS,
            UPOWER_PATH,
            'org.freedesktop.UPower',
            None,
            self._on_upower_ready,
        )

    def _on_upower_ready(self, _source, res):
        try:
            proxy = Gio.DBusProxy.new_for_bus_finish(res)
        except Exception as exc:
            print(f'Erro ao conectar ao UPower: {exc}', file=sys.stderr)
            self._on_change()
            return

        self._upower_proxy = proxy
        proxy.connect('g-signal', self._on_upower_signal)
        proxy.call(
            'EnumerateDevices',
            None,
            Gio.DBusCallFlags.NONE,
            -1,
            None,
            self._on_enumerate_done,
        )

    def _on_upower_signal(self, _proxy, _sender, signal_name, params):
        if signal_name == 'DeviceAdded':
            path = params.unpack()[0]
            self._add_device(path)
        elif signal_name == 'DeviceRemoved':
            path = params.unpack()[0]
            if path in self._devices:
                del self._devices[path]
                self._on_change()

    def _on_enumerate_done(self, proxy, res):
        try:
            result = proxy.call_finish(res)
            paths = result.unpack()[0]
        except Exception as exc:
            print(f'Erro em EnumerateDevices: {exc}', file=sys.stderr)
            self._on_change()
            return

        for path in paths:
            self._add_device(path)

    def _add_device(self, path):
        if path == DISPLAY_DEVICE_PATH or path in self._devices:
            return
        Gio.DBusProxy.new_for_bus(
            Gio.BusType.SYSTEM,
            Gio.DBusProxyFlags.NONE,
            None,
            UPOWER_BUS,
            path,
            'org.freedesktop.UPower.Device',
            None,
            self._on_device_ready,
            path,
        )

    def _on_device_ready(self, _source, res, path):
        try:
            proxy = Gio.DBusProxy.new_for_bus_finish(res)
        except Exception as exc:
            print(f'Erro ao abrir dispositivo {path}: {exc}', file=sys.stderr)
            return

        proxy.connect('g-properties-changed', lambda *_args: self._on_change())
        self._devices[path] = DeviceInfo(path, proxy)
        self._on_change()

    def refresh_all(self):
        for dev in list(self._devices.values()):
            dev.proxy.call('Refresh', None, Gio.DBusCallFlags.NONE, -1, None, None)

    def get_devices(self, include_internal=False):
        result = []
        for dev in self._devices.values():
            if dev.kind in (int(UPower.DeviceKind.UNKNOWN), int(UPower.DeviceKind.LINE_POWER)):
                continue
            if dev.power_supply and not include_internal:
                continue
            if not dev.is_present:
                continue
            result.append(dev)
        result.sort(key=lambda d: (1 if d.power_supply else 0, d.name.lower()))
        return result


class BluezBatteryMonitor:
    def __init__(self, on_change):
        self._on_change = on_change
        self._devices = {}
        self._signal_ids = []
        self._conn = None
        try:
            self._conn = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
            self._signal_ids.append(
                self._conn.signal_subscribe(
                    'org.bluez',
                    'org.freedesktop.DBus.ObjectManager',
                    'InterfacesAdded',
                    None,
                    None,
                    Gio.DBusSignalFlags.NONE,
                    lambda *_args: self.refresh(),
                )
            )
            self._signal_ids.append(
                self._conn.signal_subscribe(
                    'org.bluez',
                    'org.freedesktop.DBus.ObjectManager',
                    'InterfacesRemoved',
                    None,
                    None,
                    Gio.DBusSignalFlags.NONE,
                    lambda *_args: self.refresh(),
                )
            )
            self._signal_ids.append(
                self._conn.signal_subscribe(
                    'org.bluez',
                    'org.freedesktop.DBus.Properties',
                    'PropertiesChanged',
                    None,
                    'org.bluez.Battery1',
                    Gio.DBusSignalFlags.NONE,
                    lambda *_args: self.refresh(),
                )
            )
            self.refresh()
        except Exception as exc:
            print(f'Erro ao iniciar monitor BlueZ: {exc}', file=sys.stderr)

    def refresh(self):
        if not self._conn:
            return
        self._conn.call(
            'org.bluez',
            '/',
            'org.freedesktop.DBus.ObjectManager',
            'GetManagedObjects',
            None,
            None,
            Gio.DBusCallFlags.NONE,
            -1,
            None,
            self._on_objects_ready,
        )

    def _on_objects_ready(self, conn, res):
        try:
            result = conn.call_finish(res)
            objs = result.unpack()[0]
        except Exception:
            return

        found = {}
        for path, ifaces in objs.items():
            dev = ifaces.get('org.bluez.Device1')
            batt = ifaces.get('org.bluez.Battery1')
            if not dev or not batt or not dev.get('Connected'):
                continue
            pct = batt.get('Percentage')
            if pct is None:
                continue
            name = (dev.get('Alias') or dev.get('Name') or path.split('/')[-1]).strip()
            icon = map_form_factor_icon('', dev.get('Icon', ''))
            found[path] = ExternalBatteryDevice(
                path=f'bluez:{path}',
                name=name,
                pct=pct,
                icon_name=icon,
                mac_key=extract_mac_key(path),
            )

        self._devices = found
        self._on_change()

    def get_devices(self):
        return list(self._devices.values())

    def destroy(self):
        if self._conn:
            for sid in self._signal_ids:
                self._conn.signal_unsubscribe(sid)
        self._signal_ids.clear()


class PulseAudioBatteryMonitor:
    def __init__(self, on_change):
        self._on_change = on_change
        self._devices = {}
        self._sub_proc = None
        self._sub_stream = None
        self._cancellable = Gio.Cancellable()
        self._start_subscribe()
        self.refresh()

    @staticmethod
    def _make_launcher():
        launcher = Gio.SubprocessLauncher.new(
            Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE
        )
        launcher.setenv('LC_ALL', 'C', True)
        return launcher

    def _start_subscribe(self):
        try:
            launcher = self._make_launcher()
            self._sub_proc = launcher.spawnv(['pactl', 'subscribe'])
            stdout = self._sub_proc.get_stdout_pipe()
            self._sub_stream = Gio.DataInputStream.new(stdout)
            self._read_next_event()
        except Exception as exc:
            print(f'pactl subscribe indisponível: {exc}', file=sys.stderr)

    def _read_next_event(self):
        if not self._sub_stream or self._cancellable.is_cancelled():
            return
        self._sub_stream.read_line_async(
            GLib.PRIORITY_DEFAULT,
            self._cancellable,
            self._on_event_line,
        )

    def _on_event_line(self, stream, res):
        try:
            line_bytes, _ = stream.read_line_finish(res)
        except Exception:
            return
        if line_bytes is None:
            return
        line = line_bytes.decode('utf-8', errors='replace')
        if ' on card' in line:
            self.refresh()
        self._read_next_event()

    def refresh(self):
        if self._cancellable.is_cancelled():
            return
        try:
            launcher = self._make_launcher()
            proc = launcher.spawnv(['pactl', '-f', 'json', 'list', 'cards'])
            proc.communicate_utf8_async(None, self._cancellable, self._on_cards_done)
        except Exception as exc:
            print(f'Erro ao consultar pactl: {exc}', file=sys.stderr)

    @staticmethod
    def parse_cards_json(raw_json):
        devices = {}
        cards = json.loads(raw_json)
        for card in cards:
            props = card.get('properties') or {}
            batt_str = props.get('bluetooth.battery')
            if not batt_str:
                continue
            match = re.search(r'(\d+)', str(batt_str))
            if not match:
                continue
            pct = int(match.group(1))
            bluez_path = props.get('bluez.path') or card.get('name') or ''
            name = (
                props.get('device.description')
                or props.get('bluez.alias')
                or card.get('name')
                or 'Fone Bluetooth'
            ).strip()
            icon = map_form_factor_icon(
                props.get('device.form_factor', ''),
                props.get('device.icon_name', ''),
            )
            key = f'pulse:{bluez_path}'
            devices[key] = ExternalBatteryDevice(
                path=key,
                name=name,
                pct=pct,
                icon_name=icon,
                mac_key=extract_mac_key(bluez_path) or extract_mac_key(card.get('name', '')),
            )
        return devices

    def _on_cards_done(self, proc, res):
        try:
            ok, stdout, _stderr = proc.communicate_utf8_finish(res)
            if not ok or not stdout:
                return
            self._devices = self.parse_cards_json(stdout)
            self._on_change()
        except Exception as exc:
            print(f'Erro ao interpretar pactl list cards: {exc}', file=sys.stderr)

    def get_devices(self):
        return list(self._devices.values())

    def destroy(self):
        self._cancellable.cancel()
        if self._sub_proc:
            try:
                self._sub_proc.force_exit()
            except Exception:
                pass
            self._sub_proc = None


class TrayIndicator:
    def __init__(self, on_open_window, on_refresh, on_quit):
        self._on_open_window = on_open_window
        self._on_refresh = on_refresh
        self._on_quit = on_quit

        self._conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self._node_info = Gio.DBusNodeInfo.new_for_xml(SNI_XML)
        self._iface_info = self._node_info.interfaces[0]

        self._label = '—'
        self._label_guide = '100%'
        self._icon_name = ICON_NAME
        self._accessible_desc = APP_NAME
        self._status = 'Active'

        self._menu_server = Dbusmenu.Server.new(MENU_PATH)
        self._menu_root = Dbusmenu.Menuitem.new()
        self._menu_server.set_root(self._menu_root)

        self._reg_id = self._conn.register_object(
            SNI_PATH,
            self._iface_info,
            self._on_method_call,
            self._on_get_property,
            None,
        )

        self._watcher_id = Gio.bus_watch_name_on_connection(
            self._conn,
            SNW_BUS,
            Gio.BusNameWatcherFlags.NONE,
            self._on_watcher_appeared,
            None,
        )

    def _on_watcher_appeared(self, _conn, _name, _owner):
        self._conn.call(
            SNW_BUS,
            SNW_PATH,
            SNW_BUS,
            'RegisterStatusNotifierItem',
            GLib.Variant('(s)', (SNI_PATH,)),
            None,
            Gio.DBusCallFlags.NONE,
            -1,
            None,
            None,
        )

    def _on_method_call(self, _conn, _sender, _path, _iface, method_name, _params, invocation):
        if method_name in ('Activate', 'ContextMenu'):
            self._on_open_window()
        elif method_name in ('SecondaryActivate', 'XAyatanaSecondaryActivate'):
            self._on_refresh()
        invocation.return_value(None)

    def _on_get_property(self, _conn, _sender, _path, _iface, prop_name):
        props = {
            'Category': GLib.Variant('s', 'Hardware'),
            'Id': GLib.Variant('s', 'device-battery-app'),
            'Title': GLib.Variant('s', APP_NAME),
            'Status': GLib.Variant('s', self._status),
            'WindowId': GLib.Variant('i', 0),
            'IconThemePath': GLib.Variant('s', str(TRAY_ICON_DIR)),
            'Menu': GLib.Variant('o', MENU_PATH),
            'ItemIsMenu': GLib.Variant('b', False),
            'IconName': GLib.Variant('s', self._icon_name),
            'IconPixmap': GLib.Variant('a(iiay)', []),
            'OverlayIconName': GLib.Variant('s', ''),
            'OverlayIconPixmap': GLib.Variant('a(iiay)', []),
            'AttentionIconName': GLib.Variant('s', 'battery-caution-symbolic'),
            'AttentionIconPixmap': GLib.Variant('a(iiay)', []),
            'AttentionMovieName': GLib.Variant('s', ''),
            'IconAccessibleDesc': GLib.Variant('s', self._accessible_desc),
            'AttentionAccessibleDesc': GLib.Variant('s', self._accessible_desc),
            'XAyatanaLabel': GLib.Variant('s', self._label),
            'XAyatanaLabelGuide': GLib.Variant('s', self._label_guide),
        }
        return props.get(prop_name)

    def _emit_signal(self, name, variant=None):
        try:
            self._conn.emit_signal(
                None,
                SNI_PATH,
                'org.kde.StatusNotifierItem',
                name,
                variant,
            )
        except Exception as exc:
            print(f'Erro ao emitir sinal {name}: {exc}', file=sys.stderr)

    def _select_tray_icon(self, devices):
        if not devices:
            return f'{ICON_NAME}-empty'

        has_low = any(not d.is_charging and 0 < d.percentage[0] <= 20 for d in devices)
        if has_low:
            return f'{ICON_NAME}-low'

        if any(d.is_charging for d in devices):
            return f'{ICON_NAME}-charging'

        return ICON_NAME

    def update(self, devices, show_device_name=False):
        if not devices:
            new_label = '—'
            new_desc = 'Nenhum dispositivo conectado'
        else:
            parts = []
            desc_parts = []
            for dev in devices:
                _, pct_text = dev.percentage
                bolt = ' ⚡' if dev.is_charging else ''
                if show_device_name:
                    parts.append(f'{dev.name}: {pct_text}{bolt}')
                else:
                    parts.append(f'{pct_text}{bolt}')
                desc_parts.append(f'{dev.name} {pct_text}{bolt}')
            new_label = ' · '.join(parts)
            new_desc = ' | '.join(desc_parts)

        self._accessible_desc = new_desc
        new_icon = self._select_tray_icon(devices)
        if new_icon != self._icon_name:
            self._icon_name = new_icon
            self._emit_signal('NewIcon')

        if new_label != self._label:
            self._label = new_label
            self._emit_signal(
                'XAyatanaNewLabel',
                GLib.Variant('(ss)', (self._label, self._label_guide)),
            )

        self._rebuild_menu(devices)

    def _rebuild_menu(self, devices):
        for child in list(self._menu_root.get_children()):
            self._menu_root.child_delete(child)

        if not devices:
            empty = Dbusmenu.Menuitem.new()
            empty.property_set(Dbusmenu.MENUITEM_PROP_LABEL, 'Nenhum dispositivo conectado')
            empty.property_set_bool(Dbusmenu.MENUITEM_PROP_ENABLED, False)
            self._menu_root.child_append(empty)
        else:
            for dev in devices:
                _, pct_text = dev.percentage
                bolt = ' ⚡' if dev.is_charging else ''
                state_txt = get_device_state_label(dev.state)
                item = Dbusmenu.Menuitem.new()
                item.property_set(
                    Dbusmenu.MENUITEM_PROP_LABEL,
                    f'{dev.name}  —  {pct_text}{bolt} ({state_txt})',
                )
                item.property_set(Dbusmenu.MENUITEM_PROP_ICON_NAME, dev.icon_name)
                item.connect('item-activated', lambda *_a: self._on_open_window())
                self._menu_root.child_append(item)

        sep = Dbusmenu.Menuitem.new()
        sep.property_set(Dbusmenu.MENUITEM_PROP_TYPE, 'separator')
        self._menu_root.child_append(sep)

        open_item = Dbusmenu.Menuitem.new()
        open_item.property_set(Dbusmenu.MENUITEM_PROP_LABEL, 'Abrir painel')
        open_item.connect('item-activated', lambda *_a: self._on_open_window())
        self._menu_root.child_append(open_item)

        refresh_item = Dbusmenu.Menuitem.new()
        refresh_item.property_set(Dbusmenu.MENUITEM_PROP_LABEL, 'Atualizar agora')
        refresh_item.connect('item-activated', lambda *_a: self._on_refresh())
        self._menu_root.child_append(refresh_item)

        quit_item = Dbusmenu.Menuitem.new()
        quit_item.property_set(Dbusmenu.MENUITEM_PROP_LABEL, 'Sair')
        quit_item.connect('item-activated', lambda *_a: self._on_quit())
        self._menu_root.child_append(quit_item)

    def destroy(self):
        if self._watcher_id:
            Gio.bus_unwatch_name(self._watcher_id)
            self._watcher_id = 0
        if self._reg_id:
            self._conn.unregister_object(self._reg_id)
            self._reg_id = 0


class DeviceBatteryWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=APP_NAME)
        self._app = app
        self.set_default_size(430, 420)
        self.set_border_width(0)
        self.set_position(Gtk.WindowPosition.CENTER)

        if APP_ICON_SVG.exists():
            self.set_icon_from_file(str(APP_ICON_SVG))

        self.connect('delete-event', self._on_delete_event)

        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.props.title = APP_NAME
        self._header = header
        self.set_titlebar(header)

        refresh_btn = Gtk.Button.new_from_icon_name('view-refresh-symbolic', Gtk.IconSize.BUTTON)
        refresh_btn.set_tooltip_text('Atualizar dispositivos')
        refresh_btn.connect('clicked', lambda *_a: self._app.refresh_devices())
        header.pack_end(refresh_btn)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        outer.set_margin_top(16)
        outer.set_margin_bottom(16)
        outer.set_margin_start(16)
        outer.set_margin_end(16)
        self.add(outer)

        self._devices_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_vexpand(True)
        scrolled.add(self._devices_box)
        outer.add(scrolled)

        outer.add(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        prefs_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        outer.add(prefs_box)

        self._sw_name = self._add_switch_row(
            prefs_box,
            'Mostrar nome do dispositivo na barra',
            self._app.config['show_device_name_in_tray'],
            self._on_toggle_name,
        )
        self._sw_internal = self._add_switch_row(
            prefs_box,
            'Incluir bateria do notebook',
            self._app.config['include_internal_battery'],
            self._on_toggle_internal,
        )
        self._sw_notify = self._add_switch_row(
            prefs_box,
            'Notificar quando bateria baixa (≤ 20%)',
            self._app.config['notify_low_battery'],
            self._on_toggle_notify,
        )
        self._sw_autostart = self._add_switch_row(
            prefs_box,
            'Iniciar automaticamente ao fazer login',
            is_autostart_enabled(),
            self._on_toggle_autostart,
        )

        self._apply_css()

    def _apply_css(self):
        css = b"""
        .device-card {
            background-color: rgba(127, 127, 127, 0.10);
            border-radius: 10px;
            padding: 12px;
        }
        .device-title {
            font-weight: 700;
            font-size: 14px;
        }
        .device-subtitle {
            font-size: 12px;
            opacity: 0.75;
        }
        .device-percent {
            font-weight: 800;
            font-size: 16px;
        }
        .pct-charging { color: #26a269; }
        .pct-low { color: #e01b24; }
        """
        provider = Gtk.CssProvider()
        provider.load_from_data(css)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    def _add_switch_row(self, parent, label_text, initial, callback):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        lbl = Gtk.Label(label=label_text, xalign=0)
        lbl.set_hexpand(True)
        sw = Gtk.Switch()
        sw.set_active(initial)
        sw.connect('notify::active', callback)
        row.pack_start(lbl, True, True, 0)
        row.pack_end(sw, False, False, 0)
        parent.add(row)
        return sw

    def _on_toggle_name(self, sw, _pspec):
        self._app.set_option('show_device_name_in_tray', sw.get_active())

    def _on_toggle_internal(self, sw, _pspec):
        self._app.set_option('include_internal_battery', sw.get_active())

    def _on_toggle_notify(self, sw, _pspec):
        self._app.set_option('notify_low_battery', sw.get_active())

    def _on_toggle_autostart(self, sw, _pspec):
        set_autostart_enabled(sw.get_active())

    def _on_delete_event(self, _widget, _event):
        self.hide()
        return True

    def render_devices(self, devices):
        for child in list(self._devices_box.get_children()):
            self._devices_box.remove(child)

        count = len(devices)
        self._header.props.subtitle = (
            'Nenhum dispositivo conectado'
            if count == 0
            else f'{count} dispositivo conectado' if count == 1 else f'{count} dispositivos conectados'
        )

        if not devices:
            empty_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            empty_box.set_valign(Gtk.Align.CENTER)
            empty_box.set_margin_top(48)
            img = Gtk.Image.new_from_icon_name('battery-missing-symbolic', Gtk.IconSize.DIALOG)
            img.set_opacity(0.5)
            lbl = Gtk.Label(label='Nenhum dispositivo com bateria conectado no momento.')
            lbl.set_opacity(0.75)
            empty_box.add(img)
            empty_box.add(lbl)
            self._devices_box.add(empty_box)
            self._devices_box.show_all()
            return

        for dev in devices:
            pct_val, pct_text = dev.percentage
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            card.get_style_context().add_class('device-card')

            top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            icon = Gtk.Image.new_from_icon_name(dev.icon_name, Gtk.IconSize.LARGE_TOOLBAR)
            top_row.pack_start(icon, False, False, 0)

            text_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            name_lbl = Gtk.Label(label=dev.name, xalign=0)
            name_lbl.get_style_context().add_class('device-title')
            status_lbl = Gtk.Label(
                label=f'{get_device_state_label(dev.state)}{" ⚡" if dev.is_charging else ""}',
                xalign=0,
            )
            status_lbl.get_style_context().add_class('device-subtitle')
            text_col.pack_start(name_lbl, False, False, 0)
            text_col.pack_start(status_lbl, False, False, 0)
            top_row.pack_start(text_col, True, True, 0)

            pct_lbl = Gtk.Label(label=pct_text)
            pct_lbl.get_style_context().add_class('device-percent')
            if dev.is_charging:
                pct_lbl.get_style_context().add_class('pct-charging')
            elif pct_val <= 20:
                pct_lbl.get_style_context().add_class('pct-low')
            top_row.pack_end(pct_lbl, False, False, 0)

            card.add(top_row)

            bar = Gtk.ProgressBar()
            bar.set_fraction(max(0.0, min(1.0, pct_val / 100.0)))
            card.add(bar)

            self._devices_box.add(card)

        self._devices_box.show_all()


class DeviceBatteryApplication(Gtk.Application):
    def __init__(self, start_minimized=False):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self._start_minimized = start_minimized
        self.config = load_config()
        self._window = None
        self._tray = None
        self._monitor = None
        self._bluez_monitor = None
        self._pulse_monitor = None
        self._low_notified = set()

    def do_startup(self):
        Gtk.Application.do_startup(self)
        self.hold()
        Notify.init(APP_NAME)
        self._tray = TrayIndicator(
            on_open_window=self.show_window,
            on_refresh=self.refresh_devices,
            on_quit=self.quit_app,
        )
        self._monitor = UPowerMonitor(on_change=self._on_devices_changed)
        self._bluez_monitor = BluezBatteryMonitor(on_change=self._on_devices_changed)
        self._pulse_monitor = PulseAudioBatteryMonitor(on_change=self._on_devices_changed)
        GLib.timeout_add_seconds(30, self._periodic_refresh)

    def do_command_line(self, command_line):
        args = command_line.get_arguments()
        if '--minimized' in args or '--tray' in args:
            self._start_minimized = True
            self._on_devices_changed()
            return 0
        self.activate()
        return 0

    def do_activate(self):
        self.show_window()

    def show_window(self):
        if self._window is None:
            self._window = DeviceBatteryWindow(self)
        self._on_devices_changed()
        self._window.show_all()
        self._window.present()

    def set_option(self, key, value):
        self.config[key] = value
        save_config(self.config)
        self._on_devices_changed()

    def refresh_devices(self):
        if self._monitor:
            self._monitor.refresh_all()
        if self._bluez_monitor:
            self._bluez_monitor.refresh()
        if self._pulse_monitor:
            self._pulse_monitor.refresh()
        self._on_devices_changed()

    def _periodic_refresh(self):
        self.refresh_devices()
        return True

    def _collect_all_devices(self):
        devices = []
        seen_macs = set()

        if self._monitor:
            for dev in self._monitor.get_devices(
                include_internal=self.config.get('include_internal_battery', False)
            ):
                devices.append(dev)
                if dev.mac_key:
                    seen_macs.add(dev.mac_key)

        for monitor in (self._bluez_monitor, self._pulse_monitor):
            if not monitor:
                continue
            for dev in monitor.get_devices():
                if dev.mac_key and dev.mac_key in seen_macs:
                    continue
                devices.append(dev)
                if dev.mac_key:
                    seen_macs.add(dev.mac_key)

        devices.sort(key=lambda d: (1 if d.power_supply else 0, d.name.lower()))
        return devices

    def _on_devices_changed(self):
        if not self._monitor:
            return
        devices = self._collect_all_devices()
        if self._tray:
            self._tray.update(
                devices,
                show_device_name=self.config.get('show_device_name_in_tray', False),
            )
        if self._window:
            self._window.render_devices(devices)
        self._check_low_battery_notifications(devices)

    def _check_low_battery_notifications(self, devices):
        if not self.config.get('notify_low_battery', True):
            return
        for dev in devices:
            pct_val, pct_text = dev.percentage
            if not dev.is_charging and 0 < pct_val <= 20:
                if dev.path not in self._low_notified:
                    self._low_notified.add(dev.path)
                    try:
                        notif = Notify.Notification.new(
                            f'Bateria baixa: {dev.name}',
                            f'Nível atual em {pct_text}.',
                            dev.icon_name,
                        )
                        notif.show()
                    except Exception as exc:
                        print(f'Erro na notificação: {exc}', file=sys.stderr)
            else:
                self._low_notified.discard(dev.path)

    def quit_app(self):
        if self._bluez_monitor:
            self._bluez_monitor.destroy()
            self._bluez_monitor = None
        if self._pulse_monitor:
            self._pulse_monitor.destroy()
            self._pulse_monitor = None
        if self._tray:
            self._tray.destroy()
            self._tray = None
        Notify.uninit()
        self.release()
        self.quit()


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--minimized', action='store_true')
    parser.add_argument('--tray', action='store_true')
    known, _ = parser.parse_known_args()

    app = DeviceBatteryApplication(start_minimized=(known.minimized or known.tray))
    return app.run(sys.argv)


if __name__ == '__main__':
    sys.exit(main())
