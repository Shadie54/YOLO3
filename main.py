import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from utils.error_handler import excepthook

# Globálny exception hook — zachytí všetky neošetrené výnimky
sys.excepthook = excepthook
APP_VERSION = "3.1.0"

def main():
    # High-DPI podpora (dôležité pre ostré ikony na 4K/Retina displejoch)
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("YOLO3")
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("YOLO3")

    # Import tu — až po vytvorení QApplication
    from gui.main_window import MainWindow

    window = MainWindow()
    window.resize(1400, 900)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()