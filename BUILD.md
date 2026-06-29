# Building the MeshForge Windows app

MeshForge ships as an Electron desktop app: a native window whose UI is served by a
bundled Python backend (`server.py`), with real hardware flashing handled in the
Electron main process.

```
MeshForge.exe (Electron)
 ├─ main process (Node)  → spawns the backend, owns flashing (serial / SSH)
 ├─ renderer             → index.html, loaded from the backend at http://127.0.0.1:<port>/
 └─ backend (sidecar)    → PyInstaller build of server.py (FastAPI + Groq)
```

## 1. Run in development (any OS)

```bash
python -m venv venv && venv/bin/pip install -r requirements.txt   # Windows: venv\Scripts\pip
npm install
npm run rebuild        # rebuild the serialport native module against Electron
export GROQ_API_KEY=...        # Windows: set GROQ_API_KEY=...   (or keep the local "API KEY" file)
npm run dev
```

Electron starts, spawns `uvicorn server:app` from the venv on a free port, waits for it,
and opens the window. Serial ports and SSH deploy work live (with hardware attached).

## 2. Build the installer — **must run on Windows**

PyInstaller does not cross-compile, and the `serialport` native binary is platform
specific, so the Windows installer is built on a Windows machine.

```powershell
# a) Backend → standalone exe (dist-backend/server/server.exe)
pip install pyinstaller fastapi uvicorn groq
pyinstaller server.spec --distpath dist-backend --noconfirm

# b) Flashing CLIs → vendor/tools/ (bundled and preferred over PATH at runtime)
#    - arduino-cli.exe   : https://arduino.github.io/arduino-cli/  (then `arduino-cli core install arduino:avr`)
#    - esphome.exe       : `pip install esphome` then PyInstaller it, or ship a portable Python
#    - mpremote.exe      : optional, for Raspberry Pi Pico (MicroPython)
mkdir vendor\tools   # place the three exes here (any you omit will fall back to PATH)

# c) Node deps + native rebuild + installer
npm install
npm run rebuild
npm run build         # electron-builder → dist/MeshForge-Setup.exe
```

`electron-builder` (config in `package.json`) bundles via `extraResources`:
`dist-backend/server` → `resources/backend/`, plus `DATASET/`, `index.html`, and
`vendor/tools/`. The sidecar runs `resources/backend/server.exe <port>` with
`cwd = resources/`, so `server.py`'s relative `open("index.html")` /
`open("DATASET/...")` resolve correctly.

## 3. Runtime requirements on the end-user machine

- **USB serial drivers** for the board's USB-UART chip — commonly **CP210x** (Silicon Labs)
  or **CH340/CH341** (WCH). Without them the board won't appear in the Serial Port list.
- **Network** for the Groq API calls (analyse / generate code). The Groq key is read from
  the `GROQ_API_KEY` environment variable (preferred) or a local `API KEY` file — it is
  **not** shipped in the installer.
- ESP32 flashing via ESPHome downloads PlatformIO toolchains (~hundreds of MB) on first use.

## Known follow-ups
- **Offline UI:** `index.html` still loads Tailwind from `cdn.tailwindcss.com`, so styling
  needs internet. Vendor a local Tailwind build and serve it from the backend for full
  offline use.
- **First-run key entry:** add a settings dialog that stores `GROQ_API_KEY` in Electron
  `userData` instead of requiring an env var.
