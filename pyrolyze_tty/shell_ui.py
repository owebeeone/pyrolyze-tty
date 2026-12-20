#@pyrolyze
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt


@pyrolyze
def shell_window():
    with Qt.CQMainWindow(windowTitle="PyRolyze TTY", minimumWidth=360, minimumHeight=180):
        Qt.CQWidget(objectName="terminalHost")
