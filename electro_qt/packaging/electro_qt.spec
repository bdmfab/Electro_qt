# PyInstaller spec: pyinstaller packaging/electro_qt.spec   (run from the project folder)
import sys
from pathlib import Path

root = Path(SPECPATH).parent
datas = [(str(root / "blocks"), "blocks"),
         (str(root / "packaging" / "electro_qt.desktop"), "."),
         (str(root / "electro" / "ui" / "resources"), "electro/ui/resources")]
if (root / "docs" / "Electro_qt_Manual.pdf").exists():
    datas.append((str(root / "docs" / "Electro_qt_Manual.pdf"), "docs"))

# The program uses only QtCore, QtGui, QtWidgets, QtPdf and QtPdfWidgets. Everything else PySide6 ships
# (web engine, 3D, QML / Quick, multimedia, charts, ...) is left out: it is most of the download.
EXCLUDES = ["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
            "PySide6.QtWebChannel", "PySide6.QtWebSockets", "PySide6.QtWebView",
            "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.Qt3DInput", "PySide6.Qt3DLogic",
            "PySide6.Qt3DAnimation", "PySide6.Qt3DExtras",
            "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets", "PySide6.QtQuick3D",
            "PySide6.QtQuickControls2", "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets",
            "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtGraphs", "PySide6.QtBluetooth",
            "PySide6.QtNfc", "PySide6.QtSensors", "PySide6.QtSerialPort", "PySide6.QtSerialBus",
            "PySide6.QtPositioning", "PySide6.QtLocation", "PySide6.QtRemoteObjects", "PySide6.QtScxml",
            "PySide6.QtStateMachine", "PySide6.QtTest", "PySide6.QtSql", "PySide6.QtDesigner",
            "PySide6.QtHelp", "PySide6.QtUiTools", "PySide6.QtTextToSpeech", "PySide6.QtSpatialAudio",
            "PySide6.QtHttpServer", "PySide6.QtPdfQuick", "PySide6.QtVirtualKeyboard", "PySide6.QtSvgWidgets",
            "PySide6.QtPrintSupport"]

a = Analysis([str(root / "run_electro.py")], pathex=[str(root)], datas=datas,
             hiddenimports=["ezdxf", "pypdf"], excludes=EXCLUDES)
pyz = PYZ(a.pure)
icon = str(root / "electro" / "ui" / "resources" / "icon.ico") if sys.platform == "win32" else None
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Electro_qt", console=False, icon=icon)
coll = COLLECT(exe, a.binaries, a.datas, name="Electro_qt")
