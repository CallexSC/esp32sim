// Storage adapter. The lifecycle below only needs these asynchronous operations.
function localStore(secret) {
  let token = '', device = '';
  async function request(op, body, name = device) {
    const r = await fetch('/device/' + op, { method: 'POST', body, signal: AbortSignal.timeout(45000),
      headers: { Authorization: 'Bearer ' + secret, Device: name, Session: token } });
    if (r.status === 403) throw Error('Open the current private launcher link.');
    if (!r.ok) throw Error(await r.text());
    return r;
  }
  return {
    list: async () => (await request('list')).json(),
    create: (name, image) => request('create', image, name),
    async open(name) {
      const r = await request('open', null, name);
      device = name;
      token = r.headers.get('Session');
      return r.arrayBuffer();
    },
    save: bytes => request('save', bytes),
    heartbeat: () => request('heartbeat'),
    close: () => request('close'),
  };
}

export function mount(secret, engine) {
  const store = localStore(secret);
  const $ = id => document.getElementById(id);
  const board = $('fw_board'), go = $('fw_go'), stop = $('wavyStop');
  document.querySelector('#fwpanel .note').textContent =
    'Named devices save to this computer through the local launcher. Boot runs in this tab only.';
  const row = document.createElement('div');
  row.className = 'row';
  row.innerHTML = `<label>New device <input id="deviceName" maxlength="48"></label>
    <button id="deviceCreate">Create from image</button>
    <select id="devices" aria-label="Saved devices"></select>
    <button id="deviceRefresh">Refresh</button><button id="deviceOpen">Open</button>
    <span id="deviceInfo" role="status"></span>`;
  $('fw_image_help').after(row);
  const controls = document.createElement('span');
  controls.innerHTML = `<button class="wb-button" id="deviceSave">Save</button>
    <button class="wb-button" id="deviceCycle">Power cycle</button>
    <span id="deviceState" role="status"></span>`;
  stop.after(controls);
  const list = $('devices');
  let active = '', busy = false, pending, closing = false, last = 0;
  const status = text => {
    $('deviceInfo').textContent = $('deviceState').textContent = (active ? active + ' - ' : '') + text;
  };
  function render() {
    row.style.display = board.value === 'waveshare-touch-lcd-3.49' ? '' : 'none';
    controls.hidden = !active;
    for (const el of row.querySelectorAll('input,button,select')) el.disabled = busy || !!active;
    for (const el of [$('deviceSave'), $('deviceCycle'), stop, $('wavyPause'), $('wavyReset')]) el.disabled = busy;
    if (closing) $('wavyPause').disabled = $('wavyReset').disabled = $('deviceSave').disabled = true;
    board.disabled = go.disabled = busy || !!active;
    stop.title = active ? 'Save and release device' : 'Discard volatile state';
  }
  async function run(action) {
    if (busy || go.disabled && !active) return;
    busy = true;
    render();
    try { await action(); }
    catch (e) { status((closing ? 'Saved. Retry End session. ' : active ? 'Unsaved - ' : '') + e.message); }
    finally { busy = false; render(); }
  }
  async function refresh() {
    list.replaceChildren(...(await store.list()).map(name => new Option(name, name)));
    status('Boot is volatile. Open uses saved state.');
  }
  async function open(name) {
    if (!engine.ready()) throw Error('Wait for Wasm to load or check the build.');
    if (!name) throw Error('Select a device first.');
    status('Opening...');
    const data = await store.open(name);
    try {
      if (!await engine.boot(data)) throw Error('Boot failed. Check ROM and Wasm build.');
    } catch (e) { await store.close(); throw e; }
    active = name;
    last = Date.now();
    status('Running - autosave every 30 s');
  }
  async function save() {
    status('Saving...');
    // A retry first settles any unacknowledged write, then captures current state.
    if (pending) {
      await store.save(pending);
      engine.ack();
      pending = null;
    }
    pending = await engine.snapshot();
    if (!pending) throw Error('Snapshot failed. Keep this tab open.');
    await store.save(pending);
    engine.ack();
    pending = null;
    last = Date.now();
    status('Saved ' + new Date(last).toLocaleTimeString());
  }
  async function finish(cycle) {
    const name = active;
    if (!closing) {
      engine.pause();
      await save();
      closing = true;
    }
    await store.close();
    active = '';
    closing = false;
    engine.end();
    status('Saved and closed');
    if (cycle) await open(name);
  }
  $('deviceCreate').onclick = () => run(async () => {
    const image = $('fw_image').files[0], name = $('deviceName').value;
    if (!image || image.size !== 16 << 20) throw Error('Select an assembled 16 MiB image.');
    if (name !== name.trim() || !/^[a-zA-Z0-9 _-]+$/.test(name)) throw Error('Use letters, digits, spaces, _ or -.');
    await store.create(name, image);
    await refresh();
    list.value = name;
    status('Created. Click Open to boot.');
  });
  $('deviceRefresh').onclick = () => run(refresh);
  $('deviceOpen').onclick = () => run(() => open(list.value));
  $('deviceSave').onclick = () => run(save);
  $('deviceCycle').onclick = () => run(() => finish(true));
  stop.onclick = () => active ? run(() => finish(false)) : engine.end();
  board.addEventListener('change', render);
  window.addEventListener('beforeunload', e => {
    if (active || busy) { e.preventDefault(); e.returnValue = true; }
  });
  setInterval(() => {
    if (!active || busy || closing) return;
    if (Date.now() - last >= 30000) run(save);
    else store.heartbeat().catch(e => status('Storage unavailable - ' + e.message));
  }, 10000);
  render();
  run(refresh);
}
