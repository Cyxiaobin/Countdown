import os
import sys

from PySide6.QtWidgets import QApplication

from app_controller import AppController
from ui.assets import create_app_icon


def resolve_base_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Courteous 倒计时器")
    app.setOrganizationName("Courteous")
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(create_app_icon())

    base_dir = resolve_base_dir()
    controller = AppController(base_dir=base_dir, app=app)
    app.aboutToQuit.connect(controller.cleanup)
    controller.start_ui()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
