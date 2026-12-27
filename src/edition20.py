"""Native Qt Edition 20 presentation of the G531GD controls."""

import sys
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, QUrl
from PyQt6.QtGui import (
    QColor,
    QDesktopServices,
    QIcon,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QShortcut,
)
from PyQt6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QDialog,
    QPushButton,
    QScrollArea,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

import home20
import layout20
import lighting20
import login20
import operating
import pages20
import scroll20
import telemetry
import ui20
from features import ACCENTS, PAGES, AuraPages, Library, settings
from panel import Panel, application, combo

ASSETS = Path(__file__).resolve().parent / "assets"
GOLD = "#ebcb66"
WHITE = "#f4f4f4"
GRAY = "#b4b4b4"
STYLE = """
QWidget {color:#f2f2f2; font:15px @FONT_STACK@;}
QWidget#window {background:#101010;}
QScrollBar:vertical {border:none;background:#171717; width:9px; margin:0;}
QScrollBar::handle:vertical {min-height:22px;background:#dadada;border:2px solid #171717;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:none;}
QFrame#card {background:rgba(36,36,36,165); border:0; border-bottom:1px solid #666; border-radius:3px;}
QLabel#title {font-size:25px; font-weight:600;}
QLabel#heading {font-size:17px; font-weight:600;}
QLabel#dim {font-size:14px; color:#bbb;}
QPushButton,QSpinBox,QComboBox {border:1px solid #898989; border-radius:3px; background:#121212; min-height:22px; padding:6px 13px;}
QComboBox QAbstractItemView {background:#191919; selection-background-color:#59471f;}
QPushButton:hover,QComboBox:hover,QSpinBox:focus {border-color:#f6d881; background:#312b1f;}
QPushButton:checked,QPushButton#primary {border:1px solid #977f45; border-bottom:2px solid #e4c36a;
background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #171612,stop:1 #40341f);}
QPushButton#primary:hover {background:#5b4927;}
QPushButton:disabled,QComboBox:disabled {color:#777; border-color:#484848;}
QPushButton#hit {background:transparent;border:none;padding:0;min-height:0;}
QPushButton#hit:hover {background:rgba(255,223,144,20);}
QPushButton#hit:focus {border:1px dotted #a48c52;}
QPushButton#quit {background:transparent;border:none;padding:0;min-height:0;}
QPushButton#quit:hover {background:rgba(255,32,40,140);}
QLineEdit {background:#101010; border:1px solid #666; padding:7px; border-radius:2px;}
QLineEdit:focus {border-color:#e4c36a;}
QListWidget#games {background:transparent; border:none; outline:0;}
QListWidget#games::item {background:#171717; border:1px solid #333; margin:4px;}
QListWidget#games::item:selected {border:2px solid #e4c36a; color:#fff; background:#30291b;}
QSlider::groove:horizontal {height:4px; background:#555;}
QSlider::sub-page:horizontal {background:#e4c36a;}
QSlider::handle:horizontal {background:#f8f8f8; width:10px; margin:-6px 0;}
QToolTip {background:#212121;color:#f5f5f5;border:1px solid #947f4c;padding:6px;}
""".replace("@FONT_STACK@", ui20.CSS_FONTS)


ID = {
    "Home": "Beranda",
    "Macro": "Makro",
    "Content Platform": "Platform Konten",
    "Offers": "Promosi",
    "Account": "Pusat Pengguna",
    "Wallpaper": "Wallpaper Aura",
    "Devices": "Perangkat",
    "Settings": "Pengaturan",
    "Aura Sync": "Pencahayaan & Aura Sync",
    "Resource Monitor": "Monitor Sumber Daya",
    "Systems Monitor": "Penggunaan Sistem",
    "Audio Settings": "Pengaturan Audio",
    "Scenario Profile": "Profil Skenario",
    "Display Settings": "Pengaturan Tampilan",
    "Games Library": "Perpustakaan Game",
    "Content": "Konten",
    "Assistants": "Asisten",
    "Feature Set": "Pustaka Fitur",
    "System Info": "Info Sistem",
    "Devices (3)": "Pintasan perangkat",
    "View all": "Lihat semua",
    "Power & Display": "Daya dan Layar",
    "General Settings": "Pengaturan Umum",
    "User Guide": "Panduan Pengguna",
    "About": "Tentang",
    "Classic": "Klasik",
    "Dark theme": "Tema gelap",
    "Light theme": "Tema terang",
    "Customize theme": "Sesuaikan tema",
    "Organize Side Navi items": "Navigasi",
    "Choose your ROG Control landing page.": "Pilih halaman awal ROG Control.",
    "Frequency": "Frekuensi",
    "Temperature": "Temperatur",
    "Max Frequency": "Frekuensi maks.",
    "Memory Frequency": "Frekuensi memori",
    "CPU Usage": "Penggunaan",
    "GPU Usage": "Penggunaan",
    "Fan": "Kipas",
    "GPU Fan": "Kipas GPU",
    "CPU Fan": "Kipas CPU",
    "Fan Control": "Kontrol kipas",
    "Scale": "Skala",
    "Storage": "Penyimpanan",
    "Memory": "Memori",
    "Battery": "Baterai",
    "Power Source": "Sumber daya",
    "Profile": "Profil",
    "Charge Limit": "Batas pengisian",
    "Operating Mode": "Mode Pengoperasian",
    "Balanced": "Seimbang",
    "Silence": "Senyap",
    "Performance": "Performa",
    "Sync devices": "Sinkronkan Perangkat",
    "Aura Effects": "Efek Aura",
    "Minimize": "Minimalkan",
    "Maximize": "Maksimalkan",
    "Close": "Tutup",
}


def text(p, x, y, w, h, s, size=15, color=GRAY, align="left", bold=False):
    if color == GRAY and getattr(p.device(), "light", False):
        color = "#454545"
    alignment = {"left": "l", "mid": "m", "right": "r"}[align]
    ui20.tx(p, x, y + h / 2, w, ID.get(str(s), str(s)), size, color, alignment, bold)


def line(p, x, y, x2, y2, color="#666666", width=1):
    p.setPen(QPen(QColor(color), width))
    p.drawLine(QPointF(x, y), QPointF(x2, y2))


def gradient(x, y, dx, dy, start, end):
    g = QLinearGradient(x, y, x + dx, y + dy)
    g.setColorAt(0, QColor(start))
    g.setColorAt(1, QColor(end))
    return g


def highlight(p, x, y, w, h, accent=GOLD, light=False):
    start = QColor(accent)
    start.setAlpha(0)
    end = QColor(accent)
    end.setAlpha(38)
    p.fillRect(QRectF(x, y, w, h), gradient(x, y, 0, h, start, end))
    p.fillRect(QRectF(x, y + h - 2, w, 2), QColor(accent))


class ResizeEdge(QWidget):
    """Delegate interactive resizing to the desktop compositor (including Wayland)."""

    def __init__(self, owner, horizontal, vertical):
        super().__init__(owner)
        self.h, self.v = horizontal, vertical
        self.edges = Qt.Edge(0)
        if horizontal:
            self.edges |= Qt.Edge.LeftEdge if horizontal < 0 else Qt.Edge.RightEdge
        if vertical:
            self.edges |= Qt.Edge.TopEdge if vertical < 0 else Qt.Edge.BottomEdge
        if horizontal and vertical:
            cursor = (
                Qt.CursorShape.SizeFDiagCursor if horizontal == vertical else Qt.CursorShape.SizeBDiagCursor
            )
        else:
            cursor = Qt.CursorShape.SizeHorCursor if horizontal else Qt.CursorShape.SizeVerCursor
        self.setCursor(cursor)

    def place(self):
        w = self.parent()
        self.setVisible(not w.isMaximized() and not w.isFullScreen())
        corner = 10
        size = corner if self.h and self.v else 4
        self.setGeometry(
            0 if self.h < 0 else w.width() - size if self.h else corner,
            0 if self.v < 0 else w.height() - size if self.v else corner,
            size if self.h else w.width() - corner * 2,
            size if self.v else w.height() - corner * 2,
        )
        self.raise_()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.window().windowHandle():
            self.window().windowHandle().startSystemResize(self.edges)


def create_edges(owner):
    return [ResizeEdge(owner, x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y]


class Edition(AuraPages, Panel):
    def __init__(self):
        self.rogfont = ui20.register_font()
        self.prefs = settings()
        self.laptop = telemetry.laptop_identity(prefs=self.prefs)
        self.accent = ACCENTS["ROG 20th"]
        super().__init__()
        if self.landing.currentText() != "Home":
            self.go(self.landing.currentText())

    def apply_theme(self, name, save=True):
        if name not in ACCENTS:
            name = "ROG 20th"
        self.theme = name
        self.accent = ACCENTS[name]
        if save:
            self.prefs.setValue("theme", name)
        self.light = name == "ROG Light"
        self.ink = "#171717" if self.light else WHITE
        self.muted = "#454545" if self.light else GRAY
        style = STYLE.replace("#e4c36a", self.accent).replace("#f6d881", self.accent)
        if name != "ROG 20th":
            tone = QColor(self.accent).darker(420).name()
            for code in ("#312b1f", "#40341f", "#5b4927", "#59471f", "#30291b"):
                style = style.replace(code, tone)
            style = style.replace("#977f45", self.accent)
        if self.light:
            style += """
QWidget {color:#1a1a1a;}
QLabel#dim {color:#333;}
QFrame#card {background:rgba(250,250,250,205);}
QPushButton,QComboBox,QSpinBox,QLineEdit,QListWidget#games::item {background:#fafafa;color:#151515;}
QPushButton:checked,QPushButton:hover,QPushButton#primary,QComboBox:hover,QComboBox QAbstractItemView {background:#5f2030; color:white;}
QPushButton:disabled,QComboBox:disabled {color:#666;background:#eee;}
QListWidget#games::item:selected {color:#171717;background:#fae5e8;}
QPushButton#hit,QPushButton#quit {background:transparent;}
QPushButton#hit:hover {background:rgba(120,30,30,18);}
"""
        self.setStyleSheet(style)
        self.status.setStyleSheet("color:" + self.muted)
        for i, key in enumerate(("CPU", "GPU", "RAM")):
            c = self.accent if self.light or i == 0 else ["", "#f9ecd3", "#c59553"][i]
            self.tiles[key][3].color = QColor(c)
            self.tiles[key][0].setStyleSheet(
                f"color:{c};font:{24 if getattr(self, 'compact', False) else 32}px {ui20.CSS_FONTS};"
            )
        self.update()

    def section(self, index):
        if self.page == "Aura Sync":
            self.aura_page.setEnabled(index == 2 or self.creator.available)
            self.aura_page.setCurrentIndex(index)
            self.setWindowTitle(
                ("Aura Creator" if index == 2 else "Armoury Crate") + f"  •  G531GD Linux {ui20.VERSION}"
            )
            if index == 1:
                self.effect_view.update_state()
            if not self.creator.available:
                message = (
                    "Pengontrol Aura tidak tersedia. Aura Creator tetap dapat digunakan untuk pratinjau."
                )
            elif index == 0:
                message = "Atur zona lampu di Perangkat → G531GD → Pencahayaan → Pengaturan Umum."
            elif index == 1:
                message = "Kecerahan langsung berubah."
            else:
                message = (
                    "Putar untuk melihat pratinjau. Gunakan Simpan dan terapkan untuk memperbarui lampu."
                )
            self.status.setText(message)
        elif self.page == "Scenario Profile":
            self.pages.setCurrentIndex(self.embedded["Scenario Profile"] if index == 0 else 2)
            if index == 0:
                self.library.prepare()
            else:
                super().run(self.load_platform)
        self.arrange()
        self.update()

    def power_page_open(self):
        self.go("Scenario Profile")
        self.section(1)

    def set_landing(self):
        self.prefs.setValue("landing", self.landing.currentText())
        self.run(lambda: "Halaman awal disimpan.")

    def setup_window(self, tabs):
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.setWindowTitle(f"Armoury Crate  •  G531GD Linux {ui20.VERSION}")
        self.setStyleSheet(STYLE)
        self.setMinimumSize(850, 480)
        self.was_maximized = False
        self.auto_selected = None
        self.supported = set()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFocus()
        self.setMouseTracking(True)
        self.images = {
            n: QPixmap(str(ASSETS / (n + ".png")))
            for n in ("g531", "nb", "01-general-settings", "06-laptop-homepage")
        }
        self.lu = ui20.art("lu")
        self.rd = ui20.art("rd")
        self.home_art = ui20.art("home")
        self.sync_art = ui20.art("sync")
        self.device_art = ui20.art("device")
        self.studio_art = ui20.art("studio")
        self.art = self.images["06-laptop-homepage"]
        self.gear = self.images["01-general-settings"]
        self.page = "Home"
        self.home_cache = None
        self.motion = home20.Motion(self)
        self.folded = True

        self.mode_icons = [
            [QIcon(str(ui20.ART / f"{name}_{suffix}.svg")) for suffix in ("n", "p")]
            for name in ("windows", "silence", "performance", "turbo", "manual")
        ]
        # The two classic pages contain native layouts with a real minimum size.
        # Give them scrollbars instead of clipping controls in compact windows.
        for index in (0, 2):
            page = self.pages.widget(index)
            self.pages.removeWidget(page)
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setStyleSheet("QScrollArea{border:0;background:transparent}")
            area.viewport().setAutoFillBackground(False)
            area.setWidget(page)
            page.setAutoFillBackground(False)
            self.pages.insertWidget(index, area)
        self.pages.setCurrentIndex(0)
        self.pages.setParent(self)
        self.pages.hide()
        self.status.setParent(self)
        self.status.hide()
        self.status.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.notice = QTimer(self, singleShot=True)
        self.notice.timeout.connect(
            lambda: self.status.setVisible(
                self.page in self.embedded and self.page != "Aura Sync" and self.page not in self.special
            )
        )
        self.engine.changed.connect(self.track_replacement)
        QApplication.instance().aboutToQuit.connect(self.engine.stop)
        self.session = operating.ManualSession(self)
        self.session.changed.connect(self.manual_changed)
        self.grips = create_edges(self)
        self.embedded = {"Resource Monitor": 0, "Aura Sync": 1}
        self.library = Library(self)
        self.embedded["Games Library"] = self.pages.addWidget(self.library.view)
        self.embedded["Scenario Profile"] = self.pages.addWidget(self.library.editor)
        self.landing = combo({p: p for p in PAGES})
        self.landing.setParent(self)
        self.landing.setCurrentIndex(max(0, self.landing.findText(self.prefs.value("landing", "Home"))))
        self.landing.activated.connect(self.set_landing)
        self.landing.hide()
        self.system_view = pages20.Device(self)
        self.appearance = pages20.Appearance(self)
        self.appearance.setup(ID)
        self.zone_view = pages20.Zones(self)
        self.manual = pages20.Manual(self)
        self.special = {
            "System": self.system_view,
            "Settings": self.appearance,
            "Zone": self.zone_view,
            "Manual": self.manual,
            "Content Platform": pages20.Catalog(self),
            "Account": pages20.Catalog(self, True),
            "Scenario Profile": self.library.editor,
            "Games Library": self.library.view,
        }
        for title, widget in self.special.items():
            if title not in self.embedded:
                self.embedded[title] = self.pages.addWidget(widget)
        self.system_timer = QTimer(self)
        self.system_timer.setInterval(1000)
        self.system_timer.timeout.connect(self.system_view.sample)

        self.apply_theme(self.prefs.value("theme", "ROG 20th"), False)
        # The classic dashboard's shortcut should use the Edition navigation.
        self.nav.button(2).clicked.connect(self.power_page_open)
        for b in tabs:
            b.setParent(self)
            b.hide()
        self.side = [
            (127, "Home"),
            (180, "Devices"),
            (277, "Aura Sync"),
            (330, "Wallpaper"),
            (428, "Scenario Profile"),
            (481, "Macro"),
            (534, "Games Library"),
            (587, "Display Settings"),
            (684, "Content Platform"),
            (737, "Offers"),
            (842, "Feature Set"),
            (895, "Account"),
            (948, "Settings"),
        ]
        self.hits = []
        self.modes = {}
        self.make_targets()
        self.shortcut = QShortcut(QKeySequence("Esc"), self)
        self.shortcut.activated.connect(self.escape)
        self.back_key = QShortcut(QKeySequence("Alt+Left"), self)
        self.back_key.activated.connect(self.leave_creator)
        self.full_key = QShortcut(QKeySequence("F11"), self)
        self.full_key.activated.connect(self.fullscreen)
        for key, name in operating.NAMES.items():
            self.profiles[key].setText(name)
            self.profiles[key].setToolTip(operating.TIPS[key])
            for source, menu in self.auto.items():
                i = menu.findData(key)
                menu.setItemText(i, name)
                if key == 1 and source == "Battery":
                    menu.model().item(i).setEnabled(False)
        area = QApplication.primaryScreen().availableGeometry()
        # A 20 px artificial inset used to resample every single reference
        # element on the G531GD's 1920 px screen, even at 100% display scale.
        scale = min(1, area.width() / 1920, area.height() / 1020)
        self.resize(round(1920 * scale), round(1020 * scale))
        self.move(area.center() - self.rect().center())
        self.arrange()

    def add(self, rect, name, fn, page="*", region="content"):
        label = ID.get(name, name)
        if fn is None:
            b = ui20.UnavailableButton(label, self)
        else:
            b = QPushButton(self)
            b.setObjectName("quit" if name == "Close" else "hit")
            b.setToolTip(label)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _: self.run(fn))
        b.setAccessibleName(name)
        self.hits.append((b, rect, page, region))
        return b

    def make_targets(self):
        self.add((0, 40, 60, 58), "Menu", self.collapse, region="sidebar")
        for i, (title, fn) in enumerate(
            [("Minimize", self.showMinimized), ("Maximize", self.maximize), ("Close", self.close_title)]
        ):
            self.add((1746 + i * 58, 0, 58, 40), title, fn, region="top")
        for y, title in self.side:
            action = None if title in ui20.INACTIVE_MENU else lambda t=title: self.go(t)
            self.add((0, y - 26, 310, 53), title, action, region="sidebar")
        self.add((1598, 42, 66, 76), "System Info", None, region="header")
        self.add((1664, 42, 71, 76), "Audio Settings", None, region="header")
        self.add((1820, 42, 71, 76), "Perangkat seluler", None, region="header")

        def home(key, title, fn):
            return self.add(key, title, fn, "Home", "content")

        home("device", self.laptop.label, lambda: self.go("Devices"))
        home("view", "View all", lambda: self.go("Devices"))
        home("add", "Tambah perangkat", None)
        home(
            "official", "ASUS official", lambda: QDesktopServices.openUrl(QUrl("https://rog.asus.com/id/"))
        )
        self.edit_manual = home("edit", "Edit Mode Manual", lambda: self.go("Manual"))
        self.edit_manual.setEnabled(self.session.available)
        for i, (key, title) in enumerate(
            [(-1, "Balanced"), (2, "Silence"), (0, "Performance"), (1, "Turbo"), (3, "Manual")]
        ):
            btn = home(i, title, lambda k=key: self.choose(k))
            self.modes[key] = btn
            btn.setToolTip(
                {
                    -1: "Ikuti profil otomatis asusd untuk sumber daya saat ini",
                    3: "Edit Mode Manual",
                    **operating.TIPS,
                }[key]
            )
        self.modes[3].setEnabled(self.session.available)
        self.add((103, 181, 262, 306), "G531GD", self.system_page, "Devices", "native")
        for i, t in enumerate(["Sync devices", "Aura Effects", "Pencahayaan Aura AI"]):
            self.add(
                (100 + i * 245, 151, 245, 59),
                t,
                (lambda n=i: self.section(n)) if i < 2 else None,
                "Aura Sync",
                "native",
            )

    def system_page(self, index=0):
        self.go("System")
        self.system_view.switch(index)

    def open_creator(self):
        if self.in_studio():
            return
        self.go("Aura Sync")
        self.section(2)

    def leave_creator(self):
        if not self.in_studio():
            return
        if self.engine.key == "creator" or self.creator.edited():
            self.quick_profile.setCurrentIndex(self.creator.profile.currentIndex())
            self.effect_view.choose_profile()
        self.notice.stop()
        self.section(1)
        self.setFocus()

    def close_title(self):
        if self.in_studio():
            self.leave_creator()
        else:
            self.close()

    def in_studio(self):
        return self.page == "Aura Sync" and self.aura_page.currentIndex() == 2

    def guide(self):
        # Only the local Creator instructions belong in the editor's help dialog.
        guide = ASSETS.parent / "GUIDE.md"
        if not guide.is_file():
            guide = ASSETS.parent.parent / "docs" / "GUIDE.md"
        text = guide.read_text(encoding="utf-8")
        chapter = text.partition("### Aura Creator")[2].split("\n### ", 1)[0].strip()
        if not chapter:
            raise RuntimeError("Panduan Aura Creator tidak ditemukan.")
        dialog = QDialog(self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.setWindowTitle("Panduan Aura Creator")
        dialog.setStyleSheet("QDialog{background:#181818}")
        dialog.resize(min(760, self.width() - 48), min(580, self.height() - 48))
        layout = QVBoxLayout(dialog)
        body = QTextBrowser(dialog)
        body.setStyleSheet(
            "QTextBrowser{background:#181818;color:#eee;border:none;padding:8px;font:14px "
            + ui20.CSS_FONTS
            + "}"
        )
        body.setAccessibleName("Panduan Aura Creator")
        body.setOpenLinks(False)
        body.setMarkdown("## Aura Creator\n\n" + chapter)
        layout.addWidget(body)
        close = QPushButton("Tutup", dialog)
        close.clicked.connect(dialog.accept)
        layout.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)
        dialog.open()

    def hide_unavailable(self):
        hint = getattr(self, "unavailable_hint", None)
        if hint is not None:
            hint.hide()
            hint.timer.stop()

    def load_platform(self):
        message = super().load_platform()
        self.supported = {k for k, b in self.profiles.items() if b.isEnabled()}
        battery = self.auto["Battery"]
        battery.model().item(battery.findData(1)).setEnabled(False)
        return message

    def set_profile(self, key):
        return self.choose(key)

    def choose(self, key):
        if key == 3:
            return self.go("Manual")
        system = key == -1
        if system:
            key = operating.automatic()
        if key not in self.supported:
            raise RuntimeError("Profil tidak didukung.")
        if key == 1 and not operating.on_ac():
            raise RuntimeError("Sambungkan adaptor untuk menggunakan Turbo.")
        self.session.stop()
        self.auto_selected = None
        try:
            message = operating.select(key)
            if system:
                self.auto_selected = (key, operating.on_ac())
            return message
        finally:
            self.tick()
            self.update()

    def manual_changed(self, message):
        self.auto_selected = None
        self.manual.sample()
        if message:
            self.run(lambda: message)
        self.update()

    def active_mode(self):
        if self.session.active:
            return 3
        if self.auto_selected is not None:
            return -1
        return next((key for key, btn in self.profiles.items() if btn.isChecked()), None)

    def run(self, fn):
        self.hide_unavailable()
        self.status.clear()
        if self.page == "Aura Sync":
            self.status.hide()
        super().run(fn)
        if (
            (self.page == "Aura Sync" or self.page in self.special)
            and self.status.text()
            and not self.status.text().startswith(("Putar untuk", "Kecerahan langsung", "Atur zona lampu"))
        ):
            self.status.setStyleSheet("background:#252525;color:#f8eac6;padding:5px 10px;")
            self.status.raise_()
            self.status.show()
            self.notice.start(3800)
        if self.light and self.status.text():
            self.status.setStyleSheet("color:#453340")
        if (
            self.status.text().startswith(("Grafik penggunaan", "Kecerahan langsung"))
            and self.page not in self.embedded
        ):
            self.status.hide()
            return
        if self.status.text() and self.page not in self.embedded:
            self.status.show()
            self.notice.start(4500)
        self.update()

    def _open_aura_sync(self) -> None:
        self.aura_page.setCurrentIndex(1)
        if self.engine.key in self.effect_view.live.options:
            self.effect_view.select_live(self.engine.key)
        elif self.engine.key == "creator":
            self.quick_profile.setCurrentIndex(self.creator.profile.currentIndex())
            self.effect_view.choose_profile()
        else:
            self.effect_view.select_panel(None)
        super().run(lambda: self.show_tab(self.embedded["Aura Sync"]))
        # Restore a local palette only after show_tab has read the firmware defaults.
        if self.engine.key == "aura_basic":
            self.effect_view.resume_basic()

    def go(self, page, *, reference=False):
        if page not in {"Home", "Devices", *self.embedded} or (
            page in ui20.INACTIVE_MENU and not reference
        ):
            return
        self.hide_unavailable()
        self.notice.stop()
        self.system_timer.stop()
        self.motion.finish()
        self.home_cache = None
        self.page = page
        self.setWindowTitle(f"Armoury Crate  •  G531GD Linux {ui20.VERSION}")
        self.setFocus()
        embedded = page in self.embedded
        self.pages.setVisible(embedded)
        self.status.setStyleSheet("color:" + self.muted)
        self.status.setVisible(embedded)
        self.status.clear()
        if page != "Scenario Profile":
            self.library.editor.picker(False)
        if page == "Games Library":
            self.pages.setCurrentIndex(self.embedded[page])
            if not self.library.view.intro:
                super().run(self.library.refresh)
        elif page == "Scenario Profile":
            super().run(lambda: self.section(0))
        elif page in self.special:
            self.pages.setCurrentIndex(self.embedded[page])
            if page == "System":
                self.system_timer.start()
            elif page == "Zone":
                super().run(self.zone_view.refresh)
            elif page == "Settings":
                self.appearance.switch(0)
            elif page == "Manual":
                self.manual.open()
        elif page == "Aura Sync":
            self._open_aura_sync()
        elif embedded:
            super().run(lambda: self.show_tab(self.embedded[page]))
        elif page == "Home":
            super().run(lambda: self.show_tab(0))
        if page in ("Account", "Content Platform"):
            self.setWindowTitle(
                f"Armoury Crate • G531GD Linux {ui20.VERSION} • Referensi Windows, hanya baca"
            )
        if self.light:
            self.status.setStyleSheet("color:#453340")
        self.arrange()
        self.update()

    def tick(self):
        if self.page == "Aura Sync" and self.aura_page.isEnabled() and not self.isMinimized():
            try:
                bar = lighting20.load()[lighting20.source() + "_bar"]
                if self.sync.isChecked() != bar:
                    self.sync_state()
                    self.update()
            except (OSError, ValueError, RuntimeError):
                pass
        if self.page == "Manual":
            self.manual.sample()
        self.monitor_active = self.page == "System" and self.system_view.index == 4
        if self.page not in ("Home", "Resource Monitor") and not self.monitor_active:
            return
        super().tick()
        ac = operating.on_ac()
        if self.auto_selected is not None and self.auto_selected != (operating.current(), ac):
            self.auto_selected = None
        for key in operating.NAMES:
            enabled = key in self.supported and (key != 1 or ac)
            self.profiles[key].setEnabled(enabled)
            self.modes[key].setEnabled(enabled)
        if self.page == "Home" and not self.isMinimized():
            self.motion.sample()
            self.update()

    def gpu_values(self, *args, **kwargs):
        super().gpu_values(*args, **kwargs)
        if self.page == "Home":
            self.motion.sample()
            self.update()

    def hideEvent(self, event):
        self.motion.finish()
        self.home_cache = None
        super().hideEvent(event)

    def track_replacement(self):
        if self.engine.key not in (None, "creator"):
            self.run(lambda: login20.forget(self))

    def stop_lighting(self):
        self.engine.stop()
        if self.creator.device is not None:
            self.creator.stop()
        login20.forget(self)

    def closeEvent(self, event):
        login20.cancel(self)
        try:
            self.session.stop()
        except RuntimeError as exc:
            self.manual_changed(str(exc))
            event.ignore()
            return
        self.engine.stop()
        self.creator.stop()
        super().closeEvent(event)

    def fullscreen(self):
        if self.isFullScreen():
            self.showMaximized() if self.was_maximized else self.showNormal()
        else:
            self.was_maximized = self.isMaximized()
            self.showFullScreen()

    def maximize(self):
        self.showNormal() if self.isMaximized() or self.isFullScreen() else self.showMaximized()

    def escape(self):
        if self.isFullScreen():
            self.fullscreen()
        elif self.in_studio():
            self.leave_creator()
        elif self.page == "Zone":
            self.system_page(3)
        elif self.page == "System":
            self.go("Devices")
        elif self.page == "Settings" and self.appearance.index:
            self.appearance.switch(0)
        elif self.page == "Scenario Profile" and self.library.editor.choosing:
            self.library.editor.picker(False)
        elif self.page == "Scenario Profile" and self.pages.currentIndex() == 2:
            self.section(0)
        elif self.page != "Home":
            self.go("Home")
        elif self.isMaximized():
            self.showNormal()

    def collapse(self):
        self.folded = not self.folded
        self.arrange()
        self.update()

    def compact_cards(self, compact):
        if getattr(self, "compact", None) == compact:
            return
        self.compact = compact
        rules = (
            """
        QWidget {font-size:12px}
        QLabel#heading {font-size:14px}
        QLabel#title {font-size:18px}
        QLabel#dim {font-size:11px}
        QPushButton,QComboBox,QSpinBox {min-height:18px;padding:2px 7px}
        """
            if compact
            else ""
        )
        for index in (0, 2):
            card_page = self.pages.widget(index).widget()
            card_page.setStyleSheet(rules)
            for layout in card_page.findChildren(QBoxLayout):
                layout.setSpacing(6 if compact else 12)
                if layout.contentsMargins().left():
                    layout.setContentsMargins(*((10, 8, 10, 8) if compact else (19, 17, 19, 17)))
        for value, *_ in self.tiles.values():
            value.setStyleSheet(
                value.styleSheet().replace("32px", "24px")
                if compact
                else value.styleSheet().replace("24px", "32px")
            )

    def arrange(self):
        self.hide_unavailable()
        studio = self.in_studio()
        classic = self.page == "Resource Monitor" or (
            self.page == "Scenario Profile" and self.pages.currentIndex() == 2
        )
        design = 1920 if studio else getattr(self.special.get(self.page), "dw", 1860)
        f = self.frame = layout20.Layout(self.width(), self.height(), self.folded, studio, design)
        for b, rect, page, region in self.hits:
            if b.accessibleName() == "Close":
                b.setToolTip("Tutup Aura Creator dan kembali ke Armoury Crate" if studio else "Tutup")
            show = page in ("*", self.page) and (not studio or region == "top")
            if region == "header" and self.page != "Home":
                show = False
            b.setVisible(show)
            if show:
                b.setGeometry(f.home.targets[rect] if page == "Home" else f.target(region, rect))
        side, space, top, height = f.side, f.space, f.title, f.height
        note = max(28, round(40 * f.ts))
        margin = round(space * 0.025)
        if classic:
            self.compact_cards(space < 1060 or height < 675)
            y = round(top + 148 * f.tools.scale)
            self.pages.setGeometry(side + margin, y, space - 2 * margin, self.height() - y - note - 6)
        elif self.page in self.special or self.page == "Aura Sync":
            offset = 170 if self.page == "Aura Sync" and not studio else 0
            extra = 0
            spare = height / f.page.scale - 980
            if self.page == "Zone":
                extra = scroll20.extend(self.zone_view, spare, self.zone_view.expanded)
            elif self.page == "Settings":
                extra = scroll20.extend(self.appearance, spare, not self.appearance.index)
            elif studio:
                extra = self.creator.expand_tracks(spare)
            elif offset:
                extra = scroll20.extend(self.aura_page.currentWidget(), spare)
            self.pages.setGeometry(f.page.rect(0, offset, design, 980 - offset + extra))
            if not self.notice.isActive():
                self.status.setVisible(
                    self.page == "Aura Sync" and not self.creator.available and not studio
                )
        if studio:
            self.status.setGeometry(f.page.rect(690, 562, 830, 80))
        else:
            self.status.setGeometry(side + margin, self.height() - note - 3, space - 2 * margin, note)
        self.back_key.setEnabled(studio)
        for grip in self.grips:
            grip.place()

    def resizeEvent(self, event):
        if hasattr(self, "hits"):
            self.arrange()
        super().resizeEvent(event)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and e.position().y() < self.frame.title:
            self.windowHandle().startSystemMove()
        else:
            super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.position().y() < self.frame.title:
            self.maximize()
        else:
            super().mouseDoubleClickEvent(e)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self.page == "Home":
            ui20.paint_home(self, p, ID, event.region())
        else:
            ui20.chrome(self, p, ID)
        if self.page not in ("Home", "Devices", "Aura Sync") and (
            self.page not in self.special or self.pages.currentIndex() == 2
        ):
            self.frame.tools.apply(p)
            p.translate(-249, -33)
            if self.page == "Scenario Profile":
                self.tab_row(
                    p, ["Scenario Profile", "Power & Display"], int(self.pages.currentIndex() == 2)
                )
            elif self.page == "Resource Monitor":
                self.tab_row(p, ["Systems Monitor"], 0)
        p.end()

    def tab_row(self, p, labels, active):
        line(p, 281, 168, 281 + 196 * len(labels), 168, "#4a4a4a")
        highlight(p, 281 + 196 * active, 123, 196, 46, self.accent, self.light)
        for i, title in enumerate(labels):
            text(
                p,
                281 + 196 * i,
                123,
                196,
                46,
                title,
                16,
                self.ink if active == i else self.muted,
                "mid",
                i == active,
            )


if __name__ == "__main__":
    from instance20 import launch

    sys.exit(launch(application(), Edition, sys.argv[1:]))
