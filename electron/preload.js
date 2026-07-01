// Exposes a minimal, safe native API to the renderer (index.html) as
// window.meshforge. The renderer uses window.meshforge to detect the desktop
// app and to drive real flashing; in a plain browser it is undefined and the UI
// falls back to its simulated path.
'use strict';

const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('meshforge', {
  // Environment info (platform, backend port).
  env: () => ipcRenderer.invoke('meshforge:env'),

  // Serial ports for the port picker → { ok, ports: [{path, friendlyName}], error? }.
  listPorts: () => ipcRenderer.invoke('meshforge:listPorts'),

  // Flash one device. `job` is described in main.js; resolves to { ok, error? }.
  flashDevice: (job) => ipcRenderer.invoke('meshforge:flashDevice', job),

  // Add-Pi wizard: discover Pis on the LAN → { ok, candidates:[{ip, hostname, source}] }.
  scanNetwork: () => ipcRenderer.invoke('meshforge:scanNetwork'),

  // Add-Pi wizard: test SSH, install a key, verify Python, create the folder.
  // `creds` = { host, username, password } → { ok, steps:[{label, ok, detail}], keyInstalled }.
  setupPi: (creds) => ipcRenderer.invoke('meshforge:setupPi', creds),

  // Subscribe to streamed flash/backend logs. Returns an unsubscribe fn.
  onLog: (cb) => {
    const handler = (_evt, line) => cb(line);
    ipcRenderer.on('meshforge:log', handler);
    return () => ipcRenderer.removeListener('meshforge:log', handler);
  },
});
