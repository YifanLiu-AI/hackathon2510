'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {test} = require('node:test');
const vm = require('node:vm');
const m = require('../src/waytoagi_gesture/practice/model.js');
const writer = require('../src/waytoagi_gesture/static/settings_writer.js');
const root = path.resolve(__dirname, '..');
const page = fs.readFileSync(path.join(root, 'src/waytoagi_gesture/static/gesture_config.html'), 'utf8');

test('a stationary fingertip inside the dead zone preserves the previous cursor', () => {
  const frames = m.replay([[0.5, 0.5], [0.8, 0.5], [0.51, 0.51]], m.defaults);
  assert.equal(frames[0].cursor, null);
  assert.deepEqual(frames[1].cursor, [1024, 360]);
  assert.deepEqual(frames[2].cursor, [1024, 360]);
});

test('the three probes reproduce the numbers in the guide', () => {
  const results = [0.1, 0.3, 0.7].map(smoothing => m.measure({...m.defaults, smoothing}));
  assert.deepEqual(results.map(p => p.scatter.toFixed(1)), ['1.6', '4.6', '11.6']);
  assert.deepEqual(results.map(p => p.frames), [30, 9, 3]);
  assert.deepEqual(results.map(p => p.reach), [0.925, 0.925, 0.925]);
  assert.ok(m.measure({...m.defaults, edge_boost: 3}).reach > 0.97);
});

test('validates every field before replacing the current profile', () => {
  for (const invalid of [null, false, [], {}, {...m.defaults, smoothing: 0.02},
    {...m.defaults, power_factor: 3.1}, {...m.defaults, smoothing: NaN},
    {...m.defaults, edge_boost: Infinity}, {...m.defaults, smoothing: '0.5'},
    {...m.defaults, extra: 'x'}]) {
    assert.throws(() => m.validate(invalid));
  }
  assert.deepEqual(m.validate(m.defaults), m.defaults);
  assert.throws(() => m.samples('bad'));
});

test('all route coordinates stay on the board, including edge overshoot', () => {
  for (const route of ['loops', 'stop', 'edges']) {
    const points = m.samples(route);
    assert.ok(points.length > 90);
    for (const p of m.replay(points, {...m.defaults, edge_boost: 3})) {
      assert.ok(p.cursor && p.cursor[0] >= 0 && p.cursor[0] <= m.W);
      assert.ok(p.cursor[1] >= 0 && p.cursor[1] <= m.H);
    }
  }
});

test('the live settings writer merges adjacent fields and serializes slow updates', async () => {
  const calls = [], messages = [];
  let release;
  const updates = writer(async change => {
    calls.push(change);
    if (calls.length === 1) await new Promise(resolve => { release = resolve; });
    return {success: true};
  }, m => messages.push(m), 10000);
  updates.change({power_factor: 2.2});
  updates.change({smoothing: 0.4});
  const first = updates.flush();
  updates.change({smoothing: 0.7});
  await updates.flush();
  assert.deepEqual(calls, [{power_factor: 2.2, smoothing: 0.4}]);
  release();
  await first;
  assert.equal(updates.dirty(), false);
  assert.deepEqual(calls[1], {smoothing: 0.7});
  assert.equal(messages.at(-1), 'saved');
});

test('a retry after failure preserves both fields and the latest value', async () => {
  const calls = [], messages = [];
  const updates = writer(async change => {
    calls.push(change);
    return {success: calls.length > 1};
  }, m => messages.push(m), 10000);
  updates.change({power_factor: 2.2, smoothing: 0.1});
  await updates.flush();
  assert.equal(messages.at(-1), 'error');
  assert.ok(updates.dirty());
  updates.change({smoothing: 0.6});
  await updates.flush();
  assert.equal(updates.dirty(), false);
  assert.deepEqual(calls[1], {power_factor: 2.2, smoothing: 0.6});
});

// Exercise the actual distributed script with a small DOM fixture. No browser packages required.
function harness(online = false) {
  const elements = new Map(), handlers = {}, raf = new Map(), calls = [];
  let serial = 0;
  function element() {
    return {
      children: [], append(node) { this.children.push(node); }, replaceChildren(...nodes) { this.children = nodes; },
      removeAttribute(key) { delete this.attrs[key]; },
      attrs: {}, style: {}, dataset: {}, classList: {toggle() {}}, hidden: false,
      setAttribute(k, v) { this.attrs[k] = String(v); },
      setPointerCapture() {}, hasPointerCapture() { return false; },
      getBoundingClientRect() { return {left: 0, top: 0, width: 320, height: 180}; }
    };
  }
  for (const [, id] of page.matchAll(/\sid="([^"]+)"/g)) {
    assert.ok(!elements.has(id), 'duplicate id ' + id);
    elements.set(id, element());
  }
  const byId = id => elements.get(id);
  byId('online').hidden = true;
  const actions = {k: [], route: []};
  for (const [, key, value] of page.matchAll(/data-(route|k)="([^"]+)"/g)) {
    const item = element();
    item.dataset[key] = value;
    actions[key].push(item);
  }
  const env = vm.createContext({
    location: {protocol: online ? 'http:' : 'file:', hostname: '127.0.0.1', pathname: '/gesture_config.html'},
    performance: {now: () => 0},
    requestAnimationFrame(f) { raf.set(++serial, f); return serial; },
    cancelAnimationFrame(id) { raf.delete(id); },
    document: {
      createElement: element,
      addEventListener(key, handler) { handlers[key] = handler; },
      querySelectorAll(selector) { return actions[selector.slice(6, -1)]; },
      getElementById: byId
    },
    async fetch(path, opts) {
      calls.push({path, method: opts.method, body: opts.body});
      return {ok: true, json: async () => ({success: true, settings: {...m.defaults, smoothing: 0.2}})};
    }
  });
  for (const [, code] of page.matchAll(/<script>([\s\S]*?)<\/script>/g)) vm.runInContext(code, env);
  function step(ms) {
    for (const [id, f] of Array.from(raf)) {
      raf.delete(id);
      f(ms);
    }
  }
  return {byId, actions, step, calls};
}

test('offline startup, presets, scrub, playback, custom drawing and reset', () => {
  const {byId, actions, step, calls} = harness();
  assert.equal(byId('scatter').textContent, '4.6');
  assert.equal(byId('catch').textContent, 9);
  assert.equal(byId('seek').max, '180');
  actions.k[0].onclick();
  assert.equal(byId('catch').textContent, 30);
  byId('play').onclick();
  step(1000);
  assert.equal(byId('play').textContent, '暂停');
  byId('seek').value = '45';
  byId('seek').oninput();
  assert.equal(byId('play').textContent, '播放');
  assert.equal(byId('frame').textContent, '第 46 帧');
  actions.route[1].onclick();
  assert.equal(byId('seek').max, '135');
  const pad = byId('pad');
  const input = {button: 0, pointerId: 7, clientX: 72, clientY: 150};
  pad.onpointerdown(input);
  pad.onpointermove({...input, clientX: 250});
  step(200);
  pad.onpointerup({...input, clientX: 300, type: 'pointerup'});
  assert.equal(actions.route.at(-1).hidden, false);
  assert.ok(Number(byId('seek').max) > 1);
  const before = byId('finger').textContent;
  assert.equal(before, '1200.0');
  assert.ok(byId('cursor').textContent);
  assert.ok(byId('delta').textContent);
  byId('reset').onclick();
  assert.equal(byId('finger').textContent, before);
  assert.equal(byId('catch').textContent, 9);
  assert.equal(byId('online').hidden, true);
  assert.equal(calls.length, 0);
});

test('invalid import leaves the current setting visible, late reads do not undo edits', async () => {
  const {byId, actions, calls} = harness();
  const change = text => byId('file').onchange({target: {files: [{size: 42, text}]}});
  await change(async () => JSON.stringify({...m.defaults, smoothing: 0.7}));
  assert.equal(byId('catch').textContent, 3);
  await change(async () => '{');
  assert.match(byId('message').textContent, /读取失败/);
  assert.equal(byId('catch').textContent, 3);
  let resume;
  const read = change(() => new Promise(resolve => { resume = resolve; }));
  actions.k[0].onclick();
  resume(JSON.stringify(m.defaults));
  await read;
  assert.equal(byId('catch').textContent, 30);
  assert.equal(calls.length, 0);
});

test('a local web session only reads and writes settings on request', async () => {
  const {byId, calls} = harness(true);
  assert.equal(calls.length, 0);
  assert.equal(byId('online').hidden, false);
  await byId('read').onclick();
  assert.equal(byId('smoothing').value, '0.2');
  await byId('apply').onclick();
  assert.deepEqual(calls.map(c => c.path), ['/api/settings', '/api/settings']);
  assert.equal(calls[1].method, 'POST');
  assert.deepEqual(JSON.parse(calls[1].body), {...m.defaults, smoothing: 0.2});
});

test('keyboard samples use the current frame and stay inside the field', () => {
  const {byId} = harness();
  const pad = byId('pad');
  const input = {key: 'ArrowLeft', shiftKey: true, preventDefault() {}};
  for (let i = 0; i < 12; i++) pad.onkeydown(input);
  assert.equal(byId('finger').textContent, '0.0');
  assert.equal(byId('seek').max, '12');
  pad.onkeydown({...input, key: 'ArrowRight'});
  assert.equal(byId('finger').textContent, '128.0');
});

test('full trajectory table preserves coordinates and drives frame selection', () => {
  const {byId, actions} = harness();
  const history = byId('history');
  history.open = true;
  history.ontoggle();
  const rows = byId('historyRows').children;
  assert.equal(rows.length, 181);
  assert.equal(rows[180].attrs['aria-current'], 'true');
  rows[6].children[0].children[0].onclick();
  assert.equal(byId('seek').value, '6');
  assert.equal(rows[6].attrs['aria-current'], 'true');
  assert.equal(rows[180].attrs['aria-current'], undefined);
  assert.equal(rows[6].children[1].textContent, [byId('finger').textContent, byId('fingerY').textContent].join(', '));
  actions.route[1].onclick();
  assert.equal(byId('historyRows').children.length, 136);
});
