"""Offline installed-runtime smoke test. Writes only per-user logs and temporary files."""
import sys,os,traceback,tempfile
from pathlib import Path
import os
import app,diagnostics
if (app.BASE/"runtime").exists():os.environ["QT_PLUGIN_PATH"]=str(app.BASE/"runtime/PySide6/plugins")
def run():
    result=diagnostics.verify()
    if (app.BASE/'manifest.json').exists() and not result.startswith('All '):raise ValueError(result)
    print(result)
    from PySide6.QtWidgets import QApplication
    from ui import Window
    from welcome import Welcome
    qt=QApplication([])
    with tempfile.TemporaryDirectory() as td:
        w=Window(Path(td));banner=Welcome()
        try:
            for page in range(11):w.go(page);qt.processEvents()
        finally:w.shutdown()
    print(diagnostics.extraction_test())
    print(diagnostics.media_test())
    print(diagnostics.execute([diagnostics.tool('deno'),'--version']))
if __name__=='__main__':
    app.ROOT.mkdir(parents=True,exist_ok=True)
    with (app.ROOT/'verification.log').open('w',encoding='utf-8') as log:
        sys.stdout=sys.stderr=log
        try:run();print('Checks passed')
        except Exception:traceback.print_exc();sys.exit(1)
