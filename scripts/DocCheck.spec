# Copyright 2026 emirzhan
# SPDX-License-Identifier: LicenseRef-PolyForm-Internal-Use-1.0.0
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
    hidden.extend(imports)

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
    version = (*map(int, VERSION.split("-")[0].split(".")), 0)
    options["version"] = vi.VSVersionInfo(
        ffi=vi.FixedFileInfo(filevers=version, prodvers=version),
        kids=[vi.StringFileInfo([table]), vi.VarFileInfo([vi.VarStruct("Translation", [1033, 1200])])],
    )
    options["icon"] = str(root / "assets/doccheck.ico")

a = Analysis(
    [str(root / "src/main.py")], pathex=[str(root / "src")],
    binaries=binaries, datas=data, hiddenimports=hidden,
    excludes=["lxml", "docx", "pytest", "tkinter", "pypdf", "readline", "rlcompleter"],
)
if sys.platform.startswith("linux"):
    a.exclude_system_libraries()
if sys.platform == "win32":
    # Windows 10+ supplies UCRT. Do not pick up API-set DLLs from unrelated local applications.
    a.binaries = [
        item for item in a.binaries
        if Path(item[0]).name.lower() != "ucrtbase.dll"
        and not Path(item[0]).name.lower().startswith("api-ms-win-")
    ]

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
