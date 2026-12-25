
import sys

from PySide6.QtWidgets import QApplication
from interface.main_window import MainWindow


def main():

    app = QApplication(sys.argv)

    app.setApplicationName("微网智衡能源管理系统")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
