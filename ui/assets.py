from PySide6.QtCore import QByteArray, QPoint, Qt, QTimer
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

COURTEOUS_SVG_SMALL = """
<svg width="32" height="32" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect x="1.5" y="1.5" width="29" height="29" rx="7" stroke="#38bdf8" stroke-width="2" fill="#0f172a"/>
  <path d="M21.5 11.2A7.5 7.5 0 1 0 21.5 20.8" stroke="#38bdf8" stroke-width="2.6" stroke-linecap="round"/>
  <circle cx="22.5" cy="16" r="2" fill="#e2e8f0"/>
</svg>
""".strip()

COURTEOUS_SVG_LARGE = """
<svg width="64" height="64" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="courteousGrad" x1="0" y1="0" x2="64" y2="64" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#38bdf8"/>
      <stop offset="100%" stop-color="#6366f1"/>
    </linearGradient>
  </defs>
  <rect x="3" y="3" width="58" height="58" rx="14" stroke="url(#courteousGrad)" stroke-width="2.5" fill="#0b1120"/>
  <circle cx="32" cy="32" r="22" stroke="#38bdf8" stroke-opacity="0.22" stroke-width="1.5" stroke-dasharray="4 3"/>
  <path d="M43 22A14.5 14.5 0 1 0 43 42" stroke="url(#courteousGrad)" stroke-width="4.2" stroke-linecap="round"/>
  <line x1="32" y1="32" x2="32" y2="23" stroke="#f8fafc" stroke-width="2.4" stroke-linecap="round"/>
  <line x1="32" y1="32" x2="40" y2="32" stroke="#38bdf8" stroke-width="2.4" stroke-linecap="round"/>
  <circle cx="32" cy="32" r="2.6" fill="#f8fafc"/>
</svg>
""".strip()


def render_svg_pixmap(svg_str: str, size: int) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(svg_str.encode("utf-8")))
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    renderer.render(painter)
    painter.end()
    return pm


def create_app_icon() -> QIcon:
    return QIcon(render_svg_pixmap(COURTEOUS_SVG_LARGE, 64))


def shake_widget(widget) -> None:
    """Non-blocking window shake animation (replaces VB6 blocking Left/Top loop)."""
    if widget is None or not widget.isVisible():
        return
    if getattr(widget, "_shake_timer", None) is not None:
        return

    origin = QPoint(widget.pos())
    offsets = [
        QPoint(10, 6), QPoint(-10, -6),
        QPoint(8, -6), QPoint(-8, 6),
        QPoint(6, 4), QPoint(-6, -4),
        QPoint(4, -2), QPoint(0, 0),
    ]
    step = {"i": 0}
    timer = QTimer(widget)
    widget._shake_timer = timer

    def _tick():
        i = step["i"]
        if i >= len(offsets):
            timer.stop()
            timer.deleteLater()
            widget._shake_timer = None
            widget.move(origin)
            return
        widget.move(origin + offsets[i])
        step["i"] += 1

    timer.timeout.connect(_tick)
    timer.start(30)


GLOBAL_DIALOG_QSS = """
QDialog {
    background-color: #161b26;
    color: #e2e8f0;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
}
QLabel {
    color: #e2e8f0;
}
QLineEdit, QSpinBox, QComboBox {
    background-color: #0f141e;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 5px 8px;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border: 1px solid #38bdf8;
}
QComboBox QAbstractItemView {
    background-color: #1e2636;
    color: #f8fafc;
    selection-background-color: #0284c7;
}
QCheckBox {
    color: #e2e8f0;
    spacing: 8px;
}
QPushButton {
    background-color: #263145;
    color: #f1f5f9;
    border: 1px solid #3b4b66;
    border-radius: 6px;
    padding: 6px 14px;
}
QPushButton:hover {
    background-color: #334155;
}
QPushButton#primaryBtn {
    background-color: #0284c7;
    border-color: #0284c7;
    color: #ffffff;
    font-weight: 600;
}
QPushButton#primaryBtn:hover {
    background-color: #0369a1;
}
QGroupBox {
    border: 1px solid #2b3548;
    border-radius: 8px;
    margin-top: 10px;
    padding-top: 10px;
    color: #94a3b8;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
}
"""
