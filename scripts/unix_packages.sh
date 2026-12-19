#!/usr/bin/env bash
# Copyright 2026 emirzhan
# SPDX-License-Identifier: LicenseRef-PolyForm-Internal-Use-1.0.0
set -euo pipefail
export QT_QPA_PLATFORM=offscreen
mkdir -p release
if [[ $(uname) == Darwin ]]; then
    dist/DocCheck.app/Contents/MacOS/DocCheck --smoke
    mkdir -p build/disk
    ditto dist/DocCheck.app build/disk/DocCheck.app
    hdiutil create -volname DocCheck -srcfolder build/disk -format UDZO release/DocCheck-macOS.dmg
    hdiutil verify release/DocCheck-macOS.dmg
    hdiutil attach -readonly -nobrowse -mountpoint "$PWD/build/mounted" release/DocCheck-macOS.dmg
    trap 'hdiutil detach "$PWD/build/mounted"' EXIT
    "$PWD/build/mounted/DocCheck.app/Contents/MacOS/DocCheck" --smoke
else
    python scripts/notices.py --appimage-source
    # Use a pinned, verified type-2 runtime and a SquashFS image.
    curl -fLsS --retry 3 https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-x86_64 -o build/runtime
    echo '617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46  build/runtime' | sha256sum -c -
    app=dist/DocCheck
    cp assets/doccheck.png "$app/doccheck.png"
    cp assets/doccheck.png "$app/.DirIcon"
    printf '%s\n' '[Desktop Entry]' 'Name=DocCheck' 'Exec=DocCheck' 'Icon=doccheck' 'Type=Application' 'Categories=Office;' > "$app/DocCheck.desktop"
    ln -s DocCheck "$app/AppRun"
    "$app/AppRun" --smoke
    mksquashfs "$app" build/bundle.sqfs -noappend -comp gzip -quiet
    cat build/runtime build/bundle.sqfs > release/DocCheck-Linux.AppImage
    chmod +x release/DocCheck-Linux.AppImage
    release/DocCheck-Linux.AppImage --appimage-extract-and-run --smoke
fi
