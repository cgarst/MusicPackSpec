#!/usr/bin/env bash
# Turns the PyInstaller output in dist/mpak-manager into an AppImage.
# Usage (from tools/mpak_manager): packaging/linux/build-appimage.sh output.AppImage
set -euo pipefail
out=$(realpath -m "$1")
arch=$(uname -m)
case "$arch" in
    x86_64) sum=ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0 ;;
    aarch64) sum=f0837e7448a0c1e4e650a93bb3e85802546e60654ef287576f46c71c126a9158 ;;
    *) echo "unsupported architecture: $arch" >&2; exit 1 ;;
esac

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
curl -fsSLo "$work/appimagetool" "https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-$arch.AppImage"
echo "$sum  $work/appimagetool" | sha256sum -c -
chmod +x "$work/appimagetool"

dir="$work/AppDir"
id=net.zathu.mpakmanager
mkdir -p "$dir/usr/lib" "$dir/usr/share/applications" "$dir/usr/share/metainfo" "$dir/usr/share/icons/hicolor/512x512/apps"
cp -a dist/mpak-manager "$dir/usr/lib/mpak-manager"
ln -s usr/lib/mpak-manager/mpak-manager "$dir/AppRun"
cp "packaging/linux/$id.desktop" "$dir/$id.desktop"
cp "packaging/linux/$id.desktop" "$dir/usr/share/applications/$id.desktop"
version=$(sed -n 's/^APP_VERSION = "\(.*\)"/\1/p' mpak_manager/__init__.py)
sed "s/@VERSION@/$version/;s/@DATE@/$(date -u +%F)/" "packaging/linux/$id.metainfo.xml" > "$dir/usr/share/metainfo/$id.appdata.xml"
cp packaging/icons/icon.png "$dir/$id.png"
cp packaging/icons/icon.png "$dir/usr/share/icons/hicolor/512x512/apps/$id.png"

mkdir -p "$(dirname "$out")"
# Extract-and-run: CI runners have no FUSE for the tool's own AppImage.
ARCH="$arch" APPIMAGE_EXTRACT_AND_RUN=1 "$work/appimagetool" --no-appstream "$dir" "$out"
