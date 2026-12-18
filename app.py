import os, sys, logging, traceback
from pathlib import Path
from diagnostics import BASE, TOOLS, redact

if TOOLS.exists():
    os.environ["PATH"] = str(TOOLS) + os.pathsep + os.environ["PATH"]
os.environ["DENO_NO_UPDATE_CHECK"] = "1"
ROOT = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")) / "Venus"


def start():
    ROOT.mkdir(parents=True, exist_ok=True)
    if sys.stderr is None:
        sys.stderr = sys.stdout = open(os.devnull, "w")
    if (BASE / "runtime").exists():
        os.environ["QT_PLUGIN_PATH"] = str(BASE / "runtime/PySide6/plugins")
    from PySide6.QtCore import QLockFile, QTimer
    from PySide6.QtWidgets import QApplication, QMessageBox
    from PySide6.QtGui import QIcon, QFont
    from storage import migrate
    from welcome import Welcome
    from manager import Manager

    app = QApplication(sys.argv)
    app.setApplicationName("Venus")
    app.setStyle("Fusion")
    app.setFont(QFont("Arial", 10))
    app.setWindowIcon(QIcon(str(BASE / "assets/venus.png")))
    lock = QLockFile(str(ROOT / "venus.lock"))
    if not lock.tryLock(0):
        QMessageBox.information(
            None, "Venus", "Already open. Check the taskbar or notification area."
        )
        return 0
    migrate(ROOT)
    m = Manager(ROOT)
    splash = Welcome() if m.cfg.get("welcome", True) else None
    if splash:
        splash.message = "Loading the media workspace"
        splash.show()
        app.processEvents()
    from ui import Window

    w = Window(ROOT, m)
    app.aboutToQuit.connect(w.shutdown)

    def reveal():
        w.show()
        if splash:
            splash.tick.stop()
            splash.close()

    if splash:
        splash.message = "Your workspace is ready"
        QTimer.singleShot(max(0, 4300 - splash.clock.elapsed()), reveal)
    else:
        reveal()
    return app.exec()


if __name__ == "__main__":
    try:
        sys.exit(start())
    except Exception:
        msg = redact(traceback.format_exc())
        try:
            (ROOT / "startup.log").write_text(msg, encoding="utf-8")
        except OSError:
            pass
        if os.name == "nt":
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, msg, "Venus • Startup error", 16)
        else:
            print(msg, file=sys.stderr)
        sys.exit(1)
