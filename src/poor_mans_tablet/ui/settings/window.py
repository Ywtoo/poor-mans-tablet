#!/usr/bin/env python3
"""GTK settings and shortcut editor for Poor Man's Tablet."""
import subprocess
import threading

from poor_mans_tablet.core.paths import find_asset
from poor_mans_tablet.devices import detect
from poor_mans_tablet.devices.shortcuts import (MODIFIER_KEYS, ShortcutError,
                                                parse_shortcut)
from poor_mans_tablet.core.state import installed_version, running_pid
from poor_mans_tablet.core.update import (RELEASES_URL, check_releases,
                                          download_and_install)
from poor_mans_tablet.core.config import (FULL_SCREEN_AREA,
                                           PHOTOSHOP_NAVIGATION, load_cfg,
                                           normalize_wheel_slots, reset_area,
                                           photoshop_wheel_slots, save_cfg)
from poor_mans_tablet.ui.bindings import (DEFAULT_BINDINGS, HELD_BINDINGS,
                                          OPTIONAL_BINDINGS, SCROLL_BINDINGS,
                                          readable_key_name)
from poor_mans_tablet.ui.i18n import resolve_language, translate
from poor_mans_tablet.ui.settings.style import install_settings_style
from poor_mans_tablet.ui.settings.pages import SettingsPagesMixin
from poor_mans_tablet.service.control import restart_service, run_launcher
from poor_mans_tablet.ui.settings.wheel_model import WheelModel
from poor_mans_tablet.ui.settings.wheel_settings import WheelSettingsMixin

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk


APPLICATION_ID = "io.github.ywtoo.PoorMansTablet.Config"


class SettingsWindow(SettingsPagesMixin, WheelSettingsMixin, Gtk.ApplicationWindow):
    def __init__(self, application):
        super().__init__(application=application, title="Poor Man's Tablet")
        self.set_icon_name("poor-mans-tablet")
        icon = find_asset("tablet-icon.svg")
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
        self.wheel = WheelModel(
            normalize_wheel_slots(self.config.get("wheelSlots")), self.bindings)
        self.wheel.ensure_names(self._wheel_binding_name)
        self.capture_name = None
        self.capture_combo = None
        self.checking = False
        self.updating = False
        self.update_info = None
        self.page = 0
        install_settings_style()
        self.build_ui()
        GLib.timeout_add_seconds(2, self.refresh_status)

    def tr(self, text, **values):
        template = translate(text, self.language)
        return template.format(**values) if values else template

    def shortcut_error_text(self, error):
        """Translate a ShortcutError without string matching its message."""
        if error.code == "unknown_key":
            return self.tr("Tecla desconhecida: {key}", key=error.token)
        if error.code == "modifiers_only":
            return self.tr("A combinação precisa incluir uma tecla além dos modificadores")
        return self.tr("Escolha uma tecla")

    def validate_binding(self, name, value):
        """The one rule for a binding; returns a translated error or None."""
        try:
            codes = parse_shortcut(
                value,
                require_action_key=(
                    name not in HELD_BINDINGS
                    and (name not in OPTIONAL_BINDINGS or bool(value))))
        except ValueError as error:
            return self.shortcut_error_text(error)
        if name == "drawKey" and not codes:
            return self.tr("Escolha uma tecla para o desenho contínuo.")
        if name == "zoomModifier" and (
                not codes or not all(code in MODIFIER_KEYS for code in codes)):
            return self.tr("Para zoom, escolha modificadores: Ctrl, Alt, Shift ou Super.")
        return None

    def collect_form_state(self):
        """Read every widget back into self.config (labels included)."""
        self._sync_wheel_rows()
        for widget_name, scale in self.sensitivity_scales.items():
            self.config[widget_name] = round(scale.get_value(), 2)
        for widget_name, combo in self.scroll_wheel_combos.items():
            self.config[widget_name] = combo.get_active_id()
        self.config["invertX"] = self.invert_x.get_active()
        self.config["invertY"] = self.invert_y.get_active()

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
        self.collect_form_state()
        self.config["language"] = language
        self.language = language
        self.capture_name = self.capture_combo = None
        page = self.page
        self.build_ui()
        self.show_all()
        self.restore_page(page)
        if self.update_info is not None:
            self._show_update_info(self.update_info)

    def use_photoshop_defaults(self, _button):
        for name, value in PHOTOSHOP_NAVIGATION.items():
            if name in self.bindings:
                self.bindings[name] = value
                self.binding_buttons[name].set_label(self.binding_label(name))
            elif name in self.scroll_wheel_combos:
                self.scroll_wheel_combos[name].set_active_id(value)
        self.replace_wheel_slots(photoshop_wheel_slots(self.language))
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
        if name in self.wheel.names:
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
        error = self.validate_binding(name, combo)
        if error is not None:
            self.binding_buttons[name].set_label(self.binding_label(name))
            self.message.set_text(error)
            return
        self.bindings[name] = combo
        self.binding_buttons[name].set_label(self.binding_label(name))
        self.refresh_wheel_preview()
        self.message.set_text(self.tr("Atalho alterado. Salve e aplique para ativar."))

    def check_updates(self, _button=None):
        if self.checking or self.updating:
            return
        self.checking = True
        self.check_button.set_sensitive(False)
        self.update_status.set_text(self.tr("Verificando atualizações…"))
        threading.Thread(target=self._check_updates_worker, daemon=True).start()

    def _check_updates_worker(self):
        try:
            info = check_releases()
        except Exception as error:  # network, HTTP or JSON: all reported in the UI
            GLib.idle_add(self._show_update_error, error)
            return
        GLib.idle_add(self._show_update_info, info)

    def _show_update_error(self, error):
        self.checking = False
        self.check_button.set_sensitive(True)
        self.update_status.set_text(self.tr(
            "Não foi possível verificar atualizações: {error}", error=str(error)))
        return False

    def _show_update_info(self, info):
        self.checking = False
        self.update_info = info
        self.check_button.set_sensitive(True)
        if not info["available"]:
            self.update_status.set_text(self.tr(
                "Você está na versão mais recente ({version}).",
                version=info["current"]))
            self.install_button.hide()
        elif not info["installable"]:
            self.update_status.set_text(self.tr(
                "Atualização disponível: {version}. Atualize pelo terminal ou pela página de releases.",
                version=info["latest"]))
            self.install_button.hide()
        else:
            self.update_status.set_text(self.tr(
                "Atualização disponível: {version}.", version=info["latest"]))
            self.install_button.show()
        return False

    def install_update(self, _button=None):
        if self.updating or not self.update_info or not self.update_info.get("installable"):
            return
        self.updating = True
        self.check_button.set_sensitive(False)
        self.install_button.set_sensitive(False)
        self.update_status.set_text(self.tr("Baixando e instalando…"))
        threading.Thread(target=self._install_update_worker,
                         args=(self.update_info,), daemon=True).start()

    def _install_update_worker(self, info):
        try:
            latest = download_and_install(info)
        except Exception as error:  # download, checksum or installer failure
            GLib.idle_add(self._show_install_error, error)
            return
        GLib.idle_add(self._show_installed, latest)

    def _show_install_error(self, error):
        self.updating = False
        self.check_button.set_sensitive(True)
        self.install_button.set_sensitive(True)
        self.update_status.set_text(self.tr(
            "Não foi possível atualizar: {error}", error=str(error)))
        return False

    def _show_installed(self, latest):
        self.updating = False
        self.install_button.hide()
        self.check_button.set_sensitive(True)
        self.update_status.set_text(self.tr(
            "Atualizado para {version}. Feche e reabra as configurações.",
            version=latest))
        return False

    def refresh_status(self):
        active = running_pid() is not None
        self.status.set_text(self.tr("● Mesa ligada") if active else self.tr("○ Mesa desligada"))
        self.toggle_button.set_label(self.tr("Desligar mesa") if active else self.tr("Ligar mesa"))
        return True

    def toggle_tablet(self, _button):
        try:
            run_launcher("toggle")
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
            self.message.set_text(str(error))

    def reset_area(self, _button):
        was_active = running_pid() is not None
        reset_area(self.config)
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
            error = self.validate_binding(name, self.bindings[name])
            if error is not None:
                self.message.set_text(error)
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
            self.message.set_text(self.shortcut_error_text(error))
            return
        for name in self.wheel.names:
            value = self.bindings.get(name, "")
            if not value:
                continue
            error = self.validate_binding(name, value)
            if error is not None:
                self.message.set_text(error)
                return

        self.config.update({name: value for name, value in self.bindings.items()
                            if name not in self.wheel.names})
        self.collect_form_state()
        self.config["wheelSlots"] = self.wheel.slots()
        save_cfg(self.config)
        try:
            restart_service()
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
