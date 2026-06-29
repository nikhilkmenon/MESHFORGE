// MeshForge Electron main process.
// Boots the Python backend sidecar, opens a native window pointed at it, and
// owns all native flashing (serial / SSH) via IPC.
'use strict';

const { app, BrowserWindow, ipcMain } = require('electron');
const path = require('path');
const fs = require('fs');
const { startSidecar, stopSidecar } = require('./sidecar');

// Prefer flashing CLIs bundled under resources/tools/; otherwise fall back to PATH.
function resolveTools() {
  const exe = (n) => (process.platform === 'win32' ? `${n}.exe` : n);
  const toolsDir = app.isPackaged ? path.join(process.resourcesPath, 'tools') : path.join(__dirname, '..', 'vendor', 'tools');
  const pick = (name) => {
    const p = path.join(toolsDir, exe(name));
    return fs.existsSync(p) ? p : name; // bundled path or bare name (PATH lookup)
  };
  return { arduinoCliBin: pick('arduino-cli'), esphomeBin: pick('esphome'), mpremoteBin: pick('mpremote') };
}

let mainWindow = null;
let backendPort = null;

const appRoot = app.getAppPath();

// Broadcast a log line to the renderer's flash console (and the terminal in dev).
function sendLog(line) {
  process.stdout.write(typeof line === 'string' ? line : String(line));
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send('meshforge:log', line);
  }
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 1024,
    minHeight: 680,
    backgroundColor: '#0B0E14',
    title: 'MeshForge',
    show: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  mainWindow.once('ready-to-show', () => mainWindow.show());
  mainWindow.loadURL(`http://127.0.0.1:${backendPort}/`);
}

function showFatal(message) {
  const html = `data:text/html,${encodeURIComponent(
    `<body style="background:#0B0E14;color:#E5E9F0;font-family:system-ui;padding:40px">
       <h2>MeshForge could not start</h2><pre style="white-space:pre-wrap;color:#F08080">${message}</pre>
     </body>`
  )}`;
  if (mainWindow && !mainWindow.isDestroyed()) mainWindow.loadURL(html);
  else { mainWindow = new BrowserWindow({ width: 700, height: 400 }); mainWindow.loadURL(html); }
}

app.whenReady().then(async () => {
  try {
    const { port } = await startSidecar({ appRoot, isPackaged: app.isPackaged, onLog: sendLog });
    backendPort = port;
    createWindow();
  } catch (err) {
    showFatal(String(err && err.stack ? err.stack : err));
  }

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0 && backendPort) createWindow();
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});

app.on('before-quit', stopSidecar);
app.on('will-quit', stopSidecar);

// ----------------------------------------------------------------------------
// IPC: native capabilities exposed to the renderer through preload.js
// ----------------------------------------------------------------------------

// List serial ports for the port picker. serialport is a native module; if it
// isn't built for this Electron yet, fail soft with an empty list + a hint.
ipcMain.handle('meshforge:listPorts', async () => {
  try {
    const { SerialPort } = require('serialport');
    const ports = await SerialPort.list();
    return { ok: true, ports: ports.map((p) => ({ path: p.path, manufacturer: p.manufacturer || '', friendlyName: p.friendlyName || p.path })) };
  } catch (err) {
    return { ok: false, ports: [], error: `serialport unavailable (run "npm run rebuild"): ${err.message}` };
  }
});

// Flash one generated file to one device. `job` carries everything the flasher
// needs: { family, deviceType, target, method, port, host, ssh, filename, code }.
ipcMain.handle('meshforge:flashDevice', async (_evt, job) => {
  const log = (s) => sendLog(s.endsWith('\n') ? s : s + '\n');
  try {
    const flashers = require('./flashers');
    return await flashers.flash({ ...job, ...resolveTools() }, log);
  } catch (err) {
    log(`[flash] ERROR: ${err.message}`);
    return { ok: false, error: err.message };
  }
});

ipcMain.handle('meshforge:env', async () => ({
  platform: process.platform,
  backendPort,
  isPackaged: app.isPackaged,
}));
