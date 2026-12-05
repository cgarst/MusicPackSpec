# PyInstaller build of MPAK Manager (a one-directory app, and a .app bundle on macOS).
# Run from tools/mpak_manager:  pyinstaller packaging/mpak-manager.spec
# On macOS, APPLE_SIGNING_IDENTITY signs every binary with the hardened runtime; unset gives an ad-hoc signature.
import os
import re
import sys
from pathlib import Path

PACKAGING = Path(SPECPATH)
PROJECT = PACKAGING.parent
REPO = PROJECT.parents[1]
APP_NAME = "MPAK Manager"
VERSION = re.search(r'APP_VERSION = "([^"]+)"', (PROJECT / "mpak_manager/__init__.py").read_text(encoding="utf-8"))[1]

MAC = sys.platform == "darwin"
WINDOWS = sys.platform == "win32"
identity = os.environ.get("APPLE_SIGNING_IDENTITY") or None
# The executable name has no spaces on Linux, where it is typed in a shell.
exe_name = APP_NAME if MAC or WINDOWS else "mpak-manager"

a = Analysis(
    [str(PACKAGING / "entry.py")],
    pathex=[str(PROJECT)],
    # schema_utils.find_schema_dir() finds this copy by walking up from the package.
    datas=[(str(f), "schema") for f in sorted((REPO / "schema").glob("*.schema.json"))],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    exclude_binaries=True,
    name=exe_name,
    console=False,
    icon=str(PACKAGING / "icons" / ("icon.icns" if MAC else "icon.ico")) if MAC or WINDOWS else None,
    codesign_identity=identity,
    entitlements_file=str(PACKAGING / "macos/entitlements.plist") if MAC else None,
)
coll = COLLECT(exe, a.binaries, a.datas, name=exe_name)

if MAC:
    app = BUNDLE(
        coll,
        name=f"{APP_NAME}.app",
        icon=str(PACKAGING / "icons/icon.icns"),
        bundle_identifier="net.zathu.mpakmanager",
        version=VERSION,
        info_plist={
            "CFBundleVersion": VERSION,
            "LSMinimumSystemVersion": "14.0",
            "NSHighResolutionCapable": True,
            # "Alternate": offer to open .mpak files without taking them from a player such as MajesticTab.
            "CFBundleDocumentTypes": [
                {
                    "CFBundleTypeName": "Music Pack",
                    "CFBundleTypeRole": "Editor",
                    "LSHandlerRank": "Alternate",
                    "LSItemContentTypes": ["net.zathu.mpak"],
                }
            ],
            "UTImportedTypeDeclarations": [
                {
                    "UTTypeIdentifier": "net.zathu.mpak",
                    "UTTypeDescription": "Music Pack",
                    "UTTypeConformsTo": ["public.zip-archive"],
                    "UTTypeTagSpecification": {
                        "public.filename-extension": ["mpak"],
                        "public.mime-type": "application/vnd.mpak+zip",
                    },
                }
            ],
        },
    )
