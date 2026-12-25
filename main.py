import os
import sys

from PySide6.QtCore import QLocale, QStandardPaths
from PySide6.QtWidgets import QApplication

from autoclick.model import Config
from autoclick.ui import Panel


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("AutoClick")
    app.setStyle("Fusion")
    # Dấu thập phân luôn là "." để nhập 0.5 được trên Windows tiếng Việt.
    locale = QLocale(QLocale.Language.C)
    locale.setNumberOptions(QLocale.NumberOption.OmitGroupSeparator)
    QLocale.setDefault(locale)
    if "--selftest" in sys.argv:
        from autoclick.selftest import run
        return run()
    folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    path = os.path.join(folder, "config.json")
    app.setQuitOnLastWindowClosed(False)  # chỉ thoát khi đóng bảng điều khiển
    panel = Panel(Config.load(path), path)
    panel.closed.connect(app.quit)
    panel.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
