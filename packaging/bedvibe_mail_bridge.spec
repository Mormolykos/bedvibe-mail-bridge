# PyInstaller spec for the BedVibe Mail Bridge desktop GUI.
# Build from the project root:   pyinstaller packaging/bedvibe_mail_bridge.spec
#
# NOTE: this packages the GUI (run_app.py). The MCP bridge is packaged separately
# (see packaging/PACKAGING.md) so AI clients can launch it as its own small exe.
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

# app_config.json carries YOUR Google Desktop client_id and is bundled with the app.
# (It is gitignored; it must exist on the build machine.)
_datas = []
_cfg = os.path.join(ROOT, "app_config.json")
if os.path.exists(_cfg):
    _datas.append((_cfg, "."))

a = Analysis(
    [os.path.join(ROOT, "run_app.py")],
    pathex=[ROOT],
    binaries=[],
    datas=_datas,
    hiddenimports=["win32crypt", "win32timezone"],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="BedVibeMailBridge",
    console=False,            # windowed GUI
    icon=None,
)
coll = COLLECT(
    exe, a.binaries, a.datas,
    name="BedVibeMailBridge",   # dist/BedVibeMailBridge/
)
