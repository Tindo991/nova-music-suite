"""Open a user-selected MP3 for editing in Aurora, without modifying Aurora itself."""
import os,sys
from pathlib import Path
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE","Basic")
folder=Path(sys.argv[1]);file=Path(sys.argv[2])
sys.path.insert(0,str(folder))
from aurora import Studio
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QUrl
from PySide6.QtGui import QIcon
from PySide6.QtQml import QQmlApplicationEngine
app=QApplication([sys.argv[0]])
app.setApplicationName("Nova Music Studio Aurora")
app.setWindowIcon(QIcon(str(folder/"aurora.svg")))
studio=Studio();studio.load(str(file))
engine=QQmlApplicationEngine();engine.rootContext().setContextProperty("studio",studio)
engine.load(QUrl.fromLocalFile(str(folder/"Main.qml")))
if not engine.rootObjects():sys.exit(1)
engine.rootObjects()[0].setProperty("page",1)
app.aboutToQuit.connect(studio.shutdown)
sys.exit(app.exec())
