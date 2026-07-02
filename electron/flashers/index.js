// Dispatches a flash job to the right toolchain based on the generated file's
// `target` (preferred) or the device family.
'use strict';

const esp32 = require('./esp32');
const arduino = require('./arduino');
const pi = require('./pi');
const micropython = require('./micropython');
const swarm = require('./swarm');

function pick(job) {
  if (job.isSwarm) return swarm;

  const target = (job.target || '').toLowerCase();
  if (target === 'esphome') return esp32;
  if (target === 'arduino') return arduino;
  if (target === 'linux') return pi;
  if (target === 'micropython') return micropython;

  // Fallback by family / device type when target is absent.
  const fam = job.family;
  const t = (job.deviceType || '').toLowerCase();
  if (fam === 'ESP' || t.startsWith('esp')) return esp32;
  if (fam === 'Arduino' || t.startsWith('arduino')) return arduino;
  if (t.startsWith('rpi_pico')) return micropython;
  if (fam === 'RPi' || fam === 'Linux' || t.startsWith('rpi') || t.startsWith('linux')) return pi;
  return null;
}

async function flash(job, log) {
  if (!job || !job.code) return { ok: false, error: 'No generated code to flash. Generate code first.' };
  const flasher = pick(job);
  if (!flasher) return { ok: false, error: `No flasher for device "${job.deviceType || job.family}".` };
  return flasher.flash(job, log);
}

module.exports = { flash };
