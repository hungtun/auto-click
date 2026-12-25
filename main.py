import os
import sys

from PySide6.QtCore import QLocale, QStandardPaths
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from autoclick.model import Config
from autoclick.ui import Panel


def dark_palette():
    """Màu cố định, không phụ thuộc chế độ sáng/tối của hệ điều hành."""
    palette = QPalette(QColor("#323948"), QColor("#1f232b"))
    role = QPalette.ColorRole
    for name, color in ((role.Base, "#161a20"), (role.Text, "#e6e9ef"),
                        (role.WindowText, "#e6e9ef"), (role.ButtonText, "#e6e9ef"),
                        (role.Highlight, "#3a6ea5"), (role.ToolTipBase, "#272c36"),
                        (role.ToolTipText, "#e6e9ef")):
        palette.setColor(name, QColor(color))
    for name in (role.Text, role.WindowText, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, name, QColor("#737c8d"))
    return palette


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("AutoClick")
    app.setStyle("Fusion")
    app.setPalette(dark_palette())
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
