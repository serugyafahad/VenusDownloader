"""Trim a freshly extracted wheel tree in the build folder."""

from pathlib import Path
import shutil, sys

p = Path(sys.argv[1]) / "runtime" / "PySide6"
assert (p / "QtWidgets.pyd").exists()
for f in p.iterdir():
    if f.is_dir() and f.name not in ("plugins", "support"):
        shutil.rmtree(f)
    elif f.is_file() and (
        f.suffix in (".exe", ".lib", ".pyi")
        or f.name in ("opengl32sw.dll", "pyside6qml.abi3.dll")
        or (
            f.name.startswith("Qt")
            and f.stem
            not in (
                "Qt6Core",
                "Qt6Gui",
                "Qt6Network",
                "Qt6Widgets",
                "QtCore",
                "QtGui",
                "QtNetwork",
                "QtWidgets",
            )
        )
    ):
        f.unlink()
for f in (p / "plugins").iterdir():
    if f.is_dir() and f.name not in ("styles", "platforms", "networkinformation"):
        shutil.rmtree(f)
(p.parent / "python313._pth").write_text("python313.zip\n.\n..\n")
