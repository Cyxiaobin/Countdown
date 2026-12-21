import io
import segno
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


def make_qr_svg(data: str) -> bytes:
    qr = segno.make(data, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", scale=6, border=2, dark="#0f172a", light="#ffffff")
    return buf.getvalue()


def make_qr_pixmap(data: str, size: int = 180) -> QPixmap:
    svg_bytes = make_qr_svg(data)
    renderer = QSvgRenderer(QByteArray(svg_bytes))
    pm = QPixmap(size, size)
    pm.fill(Qt.white)
    painter = QPainter(pm)
    renderer.render(painter)
    painter.end()
    return pm
