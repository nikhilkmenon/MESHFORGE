// Shared helpers for flashers: spawn a tool, stream its output to the flash
// console, and write generated code to a temp working dir.
'use strict';

const { spawn } = require('child_process');
const path = require('path');
const os = require('os');
const fs = require('fs');

// Run a command, streaming stdout/stderr through `log`. Never throws — resolves
// to { ok, code?, error? } so the UI can show a clean message.
function run(command, args, log, opts = {}) {
  return new Promise((resolve) => {
    log(`$ ${command} ${args.join(' ')}`);
    let proc;
    try {
      proc = spawn(command, args, { windowsHide: true, ...opts });
    } catch (e) {
      log(`[exec] failed to start ${command}: ${e.message}`);
      return resolve({ ok: false, error: e.message });
    }
    proc.stdout.on('data', (d) => log(d.toString()));
    proc.stderr.on('data', (d) => log(d.toString()));
    proc.on('error', (e) => {
      log(`[exec] ${command} not found or failed: ${e.message}`);
      resolve({ ok: false, error: e.message });
    });
    proc.on('exit', (code) => resolve({ ok: code === 0, code }));
  });
}

// Write `code` to a fresh temp dir under filename; returns { dir, file }.
function writeTemp(filename, code) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'meshforge-'));
  const file = path.join(dir, filename || 'firmware.txt');
  fs.writeFileSync(file, code || '', 'utf8');
  return { dir, file };
}

module.exports = { run, writeTemp };
