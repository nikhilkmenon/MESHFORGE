// Arduino family flasher: writes the generated .ino into a matching sketch dir,
// then compiles and uploads with arduino-cli.
'use strict';

const path = require('path');
const fs = require('fs');
const { run, writeTemp } = require('./exec');

// Map MeshForge device ids → arduino-cli Fully Qualified Board Names.
const FQBN = {
  arduino_uno: 'arduino:avr:uno',
  arduino_nano: 'arduino:avr:nano',
  arduino_mega: 'arduino:avr:mega',
  arduino_nano_every: 'arduino:megaavr:nona4809',
  arduino_due: 'arduino:sam:arduino_due_x',
  esp32: 'esp32:esp32:esp32',
  esp32_s3: 'esp32:esp32:esp32s3',
  esp32_c3: 'esp32:esp32:esp32c3',
  esp8266: 'esp8266:esp8266:generic',
};

async function flash(job, log) {
  const fqbn = FQBN[job.deviceType] || 'arduino:avr:uno';
  const cli = job.arduinoCliBin || 'arduino-cli';

  // arduino-cli requires the .ino to live in a folder of the same base name.
  const base = (job.filename || 'sketch.ino').replace(/\.ino$/i, '') || 'sketch';
  const { dir } = writeTemp('.keep', '');
  const sketchDir = path.join(dir, base);
  fs.mkdirSync(sketchDir, { recursive: true });
  const ino = path.join(sketchDir, `${base}.ino`);
  fs.writeFileSync(ino, job.code || '', 'utf8');
  log(`[arduino] sketch → ${ino}  (fqbn=${fqbn})`);

  let res = await run(cli, ['compile', '--fqbn', fqbn, sketchDir], log);
  if (!res.ok) {
    log(`[arduino] compile failed (${res.error || 'exit ' + res.code}). Is 'arduino-cli' installed with the board core?`);
    return res;
  }
  if (!job.port) return { ok: false, error: 'No serial port selected for Arduino upload.' };

  res = await run(cli, ['upload', '-p', job.port, '--fqbn', fqbn, sketchDir], log);
  log(res.ok ? '[arduino] flash complete ✓' : `[arduino] upload failed (${res.error || 'exit ' + res.code}).`);
  return res;
}

module.exports = { flash };
