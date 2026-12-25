"""Open a visible, editable demonstration without writing a profile or sending LED commands."""

import sys

from edition20 import Edition, application

app = application()
w = Edition()
w.go("Aura Sync")
w.section(2)
editor = w.creator
editor.profile.setCurrentText("Baru")
editor.selection = set(range(1, 7))
editor.timeline.add_layer()
editor.timeline.insert("Pelangi", 0, 0)
editor.edit_block("end", len(editor.frames))
w.show()
w.raise_()
w.activateWindow()
editor.toggle()
w.status.setText(
    "Demo layar • 1 zona keyboard dan 6 zona light bar. Klik jeda untuk menyunting warna tiap zona."
)
app.aboutToQuit.connect(editor.stop)
print(
    "Pratinjau siap",
    len(editor.board.regions),
    "zona",
    w.isVisible(),
    editor.isVisible(),
    editor.timer.isActive(),
    w.size(),
    app.platformName(),
    flush=True,
)
sys.exit(app.exec())
