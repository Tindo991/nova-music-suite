"""Regression: queued scan completion and delayed startup scan after close."""
import os, tempfile, sys, time
from pathlib import Path

def main():
    with tempfile.TemporaryDirectory(prefix="nova-library-shutdown-") as td:
        root=Path(td)
        os.environ["XDG_CONFIG_HOME"]=str(root/"config")
        os.environ["XDG_DATA_HOME"]=str(root/"data")
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import QTimer
        import main as library
        errors=[]; old_hook=sys.excepthook
        sys.excepthook=lambda kind,value,tb:errors.append((kind,value))
        app=QApplication([]); app.setQuitOnLastWindowClosed(False)
        try:
            folder=root/"music";folder.mkdir()
            library.scan=lambda folders:(time.sleep(.2) or (0,0))
            w=library.Window(autosc=False);w.show()
            w.db.execute("INSERT INTO folders VALUES(?)",(str(folder),));w.db.commit()
            w.start_scan();assert w.scan_job.isRunning()
            w.close();app.processEvents()
            assert not errors,errors
            w2=library.Window(autosc=False);w2.show()
            QTimer.singleShot(5,w2.start_scan);w2.close()
            until=time.monotonic()+.1
            while time.monotonic()<until:app.processEvents();time.sleep(.01)
            assert w2.scan_job is None and not errors,errors
            print("PASS closing during scan and delayed scan after close")
        finally:sys.excepthook=old_hook
if __name__=="__main__":main()
