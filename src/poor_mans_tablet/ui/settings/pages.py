"""GTK view builders for the settings window."""
import gi
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gtk", "3.0")
from gi.repository import GdkPixbuf, Gtk

from ...core.config import PHOTOSHOP_NAVIGATION, normalize_scroll_sensitivity
from ...core.paths import find_asset
from ...core.state import installed_version
from ...core.update import RELEASES_URL
from ..bindings import GESTURE_ROWS, OPTIONAL_BINDINGS, SCROLL_AXES, SCROLL_BINDINGS
from .wheel_preview import ShortcutWheelPreview


class SettingsPagesMixin:

    def _tip(self, text, chars=80):
        """A wrapped, dimmed explanatory line."""
        line = Gtk.Label(label=self.tr(text), xalign=0)
        line.set_line_wrap(True)
        line.set_max_width_chars(chars)
        line.get_style_context().add_class("gesture-description")
        return line

    def _button(self, text, handler, *args):
        button = Gtk.Button(label=self.tr(text))
        button.connect("clicked", handler, *args)
        return button

    def _compact_button(self, text, handler, *args):
        """A small square button for clear and remove."""
        button = Gtk.Button(label=text)
        button.get_style_context().add_class("compact-button")
        button.set_size_request(36, -1)
        button.connect("clicked", handler, *args)
        return button

    def _scrolled(self, child):
        scroll = Gtk.ScrolledWindow()
        scroll.get_style_context().add_class("settings-scroll")
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.add(child)
        return scroll

    def _info_row(self, info, button):
        """A line of information with its action on the right."""
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.pack_start(info, True, True, 0)
        row.pack_end(button, False, False, 0)
        return row

    def build_ui(self):
        previous = self.get_child()
        if previous is not None:
            previous.destroy()
        self.binding_buttons = {}
        self.sensitivity_scales = {}
        self.scroll_wheel_combos = {}
        self.wheel_rows = {}
        self._name_wheel_slots()
        self.message = Gtk.Label()
        self.message.set_xalign(0)
        self.message.set_line_wrap(True)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        root.get_style_context().add_class("settings-root")
        self.add(root)
        root.pack_start(self._header(), False, False, 0)
        self.notebook = Gtk.Notebook()
        self.notebook.append_page(self._gestures_page(),
                                  Gtk.Label(label=self.tr("Gestos e atalhos")))
        self.notebook.append_page(self._wheel_page(),
                                  Gtk.Label(label=self.tr("Roda de atalhos")))
        self.notebook.append_page(self._screen_page(),
                                  Gtk.Label(label=self.tr("Tela e dispositivo")))
        self.notebook.append_page(self._about_page(),
                                  Gtk.Label(label=self.tr("Sobre")))
        self.notebook.connect("switch-page", self.remember_page)
        root.pack_start(self.notebook, True, True, 0)
        root.pack_start(self.message, False, False, 0)
        root.pack_start(self._action_bar(), False, False, 0)
        self.refresh_status()

    def _header(self):
        """Title, language and the on/off switch, always visible."""
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        title = Gtk.Label()
        title.set_markup("<span size='large' weight='bold'>Poor Man's Tablet</span>")
        title.set_xalign(0)
        row.pack_start(title, True, True, 0)
        self.language_combo = Gtk.ComboBoxText()
        self.language_combo.append("pt_BR", "Português")
        self.language_combo.append("en", "English")
        self.language_combo.set_active_id(self.language)
        self.language_combo.connect("changed", self.change_language)
        row.pack_start(self.language_combo, False, False, 0)
        self.status = Gtk.Label()
        row.pack_start(self.status, False, False, 0)
        self.toggle_button = Gtk.Button(label=self.tr("Ligar mesa"))
        self.toggle_button.connect("clicked", self.toggle_tablet)
        row.pack_end(self.toggle_button, False, False, 0)
        return row

    def _about_page(self):
        """Installed version and the release check."""
        page = self._page()
        version = Gtk.Label(
            label=self.tr("Versão instalada: {version}", version=installed_version()),
            xalign=0)
        page.pack_start(version, False, False, 0)
        self.update_status = Gtk.Label(xalign=0)
        self.update_status.set_line_wrap(True)
        self.update_status.set_text(self.tr("Verifique se há uma release nova no GitHub."))
        page.pack_start(self.update_status, False, False, 0)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.check_button = Gtk.Button(label=self.tr("Verificar atualizações"))
        self.check_button.connect("clicked", self.check_updates)
        row.pack_start(self.check_button, False, False, 0)
        self.install_button = Gtk.Button(label=self.tr("Baixar e instalar atualização"))
        self.install_button.connect("clicked", self.install_update)
        self.install_button.set_no_show_all(True)
        row.pack_start(self.install_button, False, False, 0)
        page.pack_start(row, False, False, 0)
        page.pack_start(Gtk.LinkButton(uri=RELEASES_URL,
                                       label=self.tr("Ver releases no GitHub")),
                        False, False, 0)
        return page

    def _action_bar(self):
        """One place to save, below every page."""
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        save = Gtk.Button(label=self.tr("Salvar e aplicar"))
        save.get_style_context().add_class("primary-button")
        save.connect("clicked", self.save_and_apply)
        bar.pack_end(save, False, False, 0)
        return bar

    def remember_page(self, _notebook, _page, number):
        """Switching language rebuilds the window; keep the same tab open."""
        self.page = number

    def restore_page(self, page=None):
        """A notebook only honours set_current_page once it is on screen."""
        self.notebook.set_current_page(max(0, self.page if page is None else page))

    def _page(self, spacing=8):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)
        page.get_style_context().add_class("settings-page")
        page.set_border_width(10)
        return page

    def _gestures_page(self):
        page = self._page()
        page.pack_start(self._tip("Clique na tecla à direita para alterar."), False, False, 0)
        self.gesture_list = Gtk.ListBox()
        self.gesture_list.set_selection_mode(Gtk.SelectionMode.NONE)
        for art_name, label, description, name, fixed_action in GESTURE_ROWS:
            self.gesture_list.add(
                self._gesture_row(art_name, label, description, name, fixed_action))
        page.pack_start(self._scrolled(self.gesture_list), True, True, 0)
        preset = self._button("Padrão Photoshop", self.use_photoshop_defaults)
        preset.set_tooltip_text(self.tr(
            "Rolagem vertical: roda vertical; horizontal: Ctrl + roda horizontal; zoom: Alt + roda."))
        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        toolbar.pack_start(preset, False, False, 0)
        page.pack_start(toolbar, False, False, 0)
        return page

    def _gesture_row(self, art_name, label, description, name, fixed_action):
        row = Gtk.ListBoxRow()
        row.set_activatable(False)
        row.get_style_context().add_class("gesture-row")
        layout = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.add(layout)
        layout.pack_start(self._gesture_art(art_name), False, False, 0)
        layout.pack_start(self._gesture_text(label, description, name), True, True, 0)
        layout.pack_end(self._gesture_controls(name, fixed_action), False, False, 0)
        return row

    def _gesture_art(self, art_name):
        art_cell = Gtk.Alignment()
        art_cell.set(0.5, 0.5, 0.0, 0.0)
        art_cell.set_size_request(140, 80)
        animation = find_asset(f"gestures/animated/{art_name}.gif")
        if animation:
            preview = GdkPixbuf.PixbufAnimation.new_from_file(str(animation))
            art_cell.add(Gtk.Image.new_from_animation(preview))
        else:
            art = find_asset(f"gestures/{art_name}.svg")
            if art:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(art), 120, 69, True)
                art_cell.add(Gtk.Image.new_from_pixbuf(pixbuf))
        return art_cell

    def _gesture_text(self, label, description, name):
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        text.set_valign(Gtk.Align.CENTER)
        heading = Gtk.Label(xalign=0)
        heading.set_markup(f"<b>{self.tr(label)}</b>")
        detail = Gtk.Label(label=self.tr(description), xalign=0)
        detail.set_line_wrap(True)
        detail.set_max_width_chars(62)
        detail.get_style_context().add_class("gesture-description")
        text.pack_start(heading, False, False, 0)
        text.pack_start(detail, False, False, 0)
        if name in SCROLL_BINDINGS:
            text.pack_start(self._sensitivity_row(name), False, False, 0)
        return text

    def _gesture_controls(self, name, fixed_action):
        controls = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        controls.set_valign(Gtk.Align.CENTER)
        controls.set_size_request(230, -1)
        if not name:
            action_label = Gtk.Label(label=self.tr(fixed_action), xalign=0.5)
            action_label.get_style_context().add_class("gesture-description")
            controls.pack_start(action_label, True, True, 0)
            return controls

        keys = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        controls.pack_start(keys, False, False, 0)
        button = Gtk.Button(label=self.binding_label(name))
        button.get_style_context().add_class("key-button")
        button.connect("clicked", self.begin_capture, name)
        keys.pack_start(button, True, True, 0)
        self.binding_buttons[name] = button
        if name in SCROLL_BINDINGS:
            self._add_wheel_combo(controls, name, button)
        if name in OPTIONAL_BINDINGS:
            clear_button = self._compact_button("×", self.clear_binding, name)
            clear_button.set_tooltip_text(self.tr("Não simular tecla extra"))
            keys.pack_end(clear_button, False, False, 0)
        if name == "drawKey":
            button.set_tooltip_text(self.tr(
                "Segure com um dedo para desenhar; solte para voltar ao ponteiro. Contatos extras são ignorados até todos levantarem."))
            caps = Gtk.Label(label="CapsLock")
            caps.get_style_context().add_class("key-chip")
            caps.set_tooltip_text(self.tr(
                "Com CapsLock ativo, um dedo inicia o desenho e bloqueia contatos extras até levantar."))
            keys.pack_end(caps, False, False, 0)
        return controls

    def _add_wheel_combo(self, controls, name, button):
        button.set_tooltip_text(self.tr(
            "Escolha a tecla que o gesto vai simular automaticamente; não é necessário segurá-la."))
        wheel_name = SCROLL_AXES[name]["wheel"]
        wheel_combo = Gtk.ComboBoxText()
        wheel_combo.append("vertical", self.tr("Enviar roda vertical"))
        wheel_combo.append("horizontal", self.tr("Enviar roda horizontal"))
        wheel_combo.set_active_id(self.config.get(wheel_name,
                                                 PHOTOSHOP_NAVIGATION[wheel_name]))
        wheel_combo.set_tooltip_text(self.tr("Escolha o eixo da roda enviado ao aplicativo."))
        controls.pack_start(wheel_combo, False, False, 0)
        self.scroll_wheel_combos[wheel_name] = wheel_combo

    def _sensitivity_row(self, name):
        sensitivity_name = SCROLL_AXES[name]["sensitivity"]
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        label = Gtk.Label(label=self.tr("Sensibilidade"), xalign=0)
        label.get_style_context().add_class("gesture-description")
        row.pack_start(label, False, False, 0)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.1, 2.0, 0.1)
        scale.set_digits(1)
        scale.set_value_pos(Gtk.PositionType.RIGHT)
        scale.set_size_request(210, -1)
        scale.set_value(normalize_scroll_sensitivity(self.config.get(sensitivity_name, 1)))
        scale.connect("format-value", self.format_sensitivity)
        scale.set_tooltip_text(self.tr("Abaixo de 1×, o mesmo gesto move menos a página."))
        row.pack_start(scale, True, True, 0)
        self.sensitivity_scales[sensitivity_name] = scale
        return row

    def _wheel_page(self):
        page = self._page()
        page.pack_start(self._wheel_guide(), False, False, 0)
        self.wheel_list = Gtk.ListBox()
        self.wheel_list.set_selection_mode(Gtk.SelectionMode.NONE)
        for name, label in zip(self.wheel.names, self.wheel.labels):
            self._append_wheel_row(name, label)
        page.pack_start(self._scrolled(self.wheel_list), True, True, 0)
        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        toolbar.pack_start(self._button("+ Adicionar item", self.add_wheel_slot), False, False, 0)
        page.pack_start(toolbar, False, False, 0)
        return page

    def _wheel_guide(self):
        """Keep the wheel guide in the same simple, single-column flow as its list."""
        guide = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        guide.pack_start(self._tip(
            "Segure um dedo parado no canto do touchpad e encoste outro no centro. Quando a roda abrir, deslize até um setor e levante para enviar o atalho."),
            False, False, 0)
        self.wheel_preview = ShortcutWheelPreview(self._wheel_preview_slots, self.tr)
        self.wheel_preview.set_tooltip_text(self.tr(
            "Prévia ilustrativa; a roda usa os itens configurados abaixo."))
        guide.pack_start(self.wheel_preview, False, False, 0)
        guide.pack_start(self._tip(
            "A lista abaixo define os setores e sua ordem. Configure ao menos um atalho para ativar a roda."),
            False, False, 0)
        return guide

    def _wheel_preview_slots(self):
        self._sync_wheel_rows()
        slots = []
        for index, label in enumerate(self.wheel.labels):
            label = label.strip() or self.tr("Item {number}", number=index + 1)
            slots.append({"label": label,
                          "shortcut": self.wheel.shortcut(self.wheel.names[index])})
        return slots

    def refresh_wheel_preview(self):
        preview = getattr(self, "wheel_preview", None)
        if preview is not None:
            preview.queue_draw()

    def _screen_page(self):
        page = self._page(spacing=10)
        self.device_info = Gtk.Label()
        self.device_info.set_xalign(0)
        self.device_info.set_line_wrap(True)
        self.device_info.set_max_width_chars(85)
        page.pack_start(self._info_row(
            self.device_info,
            self._button("Atualizar", lambda *_: self.refresh_devices())), False, False, 0)
        self.area_info = Gtk.Label()
        self.area_info.set_xalign(0)
        self.area_info.set_line_wrap(True)
        page.pack_start(self._info_row(
            self.area_info,
            self._button("Resetar área para a tela toda", self.reset_area)), False, False, 0)
        page.pack_start(Gtk.Separator(), False, False, 4)
        axes = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        self.invert_x = Gtk.CheckButton(label=self.tr("Inverter eixo horizontal"))
        self.invert_y = Gtk.CheckButton(label=self.tr("Inverter eixo vertical"))
        self.invert_x.set_active(self.config["invertX"])
        self.invert_y.set_active(self.config["invertY"])
        axes.pack_start(self.invert_x, False, False, 0)
        axes.pack_start(self.invert_y, False, False, 0)
        page.pack_start(axes, False, False, 0)
        self.refresh_devices()
        self.update_area_label()
        return page
