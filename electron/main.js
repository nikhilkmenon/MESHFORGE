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

// --- Shared SSH helpers -----------------------------------------------------
// Build connect options that offer password + local keys + agent + keyboard-
// interactive, so we authenticate against whatever method the Pi's sshd accepts.
function sshConnectOpts({ host, username, password, port = 22, readyTimeout = 15000 }) {
  const opts = { host, port, username, readyTimeout, tryKeyboard: true };
  if (password) opts.password = password;
  const keys = [];
  const dir = path.join(os.homedir(), '.ssh');
  for (const n of ['id_ed25519', 'id_rsa', 'id_ecdsa']) {
    const p = path.join(dir, n);
    try { if (fs.existsSync(p)) keys.push(fs.readFileSync(p)); } catch (_) {}
  }
  if (keys.length) opts.privateKey = keys;
  if (process.env.SSH_AUTH_SOCK) opts.agent = process.env.SSH_AUTH_SOCK;
  return opts;
}

// Answer keyboard-interactive prompts with the password. Many Raspberry Pi OS
// sshd configs only offer keyboard-interactive (not the plain `password` method),
// which is what causes "All configured authentication methods failed".
function attachKeyboardInteractive(conn, password) {
  conn.on('keyboard-interactive', (_name, _instr, _lang, prompts, finish) => {
    finish(prompts.map(() => password || ''));
  });
}

// Single-quote a value for safe use inside a remote shell command.
function shq(s) {
  return `'${String(s == null ? '' : s).replace(/'/g, `'\\''`)}'`;
}

// Service names / usernames are interpolated into remote commands — reject anything
// that isn't a plain identifier so it can't smuggle in shell metacharacters.
const SAFE_NAME = /^[A-Za-z0-9._-]+$/;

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
    attachKeyboardInteractive(conn, password);
    conn.connect(sshConnectOpts({ host, username, password }));
  });
});

let activeLogConn = null;

ipcMain.handle('meshforge:stopPiLogs', () => {
  if (activeLogConn) {
    activeLogConn.end();
    activeLogConn = null;
  }
});

// Send MQTT message via SSH and Docker Exec
ipcMain.handle('meshforge:sendMqttMessage', async (_evt, creds) => {
  const { host, username, password, serviceName, topic, message } = creds || {};
  if (!host || !username || !serviceName || !topic || !message) return { ok: false, error: 'Missing details' };
  if (!SAFE_NAME.test(serviceName)) return { ok: false, error: 'Invalid service name' };

  const { Client } = require('ssh2');
  const conn = new Client();

  return await new Promise((resolve) => {
    conn.on('ready', () => {
      // Run everything under ONE sudo shell (password piped once) and pass the
      // service/topic/message as positional args so they can't inject shell code.
      const script = 'CID=$(docker ps -q -f name="${1}_mqtt" | head -n1); ' +
        '[ -n "$CID" ] && docker exec "$CID" mosquitto_pub -t "$2" -m "$3" || echo "mqtt container not running"';
      const execCmd = `sudo -S -p '' sh -c ${shq(script)} mqtt ${shq(serviceName)} ${shq(topic)} ${shq(message)}`;
      conn.exec(execCmd, (err, stream) => {
        if (err) {
          conn.end();
          return resolve({ ok: false, error: err.message });
        }
        if (password) stream.write(password + '\n');

        let out = '';
        stream.on('data', d => out += d.toString());
        stream.stderr.on('data', d => out += d.toString());
        stream.on('close', (code) => {
          conn.end();
          if (code !== 0 || /not running/.test(out)) return resolve({ ok: false, error: `Command failed: ${out.trim() || 'exit ' + code}` });
          resolve({ ok: true });
        });
      });
    });
    conn.on('error', (e) => resolve({ ok: false, error: e.message }));
    attachKeyboardInteractive(conn, password);
    conn.connect(sshConnectOpts({ host, username, password, readyTimeout: 10000 }));
  });
});

ipcMain.handle('meshforge:viewPiLogs', async (_evt, creds) => {
  const { host, username, password, serviceName, isSwarm } = creds || {};
  if (!host || !username || !serviceName) return { ok: false, error: 'Missing details' };
  if (!SAFE_NAME.test(serviceName)) return { ok: false, error: 'Invalid service name' };

  if (activeLogConn) {
    activeLogConn.end();
    activeLogConn = null;
  }

  const { Client } = require('ssh2');
  const conn = new Client();
  activeLogConn = conn;

  return await new Promise((resolve) => {
    conn.on('ready', () => {
      const logCmd = isSwarm 
        ? `sudo -S -p '' docker service logs -f ${serviceName}_compute`
        : `sudo -S -p '' journalctl -u ${serviceName} -f`;
        
      conn.exec(logCmd, (err, stream) => {
        if (err) {
          sendLog(`[pi] failed to start journalctl: ${err.message}\n`);
          return resolve({ ok: false, error: err.message });
        }
        if (password) stream.write(password + '\n');
        sendLog(`[pi] Streaming logs for ${serviceName} from ${host}...\n`);
        stream.on('data', (d) => sendLog(d.toString()));
        stream.stderr.on('data', (d) => sendLog(d.toString()));
        stream.on('close', () => {
          sendLog(`[pi] Log stream closed.\n`);
          if (activeLogConn === conn) activeLogConn = null;
        });
        resolve({ ok: true });
      });
    });
    conn.on('error', (e) => {
      sendLog(`[pi] SSH error: ${e.message}\n`);
      if (activeLogConn === conn) activeLogConn = null;
      resolve({ ok: false, error: e.message });
    });

    attachKeyboardInteractive(conn, password);
    conn.connect(sshConnectOpts({ host, username, password }));
  });
});

ipcMain.handle('meshforge:getSwarmStatus', async (_evt, creds) => {
  const { host, username, password, serviceName } = creds || {};
  if (!host || !username || !serviceName) return { ok: false, error: 'Missing details' };
  if (!SAFE_NAME.test(serviceName) || !SAFE_NAME.test(username)) return { ok: false, error: 'Invalid service name or username' };

  return await new Promise((resolve) => {
    const { Client } = require('ssh2');
    const conn = new Client();
    
    conn.on('ready', () => {
      // The autoscaler.log contains strings like: 
      // "[Autoscaler] Avg CPU for svc: 45.2% | Avg Mem: 12.5% across 3 replicas"
      const cmd = `sudo -S -p '' tail -n 20 /home/${username}/${serviceName}/autoscaler.log | grep 'Avg CPU' | tail -n 1`;
      conn.exec(cmd, (err, stream) => {
        if (err) { conn.end(); return resolve({ ok: false, error: err.message }); }
        
        let out = '';
        if (password) stream.write(password + '\n');
        
        stream.on('data', (d) => { out += d.toString(); });
        stream.on('close', () => {
          conn.end();
          const match = out.match(/([\d\.]+)%\s+\|\s+Avg\s+Mem:\s+([\d\.]+)%\s+across\s+(\d+)\s+replicas/);
          if (match) {
            resolve({ ok: true, cpu: parseFloat(match[1]), mem: parseFloat(match[2]), replicas: parseInt(match[3], 10) });
          } else {
            // fallback for old logs without RAM
            const matchOld = out.match(/([\d\.]+)%\s+across\s+(\d+)\s+replicas/);
            if (matchOld) {
              resolve({ ok: true, cpu: parseFloat(matchOld[1]), mem: 0, replicas: parseInt(matchOld[2], 10) });
            } else {
              resolve({ ok: true, cpu: 0, mem: 0, replicas: 1, raw: out }); // Default if no logs yet
            }
          }
        });
      });
    });
    
    conn.on('error', (e) => resolve({ ok: false, error: e.message }));

    attachKeyboardInteractive(conn, password);
    conn.connect(sshConnectOpts({ host, username, password, readyTimeout: 5000 }));
  });
});

// ----------------------------------------------------------------------------
// Live swarm monitor: ONE persistent SSH connection runs a remote loop that
// emits real-time CPU% (from /proc/stat) and the running compute-replica count
// every ~2s, streamed to the renderer via 'meshforge:swarmStatus'. This replaces
// the reconnect-every-5s poll so the core status is always live.
// ----------------------------------------------------------------------------
let swarmMonitorConn = null;

function stopSwarmMonitor() {
  if (swarmMonitorConn) {
    try { swarmMonitorConn.end(); } catch (_) {}
    swarmMonitorConn = null;
  }
}
ipcMain.handle('meshforge:stopSwarmMonitor', () => { stopSwarmMonitor(); return { ok: true }; });

ipcMain.handle('meshforge:startSwarmMonitor', async (_evt, creds) => {
  const { host, username, password, serviceName } = creds || {};
  if (!host || !username || !serviceName) return { ok: false, error: 'Missing details' };
  if (!SAFE_NAME.test(serviceName)) return { ok: false, error: 'Invalid service name' };

  stopSwarmMonitor();
  const { Client } = require('ssh2');
  const conn = new Client();
  swarmMonitorConn = conn;

  // Runs as root (single sudo). CPU% = 100 - idle-delta over 1s from /proc/stat.
  // `echo` to a broken pipe (client disconnected) raises SIGPIPE and ends the loop,
  // so it cleans itself up when we close the connection.
  const loop =
    'svc="$1"; while true; do ' +
    'read -r _ u ni sy idl rest < /proc/stat 2>/dev/null || break; a=$((u+ni+sy+idl)); ai=$idl; sleep 1; ' +
    'read -r _ u ni sy idl rest < /proc/stat 2>/dev/null || break; b=$((u+ni+sy+idl)); bi=$idl; ' +
    'd=$((b-a)); [ "$d" -le 0 ] && d=1; cpu=$(( (100*(d-(bi-ai)))/d )); ' +
    'rep=$(docker ps -q -f "name=${svc}_compute" 2>/dev/null | wc -l | tr -d " "); [ -z "$rep" ] && rep=0; ' +
    'echo "MFSTATUS|cpu=${cpu}|rep=${rep}|cores=$(nproc 2>/dev/null || echo 0)"; sleep 1; done';

  return await new Promise((resolve) => {
    let resolved = false;
    const finish = (v) => { if (!resolved) { resolved = true; resolve(v); } };
    conn.on('ready', () => {
      const cmd = `sudo -S -p '' sh -c ${shq(loop)} mfmon ${shq(serviceName)}`;
      conn.exec(cmd, (err, stream) => {
        if (err) { stopSwarmMonitor(); return finish({ ok: false, error: err.message }); }
        if (password) stream.write(password + '\n');
        let buf = '';
        stream.on('data', (d) => {
          buf += d.toString();
          let nl;
          while ((nl = buf.indexOf('\n')) >= 0) {
            const line = buf.slice(0, nl); buf = buf.slice(nl + 1);
            const m = line.match(/MFSTATUS\|cpu=(-?\d+)\|rep=(\d+)\|cores=(\d+)/);
            if (m && mainWindow && !mainWindow.isDestroyed()) {
              mainWindow.webContents.send('meshforge:swarmStatus', {
                cpu: Math.max(0, Math.min(100, parseInt(m[1], 10))),
                replicas: parseInt(m[2], 10),
                cores: parseInt(m[3], 10),
              });
            }
          }
        });
        stream.stderr.on('data', () => {}); // ignore sudo prompt noise
        stream.on('close', () => { if (swarmMonitorConn === conn) swarmMonitorConn = null; });
        finish({ ok: true });
      });
    });
    conn.on('error', (e) => { if (swarmMonitorConn === conn) swarmMonitorConn = null; finish({ ok: false, error: e.message }); });
    attachKeyboardInteractive(conn, password);
    conn.connect(sshConnectOpts({ host, username, password }));
  });
});
