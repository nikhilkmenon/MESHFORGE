// Raspberry Pi / Linux flasher: SFTP the generated Python program to the device,
// install a systemd unit, and (re)start it over SSH.
'use strict';

const { Client } = require('ssh2');

function execSSH(conn, cmd, log) {
  return new Promise((resolve) => {
    conn.exec(cmd, (err, stream) => {
      if (err) { log(`[pi] exec error: ${err.message}`); return resolve({ ok: false, error: err.message }); }
      stream.on('data', (d) => log(d.toString()));
      stream.stderr.on('data', (d) => log(d.toString()));
      stream.on('close', (code) => resolve({ ok: code === 0, code }));
    });
  });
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
      let r = await putFile(conn, job.code || '', remotePath, log);
      if (!r.ok) { conn.end(); return resolve(r); }

      r = await putFile(conn, unit, `/tmp/${serviceName}.service`, log);
      if (!r.ok) { conn.end(); return resolve(r); }

      const cmd =
        `sudo mv /tmp/${serviceName}.service /etc/systemd/system/${serviceName}.service && ` +
        `sudo systemctl daemon-reload && ` +
        `sudo systemctl enable ${serviceName} && ` +
        `sudo systemctl restart ${serviceName} && ` +
        `systemctl --no-pager status ${serviceName} | head -n 5`;
      log(`[pi] installing + starting service ${serviceName}`);
      r = await execSSH(conn, cmd, log);
      conn.end();
      log(r.ok ? '[pi] deploy complete ✓' : `[pi] deploy failed (exit ${r.code}).`);
      resolve(r);
    });
    conn.on('error', (e) => {
      log(`[pi] SSH error: ${e.message}`);
      resolve({ ok: false, error: e.message });
    });

    conn.connect({
      host,
      port: ssh.port || 22,
      username: user,
      password: ssh.password,
      readyTimeout: 15000,
    });
  });
}

module.exports = { flash };
