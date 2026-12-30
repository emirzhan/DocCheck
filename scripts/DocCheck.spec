# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
"""Native bundle. Keep shared libraries replaceable and avoid repackaging the OS."""

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files

root = Path(SPECPATH).parent
sys.path.insert(0, str(root / "src"))
from doccheck import BUILD_VERSION, LICENSE_NAME, VERSION

data = [
    (str(root / f), dest)
    for f, dest in [
        ("assets/fonts", "assets/fonts"), ("assets/doccheck.svg", "assets"),
        ("assets/arrow.svg", "assets"), ("build/notices", "notices"),
        ("templates", "templates"), ("locales", "locales"),
    ]
]
binaries, hidden, options = [], [], {}
data += collect_data_files("pypdfium2")
for name in ("rapidfuzz", "pypdfium2_raw"):
    resources, libs, imports = collect_all(name)
    data.extend(resources)
    binaries.extend(libs)
    hidden.extend(module for module in imports if not module.startswith("rapidfuzz.__pyinstaller"))

if sys.platform == "win32":
    import tesserocr
    from PyInstaller.utils.win32 import versioninfo as vi

    models = Path(sys.prefix) / "tessdata"
    if not models.is_dir():
        models = root / "tessdata"
    for language in ("rus", "eng", "kaz", "osd"):
        data.append((str(models / f"{language}.traineddata"), "tessdata"))
    libs = Path(tesserocr.__file__).parents[1] / "tesserocr.libs"
    binaries.append((str(libs / "*.dll"), "tesserocr.libs"))
    labels = {
        "ProductName": "DocCheck", "FileDescription": "DocCheck",
        "OriginalFilename": "DocCheck.exe", "CompanyName": "emirzhan",
        "FileVersion": BUILD_VERSION, "ProductVersion": BUILD_VERSION,
        "LegalCopyright": "Copyright (c) 2026 emirzhan", "Comments": LICENSE_NAME,
    }
    table = vi.StringTable("040904B0", [vi.StringStruct(k, v) for k, v in labels.items()])
    number, _, candidate = VERSION.partition("-rc.")
    version = (*map(int, number.split(".")), int(candidate or 0))
    options["version"] = vi.VSVersionInfo(
        ffi=vi.FixedFileInfo(filevers=version, prodvers=version),
        kids=[vi.StringFileInfo([table]), vi.VarFileInfo([vi.VarStruct("Translation", [1033, 1200])])],
    )
    options["icon"] = str(root / "assets/doccheck.ico")

a = Analysis(
    [str(root / "src/main.py")], pathex=[str(root / "src")],
    binaries=binaries, datas=data, hiddenimports=hidden,
    excludes=["lxml", "docx", "pytest", "tkinter", "PIL.ImageTk", "PIL._imagingtk",
              "PIL.ImageMath", "PIL._imagingmath",
              "pypdf", "readline", "rlcompleter", "PyInstaller"],
)
for name, _, _ in a.pure:
    if name in {"PIL.ImageMath", "PIL._imagingmath"}:
        raise ValueError(f"Unused Pillow arithmetic module in frozen code: {name}")
    if name.split(".")[0] in {"pytest", "readline", "rlcompleter", "PyInstaller", "tkinter", "docx", "pypdf"}:
        raise ValueError(f"Unexpected frozen module: {name}")
    if name.startswith("rapidfuzz.__pyinstaller"):
        raise ValueError(f"Unexpected packaging test: {name}")
# Installed-wheel manifests include paths and digests for files not shipped in this bundle.
# RapidFuzz's Python modules are already frozen into the PYZ. Omit headers, stubs and hook tests.
a.datas = [
    item for item in a.datas
    if Path(item[0]).name != "RECORD" and Path(item[0]).parts[0] != "rapidfuzz"
]
if sys.platform.startswith("linux"):
    candidates = {name for name, _, _ in a.binaries}
    a.exclude_system_libraries()
    # Desktop X11/Wayland and offscreen only. No remote display server or embedded framebuffer.
    a.binaries = [
        item for item in a.binaries
        if not Path(item[0]).name.startswith(("libQt6Egl", "libqeglfs", "libqlinuxfb.",
                                             "libqminimalegl.", "libqvnc.", "libqvkkhrdisplay."))
    ]
    # Analysis stores the top-level links in datas. Drop only links to excluded binaries.
    excluded = candidates - {name for name, _, _ in a.binaries}
    a.datas = [item for item in a.datas if item[2] != "SYMLINK" or item[1] not in excluded]
if sys.platform == "win32":
    sys.path.insert(0, SPECPATH)
    from ms_runtime import prepare_windows

    a.binaries, notice = prepare_windows(a.binaries, Path(workpath) / "imports")
    a.datas.append(("notices/windows-imports.txt", str(notice), "DATA"))

exe = EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name="DocCheck",
          console=False, upx=False, **options)
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name="DocCheck")
if sys.platform == "darwin":
    app = BUNDLE(
        coll, name="DocCheck.app", icon=str(root / "assets/doccheck.png"),
        bundle_identifier="io.github.emirzhan.doccheck", version=VERSION.split("-")[0],
        info_plist={"NSHumanReadableCopyright": f"Copyright © 2026 emirzhan · {LICENSE_NAME}",
                    "DocCheckBuild": BUILD_VERSION},
    )
