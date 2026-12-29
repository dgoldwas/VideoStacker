# -*- mode: python ; coding: utf-8 -*-
"""Build recipe for the portable folder dist\\VideoStacker. Run it with build.ps1, which first puts the pinned
FFmpeg build in build\\tools. FFmpeg goes in as data so PyInstaller copies it verbatim into _internal\\tools."""
import os

TOOLS = os.path.join(SPECPATH, "build", "tools")
if not os.path.isfile(os.path.join(TOOLS, "ffmpeg.exe")):
    raise SystemExit("build\\tools\\ffmpeg.exe is missing. Run build.ps1.")

datas = [
    (os.path.join(SPECPATH, "assets", "VideoStacker.ico"), "assets"),
    (os.path.join(SPECPATH, "THIRD-PARTY-NOTICES.txt"), "."),
    (os.path.join(SPECPATH, "docs", "HELP.md"), "docs"),
    (TOOLS, "tools"),
]

# Modules the app never imports.
EXCLUDED_MODULES = ["tkinter", "unittest", "pydoc", "PySide6.QtNetwork", "PySide6.QtOpenGL", "PySide6.QtDBus"]

# Qt files the app has no use for: it draws with the raster engine and the built-in Fusion style, and only
# loads a .ico and PNG previews. Update checks use Python's ssl and urllib, not Qt's network stack.
EXCLUDED_BINARIES = (
    "opengl32sw.dll", "d3dcompiler_", "qt6network", "qt6opengl", "qt6pdf", "qt6qml", "qt6quick",
    "qt6virtualkeyboard", "qdirect2d", "qminimal", "qoffscreen", "qmodernwindowsstyle",
)
UNUSED_PLUGIN_FOLDERS = ("/plugins/tls/", "/plugins/networkinformation/", "/plugins/generic/", "/plugins/iconengines/")
KEPT_IMAGE_FORMATS = ("qico.dll",)


def keep_binary(entry):
    name = entry[0].replace("\\", "/").lower()
    if any(part in name.rsplit("/", 1)[-1] for part in EXCLUDED_BINARIES):
        return False
    if any(folder in f"/{name}" for folder in UNUSED_PLUGIN_FOLDERS):
        return False
    if "/plugins/imageformats/" in f"/{name}" and not name.endswith(KEPT_IMAGE_FORMATS):
        return False
    return True


a = Analysis(
    ["videostacker.py"],
    pathex=[SPECPATH],
    datas=datas,
    excludes=EXCLUDED_MODULES,
    noarchive=False,
    optimize=0,
)
a.binaries = [entry for entry in a.binaries if keep_binary(entry)]
# PyInstaller treats the EXEs in tools as binaries and would copy their DLLs a second time, beside the app.
TOOL_FILES = {name.lower() for name in os.listdir(TOOLS)}
a.binaries = [entry for entry in a.binaries if "/" in entry[0].replace("\\", "/") or entry[0].lower() not in TOOL_FILES]
a.datas = [entry for entry in a.datas if "/translations/" not in entry[0].replace("\\", "/").lower()]
pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="VideoStacker", debug=False, strip=False, upx=False,
    console=False, icon=[os.path.join(SPECPATH, "assets", "VideoStacker.ico")],
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="VideoStacker")
