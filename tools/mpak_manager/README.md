# MPAK Manager

Cross-platform native desktop GUI (Windows, macOS, Linux) for reading, inspecting, validating, and editing Music Pack (`.mpak`) archives per [SPEC.md](../../SPEC.md). Built with **Python** and **PySide6 (Qt 6)** — no Electron, no webviews.

## Features

- **Schema-driven tree & property forms:** Reads `schema/manifest.schema.json`, `schema/sync.schema.json`, and `schema/beats.schema.json` at runtime so schema additions appear automatically.
- **Full MPAK v1 validation:** Validates JSON Schemas, spec rules (`tools/check.py` parity), archive security limits (SPEC §3 & §12), and `sha256` checksums.
- **Spec §11 guardrails:** Auto-computes `sha256` and PDF `pages` on score import/replacement, normalizes `txt`/`abc`/`alphatex` to UTF-8, updates `sync.updatedAt` and `generator`, and prompts for structural/track-link decisions when replacing a score.
- **Preserves extensions:** Unknown and `x-*` fields and extra archive entries are preserved verbatim on round-trip.
- **Native media:** Built-in `QtMultimedia` audio playback for recordings, plus native `QtPdf` / text score preview.

## Install

[Releases](https://github.com/cgarst/MusicPackSpec/releases) tagged `manager-v*` have a notarized DMG for macOS 14 or later (Apple silicon and Intel), a Windows installer (x64 and ARM64, not code signed) and an AppImage (x86_64 and ARM64). On Linux there is also a Flatpak:

```bash
flatpak install https://flatpak.zathu.net/net.zathu.mpakmanager.flatpakref
```

## Run from source

```bash
cd tools/mpak_manager
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
mpak-manager                # or: python -m mpak_manager [path/to/song.mpak]
```

## Test

```bash
PYTHONPATH=tools/mpak_manager QT_QPA_PLATFORM=offscreen tools/mpak_manager/.venv/bin/python -m unittest discover -s tools/mpak_manager/tests -v
```

## Release

`.github/workflows/manager-release.yml` builds every package. To try it without releasing, run it by hand from the Actions tab; the packages are workflow artifacts. To release, set the version in both `mpak_manager/__init__.py` (`APP_VERSION`) and `pyproject.toml`, then push the tag `manager-v<version>`.

Repository secrets:

| Secret | Contents |
|---|---|
| `DEVELOPER_ID_CERTIFICATE_P12` | The "Developer ID Application" certificate and key as `.p12`, base64 |
| `DEVELOPER_ID_CERTIFICATE_PASSWORD` | Password of the `.p12` |
| `ASC_KEY_ID`, `ASC_ISSUER_ID` | App Store Connect API key used for notarization |
| `ASC_KEY_CONTENT` | The text of that key's `.p8` file |
| `FLATPAK_REPO_TOKEN` | Fine-grained token with Contents read/write on `cgarst/zathu-flatpak` |

A tag build fails without the Apple secrets. A manual run without them makes an ad-hoc signed macOS app. The packaging files are in [`packaging/`](packaging); a local build is `pip install -r packaging/requirements.txt && pyinstaller packaging/mpak-manager.spec`.
