#!/usr/bin/env bash
# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
# Inspect an archived image supplied locally. Never modify the original.
set -euo pipefail
export QT_QPA_PLATFORM=offscreen
image=$(realpath "${1:?Supply the archived AppImage path}")
review=$(mktemp -d)
cd "$review"
cp "$image" old.AppImage
echo '8c3a96f1883adec2978994d38159d498db4efc99d85fde44eb6be1b5bb23aa41  old.AppImage' | sha256sum -c -
chmod +x old.AppImage
./old.AppImage --appimage-extract >/dev/null
lib=squashfs-root/_internal
ext="$lib/python3.13/lib-dynload/readline.cpython-313-x86_64-linux-gnu.so"
sha256sum "$lib/libreadline.so.8" "$ext"
readelf -d "$ext" | grep NEEDED
check_trace() {
    grep -m1 'calling init: .*libpython3' "$1"
    if grep -i readline "$1"; then
        echo "Readline reference during $1" >&2
        exit 1
    fi
    echo "$1: smoke passed and no Readline loaded"
}
LD_DEBUG=libs ./old.AppImage --appimage-extract-and-run --smoke 2>original.trace
check_trace original.trace
mv "$lib/libreadline.so.8" "$ext" .
LD_DEBUG=libs ./squashfs-root/AppRun --smoke 2>isolated.trace
check_trace isolated.trace
