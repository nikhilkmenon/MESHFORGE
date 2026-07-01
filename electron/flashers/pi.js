// Raspberry Pi / Linux flasher: SFTP the generated Python program to the device,
// install a systemd unit, and (re)start it over SSH.
'use strict';

const fs = require('fs');
const os = require('os');
const path = require('path');
const { Client } = require('ssh2');

// Run a command over SSH. If `stdin` is given it is written to the remote
// process (used to answer `sudo -S` password prompts non-interactively).
function execSSH(conn, cmd, log, stdin) {
  return new Promise((resolve) => {
    conn.exec(cmd, (err, stream) => {
      if (err) { log(`[pi] exec error: ${err.message}`); return resolve({ ok: false, error: err.message }); }
      stream.on('data', (d) => log(d.toString()));
      stream.stderr.on('data', (d) => log(d.toString()));
      stream.on('close', (code) => resolve({ ok: code === 0, code }));
      if (stdin !== undefined) stream.write(stdin);
    });
  });
}

// Load a default SSH private key from ~/.ssh when no password is supplied, so
// key-based Pi/Linux logins work out of the box.
function defaultPrivateKey(log) {
  for (const name of ['id_ed25519', 'id_rsa', 'id_ecdsa']) {
    const p = path.join(os.homedir(), '.ssh', name);
    try {
      if (fs.existsSync(p)) { log(`[pi] using SSH key ~/.ssh/${name}`); return fs.readFileSync(p); }
    } catch (_) { /* ignore unreadable keys */ }
  }
  return null;
}

function putFile(conn, content, remotePath, log) {
  return new Promise((resolve) => {
    conn.sftp((err, sftp) => {
      if (err) { log(`[pi] sftp error: ${err.message}`); return resolve({ ok: false, error: err.message }); }
      const ws = sftp.createWriteStream(remotePath);
      ws.on('close', () => { log(`[pi] uploaded → ${remotePath}`); resolve({ ok: true }); });
      ws.on('error', (e) => { log(`[pi] upload error: ${e.message}`); resolve({ ok: false, error: e.message }); });
      ws.end(content);
    });
  });
}

function flash(job, log) {
  return new Promise((resolve) => {
    const host = job.host;
    const ssh = job.ssh || {};
    if (!host) return resolve({ ok: false, error: 'No host/IP set for this device (set it in the device config panel).' });
    if (!ssh.username) return resolve({ ok: false, error: 'SSH username is required to deploy to the Pi/Linux node.' });

    const user = ssh.username;
    const filename = job.filename || 'meshforge_app.py';
    const serviceName = `meshforge-${(job.deviceId || 'app').replace(/[^a-zA-Z0-9_-]/g, '')}`;
    const remotePath = `/home/${user}/${filename}`;
    const unit = [
      '[Unit]',
      'Description=MeshForge deployed program',
      'After=network.target',
      '',
      '[Service]',
      `User=${user}`,
      `ExecStart=/usr/bin/python3 ${remotePath}`,
      'Restart=always',
      '',
      '[Install]',
      'WantedBy=multi-user.target',
      '',
    ].join('\n');

    const conn = new Client();
    conn.on('ready', async () => {
      log(`[pi] connected to ${user}@${host}`);

      // Back up any existing deployment first so the user can roll back.
      await execSSH(conn,
        `if [ -f ${remotePath} ]; then cp -f ${remotePath} ${remotePath}.bak && echo "[pi] backed up existing ${filename} -> ${filename}.bak"; else echo "[pi] no existing file to back up"; fi`,
        log);

      let r = await putFile(conn, job.code || '', remotePath, log);
      if (!r.ok) { conn.end(); return resolve(r); }

      r = await putFile(conn, unit, `/tmp/${serviceName}.service`, log);
      if (!r.ok) { conn.end(); return resolve(r); }

      // `sudo -S -p ''` reads the password from stdin (which we feed below), so
      // installs work even when the Pi's sudo requires a password and there is no
      // TTY. With passwordless sudo the piped password is simply ignored.
      const S = "sudo -S -p '' ";
      const cmd =
        `${S}mv /tmp/${serviceName}.service /etc/systemd/system/${serviceName}.service && ` +
        `${S}systemctl daemon-reload && ` +
        `${S}systemctl enable ${serviceName} && ` +
        `${S}systemctl restart ${serviceName} && ` +
        `${S}systemctl --no-pager status ${serviceName} | head -n 5`;
      log(`[pi] installing + starting service ${serviceName}`);
      r = await execSSH(conn, cmd, log, (ssh.password || '') + '\n');
      conn.end();
      log(r.ok ? '[pi] deploy complete ✓' : `[pi] deploy failed (exit ${r.code}). Check sudo rights for ${user}.`);
      resolve(r);
    });
    conn.on('error', (e) => {
      log(`[pi] SSH error: ${e.message}`);
      resolve({ ok: false, error: e.message });
    });

    // Auth: prefer an explicit password; otherwise fall back to a default SSH key.
    const connectCfg = { host, port: ssh.port || 22, username: user, readyTimeout: 15000 };
    if (ssh.password) {
      connectCfg.password = ssh.password;
    } else {
      const key = defaultPrivateKey(log);
      if (key) connectCfg.privateKey = key;
      else return resolve({ ok: false, error: `No SSH password set and no key found in ~/.ssh for ${user}@${host}. Add a password in the device panel or set up an SSH key.` });
    }
    conn.connect(connectCfg);
  });
}

module.exports = { flash };
