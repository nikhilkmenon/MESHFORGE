// ESP family flasher: writes the generated ESPHome YAML and runs
// `esphome run <file> --device <port|ip>`, which compiles and uploads in one step.
'use strict';

const { run, writeTemp } = require('./exec');

async function flash(job, log) {
  const { file } = writeTemp(job.filename || `${job.deviceId || 'esp'}.yaml`, job.code);
  log(`[esp32] wrote ESPHome config → ${file}`);

  // OTA flashes to an IP/host; USB Serial flashes to a COM/tty port.
  const isOta = (job.method || '').toUpperCase().startsWith('OTA');
  const device = isOta ? job.host : job.port;
  if (!device) {
    return { ok: false, error: isOta
      ? 'OTA selected but no host/IP set for this ESP device.'
      : 'No serial port selected for this ESP device.' };
  }

  const esphome = job.esphomeBin || 'esphome';
  log(`[esp32] esphome run via ${isOta ? 'OTA' : 'serial'} → ${device}`);
  const res = await run(esphome, ['run', file, '--device', device, '--no-logs'], log);
  log(res.ok ? '[esp32] flash complete ✓'
            : `[esp32] flash failed (${res.error || 'exit ' + res.code}). Is the 'esphome' CLI installed and the board connected?`);
  return res;
}

module.exports = { flash };
