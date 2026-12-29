#!/usr/bin/env python3
"""macOS 27 Golden Gate Notes Pro: Freehand Drawing Canvas & Internal Section Links (`[[Nota#Sección]]`)."""
from __future__ import annotations

import re
import time
from pathlib import Path

SKETCH_DIR = Path.home() / ".local/share/leoos/note_sketches"


def extract_headings(text: str) -> list[dict]:
    """Extract Markdown/plain headings from a note so users can create instant jump links."""
    out = []
    for idx, ln in enumerate(str(text or "").splitlines(), 1):
        s = ln.strip()
        m = re.match(r"^(#{1,4})\s+(.+)$", s)
        if m:
            out.append({"line": idx, "level": len(m.group(1)), "title": m.group(2).strip()})
    return out


def format_section_link(note_title: str, section_title: str) -> str:
    clean_n = str(note_title or "Nota").strip()
    clean_s = str(section_title or "").strip()
    return f"[[{clean_n}#{clean_s}]]" if clean_s else f"[[{clean_n}]]"


def find_section_links(text: str) -> list[tuple[str, str]]:
    """Parse all `[[Note#Section]]` or `[[Note]]` internal jump links inside a note."""
    links: list[tuple[str, str]] = []
    for m in re.finditer(r"\[\[([^\]#]+?)(?:#([^\]]+))?\]\]", str(text or "")):
        links.append((m.group(1).strip(), (m.group(2) or "").strip()))
    return links


def show_sketch_dialog(parent=None) -> str:
    """Open a smooth PyQt5 Freehand Drawing / Handwriting Canvas (pen, highlighter, eraser) and return saved PNG path."""
    from PyQt5.QtCore import QPoint, Qt
    from PyQt5.QtGui import QColor, QImage, QPainter, QPen
    from PyQt5.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

    class _Canvas(QWidget):
        def __init__(self, w: int = 720, h: int = 400):
            super().__init__()
            self.setFixedSize(w, h)
            self.setCursor(Qt.CrossCursor)
            self.img = QImage(w, h, QImage.Format_ARGB32)
            self.img.fill(QColor("#181C28"))
            self.pen_color = QColor("#F8FAFC")
            self.pen_width = 4
            self.highlighter = False
            self._last: QPoint | None = None

        def clear(self):
            self.img.fill(QColor("#181C28"))
            self.update()

        def mousePressEvent(self, ev):
            if ev.button() == Qt.LeftButton:
                self._last = ev.pos()

        def mouseMoveEvent(self, ev):
            if self._last is not None and (ev.buttons() & Qt.LeftButton):
                p = QPainter(self.img)
                p.setRenderHint(QPainter.Antialiasing, True)
                c = QColor(self.pen_color)
                if self.highlighter:
                    c.setAlpha(95)
                pen = QPen(c, self.pen_width * (3 if self.highlighter else 1), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                p.setPen(pen)
                p.drawLine(self._last, ev.pos())
                p.end()
                self._last = ev.pos()
                self.update()

        def mouseReleaseEvent(self, _ev):
            self._last = None

        def paintEvent(self, _ev):
            p = QPainter(self)
            p.drawImage(0, 0, self.img)
            p.end()

    dlg = QDialog(parent)
    dlg.setWindowTitle("✏️ Dibujo y Escritura a Mano · Notas Leo")
    dlg.setStyleSheet(
        "QDialog { background: #10141F; color: #F5F5F7; }"
        "QPushButton { background: rgba(255,255,255,0.12); color: #F5F5F7; border: 1px solid rgba(255,255,255,0.18); border-radius: 8px; padding: 6px 10px; font-weight: 600; }"
        "QPushButton#pri { background: #0A84FF; border: none; color: #FFF; }"
    )
    lay = QVBoxLayout(dlg)
    lay.setSpacing(8)

    bar = QHBoxLayout()
    canvas = _Canvas()

    for col_hex, lbl in (("#F8FAFC", "⚪"), ("#38BDF8", "🔵"), ("#FACC15", "🟡"), ("#FB7185", "🔴"), ("#34D399", "🟢")):
        b = QPushButton(lbl)
        b.setFixedWidth(34)
        b.clicked.connect(lambda _=False, hx=col_hex: (setattr(canvas, "pen_color", QColor(hx)), setattr(canvas, "highlighter", False)))
        bar.addWidget(b)

    btn_hi = QPushButton("🖍 Resaltador")
    btn_hi.clicked.connect(lambda: (setattr(canvas, "pen_color", QColor("#FACC15")), setattr(canvas, "highlighter", True)))
    btn_er = QPushButton("🧽 Borrador")
    btn_er.clicked.connect(lambda: (setattr(canvas, "pen_color", QColor("#181C28")), setattr(canvas, "highlighter", False)))
    btn_cl = QPushButton("🗑 Limpiar")
    btn_cl.clicked.connect(canvas.clear)

    w_sld = QSlider(Qt.Horizontal)
    w_sld.setRange(2, 14)
    w_sld.setValue(4)
    w_sld.setFixedWidth(90)
    w_sld.valueChanged.connect(lambda v: setattr(canvas, "pen_width", int(v)))

    bar.addWidget(btn_hi)
    bar.addWidget(btn_er)
    bar.addWidget(QLabel("Grosor:"))
    bar.addWidget(w_sld)
    bar.addWidget(btn_cl)
    bar.addStretch(1)
    lay.addLayout(bar)
    lay.addWidget(canvas)

    saved = {"path": ""}
    foot = QHBoxLayout()
    btn_cancel = QPushButton("Cancelar")
    btn_cancel.clicked.connect(dlg.reject)
    btn_ok = QPushButton("✓ Insertar dibujo en la nota")
    btn_ok.setObjectName("pri")

    def _save():
        SKETCH_DIR.mkdir(parents=True, exist_ok=True)
        out = SKETCH_DIR / f"boceto_{int(time.time())}.png"
        canvas.img.save(str(out), "PNG")
        saved["path"] = str(out)
        dlg.accept()

    btn_ok.clicked.connect(_save)
    foot.addStretch(1)
    foot.addWidget(btn_cancel)
    foot.addWidget(btn_ok)
    lay.addLayout(foot)
    dlg.exec_()
    return saved["path"]
