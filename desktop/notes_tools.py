#!/usr/bin/env python3
"""macOS 27 Golden Gate Notes tools: Paste as Markdown (Ctrl+Shift+V), Divider Line (Ctrl+L) & Quick Markup."""

from __future__ import annotations

import html
import re
import time
from pathlib import Path
from PyQt5.QtCore import QPoint, Qt
from PyQt5.QtGui import QColor, QImage, QPainter, QPen, QTextCursor
from PyQt5.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)


def markdown_to_html(md_text: str) -> str:
    """Convert Markdown text (e.g. copied from Aitana/ChatGPT/Claude) into safe, clean rich HTML."""
    lines = (md_text or "").replace("\r\n", "\n").split("\n")
    out: list[str] = []
    in_ul = False
    in_ol = False

    def _inline(raw: str) -> str:
        s = html.escape(raw)
        s = re.sub(r"`([^`]+)`", r"<code style='background:rgba(128,128,140,0.22);padding:1px 4px;border-radius:4px;'>\1</code>", s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"__(.+?)__", r"<b>\1</b>", s)
        s = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<i>\1</i>", s)
        return s

    def _close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    for ln in lines:
        s = ln.strip()
        if not s:
            _close_lists()
            out.append("<br/>")
            continue
        if re.match(r"^([-*_])\1{2,}$", s):
            _close_lists()
            out.append("<hr style='border:none;border-top:1px solid rgba(142,142,147,0.45);margin:10px 0;'/>")
            continue
        m_h = re.match(r"^(#{1,4})\s+(.+)$", s)
        if m_h:
            _close_lists()
            lvl = len(m_h.group(1))
            sz = {1: 20, 2: 17, 3: 15, 4: 14}[lvl]
            out.append(f"<p style='font-size:{sz}px;font-weight:700;margin:8px 0 4px 0;'>{_inline(m_h.group(2))}</p>")
            continue
        m_chk = re.match(r"^[-*]\s+\[([ xX])\]\s+(.+)$", s)
        if m_chk:
            _close_lists()
            mark = "☑" if m_chk.group(1).lower() == "x" else "☐"
            out.append(f"<p style='margin:2px 0;'>{mark} {_inline(m_chk.group(2))}</p>")
            continue
        m_ul = re.match(r"^[-*•]\s+(.+)$", s)
        if m_ul:
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul style='margin:4px 0 4px 18px;'>")
                in_ul = True
            out.append(f"<li>{_inline(m_ul.group(1))}</li>")
            continue
        m_ol = re.match(r"^\d+\.\s+(.+)$", s)
        if m_ol:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol style='margin:4px 0 4px 18px;'>")
                in_ol = True
            out.append(f"<li>{_inline(m_ol.group(1))}</li>")
            continue
        _close_lists()
        out.append(f"<p style='margin:3px 0;'>{_inline(s)}</p>")

    _close_lists()
    return "\n".join(out)


def paste_markdown_into(text_edit, md_text: str | None = None) -> bool:
    """Paste clipboard (or explicit text) formatted cleanly from Markdown into a QTextEdit."""
    raw = md_text if md_text is not None else (QApplication.clipboard().text() or "")
    if not raw.strip():
        return False
    cur = text_edit.textCursor()
    cur.insertHtml(markdown_to_html(raw))
    text_edit.setTextCursor(cur)
    return True


def insert_divider_line(text_edit) -> None:
    """Insert a crisp macOS 27 horizontal divider line (Ctrl+L) into a QTextEdit."""
    cur = text_edit.textCursor()
    cur.insertHtml(
        "<br/><hr style='border:none;border-top:1px solid rgba(142,142,147,0.48);margin:10px 0;'/><br/>"
    )
    text_edit.setTextCursor(cur)


class _SketchCanvas(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(560, 280)
        self._img = QImage(560, 280, QImage.Format_ARGB32_Premultiplied)
        self._img.fill(QColor(255, 255, 255, 255))
        self._last: QPoint | None = None
        self._color = QColor("#111827")
        self._width = 3

    def set_pen(self, color_hex: str, width: int) -> None:
        self._color = QColor(color_hex)
        self._width = max(1, min(18, int(width)))

    def clear_canvas(self) -> None:
        self._img.fill(QColor(255, 255, 255, 255))
        self.update()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self._last = ev.pos()

    def mouseMoveEvent(self, ev):
        if self._last is not None and (ev.buttons() & Qt.LeftButton):
            p = QPainter(self._img)
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setPen(QPen(self._color, self._width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawLine(self._last, ev.pos())
            p.end()
            self._last = ev.pos()
            self.update()

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self._last = None

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.drawImage(0, 0, self._img)
        p.setPen(QPen(QColor(140, 145, 160, 140), 1))
        p.drawRect(0, 0, self.width() - 1, self.height() - 1)

    def save_png(self, dest_dir: Path | None = None) -> Path:
        out_dir = dest_dir or (Path.home() / ".local/share/leoos/note_sketches")
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"sketch_{int(time.time() * 1000)}.png"
        self._img.save(str(out), "PNG")
        return out


class QuickMarkupDialog(QDialog):
    """Fast macOS 27 Markup / Drawing / Signature pad to embed sketches directly in Notes."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("✎ Marcado y firma rápida")
        self.saved_path: Path | None = None
        self._col = "#111827"
        self.setStyleSheet(
            "QDialog { background: #1C1F28; color: #F5F7FA; }"
            "QPushButton { background: rgba(255,255,255,0.10); color: #FFF; border: none; border-radius: 8px; padding: 6px 12px; }"
            "QPushButton#primary { background: #0A84FF; font-weight: 700; }"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(10)

        bar = QHBoxLayout()
        for hx, name in (("#111827", "Negro"), ("#0A84FF", "Azul"), ("#FF453A", "Rojo"), ("#30D158", "Verde"), ("#FF9F0A", "Naranja")):
            b = QPushButton("", self)
            b.setFixedSize(22, 22)
            b.setToolTip(name)
            b.setStyleSheet(f"background:{hx}; border-radius:11px; border:2px solid rgba(255,255,255,0.4);")
            b.clicked.connect(lambda _c=False, c=hx: self._set_col(c))
            bar.addWidget(b)
        bar.addSpacing(8)
        bar.addWidget(QLabel("Grosor:", self))
        self.sld = QSlider(Qt.Horizontal, self)
        self.sld.setRange(1, 14)
        self.sld.setValue(3)
        self.sld.setFixedWidth(110)
        self.sld.valueChanged.connect(lambda v: self.canvas.set_pen(self._col, v))
        bar.addWidget(self.sld)
        bar.addStretch(1)
        b_clr = QPushButton("Limpiar", self)
        bar.addWidget(b_clr)
        lay.addLayout(bar)

        self.canvas = _SketchCanvas(self)
        b_clr.clicked.connect(self.canvas.clear_canvas)
        lay.addWidget(self.canvas)

        foot = QHBoxLayout()
        foot.addStretch(1)
        bc = QPushButton("Cancelar", self)
        bc.clicked.connect(self.reject)
        bi = QPushButton("Insertar en nota", self)
        bi.setObjectName("primary")
        bi.clicked.connect(self._accept_save)
        foot.addWidget(bc)
        foot.addWidget(bi)
        lay.addLayout(foot)

    def _set_col(self, hx: str) -> None:
        self._col = hx
        self.canvas.set_pen(hx, self.sld.value())

    def _accept_save(self) -> None:
        self.saved_path = self.canvas.save_png()
        self.accept()
