#!/usr/bin/env bash
# Packs dist/MPAK Manager.app into a DMG. With APPLE_SIGNING_IDENTITY, APPLE_API_KEY, APPLE_API_ISSUER and
# APPLE_API_KEY_PATH set, notarizes and staples both the app and the DMG, so each opens offline.
# Usage (from tools/mpak_manager): packaging/macos/make-dmg.sh output.dmg
set -euo pipefail
out=$1
app="dist/MPAK Manager.app"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

notarize=
if [ -n "${APPLE_SIGNING_IDENTITY:-}" ] && [ -n "${APPLE_API_KEY_PATH:-}" ]; then
    : "${APPLE_API_KEY:?}" "${APPLE_API_ISSUER:?}"
    notarize=1
fi

submit() {
    local auth=(--key "$APPLE_API_KEY_PATH" --key-id "$APPLE_API_KEY" --issuer "$APPLE_API_ISSUER")
    local result id status
    result=$(xcrun notarytool submit "$1" "${auth[@]}" --wait --timeout 30m --output-format json)
    echo "$result"
    id=$(printf '%s' "$result" | plutil -extract id raw -)
    status=$(printf '%s' "$result" | plutil -extract status raw -)
    if [ "$status" != Accepted ]; then
        xcrun notarytool log "$id" "${auth[@]}" >&2
        exit 1
    fi
}

codesign --verify --deep --strict "$app"

if [ -n "$notarize" ]; then
    ditto -c -k --keepParent "$app" "$work/app.zip"
    submit "$work/app.zip"
    xcrun stapler staple "$app"
fi

mkdir "$work/dmg"
ditto "$app" "$work/dmg/MPAK Manager.app"
ln -s /Applications "$work/dmg/Applications"
mkdir -p "$(dirname "$out")"
hdiutil create -volname "MPAK Manager" -srcfolder "$work/dmg" -ov -format UDZO "$out"

if [ -n "${APPLE_SIGNING_IDENTITY:-}" ]; then
    codesign --sign "$APPLE_SIGNING_IDENTITY" --timestamp "$out"
fi
if [ -n "$notarize" ]; then
    submit "$out"
    xcrun stapler staple "$out"
    spctl --assess --type execute -vv "$app"
    spctl --assess --type open --context context:primary-signature -vv "$out"
fi
