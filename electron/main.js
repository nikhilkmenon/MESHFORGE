// MeshForge Electron main process.
// Boots the Python backend sidecar, opens a native window pointed at it, and
// owns all native flashing (serial / SSH) via IPC.
'use strict';

const { app, BrowserWindow, ipcMain } = require('electron');
const path = require('path');
const fs = require('fs');
const os = require('os');
const dns = require('dns');
const net = require('net');
const { execFile } = require('child_process');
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

// ----------------------------------------------------------------------------
// Add-Pi wizard: discover Pis on the LAN, then set one up over SSH.
// ----------------------------------------------------------------------------

// True if a TCP connection to host:port opens within `timeout` ms.
function tcpProbe(host, port, timeout) {
  return new Promise((resolve) => {
    const sock = new net.Socket();
    let settled = false;
    const done = (ok) => { if (settled) return; settled = true; sock.destroy(); resolve(ok); };
    sock.setTimeout(timeout);
    sock.once('connect', () => done(true));
    sock.once('timeout', () => done(false));
    sock.once('error', () => done(false));
    sock.connect(port, host);
  });
}

// First non-internal IPv4 /24 base, e.g. "192.168.1.".
function localSubnetBase() {
  const ifs = os.networkInterfaces();
  for (const name of Object.keys(ifs)) {
    for (const ni of ifs[name] || []) {
      if (ni.family === 'IPv4' && !ni.internal) {
        const p = ni.address.split('.');
        if (p.length === 4) return p.slice(0, 3).join('.') + '.';
      }
    }
  }
  return null;
}

// mDNS first (resolve common Pi hostnames via the system resolver), then a
// bounded port-22 sweep of the local /24.
ipcMain.handle('meshforge:scanNetwork', async () => {
  const found = new Map(); // ip -> { ip, hostname, source }
  try {
    for (const name of ['raspberrypi.local', 'raspberrypi', 'pi.local']) {
      try {
        const { address } = await dns.promises.lookup(name, { family: 4 });
        if (address && await tcpProbe(address, 22, 800)) found.set(address, { ip: address, hostname: name, source: 'mdns' });
      } catch (_) { /* name not resolvable — fine */ }
    }

    const base = localSubnetBase();
    if (base) {
      const hosts = [];
      for (let i = 1; i <= 254; i++) hosts.push(base + i);
      let idx = 0;
      const worker = async () => {
        while (idx < hosts.length) {
          const h = hosts[idx++];
          if (found.has(h)) continue;
          if (await tcpProbe(h, 22, 400)) {
            let hostname = '';
            try { hostname = (await dns.promises.reverse(h))[0] || ''; } catch (_) {}
            found.set(h, { ip: h, hostname, source: 'scan' });
          }
        }
      };
      await Promise.all(Array.from({ length: 64 }, worker)); // 64-way concurrency
    }

    const list = Array.from(found.values());
    const isPi = (x) => /(rasp|pi\b)/i.test(x.hostname || '');
    list.sort((a, b) => (isPi(b) - isPi(a)) || a.ip.localeCompare(b.ip, undefined, { numeric: true }));
    return { ok: true, candidates: list, subnet: base };
  } catch (err) {
    return { ok: false, candidates: [], error: err.message };
  }
});

// Run a command over an open ssh2 connection, capturing combined output.
function execOverSsh(conn, cmd) {
  return new Promise((resolve) => {
    conn.exec(cmd, (err, stream) => {
      if (err) return resolve({ ok: false, out: '', error: err.message });
      let out = '';
      stream.on('data', (d) => { out += d.toString(); });
      stream.stderr.on('data', (d) => { out += d.toString(); });
      stream.on('close', (code) => resolve({ ok: code === 0, out, code }));
    });
  });
}

// Reuse a local public key, else generate one with ssh-keygen. Returns the
// public-key string (OpenSSH format) or null if none could be produced.
function ensureLocalPubKey() {
  return new Promise((resolve) => {
    const dir = path.join(os.homedir(), '.ssh');
    for (const n of ['id_ed25519.pub', 'id_rsa.pub', 'id_ecdsa.pub']) {
      const p = path.join(dir, n);
      try { if (fs.existsSync(p)) return resolve(fs.readFileSync(p, 'utf8').trim()); } catch (_) {}
    }
    try { fs.mkdirSync(dir, { recursive: true }); } catch (_) {}
    const keyPath = path.join(dir, 'id_ed25519');
    execFile('ssh-keygen', ['-t', 'ed25519', '-N', '', '-f', keyPath], (err) => {
      if (err) return resolve(null); // ssh-keygen missing — caller falls back to password
      try { resolve(fs.readFileSync(keyPath + '.pub', 'utf8').trim()); } catch (_) { resolve(null); }
    });
  });
}

ipcMain.handle('meshforge:setupPi', async (_evt, creds) => {
  const { host, username, password } = creds || {};
  if (!host || !username) return { ok: false, steps: [{ label: 'Check details', ok: false, detail: 'Host and username are required.' }] };

  const pubkey = await ensureLocalPubKey();
  const { Client } = require('ssh2');

  return await new Promise((resolve) => {
    const steps = [];
    const conn = new Client();
    conn.on('ready', async () => {
      steps.push({ label: 'Connected to your Pi', ok: true, detail: `${username}@${host}` });

      if (pubkey) {
        const safe = pubkey.replace(/'/g, "'\\''");
        const r = await execOverSsh(conn,
          `mkdir -p ~/.ssh && chmod 700 ~/.ssh && touch ~/.ssh/authorized_keys && ` +
          `grep -qxF '${safe}' ~/.ssh/authorized_keys || echo '${safe}' >> ~/.ssh/authorized_keys && ` +
          `chmod 600 ~/.ssh/authorized_keys && echo OK`);
        steps.push({ label: 'Set up password-free login', ok: r.ok, detail: r.ok ? 'SSH key installed — you won’t need the password again' : 'could not install key' });
      } else {
        steps.push({ label: 'Set up password-free login', ok: false, detail: 'skipped — no SSH key available' });
      }

      let r = await execOverSsh(conn, 'python3 --version');
      steps.push({ label: 'Checked Python 3 is installed', ok: r.ok, detail: (r.out || '').trim() || (r.ok ? '' : 'python3 not found') });

      r = await execOverSsh(conn, 'mkdir -p ~/meshforge && echo OK');
      steps.push({ label: 'Created the MeshForge folder', ok: r.ok, detail: '~/meshforge' });

      conn.end();
      // Connection + folder are required; the key step is best-effort.
      const required = steps.filter((s) => !/password-free/.test(s.label));
      resolve({ ok: required.every((s) => s.ok), steps, keyInstalled: !!pubkey });
    });
    conn.on('error', (e) => {
      steps.push({ label: 'Connected to your Pi', ok: false, detail: e.message });
      resolve({ ok: false, steps, keyInstalled: false });
    });
    conn.connect({ host, port: 22, username, password, readyTimeout: 15000 });
  });
});
