//flashing reserch  



// main.js — Electron main process
const AvrgirlArduino = require('avrgirl-arduino');
const { ESPLoader, Transport } = require('esptool-js');
const { Client } = require('ssh2');
const { SerialPort } = require('serialport');

// Flash Arduino — just works, no protocol code needed
function flashArduino(port, hexFilePath, onDone) {
  const avrgirl = new AvrgirlArduino({ board: 'uno', port });
  avrgirl.flash(hexFilePath, (err) => onDone(err));
}

// Flash ESP32 — same esptool-js logic as before, now with native serial
async function flashESP32(portPath, binBuffer, onProgress) {
  const port = new SerialPort({ path: portPath, baudRate: 115200 });
  const transport = new Transport(port);
  const loader = new ESPLoader({ transport, baudrate: 460800 });
  await loader.main();
  await loader.writeFlash({ fileArray: [{ data: binBuffer, address: 0x10000 }], onProgress });
}

// Deploy to Pi — genuinely impossible in a browser, trivial in Electron
function deployToPi(host, username, password, tarballPath, onDone) {
  const conn = new Client();
  conn.on('ready', () => {
    conn.sftp((err, sftp) => {
      sftp.fastPut(tarballPath, '/tmp/meshforge.tar.gz', () => {
        conn.exec('tar -xzf /tmp/meshforge.tar.gz && sudo systemctl restart meshforge', (err, stream) => {
          stream.on('close', () => { conn.end(); onDone(); });
        });
      });
    });
  }).connect({ host, username, password });
}