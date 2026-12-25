"""Edition 20 pages. Only user-initiated actions apply device settings."""

import json
import time
from pathlib import Path

from gi.repository import Gio
from PyQt6.QtCore import QEvent, QPointF, QSettings, QSize, Qt
from PyQt6.QtGui import (
    QColor,
    QIcon,
    QImageReader,
    QPainter,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QStyle,
    QWidget,
)

import live_aura
import login20
import pages20
import ui20
from creator import ART, Creator
from effects20 import EffectSlider, available
from panel import column, combo, label, read, row

EFFECTS = {0: "Statis", 1: "Bernapas", 9: "Berkedip", 2: "Siklus warna", 3: "Pelangi"}
TILES = [
    (0, "static", "Statis"),
    (1, "breathing", "Bernapas"),
    (9, "strobing", "Berkedip"),
    (2, "colorcycle", "Siklus warna"),
    (3, "rainbow", "Pelangi"),
    (10, "starrynight", "Malam berbintang"),
    (11, "musiceffect", "Musik"),
    (12, "smart", "Cerdas"),
    (13, "screenextension", "Warna adaptif"),
    (14, "immersion", "Imersi"),
    (15, "dark", "Gelap"),
    (16, "ai_lighting", "Aura AI"),
]


def svg(name):
    reader = QImageReader(str(ART / (name + ".svg")))
    reader.setScaledSize(QSize(144, 144))
    return QPixmap.fromImage(reader.read())


CENTER = Qt.AlignmentFlag.AlignCenter
PAGES = [
    "Home",
    "Devices",
    "Aura Sync",
    "Games Library",
    "Scenario Profile",
    "Settings",
]
ACCENTS = {
    "ROG 20th": "#ebcb66",
    "ROG": "#ff3045",
    "TUF GAMING": "#ffae34",
    "PRIME": "#72ebeb",
    "ProArt": "#dfba86",
    "ROG Light": "#c31d36",
}


def settings():
    return QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope, "ROG-G531GD", "Control")


def heading(name):
    mark = label("◥◥◥")
    mark.setStyleSheet("font-size:13px;color:#f40022;")
    return row(mark, label(name, "heading"), None)


def block(*items):
    w = QWidget()
    w.setLayout(column(*items))
    return w


class EffectButton(QPushButton):
    def __init__(self, key, icon, title, owner):
        super().__init__(title)
        self.key = key
        self.owner = owner
        self.native = key in EFFECTS
        self.software = not self.native and available(key)
        self.setProperty("auraIcon", icon)
        # The Windows grid uses 90 px SVGs with a 3 px inset on its second row.
        self.inset = 3 if key in (13, 14, 15, 16) else 0
        self.caption = {13: "Warna Adaptif", 15: "Gelap (Mati)", 16: "Pencahayaan Aura AI"}.get(key, title)
        self.icons = [QIcon(str(ART / f"{icon}_{state}.svg")) for state in ("n", "s")]
        self.scaled_icons = {}
        self.setAccessibleName(title)
        if self.native or self.software:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            if key == 9:
                self.setToolTip("Berkedip · Pulse dari asusd")
            else:
                self.setToolTip(
                    {
                        11: "Musik · Mengikuti audio keluaran",
                        13: "Warna Adaptif · Pilih layar atau jendela di KDE",
                        14: "Imersi · Mengikuti audio keluaran",
                        15: "Gelap (Mati) · Padamkan keyboard dan light bar",
                    }.get(key, title)
                )
        else:
            self.setEnabled(False)
            self.setProperty("unavailable", True)
            self.setCursor(Qt.CursorShape.ForbiddenCursor)
            self.setAccessibleDescription(ui20.NOT_READY)
            self.setToolTip(f"{self.caption} · {ui20.NOT_READY}")
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setStyleSheet("QPushButton {min-width:0;min-height:0;border:0;padding:0;}")
        self.clicked.connect(self.activate)

    def event(self, event):
        if event.type() in (QEvent.Type.ToolTip, QEvent.Type.ContextMenu) and not (
            self.native or self.software
        ):
            ui20.show_unavailable(self)
            return True
        return super().event(event)

    def show_reference(self, n):
        self.owner.section(1)
        self.owner.effect_view.select_panel(n)

    def activate(self):
        if not self.isVisible() or not self.isEnabled():
            return
        self.owner.run(self.apply_selection)

    def apply_selection(self):
        view = self.owner.effect_view
        # Reselecting a tile keeps its palette, position and audio source.
        if not (
            self.native
            and view.basic.isVisible()
            and self.owner.mode.currentData() in ((9, 10) if self.key == 9 else (self.key,))
        ):
            self.reveal()
        if self.software:
            try:
                view.live.activate()
            except Exception:
                self.owner.restore_effect_view()
                raise
        elif self.native:
            view.basic.apply()

    def reveal(self):
        """Update the editor only, e.g. while populating an offline comparison."""
        if self.software:
            self.owner.effect_view.select_live(self.key)
            return
        if not self.native:
            ui20.show_unavailable(self)
            return
        view = self.owner.effect_view
        view.select_panel(None)
        i = self.owner.mode.findData(self.key)
        if self.key == 9 and i < 0:
            i = self.owner.mode.findData(10)
        if i >= 0:
            self.owner.mode.setCurrentIndex(i)
            view.dirty = self.owner.engine.key is not None or view.current_effect() != view.loaded_effect
            view.update_state()

    def paintEvent(self, event):
        p = QPainter(self)
        view = self.owner.effect_view
        active = (
            self.key == (view.read_only or view.live.key)
            if view.read_only or view.live.key
            else not view.advanced
            and self.native
            and self.owner.mode.currentData() in ((9, 10) if self.key == 9 else (self.key,))
        )
        unavailable = not self.isEnabled() or not (self.native or self.software)
        if unavailable:
            p.setOpacity(0.4)
        selected = (active or self.underMouse()) and not unavailable
        scale = min(self.width() / 149, self.height() / 176)
        ratio = self.devicePixelRatioF()
        side = max(1, round(90 * scale * ratio))
        icon = self.scaled_icons.get(selected)
        if icon is None or icon.width() != side:
            icon = self.icons[selected].pixmap(QSize(side, side), 1.0)
            if selected:
                # The supplied SVG carries the Creator gold. Aura Sync uses red.
                tint = QPainter(icon)
                tint.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
                tint.fillRect(icon.rect(), QColor("#ff1929"))
                tint.end()
            self.scaled_icons[selected] = icon
        icon.setDevicePixelRatio(ratio)
        x = round((self.width() * ratio - side) / 2 - 0.5 * scale * ratio)
        y = round((21 + self.inset) * scale * ratio)
        p.drawPixmap(QPointF(x / ratio, y / ratio), icon)

        # Give long effect names a second line within their existing hit area.
        rows = self.caption.split(" ", 1) if len(self.caption) > 12 else [self.caption]
        cy = (144.5 + self.inset) * self.height() / 176
        for i, row in enumerate(rows):
            y = cy + (i - (len(rows) - 1) / 2) * max(10, 19 * scale)
            ui20.tx(p, 2, y, self.width() - 4, row, max(9, round(16 * scale)), "#b3b3b3", "m")
        p.setOpacity(1)
        if self.hasFocus():
            p.resetTransform()
            p.setPen(QPen(QColor("#777" if unavailable else self.owner.accent), 1, Qt.PenStyle.DotLine))
            p.drawRect(self.rect().adjusted(1, 1, -1, -1))
        p.end()


class AuraPages:
    """Reuses Panel's validated Aura controller and effect serialization."""

    def lighting(self):
        self.engine = live_aura.Engine(self)
        self.preview = None  # Only the standalone classic panel has a preview card.
        self.sync = self.button("Ikuti keyboard", self.toggle_sync)
        self.sync.setCheckable(True)
        self.power_text = label("", "dim")
        self.power_text.setWordWrap(True)
        self.resync = QPushButton()  # Internal state for Panel.sync_state, no visible action.
        self.mode = combo({})
        self.mode.hide()
        self.mode.currentIndexChanged.connect(self.select_effect)
        self.colors = [self.button("", lambda i=i: self.pick(i)) for i in range(2)]
        self.speed = combo({"Low": "Lambat", "Med": "Sedang", "High": "Cepat"})
        self.direction = combo({"Right": "Kanan", "Left": "Kiri", "Up": "Atas", "Down": "Bawah"})
        self.bright = combo({0: "Mati", 1: "Rendah", 2: "Sedang", 3: "Tinggi"})
        self.bright.activated.connect(lambda _: self.run(self.brightness))
        self.tiles_aura = [EffectButton(*spec, self) for spec in TILES]
        self.effect_buttons = [b for b in self.tiles_aura if b.native]
        self.creator = Creator(self)
        self.engine.presented.connect(self.creator.display_live)
        self.engine.changed.connect(self.creator.board.update)
        self.quick_profile = QComboBox()
        self.quick_profile.setModel(self.creator.profile.model())
        self.quick_profile.setMaximumWidth(270)
        self.quick_profile.setMinimumWidth(120)
        self.creator.profile.currentIndexChanged.connect(self.quick_profile.setCurrentIndex)
        self.effect_name = label("", "heading")
        self.effect_name.setMinimumWidth(120)
        self.rate = EffectSlider()
        self.rate.setRange(0, 2)
        self.rate.setPageStep(1)
        self.rate.valueChanged.connect(self.speed.setCurrentIndex)
        self.speed.currentIndexChanged.connect(self.rate.setValue)
        self.effect_view = ui20.Lighting(self)
        sync_devices = ui20.SyncPage(self)
        self.aura_page = QStackedWidget()
        self.aura_page.addWidget(sync_devices)
        self.aura_page.addWidget(self.effect_view)
        self.aura_page.addWidget(self.creator)
        self.aura_page.setCurrentIndex(1)
        self.engine.changed.connect(self.effect_view.update_state)
        self.engine.failed.connect(lambda text: self.run(lambda: text))
        return self.aura_page

    def load_aura(self):
        try:
            super().load_aura()
        finally:
            self.creator.available = self.aura_page.isEnabled()
            self.creator.refresh()
            for i in (0, 1):
                self.aura_page.widget(i).setEnabled(self.creator.available)
        self.effect_view.loaded_effect = self.effect_view.current_effect()
        self.effect_view.dirty = False
        self.effect_view.update_state()
        return "Kecerahan langsung berubah."

    def brightness(self):
        level = self.bright.currentData()
        live = self.engine.key
        if live is not None and not level:
            self.engine.stop()
        message = super().brightness()
        if not level:
            login20.forget(self)
        elif self.engine.output is not None:
            self.engine.output.level = int(level)
            if live == "creator":
                record = login20.snapshot(self.prefs)
                if record:
                    login20.remember(self, record["name"], record["project"])
        return message

    def toggle_sync(self):
        return super().toggle_sync()

    def pick(self, i):
        old = self.palette_rgb[i].name()
        super().pick(i)
        if old != self.palette_rgb[i].name():
            self.effect_view.basic.edit()

    def apply_effect(self):
        # Firmware writes are synchronous on the GUI thread. Keep the current
        # controller and audio source until asusd has confirmed the new mode.
        try:
            result = super().apply_effect()
        except Exception:
            if self.effect_view.isVisible():
                self.restore_effect_view()
            raise
        self.engine.stop(restore=False)
        login20.forget(self)
        self.effect_view.loaded_effect = self.effect_view.current_effect()
        self.effect_view.dirty = False
        self.effect_view.update_state()
        return result

    def restore_effect_view(self):
        view = self.effect_view
        if self.engine.key == "creator":
            name = getattr(self.engine.pattern, "profile_name", "")
            self.quick_profile.setCurrentIndex(self.quick_profile.findText(name))
            view.choose_profile()
        elif self.engine.key in view.live.options:
            view.select_live(self.engine.key)
        elif self.engine.key == "aura_basic":
            view.resume_basic()
        elif view.loaded_effect:
            view.select_panel(None)
            self.mode.setCurrentIndex(self.mode.findData(view.loaded_effect[0]))
            self.select_effect()

    def paint_colors(self):
        super().paint_colors()
        self.effect_view.update_state()

    def select_effect(self, *args):
        super().select_effect(*args)
        key = self.mode.currentData()
        if key is None:
            return
        self.effect_name.setText(EFFECTS.get(key, "Denyut"))
        self.effect_view.update_state()
        self.rate.setValue(self.speed.currentIndex())
        self.rate.setEnabled(key != 0)
        for b in self.effect_buttons:
            b.setEnabled(self.mode.findData(b.key) >= 0 or (b.key == 9 and self.mode.findData(10) >= 0))
            b.update()


def installed():
    """Resolve only visible launchers registered in the current desktop menu."""
    return {
        a.get_id(): a
        for a in Gio.AppInfo.get_all()
        if a.should_show()
        and a.get_id()
        and hasattr(a, "get_categories")
        and a.get_id() != "rog-g531gd.desktop"
    }


def is_game(app):
    return "Game" in (app.get_categories() or "").split(";")


def app_icon(app):
    icon = app.get_icon()
    if icon is not None:
        if isinstance(icon, Gio.FileIcon):
            return QIcon(icon.get_file().get_path())
        if isinstance(icon, Gio.ThemedIcon):
            for name in icon.get_names():
                if Path(name).name == name and name.startswith("steam"):
                    for base in (Path.home() / ".local/share/icons", Path("/usr/share/icons")):
                        path = base / "hicolor/256x256/apps" / (name + ".png")
                        if path.is_file():
                            return QIcon(str(path))
                result = QIcon.fromTheme(name)
                if not result.isNull():
                    return result
    return QApplication.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)


def game_icon(app):
    icon = app.get_icon()
    if isinstance(icon, Gio.ThemedIcon):
        for name in icon.get_names():
            code = name.removeprefix("steam_icon_")
            if code.isdecimal():
                art = Path.home() / ".local/share/Steam/appcache/librarycache" / code / "header.jpg"
                if art.is_file():
                    return QIcon(str(art))
    art = QPixmap(330, 158)
    art.fill(Qt.GlobalColor.transparent)
    p = QPainter(art)
    app_icon(app).paint(p, 118, 30, 94, 94)
    p.end()
    return QIcon(art)


class Library:
    def __init__(self, window):
        self.host = window
        self.prefs = window.prefs
        self.apps = {}
        self.recipes = self.load_map("profiles")
        self.history = self.load_map("history")
        self.category = combo({"games": "Game", "linked": "Aplikasi tertaut", "all": "Semua aplikasi"})
        self.order = combo({"last": "Baru dimainkan", "name": "Nama"})
        self.query = QLineEdit()
        self.query.setPlaceholderText("Cari")
        self.query.setClearButtonEnabled(True)
        self.grid = QListWidget()
        self.icon_cache = {}
        self.grid.setViewMode(QListWidget.ViewMode.IconMode)
        self.grid.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.grid.setMovement(QListWidget.Movement.Static)
        self.grid.setIconSize(QSize(306, 146))
        self.grid.setGridSize(QSize(332, 195))
        self.grid.setWordWrap(False)
        self.grid.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.grid.setObjectName("games")
        self.grid.currentItemChanged.connect(self.explain)
        self.grid.itemDoubleClicked.connect(lambda *_: window.run(self.play))
        self.play_button = window.button("Mainkan", self.play, True)
        self.link_button = window.button("Profil Skenario", self.edit_selected)
        self.hint = label("", "dim")
        self.hint.setWordWrap(True)
        self.hint.setMinimumWidth(100)
        self.hint.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.category.currentIndexChanged.connect(self.populate)
        self.order.currentIndexChanged.connect(self.populate)
        self.query.textChanged.connect(self.populate)
        self.app_list = QComboBox()
        self.app_list.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.app_list.setMinimumContentsLength(14)
        self.app_list.setMinimumWidth(210)
        self.app_list.setMaxVisibleItems(15)
        self.app_list.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.app_list.setMaximumWidth(335)
        self.app_list.currentIndexChanged.connect(self.show_profile)
        self.title = QLineEdit()
        self.title.setMaxLength(50)
        self.title.setPlaceholderText("Profile name")

        self.dc = combo({None: "Tetap", 0: "Performa", 1: "Turbo", 2: "Senyap"})
        self.dc.model().item(self.dc.findData(1)).setEnabled(False)
        self.ac = combo({None: "Tetap", 0: "Performa", 1: "Turbo", 2: "Senyap"})
        self.fx = combo({None: "Tetap", **EFFECTS})
        self.note = label(
            "Profil aktif saat menekan Play di Games Library. Pengaturan tetap aktif setelah aplikasi ditutup.",
            "dim",
        )
        self.note.setWordWrap(True)
        self.note.setMinimumWidth(150)
        self.remove_button = window.button("Hapus tautan", self.unlink)
        self.view = pages20.Games(window, self)
        self.editor = pages20.Scenario(window, self)

    def load_map(self, key):
        try:
            data = json.loads(self.prefs.value(key, "{}"))
            return data if isinstance(data, dict) else {}
        except (TypeError, ValueError):
            return {}

    def store(self, key, data):
        self.prefs.setValue(key, json.dumps(data))
        self.prefs.sync()
        if self.prefs.status() != QSettings.Status.NoError:
            raise RuntimeError("Tidak dapat menyimpan pengaturan lokal.")

    def refresh(self):
        self.apps = installed()
        self.icon_cache.clear()
        self.populate()

    def populate(self, *args):
        current = self.selected()
        cat = self.category.currentData()
        q = self.query.text().casefold().strip()
        ids = [
            k
            for k, a in self.apps.items()
            if q in a.get_display_name().casefold()
            and (cat == "all" or k in self.recipes or (cat == "games" and is_game(a)))
        ]
        ids.sort(key=lambda k: self.apps[k].get_display_name().casefold())
        if self.order.currentData() == "last":
            ids.sort(key=lambda k: self.history.get(k, 0), reverse=True)
        self.grid.clear()
        selected = 0
        for i, k in enumerate(ids):
            app = self.apps[k]
            if k == current:
                selected = i
            if k not in self.icon_cache:
                self.icon_cache[k] = game_icon(app)
            item = QListWidgetItem(self.icon_cache[k], app.get_display_name())
            item.setData(Qt.ItemDataRole.UserRole, k)
            item.setToolTip(app.get_display_name())
            self.grid.addItem(item)
        if ids:
            self.grid.setCurrentRow(selected)
        self.explain()

    def selected(self):
        item = self.grid.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def explain(self, *args):
        k = self.selected()
        self.play_button.setEnabled(bool(k))
        self.link_button.setEnabled(bool(k))
        if not k:
            self.hint.setText("Tidak ada hasil. Coba Semua aplikasi atau ubah pencarian.")
            return
        name = self.apps[k].get_display_name()
        recipe = self.recipes.get(k)
        self.hint.setText(name + "   /   " + (recipe["name"] if recipe else "Tanpa profil"))

    def edit_selected(self):
        selected = self.selected()
        self.host.go("Scenario Profile")
        self.app_list.setCurrentIndex(self.app_list.findData(selected))

    def prepare(self):
        if not self.apps:
            self.apps = installed()
        prev = self.app_list.currentData()
        self.app_list.blockSignals(True)
        self.app_list.clear()
        for k in sorted(
            self.apps,
            key=lambda k: (
                k not in self.recipes,
                not is_game(self.apps[k]),
                self.apps[k].get_display_name().casefold(),
            ),
        ):
            self.app_list.addItem(self.apps[k].get_display_name(), k)
        self.app_list.setCurrentIndex(self.app_list.findData(prev) if prev else -1)
        self.app_list.blockSignals(False)
        self.show_profile()

    def show_profile(self, *args):
        key = self.app_list.currentData()
        r = self.recipes.get(key, {})
        self.title.setText(r.get("name", "Profile 1"))
        self.app_list.setToolTip(self.apps[key].get_display_name() if key else "Pilih aplikasi")
        self.editor.selection()
        self.remove_button.setEnabled(bool(r))
        for widget, name in [(self.dc, "dc"), (self.ac, "ac"), (self.fx, "fx")]:
            widget.setCurrentIndex(max(0, widget.findData(r.get(name))))

    def save(self):
        key = self.app_list.currentData()
        if not key or not self.title.text().strip():
            raise RuntimeError("Pilih aplikasi dan isi nama profil.")
        self.recipes[key] = {
            "name": self.title.text().strip(),
            "dc": self.dc.currentData(),
            "ac": self.ac.currentData(),
            "fx": self.fx.currentData(),
        }
        self.store("profiles", self.recipes)
        self.remove_button.setEnabled(True)
        self.editor.selection()
        return "Profil tersimpan untuk " + self.apps[key].get_display_name() + "."

    def unlink(self):
        key = self.app_list.currentData()
        if (
            key in self.recipes
            and QMessageBox.question(self.host, "Unlink", "Hapus profil lokal untuk aplikasi ini?")
            == QMessageBox.StandardButton.Yes
        ):
            del self.recipes[key]
            self.store("profiles", self.recipes)
            self.show_profile()
            return "Profil lokal dihapus."

    def save_apply(self):
        self.save()
        self.apply(self.app_list.currentData())
        return "Profil tersimpan dan diterapkan."

    def apply(self, key):
        r = self.recipes.get(key, {})
        kind = "ac" if read("/sys/class/power_supply/AC0/online") == "1" else "dc"
        host = self.host
        profile = r.get(kind)
        effect = r.get("fx") if self.host.effect_view.games else None
        if effect is not None:
            host.load_aura()
            i = host.mode.findData(effect)
            if i < 0 and effect == 9:
                i = host.mode.findData(10)
            if i < 0 or not host.bright.currentData():
                raise RuntimeError("Periksa dukungan efek dan kecerahan di Aura Sync.")
            host.mode.setCurrentIndex(i)
        if profile is not None:
            host.choose(profile)
        if effect is not None:
            host.apply_effect()

    def play(self):
        key = self.selected()
        if key not in self.apps:
            return
        app = self.apps[key]
        self.apply(key)
        try:
            launched = app.launch([], None)
        except Exception as exc:
            raise RuntimeError("Aplikasi gagal dibuka. Profil yang diterapkan masih aktif.") from exc
        if not launched:
            raise RuntimeError("Aplikasi gagal dibuka. Profil yang diterapkan masih aktif.")
        self.history[key] = int(time.time())
        self.store("history", self.history)
        self.populate()
        return "Membuka " + app.get_display_name() + "."
