// SPDX-License-Identifier: GPL-3.0-only
const { test } = require('node:test');
const assert = require('node:assert/strict');
const appearance = require('../handset/web/appearance.js');

test('Auto recognizes known hardware and leaves unknown devices neutral', () => {
  assert.equal(appearance.resolveAuto('iPhone18,3'), 'modern'); // iPhone 17
  assert.equal(appearance.resolveAuto('iPhone17,5'), 'classic'); // iPhone 16e
  assert.equal(appearance.resolveAuto('iPhone14,6'), 'home');
  assert.equal(appearance.resolveAuto('iPad16,5'), 'tablet');
  assert.equal(appearance.resolveAuto('iPhone999,1'), 'minimal');
  assert.equal(appearance.resolveAuto('<script>'), 'minimal');
  assert.equal(appearance.resolveAuto(null), 'minimal');
});

test('saved values are allowlisted and earlier preferences stay separate', () => {
  const invalid = appearance.normalize({ style: 'url(javascript:alert(1))', material: '<svg>', buttons: 'false', shadow: null });
  assert.deepEqual(invalid, appearance.DEFAULTS);
  const stored = { getItem(key) { assert.equal(key, 'handset-appearance'); return '{"style":"screen","material":"blue","buttons":false,"shadow":false}'; } };
  assert.deepEqual(appearance.read(stored), { style: 'screen', material: 'blue', buttons: false, shadow: false });
  assert.deepEqual(appearance.read({ getItem() { throw Error('storage unavailable'); } }), appearance.DEFAULTS);
});

test('the visible opening keeps the video ratio in both orientations', () => {
  for (const style of Object.keys(appearance.STYLES).filter((key) => key !== 'auto')) {
    for (const [width, height] of [[1179, 2556], [2556, 1179], [2048, 1536], [1536, 2048]]) {
      const g = appearance.geometry(width, height, style);
      const outerW = g.ratio;
      const openingW = outerW * (1 - 2 * g.x);
      const openingH = 1 - 2 * outerW * g.y;
      assert.ok(Math.abs(openingW / openingH - width / height) < 1e-10, `${style} ${width}×${height}`);
    }
  }
});

test('screen only uses the raw display ratio and has no bezel', () => {
  assert.deepEqual(appearance.geometry(1080, 1920, 'screen'), {
    ratio: 1080 / 1920, x: 0, y: 0, landscape: false,
  });
});

function controllerFixture() {
  const values = new Map();
  const style = { setProperty(key, value) { this[key] = value; } };
  const shell = { dataset: {}, style, closest() { return { dataset: { dock: 'bottom' } }; } };
  const pane = { clientWidth: 920, clientHeight: 780 };
  const doc = {
    getElementById(id) { return id === 'phone-shell' ? shell : id === 'pane-dock' ? { offsetHeight: 48 } : { offsetHeight: 20 }; },
    querySelector(selector) { return selector === '.mirror-pane' ? pane : { offsetHeight: 20 }; },
  };
  const browser = {
    innerWidth: 920, innerHeight: 780,
    localStorage: { getItem(key) { return values.get(key) || null; }, setItem(key, value) { values.set(key, value); } },
    addEventListener() {}, ResizeObserver: class { observe() {} },
    requestAnimationFrame(fn) { fn(); }, PaneDock: { layout() {} },
  };
  return { controller: appearance.createController(doc, browser), shell, pane, values };
}

test('manual frame and finish persist across device switches and refresh', () => {
  const { controller, shell, values } = controllerFixture();
  controller.setDevice('iPhone18,3');
  assert.equal(controller.effectiveStyle(), 'modern');
  controller.setPreference('style', 'classic');
  controller.setPreference('material', 'blue');
  controller.setDevice('iPad16,5');
  assert.equal(controller.effectiveStyle(), 'classic');
  assert.equal(shell.dataset.material, 'blue');
  assert.deepEqual(appearance.read({ getItem(key) { return values.get(key); } }), controller.getPreferences());
  controller.setPreference('style', 'auto');
  assert.equal(controller.effectiveStyle(), 'tablet');
  controller.setDevice(null);
  assert.equal(controller.effectiveStyle(), 'minimal');
  controller.reset();
  assert.deepEqual(controller.getPreferences(), appearance.DEFAULTS);
});

test('display changes and resizing update orientation and fit within the pane', () => {
  const { controller, shell, pane } = controllerFixture();
  controller.setDisplay(2556, 1179, 'right');
  assert.equal(shell.dataset.orientation, 'right');
  assert.ok(parseInt(shell.style.width, 10) <= 920);
  pane.clientWidth = 500;
  pane.clientHeight = 650;
  controller.layout();
  assert.ok(parseInt(shell.style.width, 10) <= 500);
  controller.setDisplay(1179, 2556, 'left');
  assert.equal(shell.dataset.orientation, 'portrait');
  const previousHeight = shell.style.height;
  controller.setDisplay(-1, 0, 'right');
  assert.equal(shell.style.height, previousHeight);
  controller.clearDisplay();
  assert.equal(shell.dataset.orientation, 'portrait');
});
