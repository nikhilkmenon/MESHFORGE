'use strict';

const fs = require('fs');
const os = require('os');
const path = require('path');
const { Client } = require('ssh2');

function execSSH(conn, cmd, log, stdin) {
  return new Promise((resolve) => {
    conn.exec(cmd, (err, stream) => {
      if (err) { log(`[swarm] exec error: ${err.message}`); return resolve({ ok: false, error: err.message }); }
      stream.on('data', (d) => log(d.toString()));
      stream.stderr.on('data', (d) => log(d.toString()));
      stream.on('close', (code) => resolve({ ok: code === 0, code }));
      if (stdin !== undefined) stream.write(stdin);
    });
  });
}

function defaultPrivateKey(log) {
  for (const name of ['id_ed25519', 'id_rsa', 'id_ecdsa']) {
    const p = path.join(os.homedir(), '.ssh', name);
    try {
      if (fs.existsSync(p)) { log(`[swarm] using SSH key ~/.ssh/${name}`); return fs.readFileSync(p); }
    } catch (_) { }
  }
  return null;
}

function putFile(conn, content, remotePath, log) {
  return new Promise((resolve) => {
    conn.sftp((err, sftp) => {
      if (err) { log(`[swarm] sftp error: ${err.message}`); return resolve({ ok: false, error: err.message }); }
      const ws = sftp.createWriteStream(remotePath);
      ws.on('close', () => { log(`[swarm] uploaded → ${remotePath}`); resolve({ ok: true }); });
      ws.on('error', (e) => { log(`[swarm] upload error: ${e.message}`); resolve({ ok: false, error: e.message }); });
      ws.end(content);
    });
  });
}

function flash(job, log) {
  return new Promise((resolve) => {
    const host = job.host;
    const ssh = job.ssh || {};
    if (!host) return resolve({ ok: false, error: 'No host/IP set for this device.' });
    if (!ssh.username) return resolve({ ok: false, error: 'SSH username is required.' });

    const user = ssh.username;
    const filename = job.filename || 'meshforge_app.py';
    const serviceName = `meshforge-${(job.deviceId || 'app').replace(/[^a-zA-Z0-9_-]/g, '')}`;
    const timestamp = Date.now();
    const configName = `code_${timestamp}`;
    const remoteDir = `/home/${user}/${serviceName}`;
    const remotePyPath = `${remoteDir}/${filename}`;
    const remoteComposePath = `${remoteDir}/docker-compose.yml`;
    const remoteAutoscalerPath = `${remoteDir}/autoscaler.py`;

    const isCpp = filename.endsWith('.c') || filename.endsWith('.cpp');
    const imageStr = isCpp ? 'gcc:latest' : 'python:3.12-slim';
    const compiler = filename.endsWith('.c') ? 'gcc' : 'g++';
    const code = job.code || '';
    let cApt = [];
    let cLinks = [];
    let pyDeps = ['paho-mqtt'];
    
    if (isCpp) {
      if (/\b(cblas|openblas)\.h\b/i.test(code)) { cApt.push('libopenblas-dev'); cLinks.push('-lopenblas'); }
      if (/\b(sqlite3)\.h\b/i.test(code)) { cApt.push('libsqlite3-dev'); cLinks.push('-lsqlite3'); }
      if (/\b(curl\/curl)\.h\b/i.test(code)) { cApt.push('libcurl4-openssl-dev'); cLinks.push('-lcurl'); }
      if (/\b(openssl\/ssl)\.h\b/i.test(code)) { cApt.push('libssl-dev'); cLinks.push('-lssl -lcrypto'); }
      if (/\b(math)\.h\b/i.test(code)) { cLinks.push('-lm'); }
      if (/\b(pthread)\.h\b/i.test(code)) { cLinks.push('-lpthread'); }
    } else {
      const commonPy = ['numpy', 'pandas', 'scipy', 'requests', 'flask', 'matplotlib', 'scikit-learn'];
      for (const dep of commonPy) {
        if (new RegExp(`\\b(?:import|from)\\s+${dep}\\b`).test(code)) pyDeps.push(dep);
      }
    }

    const aptCmd = cApt.length > 0 ? `apt-get update -qq && apt-get install -y -qq ${cApt.join(' ')} && ` : '';
    const linkFlags = cLinks.length > 0 ? ` ${cLinks.join(' ')}` : '';
    const pipCmd = pyDeps.length > 0 ? `pip install -q ${pyDeps.join(' ')} && ` : '';

    // -march=native lets each node tune to its own CPU (e.g. Cortex-A53 NEON).
    const cflags = '-O3 -march=native -ffast-math -funroll-loops -fopenmp';
    const commandInner = isCpp
      ? `${aptCmd}${compiler} ${cflags} -o /app/prog /app/${filename}${linkFlags} && stdbuf -o0 /app/prog`
      : `${pipCmd}python3 -u /app/${filename}`;
    const commandStr = `["/bin/sh", "-c", ${JSON.stringify(commandInner)}]`;

    const deployMode = job.swarmMaxPower ? 'global' : 'replicated';
    const replicasProp = job.swarmMaxPower ? '' : '\n      replicas: 1';

    const composeYml = `
version: '3.8'
services:
  mqtt:
    image: eclipse-mosquitto:latest
    ports:
      - "1883:1883"
    command: mosquitto -c /mosquitto/config/mosquitto.conf
    configs:
      - source: mqtt_conf_${timestamp}
        target: /mosquitto/config/mosquitto.conf
  compute:
    image: ${imageStr}
    command: ${commandStr}
    environment:
      - MQTT_HOST=mqtt
    configs:
      - source: ${configName}
        target: /app/${filename}
    deploy:
      mode: ${deployMode}${replicasProp}
      restart_policy:
        condition: on-failure

configs:
  ${configName}:
    file: ./${filename}
  mqtt_conf_${timestamp}:
    file: ./mosquitto.conf
`;

    // A lightweight autoscaler that runs on the Swarm manager.
    // It polls docker stats and scales up the service if CPU > 50%.
    // In Max Power Mode, scaling is ignored but stats are still reported.
    const autoscalerPy = `
import time
import subprocess

SERVICE_NAME = "${serviceName}_compute"
MAX_REPLICAS = 3
MAX_POWER = ${job.swarmMaxPower ? 'True' : 'False'}

print("Starting lightweight Swarm CPU/RAM monitor...", flush=True)

while True:
    try:
        # Get stats for containers belonging to the service
        out = subprocess.check_output(f"docker ps -q -f name={SERVICE_NAME}", shell=True).decode().splitlines()
        if not out:
            time.sleep(10)
            continue
            
        total_cpu = 0.0
        total_mem = 0.0
        for container in out:
            stat = subprocess.check_output(f"docker stats --no-stream --format '{{{{.CPUPerc}}}}|{{{{.MemPerc}}}}' {container}", shell=True).decode().strip()
            parts = stat.split('|')
            if len(parts) == 2:
                total_cpu += float(parts[0].replace('%', ''))
                total_mem += float(parts[1].replace('%', ''))
            
        avg_cpu = total_cpu / len(out)
        avg_mem = total_mem / len(out)
        print(f"[Autoscaler] Avg CPU for {SERVICE_NAME}: {avg_cpu:.1f}% | Avg Mem: {avg_mem:.1f}% across {len(out)} replicas", flush=True)
        
        if not MAX_POWER and avg_cpu > 50.0 and len(out) < MAX_REPLICAS:
            new_replicas = len(out) + 1
            print(f"[Autoscaler] High load detected. Scaling {SERVICE_NAME} to {new_replicas} replicas.", flush=True)
            subprocess.run(f"docker service scale {SERVICE_NAME}={new_replicas}", shell=True)
            
    except Exception as e:
        print(f"[Autoscaler] Error: {e}", flush=True)
        
    time.sleep(15)
`;

    const conn = new Client();
    conn.on('ready', async () => {
      log(`[swarm] connected to ${user}@${host}`);

      const S = "sudo -S -p '' ";
      
      log(`[swarm] checking dependencies (Docker, Swarm) on ${host}...`);
      const setupCmd = 
        `${S}command -v docker >/dev/null 2>&1 || (echo "[swarm] installing Docker, this may take a few minutes..." && curl -fsSL https://get.docker.com -o get-docker.sh && ${S}sh get-docker.sh) && ` +
        `${S}docker info | grep -q 'Swarm: active' || (echo "[swarm] initializing Docker Swarm..." && ${S}docker swarm init) && ` +
        `echo "[swarm] pulling base image..." && ${S}docker pull ${imageStr}`;
      await execSSH(conn, setupCmd, log, (ssh.password || '') + '\n');

      await execSSH(conn, `mkdir -p ${remoteDir}`, log);

      let r = await putFile(conn, job.code || '', remotePyPath, log);
      if (!r.ok) { conn.end(); return resolve(r); }

      const mosquittoConf = `
listener 1883
allow_anonymous true
`;
      r = await putFile(conn, mosquittoConf, `${remoteDir}/mosquitto.conf`, log);
      if (!r.ok) { conn.end(); return resolve(r); }

      log(`[swarm] uploading docker-compose.yml...`);
      r = await putFile(conn, composeYml, remoteComposePath, log);
      if (!r.ok) { conn.end(); return resolve(r); }

      log(`[swarm] uploading autoscaler.py...`);
      r = await putFile(conn, autoscalerPy, remoteAutoscalerPath, log);
      if (!r.ok) { conn.end(); return resolve(r); }

      log(`[swarm] deploying Docker Swarm stack ${serviceName}...`);
      const cmd =
        `cd ${remoteDir} && ` +
        `${S}sh -c "docker stack ls --format '{{.Name}}' | grep '^meshforge-' | grep -v '^${serviceName}$' | xargs -r docker stack rm" || true && ` +
        `sleep 3 && ` +
        `${S}docker stack deploy -c docker-compose.yml ${serviceName} && ` +
        // Stop any old autoscaler, start the new one in the background
        `${S}pkill -f "python3 autoscaler.py" || true && ` +
        `${S}nohup python3 autoscaler.py > autoscaler.log 2>&1 &`;
        
      r = await execSSH(conn, cmd, log, (ssh.password || '') + '\n');
      conn.end();
      log(r.ok ? '[swarm] deploy complete ✓' : `[swarm] deploy failed. Check docker permissions.`);
      resolve(r);
    });
    conn.on('error', (e) => {
      log(`[swarm] SSH error: ${e.message}`);
      resolve({ ok: false, error: e.message });
    });

    const connectCfg = { host, port: ssh.port || 22, username: user, readyTimeout: 15000, tryKeyboard: true };
    if (ssh.password) {
      connectCfg.password = ssh.password;
    } else {
      const key = defaultPrivateKey(log);
      if (key) connectCfg.privateKey = key;
      else return resolve({ ok: false, error: `No SSH password/key for ${user}@${host}.` });
    }
    conn.on('keyboard-interactive', (_n, _i, _l, prompts, finish) => finish(prompts.map(() => ssh.password || '')));
    conn.connect(connectCfg);
  });
}

module.exports = { flash };
