# PyInstaller specification for the Windows desktop build.
# Build from the repository root with:
#   pyinstaller packaging/ExamPro.spec --clean --noconfirm
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules


# PyInstaller exposes SPECPATH as the directory containing this spec file.
PROJECT_ROOT = Path(SPECPATH).resolve().parent

# Runtime assets are read from paths derived from app/config.py, so preserve
# the repository layout inside the frozen application directory.
datas = [
    (str(PROJECT_ROOT / "data" / "sample_data"), "data/sample_data"),
    (str(PROJECT_ROOT / "assets"), "assets"),
]
datas += collect_data_files("qtawesome", include_py_files=False)
hiddenimports = collect_submodules("qtawesome")

analysis = Analysis(
    [str(PROJECT_ROOT / "main.py")],
    pathex=[str(PROJECT_ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter"],
    noarchive=False,
)

pyz = PYZ(analysis.pure)

# One-file, windowed executable: users can run ExamPro.exe without opening a
# console or installing Python. SQLite data remains in the user's profile
# under ~/.exampro, not inside the temporary PyInstaller extraction folder.
exe = EXE(
    pyz,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    [],
    name="ExamPro",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)
