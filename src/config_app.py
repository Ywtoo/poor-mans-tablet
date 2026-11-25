#!/usr/bin/env python3
"""GTK settings and shortcut editor for Poor Man's Tablet."""
import subprocess
import sys
import time
from pathlib import Path

_here = Path(__file__).resolve().parent
for _candidate in (_here, Path.home() / ".local/lib/poor-mans-tablet"):
    if (_candidate / "tt").is_dir():
        sys.path.insert(0, str(_candidate))
        break

from tt.devices import detect
from tt.devices.shortcuts import MODIFIER_KEYS, parse_shortcut
from tt.runtime import running_pid
from tt.settings import (PHOTOSHOP_NAVIGATION, load_cfg,
                         normalize_wheel_slots,
                         save_cfg)
from tt.ui.bindings import (DEFAULT_BINDINGS, HELD_BINDINGS,
                            OPTIONAL_BINDINGS, SCROLL_BINDINGS,
                            readable_key_name)
from tt.ui.i18n import resolve_language, translate
from tt.ui.settings_style import install_settings_style
from tt.ui.settings_pages import SettingsPagesMixin
from tt.ui.wheel_settings import WheelSettingsMixin

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk


def launcher_path():
    candidates = (_here / "poor-mans-tablet",
                  Path.home() / ".local/bin/poor-mans-tablet")
    return next((path for path in candidates if path.is_file()), None)


def app_icon_path():
    candidates = (
        _here.parent / "docs/assets/tablet-icon.svg",
        Path.home() / ".local/share/icons/hicolor/scalable/apps/poor-mans-tablet.svg",
    )
    return next((path for path in candidates if path.is_file()), None)


def run_launcher(action):
    executable = launcher_path()
    if executable is None:
        raise RuntimeError("Não encontrei o executável poor-mans-tablet.")
    return subprocess.run([str(executable), action], check=False, timeout=5,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


APPLICATION_ID = "io.github.ywtoo.PoorMansTablet.Config"


class SettingsWindow(SettingsPagesMixin, WheelSettingsMixin, Gtk.ApplicationWindow):
    def __init__(self, application):
        super().__init__(application=application, title="Poor Man's Tablet")
        self.set_icon_name("poor-mans-tablet")
        icon = app_icon_path()
        if icon is not None:
            self.set_icon_from_file(str(icon))
        monitor = Gdk.Display.get_default().get_primary_monitor()
        if monitor is None:
            monitor = Gdk.Display.get_default().get_monitor(0)
        workarea = monitor.get_workarea()
        self.set_default_size(min(960, workarea.width - 40),
                              min(800, workarea.height - 60))
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_border_width(12)
        self.add_events(Gdk.EventMask.KEY_PRESS_MASK)
        self.connect("key-press-event", self.on_key_press)
        self.connect("key-release-event", self.on_key_release)

        self.config = load_cfg()
        self.language = resolve_language(self.config.get("language", "auto"))
        self.bindings = {name: self.config.get(name, value)
                         for name, value in DEFAULT_BINDINGS.items()}
        self.wheel_slots = normalize_wheel_slots(self.config.get("wheelSlots"))
        self.wheel_names = []
        self.wheel_rows = {}
        self._name_wheel_slots()
        for name, slot in zip(self.wheel_names, self.wheel_slots):
            self.bindings[name] = slot["shortcut"]
        self.binding_buttons = {}
        self.sensitivity_scales = {}
        self.scroll_wheel_combos = {}
        self.capture_name = None
        self.capture_combo = None
        self.page = 0
        install_settings_style()
        self.build_ui()
        GLib.timeout_add_seconds(2, self.refresh_status)

    def tr(self, text, **values):
        template = translate(text, self.language)
        return template.format(**values) if values else template









    def format_sensitivity(self, _scale, value):
        number = f"{value:.1f}"
        return (number.replace(".", ",") if self.language == "pt_BR" else number) + "×"

    def change_language(self, combo):
        language = combo.get_active_id()
        if not language or language == self.language:
            return
        # Save only the language choice; keep pending edits in memory.
        try:
            latest = load_cfg()
            latest["language"] = language
            save_cfg(latest)
        except OSError as error:
            self.message.set_text(str(error))
            combo.set_active_id(self.language)
            return
        for name, scale in self.sensitivity_scales.items():
            self.config[name] = scale.get_value()
        for name, combo in self.scroll_wheel_combos.items():
            self.config[name] = combo.get_active_id()
        self._sync_wheel_rows()
        self.config["invertX"] = self.invert_x.get_active()
        self.config["invertY"] = self.invert_y.get_active()
        self.config["language"] = language
        self.language = language
        self.capture_name = self.capture_combo = None
        page = self.page
        self.build_ui()
        self.show_all()
        self.restore_page(page)

    def use_photoshop_defaults(self, _button):
        for name, value in PHOTOSHOP_NAVIGATION.items():
            if name in self.bindings:
                self.bindings[name] = value
                self.binding_buttons[name].set_label(self.binding_label(name))
            elif name in self.scroll_wheel_combos:
                self.scroll_wheel_combos[name].set_active_id(value)
        self.message.set_text(self.tr("Padrão Photoshop preparado. Salve para aplicar."))

    def refresh_devices(self):
        screen_width, screen_height = detect.screen_size()
        session = "Wayland" if detect.is_wayland() else "X11"
        device = None
        try:
            device = detect.find_pad(self.config.get("deviceName", ""))
            if device is None:
                self.device_info.set_text(
                    self.tr("Touchpad: não detectado · Tela: {width} × {height} ({session})",
                            width=screen_width, height=screen_height, session=session))
            else:
                x_axis, y_axis = detect.pad_ranges(device)
                self.device_info.set_text(
                    self.tr("Touchpad: {name} ({path}) · área sensível {pad_width} × {pad_height} · Tela: {width} × {height} ({session})",
                            name=device.name, path=device.path,
                            pad_width=x_axis.max - x_axis.min,
                            pad_height=y_axis.max - y_axis.min,
                            width=screen_width, height=screen_height, session=session))
        except (OSError, RuntimeError) as error:
            self.device_info.set_text(
                self.tr("Touchpad: sem acesso ({error}) · Tela: {width} × {height} ({session})",
                        error=error, width=screen_width, height=screen_height, session=session))
        finally:
            if device is not None:
                device.close()

    def update_area_label(self):
        area = self.config["screen"]
        width = int(round((area["x1"] - area["x0"]) * 100))
        height = int(round((area["y1"] - area["y0"]) * 100))
        is_full = (area["x0"] <= 0.001 and area["y0"] <= 0.001
                   and area["x1"] >= 0.999 and area["y1"] >= 0.999)
        self.area_info.set_text(self.tr("Área: tela inteira") if is_full else
                                self.tr("Área atual: {width}% × {height}% da tela",
                                        width=width, height=height))

    # -- shortcut wheel: as many items as the person adds -------------------







    def binding_label(self, name):
        if name in self.wheel_names:
            return self.bindings[name] or self.tr("Sem atalho")
        if name == "zoomModifier":
            return self.tr("{keys} + roda", keys=self.bindings[name])
        if name in SCROLL_BINDINGS:
            return self.tr("{keys} + roda", keys=self.bindings[name]) if self.bindings[name] else self.tr("Escolher tecla")
        return self.bindings[name] or self.tr("Sem atalho")

    def begin_capture(self, _button, name):
        if self.capture_name is not None:
            previous = self.capture_name
            self.binding_buttons[previous].set_label(self.binding_label(previous))
        self.capture_name = name
        self.capture_combo = None
        self.message.set_text(self.tr("Pressione a tecla ou combinação desejada… (Esc cancela)"))
        self.binding_buttons[name].set_label(self.tr("Aguardando tecla…"))
        self.set_focus(None)

    def clear_binding(self, _button, name):
        if self.capture_name == name:
            self.capture_name = None
            self.capture_combo = None
        self.bindings[name] = ""
        self.binding_buttons[name].set_label(self.binding_label(name))
        self.refresh_wheel_preview()
        self.message.set_text(self.tr("Tecla extra removida. Salve para aplicar."))

    def on_key_press(self, _widget, event):
        if self.capture_name is None:
            return False
        if event.keyval == Gdk.KEY_Escape:
            name, self.capture_name = self.capture_name, None
            self.binding_buttons[name].set_label(self.binding_label(name))
            self.message.set_text(self.tr("Alteração cancelada."))
            return True
        key_name = Gdk.keyval_name(event.keyval) or ""
        mods = []
        state = event.state
        if state & Gdk.ModifierType.CONTROL_MASK:
            mods.append("Ctrl")
        if state & Gdk.ModifierType.MOD1_MASK:
            mods.append("Alt")
        if state & Gdk.ModifierType.SHIFT_MASK:
            mods.append("Shift")
        if state & Gdk.ModifierType.SUPER_MASK:
            mods.append("Super")
        key = readable_key_name(key_name).upper()
        if key == "CAPS_LOCK":
            self.message.set_text(self.tr("CapsLock fica reservado para desenho e não é reconfigurável."))
            return True
        if key in ("CTRL", "ALT", "SHIFT", "SUPER"):
            mods.append(key.title())
            combo = "+".join(dict.fromkeys(mods))
            self.capture_combo = combo
            self.binding_buttons[self.capture_name].set_label(combo + "…")
            return True
        else:
            combo = "+".join(mods + [key])
        self.finish_capture(combo)
        return True

    def on_key_release(self, _widget, _event):
        if self.capture_name is None:
            return False
        if self.capture_combo and self.capture_name in HELD_BINDINGS:
            self.finish_capture(self.capture_combo)
        elif self.capture_combo:
            self.capture_combo = None
            self.message.set_text(self.tr("Segure os modificadores e pressione a tecla do atalho."))
        return True

    def finish_capture(self, combo):
        name, self.capture_name = self.capture_name, None
        self.capture_combo = None
        try:
            codes = parse_shortcut(
                combo, require_action_key=name not in HELD_BINDINGS)
            if name == "drawKey" and not codes:
                raise ValueError("Escolha uma tecla para o desenho contínuo.")
            if name == "zoomModifier" and (
                    not codes or not all(code in MODIFIER_KEYS for code in codes)):
                raise ValueError("Para zoom, escolha modificadores: Ctrl, Alt, Shift ou Super.")
            self.bindings[name] = combo
            self.binding_buttons[name].set_label(self.binding_label(name))
            self.refresh_wheel_preview()
            self.message.set_text(self.tr("Atalho alterado. Salve e aplique para ativar."))
        except ValueError as error:
            self.binding_buttons[name].set_label(self.binding_label(name))
            self.message.set_text(self.tr(str(error)))

    def refresh_status(self):
        active = running_pid() is not None
        self.status.set_text(self.tr("● Mesa ligada") if active else self.tr("○ Mesa desligada"))
        self.toggle_button.set_label(self.tr("Desligar mesa") if active else self.tr("Ligar mesa"))
        return True

    def toggle_tablet(self, _button):
        try:
            run_launcher("toggle")
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
            self.message.set_text(self.tr(str(error)))

    def reset_area(self, _button):
        was_active = running_pid() is not None
        self.config["screen"] = {"x0": 0.0, "y0": 0.0, "x1": 1.0, "y1": 1.0}
        self.config["fitAspect"] = False
        self.config["calibrated"] = False
        save_cfg(self.config)
        self.update_area_label()
        if was_active:
            try:
                run_launcher("reselect")
                self.message.set_text(self.tr("Área restaurada para a tela toda; mesa reiniciada."))
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
                self.message.set_text(self.tr(str(error)))
        else:
            self.message.set_text(self.tr("Área restaurada. Será usada ao ligar a mesa."))

    def save_and_apply(self, _button):
        for name in DEFAULT_BINDINGS:
            value = self.bindings[name]
            try:
                codes = parse_shortcut(
                    value,
                    require_action_key=(
                        name not in HELD_BINDINGS
                        and (name not in OPTIONAL_BINDINGS or bool(value))))
                if name == "drawKey" and not codes:
                    self.message.set_text(self.tr("Escolha uma tecla para o desenho contínuo."))
                    return
            except ValueError as error:
                self.message.set_text(self.tr(str(error)))
                return
            if name == "zoomModifier" and (
                    not codes or not all(code in MODIFIER_KEYS for code in codes)):
                self.message.set_text(self.tr("Zoom aceita combinações de Ctrl, Alt, Shift ou Super."))
                return
        try:
            toggle_codes = parse_shortcut(self.bindings["toggleShortcut"], True)
            reset_codes = parse_shortcut(self.bindings["resetShortcut"], True)
            if (toggle_codes[-1] == reset_codes[-1]
                    or set(toggle_codes) <= set(reset_codes)
                    or set(reset_codes) <= set(toggle_codes)):
                self.message.set_text(self.tr("Os atalhos de ligar e resetar precisam ser diferentes."))
                return
        except ValueError as error:
            self.message.set_text(self.tr(str(error)))
            return
        self._sync_wheel_rows()
        for name in self.wheel_names:
            value = self.bindings.get(name, "")
            if not value:
                continue
            try:
                parse_shortcut(value, require_action_key=True)
            except ValueError as error:
                self.message.set_text(self.tr(str(error)))
                return

        was_active = running_pid() is not None
        self.config.update({name: value for name, value in self.bindings.items()
                            if name not in self.wheel_names})
        self.config["wheelSlots"] = [dict(slot) for slot in self.wheel_slots]
        self.config["invertX"] = self.invert_x.get_active()
        self.config["invertY"] = self.invert_y.get_active()
        for name, scale in self.sensitivity_scales.items():
            self.config[name] = round(scale.get_value(), 2)
        for name, combo in self.scroll_wheel_combos.items():
            self.config[name] = combo.get_active_id()
        save_cfg(self.config)
        try:
            if was_active:
                run_launcher("toggle")
                deadline = time.monotonic() + 4
                while running_pid() is not None and time.monotonic() < deadline:
                    time.sleep(0.05)
            restarted = subprocess.run(
                ["systemctl", "--user", "restart", "poor-mans-tablet"],
                check=False, timeout=10, stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE, text=True)
            if restarted.returncode:
                raise RuntimeError(restarted.stderr.strip()
                                   or "Não foi possível reiniciar o serviço.")
            if was_active:
                run_launcher("toggle")
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
            self.message.set_text(self.tr("Ajustes salvos. Reinicie o serviço para aplicar: {error}",
                                          error=self.tr(str(error))))
            return
        self.message.set_text(self.tr("Atalhos salvos e aplicados."))
        self.refresh_devices()
        self.refresh_status()


def activate_settings(application):
    windows = application.get_windows()
    if windows:
        windows[0].present()
        return
    window = SettingsWindow(application)
    window.show_all()
    window.restore_page()
    window.present()


def main():
    GLib.set_prgname(APPLICATION_ID)
    application = Gtk.Application(application_id=APPLICATION_ID)
    application.connect("activate", activate_settings)
    return application.run([])


if __name__ == "__main__":
    raise SystemExit(main())
