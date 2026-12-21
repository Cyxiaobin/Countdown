from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from .assets import COURTEOUS_SVG_LARGE, GLOBAL_DIALOG_QSS, create_app_icon, render_svg_pixmap


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("关于倒计时器")
        self.setWindowIcon(create_app_icon())
        self.setStyleSheet(GLOBAL_DIALOG_QSS)
        self.setFixedWidth(420)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        card = QFrame()
        card.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0f172a, stop:1 #1e293b);
                border: 1px solid #334155;
                border-radius: 10px;
            }
        """)
        c_lay = QHBoxLayout(card)
        c_lay.setContentsMargins(16, 16, 16, 16)
        c_lay.setSpacing(14)

        logo = QLabel()
        logo.setPixmap(render_svg_pixmap(COURTEOUS_SVG_LARGE, 58))
        logo.setStyleSheet("border: none; background: transparent;")
        c_lay.addWidget(logo)

        info_col = QVBoxLayout()
        info_col.setSpacing(5)

        t1 = QLabel("Countdown 倒计时器 v2.0")
        t1.setStyleSheet("color: #ffffff; font-size: 15px; font-weight: 700; border: none; background: transparent;")
        info_col.addWidget(t1)

        t2 = QLabel("Open-Source Conference Countdown Timer")
        t2.setStyleSheet("color: #94a3b8; font-size: 12px; border: none; background: transparent;")
        info_col.addWidget(t2)

        sig_row = QHBoxLayout()
        sig_row.setSpacing(6)
        lbl_by = QLabel("Crafted by")
        lbl_by.setStyleSheet("color: #94a3b8; font-size: 12px; border: none; background: transparent;")
        sig_row.addWidget(lbl_by)

        lbl_c = QLabel("Courteous")
        lbl_c.setStyleSheet(
            'background-color: rgba(56, 189, 248, 0.16); color: #7dd3fc; '
            'border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 4px; '
            'padding: 1px 8px; font-family: "Consolas", monospace; font-size: 12px; font-weight: 600;'
        )
        sig_row.addWidget(lbl_c)
        sig_row.addStretch()
        info_col.addLayout(sig_row)

        c_lay.addLayout(info_col, 1)
        root.addWidget(card)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_ok = QPushButton("确 定")
        btn_ok.setObjectName("primaryBtn")
        btn_ok.setMinimumWidth(88)
        btn_ok.clicked.connect(self.accept)
        btn_row.addWidget(btn_ok)
        root.addLayout(btn_row)
