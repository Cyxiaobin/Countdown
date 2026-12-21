from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)

from core.qr_generator import make_qr_pixmap
from core.tunnel_manager import download_cloudflared_async, find_cloudflared
from .assets import GLOBAL_DIALOG_QSS, create_app_icon


class RemoteDialog(QDialog):
    """Desktop control center for public HTTPS mobile remote control."""

    start_requested = Signal(str)       # custom_public_url ("" -> Cloudflare Quick Tunnel)
    stop_requested = Signal()
    rotate_token_requested = Signal()

    # Internal signals for thread-safe download UI updates
    _dl_progress = Signal(int)
    _dl_done = Signal(str)
    _dl_error = Signal(str)

    def __init__(self, base_dir: str, parent=None):
        super().__init__(parent)
        self.base_dir = base_dir
        self.setWindowTitle("手机公网遥控")
        self.setWindowIcon(create_app_icon())
        self.setStyleSheet(GLOBAL_DIALOG_QSS)
        self.setFixedWidth(540)

        self._active = False
        self._full_url = ""
        self._local_port = 0
        self._client_count = 0
        self._downloading = False

        self._dl_progress.connect(self._on_dl_progress)
        self._dl_done.connect(self._on_dl_done)
        self._dl_error.connect(self._on_dl_error)

        self._build_ui()
        self._refresh_cloudflared_banner()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        # Status & Switch Card
        top_card = QFrame()
        top_card.setStyleSheet(
            "QFrame { background-color: #101520; border: 1px solid #2b3548; border-radius: 10px; }"
        )
        t_lay = QHBoxLayout(top_card)
        t_lay.setContentsMargins(14, 12, 14, 12)
        t_lay.setSpacing(12)

        left_col = QVBoxLayout()
        left_col.setSpacing(3)
        self.status_title = QLabel("● 公网遥控未启动")
        self.status_title.setStyleSheet("color: #cbd5e1; font-size: 14px; font-weight: 700; border: none;")
        self.status_desc = QLabel("本地仅监听 127.0.0.1（免防火墙弹窗），通过公网 HTTPS 通道供手机 4G/5G 遥控")
        self.status_desc.setWordWrap(True)
        self.status_desc.setStyleSheet("color: #94a3b8; font-size: 12px; border: none;")
        left_col.addWidget(self.status_title)
        left_col.addWidget(self.status_desc)
        t_lay.addLayout(left_col, 1)

        self.btn_toggle = QPushButton("开启公网遥控")
        self.btn_toggle.setObjectName("primaryBtn")
        self.btn_toggle.setMinimumHeight(34)
        self.btn_toggle.clicked.connect(self._on_toggle)
        t_lay.addWidget(self.btn_toggle)
        root.addWidget(top_card)

        # Cloudflared installer banner (only visible when cloudflared is missing)
        self.cf_banner = QFrame()
        self.cf_banner.setStyleSheet(
            "QFrame { background-color: #1f170a; border: 1px solid #b45309; border-radius: 8px; }"
        )
        cf_lay = QVBoxLayout(self.cf_banner)
        cf_lay.setContentsMargins(12, 10, 12, 10)
        cf_lay.setSpacing(8)
        cf_top = QHBoxLayout()
        self.cf_msg = QLabel("未检测到 cloudflared 公网隧道组件（免费免注册）。可一键下载到程序目录，或在下方填写自定义公网映射地址。")
        self.cf_msg.setWordWrap(True)
        self.cf_msg.setStyleSheet("color: #fde68a; font-size: 12px; border: none;")
        cf_top.addWidget(self.cf_msg, 1)
        self.btn_dl_cf = QPushButton("一键下载组件")
        self.btn_dl_cf.setObjectName("primaryBtn")
        self.btn_dl_cf.clicked.connect(self._on_download_cf)
        cf_top.addWidget(self.btn_dl_cf)
        cf_lay.addLayout(cf_top)

        self.dl_bar = QProgressBar()
        self.dl_bar.setRange(0, 100)
        self.dl_bar.setFixedHeight(10)
        self.dl_bar.hide()
        cf_lay.addWidget(self.dl_bar)
        root.addWidget(self.cf_banner)

        # QR + URL Card
        self.qr_card = QFrame()
        self.qr_card.setStyleSheet(
            "QFrame { background-color: #101520; border: 1px solid #2b3548; border-radius: 10px; }"
        )
        q_lay = QHBoxLayout(self.qr_card)
        q_lay.setContentsMargins(14, 14, 14, 14)
        q_lay.setSpacing(14)

        self.qr_label = QLabel("启动后生成\n公网二维码")
        self.qr_label.setFixedSize(164, 164)
        self.qr_label.setAlignment(Qt.AlignCenter)
        self.qr_label.setStyleSheet(
            "background-color: #0b0f17; color: #64748b; border: 1px dashed #334155; border-radius: 8px; font-size: 12px;"
        )
        q_lay.addWidget(self.qr_label)

        r_col = QVBoxLayout()
        r_col.setSpacing(8)
        lbl_tip = QLabel("微信 / 手机相机扫码即可实时遥控电脑：")
        lbl_tip.setStyleSheet("color: #cbd5e1; font-size: 12px; border: none;")
        r_col.addWidget(lbl_tip)

        self.ed_url = QLineEdit()
        self.ed_url.setReadOnly(True)
        self.ed_url.setPlaceholderText("尚未建立公网遥控链接")
        r_col.addWidget(self.ed_url)

        self.lbl_clients = QLabel("● 在线遥控设备：0 台")
        self.lbl_clients.setStyleSheet("color: #94a3b8; font-size: 12px; font-weight: 600; border: none;")
        r_col.addWidget(self.lbl_clients)

        self.lbl_local_port = QLabel("本地回环端口：未启动")
        self.lbl_local_port.setStyleSheet("color: #64748b; font-size: 11px; border: none;")
        r_col.addWidget(self.lbl_local_port)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.btn_copy = QPushButton("复制链接")
        self.btn_copy.setEnabled(False)
        self.btn_copy.clicked.connect(self._on_copy)
        self.btn_rotate = QPushButton("刷新密钥")
        self.btn_rotate.setToolTip("生成新随机密钥并立即断开旧手机连接")
        self.btn_rotate.setEnabled(False)
        self.btn_rotate.clicked.connect(self.rotate_token_requested.emit)
        btn_row.addWidget(self.btn_copy)
        btn_row.addWidget(self.btn_rotate)
        btn_row.addStretch()
        r_col.addLayout(btn_row)
        r_col.addStretch()
        q_lay.addLayout(r_col, 1)
        root.addWidget(self.qr_card)

        # Advanced: Optional Custom Public Tunnel URL
        adv_lbl = QLabel("高级选项：自定义公网穿透地址（留空则自动使用 Cloudflare HTTPS 隧道）")
        adv_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
        root.addWidget(adv_lbl)

        adv_row = QHBoxLayout()
        self.ed_custom_url = QLineEdit()
        self.ed_custom_url.setPlaceholderText("例如 https://timer.yourdomain.com（frp / cpolar / ngrok）")
        btn_apply_custom = QPushButton("使用此地址启动")
        btn_apply_custom.clicked.connect(self._on_start_custom)
        adv_row.addWidget(self.ed_custom_url, 1)
        adv_row.addWidget(btn_apply_custom)
        root.addLayout(adv_row)

        # Bottom Close (keeps remote running in background!)
        foot = QHBoxLayout()
        note = QLabel("关闭此窗口不会停止已开启的公网遥控服务")
        note.setStyleSheet("color: #64748b; font-size: 11px;")
        foot.addWidget(note)
        foot.addStretch()
        btn_close = QPushButton("收起窗口")
        btn_close.clicked.connect(self.hide)
        foot.addWidget(btn_close)
        root.addLayout(foot)

    def _refresh_cloudflared_banner(self):
        found = find_cloudflared(self.base_dir)
        self.cf_banner.setVisible(found is None)

    def _on_toggle(self):
        if self._active:
            self.stop_requested.emit()
        else:
            custom = self.ed_custom_url.text().strip()
            if not custom and find_cloudflared(self.base_dir) is None:
                QMessageBox.information(
                    self,
                    "需要公网隧道组件",
                    "请先点击上方「一键下载组件」获取免费的 Cloudflare 公网隧道组件（cloudflared.exe），"
                    "或在下方填入您已有的公网穿透地址。",
                )
                return
            self.start_requested.emit(custom)

    def _on_start_custom(self):
        url = self.ed_custom_url.text().strip()
        if not url:
            self._on_toggle()
            return
        if not (url.startswith("http://") or url.startswith("https://")):
            url = "https://" + url
            self.ed_custom_url.setText(url)
        self.start_requested.emit(url)

    def _on_copy(self):
        if self._full_url:
            QApplication.clipboard().setText(self._full_url)
            self.btn_copy.setText("已复制 ✓")

    def _on_download_cf(self):
        if self._downloading:
            return
        self._downloading = True
        self.btn_dl_cf.setEnabled(False)
        self.btn_dl_cf.setText("下载中...")
        self.dl_bar.setValue(0)
        self.dl_bar.show()
        download_cloudflared_async(
            self.base_dir,
            on_progress=self._dl_progress.emit,
            on_done=self._dl_done.emit,
            on_error=self._dl_error.emit,
        )

    def _on_dl_progress(self, pct: int):
        self.dl_bar.setValue(pct)

    def _on_dl_done(self, path: str):
        self._downloading = False
        self.dl_bar.hide()
        self.btn_dl_cf.setEnabled(True)
        self.btn_dl_cf.setText("一键下载组件")
        self._refresh_cloudflared_banner()
        QMessageBox.information(self, "下载完成", f"已下载 cloudflared 组件至程序目录：\n{path}\n\n现在可以点击「开启公网遥控」了！")

    def _on_dl_error(self, err: str):
        self._downloading = False
        self.dl_bar.hide()
        self.btn_dl_cf.setEnabled(True)
        self.btn_dl_cf.setText("重试下载")
        QMessageBox.warning(
            self,
            "下载失败",
            f"自动下载 cloudflared 失败：{err}\n\n您也可以手动在终端执行：\nwinget install Cloudflare.cloudflared",
        )

    def update_state(
        self,
        active: bool,
        connecting: bool,
        full_url: str,
        local_port: int,
        client_count: int,
        error_msg: str = "",
    ):
        self._active = active or connecting
        self._full_url = full_url
        self._local_port = local_port
        self._client_count = client_count
        self._refresh_cloudflared_banner()
        self.btn_copy.setText("复制链接")

        if local_port > 0:
            self.lbl_local_port.setText(f"本地回环端口：127.0.0.1:{local_port}（已映射至公网）")
        else:
            self.lbl_local_port.setText("本地回环端口：未启动")

        if error_msg:
            self.status_title.setText("● 公网通道启动失败")
            self.status_title.setStyleSheet("color: #f87171; font-size: 14px; font-weight: 700; border: none;")
            self.status_desc.setText(error_msg)
            self.btn_toggle.setText("开启公网遥控")
            self.btn_toggle.setStyleSheet("")
            self.btn_toggle.setObjectName("primaryBtn")
            self.ed_url.clear()
            self.btn_copy.setEnabled(False)
            self.btn_rotate.setEnabled(False)
            self.qr_label.setPixmap(self._empty_qr_placeholder("公网启动失败\n请检查网络"))
            return

        if connecting:
            self.status_title.setText("● 正在建立 Cloudflare 公网 HTTPS 隧道...")
            self.status_title.setStyleSheet("color: #fbbf24; font-size: 14px; font-weight: 700; border: none;")
            self.status_desc.setText("请稍候 3~8 秒，隧道就绪后自动生成手机扫码二维码")
            self.btn_toggle.setText("取消启动")
            self.btn_toggle.setStyleSheet("background-color: #b45309; border-color: #b45309; color: #fff; font-weight: 600;")
            self.ed_url.setText("正在申请临时公网 HTTPS 地址...")
            self.btn_copy.setEnabled(False)
            self.btn_rotate.setEnabled(False)
            return

        if active and full_url:
            self.status_title.setText("● 公网 HTTPS 遥控已就绪")
            self.status_title.setStyleSheet("color: #34d399; font-size: 14px; font-weight: 700; border: none;")
            self.status_desc.setText("手机任意网络（4G/5G/Wi-Fi）扫码即可实时遥控，关闭即销毁通道")
            self.btn_toggle.setText("关闭公网遥控")
            self.btn_toggle.setStyleSheet("background-color: #dc2626; border-color: #dc2626; color: #fff; font-weight: 600;")
            self.ed_url.setText(full_url)
            self.btn_copy.setEnabled(True)
            self.btn_rotate.setEnabled(True)
            self.qr_label.setStyleSheet("background-color: #ffffff; border-radius: 8px; padding: 4px;")
            self.qr_label.setPixmap(make_qr_pixmap(full_url, 156))
            self.lbl_clients.setText(f"● 在线遥控设备：{client_count} 台")
            self.lbl_clients.setStyleSheet(
                f"color: {'#34d399' if client_count > 0 else '#94a3b8'}; font-size: 12px; font-weight: 600; border: none;"
            )
        else:
            self.status_title.setText("● 公网遥控未启动")
            self.status_title.setStyleSheet("color: #cbd5e1; font-size: 14px; font-weight: 700; border: none;")
            self.status_desc.setText("本地仅监听 127.0.0.1（免防火墙弹窗），通过公网 HTTPS 通道供手机 4G/5G 遥控")
            self.btn_toggle.setText("开启公网遥控")
            self.btn_toggle.setStyleSheet("")
            self.ed_url.clear()
            self.btn_copy.setEnabled(False)
            self.btn_rotate.setEnabled(False)
            self.qr_label.clear()
            self.qr_label.setText("启动后生成\n公网二维码")
            self.qr_label.setStyleSheet(
                "background-color: #0b0f17; color: #64748b; border: 1px dashed #334155; border-radius: 8px; font-size: 12px;"
            )
            self.lbl_clients.setText("● 在线遥控设备：0 台")
            self.lbl_clients.setStyleSheet("color: #94a3b8; font-size: 12px; font-weight: 600; border: none;")

    def _empty_qr_placeholder(self, text: str):
        self.qr_label.clear()
        self.qr_label.setText(text)
        self.qr_label.setStyleSheet(
            "background-color: #0b0f17; color: #f87171; border: 1px dashed #b91c1c; border-radius: 8px; font-size: 12px;"
        )
        return self.qr_label.pixmap()
