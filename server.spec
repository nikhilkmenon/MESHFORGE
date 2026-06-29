# PyInstaller spec for the MeshForge backend.
# Build on the TARGET OS (PyInstaller does not cross-compile) — i.e. run this on
# Windows to get the Windows server.exe that the Electron app spawns:
#
#   pip install pyinstaller fastapi uvicorn groq
#   pyinstaller server.spec --distpath dist-backend --noconfirm
#
# Produces dist-backend/server/server(.exe). DATASET/ and index.html are NOT
# bundled here — electron-builder ships them next to the exe via extraResources,
# and the sidecar runs the exe with cwd = resources/ so the relative open() calls
# in server.py resolve correctly.

block_cipher = None

a = Analysis(
    ['server.py'],
    pathex=[],
    binaries=[],
    datas=[],
    # uvicorn loads these lazily, so PyInstaller can't see them by default.
    hiddenimports=[
        'uvicorn.logging',
        'uvicorn.loops', 'uvicorn.loops.auto',
        'uvicorn.protocols', 'uvicorn.protocols.http', 'uvicorn.protocols.http.auto',
        'uvicorn.protocols.http.h11_impl',
        'uvicorn.protocols.websockets', 'uvicorn.protocols.websockets.auto',
        'uvicorn.lifespan', 'uvicorn.lifespan.on',
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='server',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='server',
)
