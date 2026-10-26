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
from tt.settings import PHOTOSHOP_NAVIGATION, load_cfg, normalize_scroll_sensitivity, save_cfg
from tt.ui.i18n import resolve_language, translate

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk


DEFAULT_BINDINGS = {
    "drawKey": "Shift",
    "undoShortcut": "Ctrl+Z",
    "zoomModifier": PHOTOSHOP_NAVIGATION["zoomModifier"],
    "scrollVerticalModifier": "",
    "scrollHorizontalModifier": PHOTOSHOP_NAVIGATION["scrollHorizontalModifier"],
    "eraserShortcut": "",
    "toggleShortcut": "Ctrl+Alt+Shift+T",
    "resetShortcut": "Ctrl+Alt+Shift+R",
}
SHORTCUTS = (
    ("drawKey", "Desenho contínuo", "Pressione com exatamente 1 dedo no pad; a escrita fica travada até ele levantar."),
    ("zoomModifier", "Modificador do zoom", "Enviado junto com a roda ao pinçar."),
    ("scrollVerticalModifier", "Rolagem vertical", "Tecla opcional enviada junto da rolagem vertical."),
    ("scrollHorizontalModifier", "Rolagem horizontal", "Tecla opcional enviada junto da rolagem horizontal."),
    ("undoShortcut", "Tecla de desfazer", "Enviada ao tocar rapidamente com 3 dedos."),
    ("eraserShortcut", "Atalho de borracha", "Opcional no gesto de âncora + 2 toques; vazio usa o botão direito."),
    ("toggleShortcut", "Atalho liga/desliga", "Atalho global do teclado físico."),
    ("resetShortcut", "Atalho resetar área", "Restaura a área e reinicia a mesa."),
)
GESTURE_ROWS = (
    ("draw", "Desenhar", "1 dedo + botão esquerdo, tecla ou CapsLock. Tecla/CapsLock trava os extras até levantar; 2 toques seguem normais.", "drawKey", None),
    ("scroll-vertical", "Rolar na vertical", "2 dedos para cima/baixo. Escolha a tecla simulada pelo gesto; não precisa apertá-la.", "scrollVerticalModifier", None),
    ("scroll-horizontal", "Rolar na horizontal", "2 dedos para os lados. Escolha a tecla simulada pelo gesto; não precisa apertá-la.", "scrollHorizontalModifier", None),
    ("zoom", "Zoom", "Junte ou afaste 2 dedos, sem botão. O app recebe a tecla + roda.", "zoomModifier", None),
    ("undo", "Desfazer", "Dê um toque rápido com 3 dedos.", "undoShortcut", None),
    ("eraser", "Alternar borracha", "Mantenha 1 dedo parado e dê 2 toques com o outro.", "eraserShortcut", None),
    ("resize", "Redimensionar área", "Mantenha 1 dedo no canto do touchpad e afaste os outros 2.", None, "Sem tecla"),
    ("move", "Mover área", "Mantenha 1 dedo no canto do touchpad e deslize os outros 2 juntos.", None, "Sem tecla"),
    ("power", "Ligar / desligar", "2 dedos fixos em qualquer lateral + o terceiro deslizando. Funciona dos dois lados.", "toggleShortcut", None),
    ("exit", "Desligar de emergência", "Encoste 4 dedos ao mesmo tempo para desligar a mesa.", None, "Sem tecla"),
    ("reset", "Restaurar a área", "Use o atalho ou o botão de reset para ocupar a tela toda.", "resetShortcut", None),
)
SCROLL_BINDINGS = {"scrollVerticalModifier", "scrollHorizontalModifier"}
OPTIONAL_BINDINGS = SCROLL_BINDINGS | {"eraserShortcut"}
HELD_BINDINGS = SCROLL_BINDINGS | {"drawKey", "zoomModifier"}


def asset_path(name="gesture-atlas.svg"):
    candidates = (_here / name, _here.parent / "docs/assets" / name)
    return next((path for path in candidates if path.exists()), None)


def launcher_path():
    candidates = (_here / "poor-mans-tablet",
                  Path.home() / ".local/bin/poor-mans-tablet")
    return next((path for path in candidates if path.is_file()), None)


def run_launcher(action):
    executable = launcher_path()
    if executable is None:
        raise RuntimeError("Não encontrei o executável poor-mans-tablet.")
    return subprocess.run([str(executable), action], check=False, timeout=5,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def apply_key_name(key_name):
    aliases = {
        "Control_L": "Ctrl", "Control_R": "Ctrl",
        "Shift_L": "Shift", "Shift_R": "Shift",
        "Alt_L": "Alt", "Alt_R": "Alt", "Meta_L": "Super",
        "Meta_R": "Super", "Super_L": "Super", "Super_R": "Super",
        "ISO_Left_Tab": "Tab", "Page_Up": "PageUp", "Page_Down": "PageDown",
    }
    if key_name in aliases:
        return aliases[key_name]
    return key_name.replace("_L", "").replace("_R", "").upper()


class SettingsWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="Poor Man's Tablet")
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
        self.binding_buttons = {}
        self.sensitivity_scales = {}
        self.scroll_wheel_combos = {}
        self.capture_name = None
        self.capture_combo = None
        self._install_style()
        self.build_ui()
        GLib.timeout_add_seconds(2, self.refresh_status)

    def tr(self, text, **values):
        template = translate(text, self.language)
        return template.format(**values) if values else template

    def build_ui(self):
        previous = self.get_child()
        if previous is not None:
            previous.destroy()
        self.binding_buttons = {}
        self.sensitivity_scales = {}
        self.scroll_wheel_combos = {}
        self.message = Gtk.Label()
        self.message.set_xalign(0)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.add(root)
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        root.pack_start(content, False, False, 0)

        title = Gtk.Label()
        title.set_markup("<span size='large' weight='bold'>Poor Man's Tablet</span>")
        title.set_xalign(0)
        status_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        status_row.pack_start(title, True, True, 0)
        self.language_combo = Gtk.ComboBoxText()
        self.language_combo.append("pt_BR", "Português")
        self.language_combo.append("en", "English")
        self.language_combo.set_active_id(self.language)
        self.language_combo.connect("changed", self.change_language)
        status_row.pack_start(self.language_combo, False, False, 0)
        self.status = Gtk.Label()
        self.status.set_xalign(0)
        status_row.pack_start(self.status, False, False, 0)
        self.toggle_button = Gtk.Button(label=self.tr("Ligar mesa"))
        self.toggle_button.connect("clicked", self.toggle_tablet)
        status_row.pack_end(self.toggle_button, False, False, 0)
        content.pack_start(status_row, False, False, 0)

        self.device_info = Gtk.Label()
        self.device_info.set_xalign(0)
        self.device_info.set_line_wrap(True)
        self.device_info.set_max_width_chars(85)
        device_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        device_row.pack_start(self.device_info, True, True, 0)
        refresh = Gtk.Button(label=self.tr("Atualizar"))
        refresh.connect("clicked", lambda *_: self.refresh_devices())
        device_row.pack_end(refresh, False, False, 0)
        content.pack_start(device_row, False, False, 0)
        self.refresh_devices()

        area_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.area_info = Gtk.Label()
        self.area_info.set_xalign(0)
        area_row.pack_start(self.area_info, True, True, 0)
        reset_area = Gtk.Button(label=self.tr("Resetar área para a tela toda"))
        reset_area.connect("clicked", self.reset_area)
        area_row.pack_end(reset_area, False, False, 0)
        content.pack_start(area_row, False, False, 0)
        self.update_area_label()

        hint = Gtk.Label(label=self.tr("Gestos e atalhos · Clique na tecla à direita para alterar."), xalign=0)
        root.pack_start(hint, False, False, 0)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        root.pack_start(scroll, True, True, 0)
        self.gesture_list = Gtk.ListBox()
        self.gesture_list.set_selection_mode(Gtk.SelectionMode.NONE)
        scroll.add(self.gesture_list)
        for art_name, label, description, name, fixed_action in GESTURE_ROWS:
            row = Gtk.ListBoxRow()
            row.set_activatable(False)
            row.get_style_context().add_class("gesture-row")
            layout = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            row.add(layout)
            animation = asset_path(f"gestures/animated/{art_name}.gif")
            art = asset_path(f"gestures/{art_name}.svg")
            if animation:
                preview = GdkPixbuf.PixbufAnimation.new_from_file(str(animation))
                layout.pack_start(Gtk.Image.new_from_animation(preview), False, False, 0)
            elif art:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(art), 84, 48, True)
                layout.pack_start(Gtk.Image.new_from_pixbuf(pixbuf), False, False, 0)
            text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            heading = Gtk.Label(xalign=0)
            heading.set_markup(f"<b>{self.tr(label)}</b>")
            detail = Gtk.Label(label=self.tr(description), xalign=0)
            detail.set_line_wrap(True)
            detail.set_max_width_chars(62)
            detail.get_style_context().add_class("gesture-description")
            text.pack_start(heading, False, False, 0)
            text.pack_start(detail, False, False, 0)
            if name in SCROLL_BINDINGS:
                sensitivity_name = name.replace("Modifier", "Sensitivity")
                sensitivity_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                sensitivity_label = Gtk.Label(label=self.tr("Sensibilidade"), xalign=0)
                sensitivity_label.get_style_context().add_class("gesture-description")
                sensitivity_row.pack_start(sensitivity_label, False, False, 0)
                scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.1, 2.0, 0.1)
                scale.set_digits(1)
                scale.set_value_pos(Gtk.PositionType.RIGHT)
                scale.set_size_request(210, -1)
                scale.set_value(normalize_scroll_sensitivity(self.config.get(sensitivity_name, 1)))
                scale.connect("format-value", self.format_sensitivity)
                scale.set_tooltip_text(self.tr("Abaixo de 1×, o mesmo gesto move menos a página."))
                sensitivity_row.pack_start(scale, True, True, 0)
                text.pack_start(sensitivity_row, False, False, 0)
                self.sensitivity_scales[sensitivity_name] = scale
            layout.pack_start(text, True, True, 0)
            controls = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if name in SCROLL_BINDINGS
                               else Gtk.Orientation.HORIZONTAL, spacing=6)
            controls.set_size_request(220, -1)
            layout.pack_end(controls, False, False, 0)
            key_controls = controls
            if name in SCROLL_BINDINGS:
                key_controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                controls.pack_start(key_controls, False, False, 0)
            if name:
                button = Gtk.Button(label=self.binding_label(name))
                button.get_style_context().add_class("key-button")
                button.connect("clicked", self.begin_capture, name)
                if name in SCROLL_BINDINGS:
                    button.set_tooltip_text(self.tr("Escolha a tecla que o gesto vai simular automaticamente; não é necessário segurá-la."))
                key_controls.pack_start(button, True, True, 0)
                self.binding_buttons[name] = button
                if name == "drawKey":
                    button.set_tooltip_text(self.tr(
                        "Pressione a tecla com exatamente um dedo no touchpad; esse dedo mantém a escrita até levantar e bloqueia os contatos extras."))
                    caps = Gtk.Label(label="CapsLock")
                    caps.get_style_context().add_class("key-chip")
                    caps.set_tooltip_text(self.tr(
                        "Com CapsLock ativo, um dedo inicia o desenho e bloqueia contatos extras até levantar."))
                    controls.pack_end(caps, False, False, 0)
                if name in OPTIONAL_BINDINGS:
                    clear_button = Gtk.Button(label="×")
                    clear_button.set_tooltip_text(self.tr("Não simular tecla extra"))
                    clear_button.connect("clicked", self.clear_binding, name)
                    key_controls.pack_end(clear_button, False, False, 0)
                if name in SCROLL_BINDINGS:
                    wheel_name = name.replace("Modifier", "Wheel")
                    wheel_combo = Gtk.ComboBoxText()
                    wheel_combo.append("vertical", self.tr("Enviar roda vertical"))
                    wheel_combo.append("horizontal", self.tr("Enviar roda horizontal"))
                    wheel_combo.set_active_id(self.config.get(wheel_name, PHOTOSHOP_NAVIGATION[wheel_name]))
                    wheel_combo.set_tooltip_text(self.tr("Escolha o eixo da roda enviado ao aplicativo."))
                    controls.pack_start(wheel_combo, False, False, 0)
                    self.scroll_wheel_combos[wheel_name] = wheel_combo
            else:
                action_label = Gtk.Label(label=self.tr(fixed_action), xalign=0.5)
                action_label.get_style_context().add_class("gesture-description")
                controls.pack_start(action_label, True, True, 0)
            self.gesture_list.add(row)

        zoom_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.invert_x = Gtk.CheckButton(label=self.tr("Inverter eixo horizontal"))
        self.invert_y = Gtk.CheckButton(label=self.tr("Inverter eixo vertical"))
        self.invert_x.set_active(self.config["invertX"])
        self.invert_y.set_active(self.config["invertY"])
        zoom_row.pack_start(self.invert_x, False, False, 0)
        zoom_row.pack_start(self.invert_y, False, False, 0)

        self.message.set_line_wrap(True)
        root.pack_start(self.message, False, False, 0)
        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        actions.pack_start(zoom_row, True, True, 0)
        preset = Gtk.Button(label=self.tr("Padrão Photoshop"))
        preset.set_tooltip_text(self.tr("Rolagem vertical: roda; horizontal: Ctrl + roda; zoom: Alt + roda."))
        preset.connect("clicked", self.use_photoshop_defaults)
        actions.pack_start(preset, False, False, 0)
        save = Gtk.Button(label=self.tr("Salvar e aplicar atalhos"))
        save.get_style_context().add_class("primary-button")
        save.connect("clicked", self.save_and_apply)
        actions.pack_end(save, False, False, 0)
        root.pack_start(actions, False, False, 0)

        self.refresh_status()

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
        self.config["invertX"] = self.invert_x.get_active()
        self.config["invertY"] = self.invert_y.get_active()
        self.config["language"] = language
        self.language = language
        self.capture_name = self.capture_combo = None
        self.build_ui()
        self.show_all()

    def use_photoshop_defaults(self, _button):
        for name, value in PHOTOSHOP_NAVIGATION.items():
            if name in self.bindings:
                self.bindings[name] = value
                self.binding_buttons[name].set_label(self.binding_label(name))
            elif name in self.scroll_wheel_combos:
                self.scroll_wheel_combos[name].set_active_id(value)
        self.message.set_text(self.tr("Padrão Photoshop preparado. Salve para aplicar."))

    def _install_style(self):
        css = b"""
        window { background: #091322; color: #dce8ff; }
        label { color: #c5d8fa; }
        list { background: #0d192b; }
        .gesture-row { padding: 5px 10px; border-bottom: 1px solid #243650; }
        .gesture-row:hover { background: #15243b; }
        .gesture-description { color: #9eb3d1; font-size: 12px; }
        button { background: #192b49; color: #e4edff; border: 1px solid #3b5687;
                 border-radius: 8px; padding: 8px 14px; }
        button:hover { background: #243e67; }
        .key-button { color: #7dc4ff; font-weight: bold; }
        .key-chip { color: #b5cae6; border: 1px solid #3b5687; border-radius: 7px; padding: 8px; }
        .primary-button { background: #1266ba; color: white; font-weight: bold; }
        """
        provider = Gtk.CssProvider()
        provider.load_from_data(css)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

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

    def binding_label(self, name):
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

    def clear_eraser_shortcut(self, _button):
        self.clear_binding(_button, "eraserShortcut")

    def clear_binding(self, _button, name):
        if self.capture_name == name:
            self.capture_name = None
            self.capture_combo = None
        self.bindings[name] = ""
        self.binding_buttons[name].set_label(self.binding_label(name))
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
        key = apply_key_name(key_name).upper()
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
        for name, _label, _description in SHORTCUTS:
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

        was_active = running_pid() is not None
        self.config.update(self.bindings)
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


if __name__ == "__main__":
    window = SettingsWindow()
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    Gtk.main()
