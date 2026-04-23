# ionQRode — QR Generator for ETISCAN

Small Windows desktop app for batch-generating A6 labels with GS1 `/F99`
QR codes for ETIscan scanners. Python + Tkinter, distributed as a single
`.exe` plus an Inno Setup installer.

## Features

- Prefix name + start value + end value → one file per number
- QR payload: `/F99 {prefix} {number} {date}` (GS1 convention for ETIscan boxes)
- Human-readable text printed below the QR code: `{prefix} {number} {date}`
- Output as **PDF** or **PNG**, A6 portrait (105 × 148 mm)
- Optional zero-padding (e.g. `001` instead of `1`)
- Pickable output folder, live preview of payload and label

## Install on Windows

Grab the latest installer from the [GitHub Releases page][releases]
(or from the `ionQRode-installer-*` artifact of the latest successful
[Build Windows installer workflow run][actions]) and run
`ionQRode-Setup-<version>.exe`.

The installer is per-user (no admin required), creates a Start Menu shortcut
and optionally a desktop shortcut.

A portable single-file build (`ionQRode.exe`) is also published alongside each
installer if you prefer not to install.

[releases]: ../../releases
[actions]: ../../actions/workflows/build-windows.yml

## Run from source

```bash
python -m venv .venv
# Windows:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
python main.py
```

> **macOS note:** Homebrew's `python@3.x` is built without Tkinter.
> Install `python-tk@3.x` via Homebrew (`brew install python-tk@3.14`)
> or use the python.org installer — the default macOS Python 3.9 ships
> with the broken Tk 8.5, which renders badly under dark mode.

## Build on Windows (local)

Requires Python 3.10+ (from python.org — bundles Tkinter) and, for the
installer, [Inno Setup 6](https://jrsoftware.org/isinfo.php).

```powershell
# portable .exe only
.\build_windows.ps1

# portable .exe + signed installer
.\build_windows.ps1 -Installer -AppVersion 1.0.0
```

Outputs:

- `dist\ionQRode.exe` — portable single-file executable
- `dist\installer\ionQRode-Setup-<version>.exe` — installer

## Build via GitHub Actions

Workflow file: [`.github/workflows/build-windows.yml`](.github/workflows/build-windows.yml)

Triggers:

- **Push to `main`** or **pull request** → build and upload artifacts
- **Push a tag `vX.Y.Z`** → build and publish as GitHub Release
- **Manual run** (`workflow_dispatch`) → optional version override

Artifacts are available under the workflow run's "Summary" page.
To publish a versioned installer to a release, create and push a tag:

```bash
git tag v1.0.0 && git push origin v1.0.0
```

## QR payload example

Inputs: prefix `Keuco Pallet`, start `1`, end `3`, date `23-4-2026`

Produces three files with these QR payloads:

```
/F99 Keuco Pallet 1 23-4-2026
/F99 Keuco Pallet 2 23-4-2026
/F99 Keuco Pallet 3 23-4-2026
```

The visible text below each QR code is the same string without the `/F99 `
prefix.
