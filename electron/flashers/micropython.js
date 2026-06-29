// Raspberry Pi Pico (MicroPython) flasher: copies the generated script to the
// board as main.py over the serial REPL using mpremote.
'use strict';

const { run, writeTemp } = require('./exec');

async function flash(job, log) {
  if (!job.port) return { ok: false, error: 'No serial port selected for the Pico.' };
  const { file } = writeTemp(job.filename || 'main.py', job.code);
  log(`[pico] wrote MicroPython script → ${file}`);

  const mpremote = job.mpremoteBin || 'mpremote';
  // Copy as main.py so it runs on boot, then soft-reset.
  let res = await run(mpremote, ['connect', job.port, 'fs', 'cp', file, ':main.py'], log);
  if (!res.ok) {
    log(`[pico] copy failed (${res.error || 'exit ' + res.code}). Is 'mpremote' installed and the Pico in MicroPython mode?`);
    return res;
  }
  res = await run(mpremote, ['connect', job.port, 'reset'], log);
  log(res.ok ? '[pico] deploy complete ✓' : `[pico] reset failed (exit ${res.code}).`);
  return res;
}

module.exports = { flash };
