// Exercise local file validation and the board controls without firmware or a ROM.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import vm from 'node:vm';

const html = readFileSync(new URL('../web/run.html', import.meta.url), 'utf8');
const emu = readFileSync(new URL('../web/emu.js', import.meta.url), 'utf8');
const wavy = 'waveshare-touch-lcd-3.49';

test('Wavy selects a whole flash image and ROM even after an app-direct session', async () => {
  const fields = new Map();
  const $ = id => {
    if (!fields.has(id)) fields.set(id, { style: {}, parentElement: {style:{}}, files: [] });
    return fields.get(id);
  };
  const boots = [];
  let status;
  const context = vm.createContext({ $, readFile: f => f.data, setStatus: s => status = s, boot: (...args) => boots.push(args) });
  vm.runInContext(emu.slice(emu.indexOf('const MEMORY ='), emu.indexOf('const readFile =')) +
    emu.slice(emu.indexOf('async function bootLocal'), emu.indexOf("fetch('wasm/fw/demos.json'")), context);
  $('fw_board').value = wavy;
  $('fw_appdirect').checked = true;
  $('fw_board').onchange();
  assert.equal($('fw_flash').value, 16);
  assert.equal($('fw_psram').value, 8);
  $('fw_image').files = [{ size: 12 }];
  await context.bootLocal();
  assert.match(status, /16 MiB/);
  const data = new ArrayBuffer(16 << 20);
  $('fw_image').files = [{ size: data.byteLength, data }];
  await context.bootLocal();
  assert.match(status, /bootloader/);
  assert.equal(boots.length, 0);
  const h = new Uint8Array(data);
  h[0] = 0xe9; h[1] = 2; h[12] = 9;
  $('fw_rom').files = [{ data: 'local ROM' }];
  await context.bootLocal();
  const [[cfg, files]] = boots;
  assert.equal(cfg.board, wavy);
  assert.equal(!!cfg.appDirect, false);
  assert.equal(files[0][0], 'flash');
  assert.equal(files[0][1], data);
  assert.equal(files[1][0], 'rom');
  $('fw_board').value = 'wroom32';
  $('fw_board').onchange();
  assert.equal($('fw_flash').disabled, false);
  assert.equal($('fw_image').parentElement.style.display, 'none');
  assert.equal($('fw_app').parentElement.style.display, '');
});

test('each key releases once on pointer exit, cancellation or loss of focus', () => {
  const keys = ['boot', 'pwr'].map(key => ({ dataset: {key}, classList: {toggle() {}} }));
  const messages = [];
  vm.runInNewContext(html.slice(html.indexOf('const wavyReleases'), html.indexOf('function releaseWavy')), {
    document: {querySelectorAll: () => keys}, $: () => ({classList: {contains: () => false}}),
    send: m => messages.push(JSON.parse(JSON.stringify(m))),
  });
  const point = {pointerId: 7, button: 0};
  keys[0].onpointerdown(point);
  keys[0].onpointerleave(point);
  keys[0].onpointerup(point);
  keys[1].onpointerdown(point);
  keys[1].onpointercancel(point);
  keys[1].onkeydown({key: ' ', preventDefault() {}});
  keys[1].onblur();
  assert.deepEqual(messages, [{t:'btn', pin:0, v:1}, {t:'btn', pin:0, v:0},
    {t:'power', input:'key 1'}, {t:'power', input:'key 0'}, {t:'power', input:'key 1'}, {t:'power', input:'key 0'}]);
});
