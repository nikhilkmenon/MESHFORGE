// Spawns the Python FastAPI backend (server.py) as a child process and waits
// until it answers HTTP. In dev it runs uvicorn from the repo venv; in a packaged
// build it runs the PyInstaller'd backend exe shipped under resources/backend/.
'use strict';

const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');
const http = require('http');
const net = require('net');

let child = null;

// Ask the OS for a free TCP port by binding to :0 and reading back the assignment.
function findFreePort() {
  return new Promise((resolve, reject) => {
    const srv = net.createServer();
    srv.unref();
    srv.on('error', reject);
    srv.listen(0, '127.0.0.1', () => {
      const { port } = srv.address();
      srv.close(() => resolve(port));
    });
  });
}

// Resolve how to launch the backend: { command, args, cwd }.
function resolveBackend(appRoot, isPackaged, port) {
  if (isPackaged) {
    // PyInstaller build shipped as resources/backend/server(.exe). cwd must hold
    // DATASET/ and index.html, which we also ship under resources/.
    const resources = process.resourcesPath;
    const exe = process.platform === 'win32' ? 'server.exe' : 'server';
    const command = path.join(resources, 'backend', exe);
    return { command, args: [String(port)], cwd: resources };
  }
  // Dev: use the repo virtualenv if present, else fall back to `python3`.
  const venvPython = process.platform === 'win32'
    ? path.join(appRoot, 'venv', 'Scripts', 'python.exe')
    : path.join(appRoot, 'venv', 'bin', 'python');
  const command = fs.existsSync(venvPython) ? venvPython : 'python3';
  const args = ['-m', 'uvicorn', 'server:app', '--host', '127.0.0.1', '--port', String(port)];
  return { command, args, cwd: appRoot };
}

// Poll http://127.0.0.1:<port>/ until it responds or we time out.
function waitForServer(port, timeoutMs = 30000) {
  const deadline = Date.now() + timeoutMs;
  return new Promise((resolve, reject) => {
    const attempt = () => {
      const req = http.get({ host: '127.0.0.1', port, path: '/', timeout: 1500 }, (res) => {
        res.resume();
        resolve();
      });
      req.on('error', retry);
      req.on('timeout', () => { req.destroy(); retry(); });
    };
    const retry = () => {
      if (Date.now() > deadline) return reject(new Error('Backend did not start in time.'));
      setTimeout(attempt, 400);
    };
    attempt();
  });
}

// Start the backend; resolves to { port } once it is serving.
async function startSidecar({ appRoot, isPackaged, onLog }) {
  const port = await findFreePort();
  const { command, args, cwd } = resolveBackend(appRoot, isPackaged, port);

  onLog && onLog(`[sidecar] launching: ${command} ${args.join(' ')} (cwd=${cwd})\n`);

  child = spawn(command, args, {
    cwd,
    env: { ...process.env, PYTHONUNBUFFERED: '1' },
    windowsHide: true,
  });

  child.stdout.on('data', (d) => onLog && onLog(`[backend] ${d}`));
  child.stderr.on('data', (d) => onLog && onLog(`[backend] ${d}`));
  child.on('exit', (code) => onLog && onLog(`[sidecar] backend exited with code ${code}\n`));

  await waitForServer(port);
  onLog && onLog(`[sidecar] backend ready on http://127.0.0.1:${port}\n`);
  return { port };
}

function stopSidecar() {
  if (!child) return;
  try {
    if (process.platform === 'win32') {
      // Kill the whole tree (uvicorn may spawn a reloader/worker).
      spawn('taskkill', ['/pid', String(child.pid), '/T', '/F']);
    } else {
      child.kill('SIGTERM');
    }
  } catch (_) { /* ignore */ }
  child = null;
}

module.exports = { startSidecar, stopSidecar };
