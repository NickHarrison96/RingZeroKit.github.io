'use strict';

const outputEl = document.getElementById('diagnostics-output');
const statusEl = document.getElementById('server-status');
const refreshBtn = document.getElementById('refresh-status');
const hashInput = document.getElementById('hash-file');
const hashOutput = document.getElementById('hash-output');

function isStaticHosting() {
  const host = window.location.hostname;
  return (
    window.location.protocol === 'file:' ||
    host === 'github.io' ||
    host.endsWith('.github.io') ||
    host.endsWith('.githubusercontent.com')
  );
}

function setStatus(kind, text) {
  if (!statusEl) return;
  statusEl.classList.remove('ok', 'warn');
  if (kind === 'ok' || kind === 'warn') statusEl.classList.add(kind);
  const label = statusEl.querySelector('span:last-child');
  if (label) label.textContent = text;
}

function showOutput(value) {
  if (!outputEl) return;
  outputEl.textContent = typeof value === 'string' ? value : JSON.stringify(value, null, 2);
}

async function checkServer() {
  if (isStaticHosting()) {
    setStatus('warn', 'Static site mode — local companion server not running here');
    return;
  }

  try {
    const res = await fetch('/api/status', { cache: 'no-store' });
    const data = await res.json();
    if (data && data.status === 'ok') {
      if (!data.adb_available) {
        setStatus('warn', 'Companion online — adb not found on PATH');
      } else if (data.device_connected) {
        setStatus('ok', 'Companion online — authorized device detected');
      } else {
        setStatus('warn', 'Companion online — no authorized device connected');
      }
    } else {
      setStatus('warn', 'Static site mode — local companion server not running here');
    }
  } catch {
    setStatus('warn', 'Static site mode — local companion server not running here');
  }
}

async function runQuery(endpoint) {
  if (isStaticHosting()) {
    showOutput(
      'The diagnostics panel needs the local companion server.\n\n' +
      'On GitHub Pages this page is static and cannot call adb directly.\n' +
      'To use the panel:\n' +
      '  1. Download or clone this project.\n' +
      '  2. Run: python serve.py\n' +
      '  3. Open: http://127.0.0.1:8080/\n' +
      '  4. Connect a device you own or are authorized to test.\n\n' +
      'The ADB reference, settings shortcuts, evidence hasher, and checklist on this page work without the companion.'
    );
    return;
  }

  showOutput('Running read-only query…');
  try {
    const res = await fetch(endpoint, { cache: 'no-store' });
    const contentType = res.headers.get('content-type') || '';
    const data = contentType.includes('application/json') ? await res.json() : await res.text();
    if (!res.ok) {
      const message = data && typeof data === 'object' && data.error
        ? data.error
        : `Request failed with HTTP ${res.status}`;
      showOutput(`Query could not be completed: ${message}`);
      return;
    }
    showOutput(data);
  } catch (error) {
    showOutput(
      'Could not reach the local companion server.\n\n' +
      'Start it from the project folder with: python serve.py\n' +
      'Then open http://127.0.0.1:8080/ in your browser.\n\n' +
      `Details: ${error && error.message ? error.message : 'network error'}`
    );
  }
}

document.querySelectorAll('.query-btn').forEach((button) => {
  button.addEventListener('click', async () => {
    const endpoint = button.dataset.endpoint;
    if (!endpoint) return;
    const buttons = Array.from(document.querySelectorAll('.query-btn'));
    buttons.forEach((b) => { b.disabled = true; });
    try {
      await runQuery(endpoint);
    } finally {
      buttons.forEach((b) => { b.disabled = false; });
    }
  });
});

if (refreshBtn) {
  refreshBtn.addEventListener('click', () => { checkServer(); });
}

document.querySelectorAll('[data-copy]').forEach((button) => {
  button.addEventListener('click', async () => {
    const target = document.querySelector(button.dataset.copy);
    if (!target) return;
    const text = target.textContent || '';
    const original = button.textContent;
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const area = document.createElement('textarea');
        area.value = text;
        area.setAttribute('readonly', '');
        area.style.position = 'fixed';
        area.style.left = '-9999px';
        document.body.appendChild(area);
        area.select();
        document.execCommand('copy');
        area.remove();
      }
      button.textContent = 'Copied';
    } catch {
      button.textContent = 'Copy failed';
    }
    window.setTimeout(() => { button.textContent = original; }, 1400);
  });
});

function bytesToHex(buffer) {
  return Array.from(new Uint8Array(buffer))
    .map((byte) => byte.toString(16).padStart(2, '0'))
    .join('');
}

if (hashInput && hashOutput) {
  hashInput.addEventListener('change', async () => {
    const file = hashInput.files && hashInput.files[0];
    if (!file) {
      hashOutput.innerHTML = '<p class="muted">No file selected. Nothing is uploaded.</p>';
      return;
    }

    hashOutput.textContent = `Hashing ${file.name} locally…`;
    if (!window.crypto || !window.crypto.subtle || !window.crypto.subtle.digest) {
      hashOutput.textContent = 'Web Crypto is not available in this browser context. Use sha256sum or Get-FileHash instead.';
      return;
    }

    try {
      const buffer = await file.arrayBuffer();
      const digest = await window.crypto.subtle.digest('SHA-256', buffer);
      const hex = bytesToHex(digest);
      hashOutput.textContent = '';

      const list = document.createElement('dl');
      const rows = [
        ['File', file.name],
        ['Size', `${file.size.toLocaleString()} bytes`],
        ['SHA-256', hex],
        ['Hashed at', new Date().toISOString()],
      ];
      rows.forEach(([label, value]) => {
        const dt = document.createElement('dt');
        dt.textContent = label;
        const dd = document.createElement('dd');
        dd.textContent = value;
        list.append(dt, dd);
      });
      hashOutput.appendChild(list);
    } catch (error) {
      hashOutput.textContent = `Could not hash file: ${error && error.message ? error.message : 'unknown error'}`;
    }
  });
}

checkServer();
