// SPDX-License-Identifier: GPL-3.0-only
// Device chrome is independent of the mirrored canvas and its input coordinates.
(function (root) {
  'use strict';

  const STORAGE_KEY = 'handset-appearance';
  const STYLES = Object.freeze({
    auto: 'Auto', modern: 'Modern', classic: 'Classic', compact: 'Compact',
    minimal: 'Minimal', home: 'Classic iPhone', tablet: 'Tablet', screen: 'Screen only',
  });
  const MATERIALS = Object.freeze({
    graphite: 'Graphite', black: 'Black', silver: 'Silver',
    titanium: 'Natural titanium', blue: 'Deep blue',
  });
  const DEFAULTS = Object.freeze({ style: 'auto', material: 'graphite', buttons: true, shadow: true });

  function normalize(raw) {
    const value = raw && typeof raw === 'object' && !Array.isArray(raw) ? raw : {};
    return {
      style: Object.hasOwn(STYLES, value.style) ? value.style : DEFAULTS.style,
      material: Object.hasOwn(MATERIALS, value.material) ? value.material : DEFAULTS.material,
      buttons: typeof value.buttons === 'boolean' ? value.buttons : DEFAULTS.buttons,
      shadow: typeof value.shadow === 'boolean' ? value.shadow : DEFAULTS.shadow,
    };
  }

  function resolveAuto(productType) {
    if (typeof productType !== 'string') return 'minimal';
    if (/^iPad\d+,\d+$/.test(productType)) return 'tablet';
    const match = /^iPhone(\d+),(\d+)$/.exec(productType);
    if (!match) return 'minimal';
    const major = Number(match[1]);
    const minor = Number(match[2]);
    if (major === 17 && minor === 5) return 'classic'; // iPhone 16e
    if (major === 14 && minor === 6) return 'home';    // iPhone SE (3rd gen)
    if (major === 18 && minor >= 1 && minor <= 4) return 'modern';
    if (major === 17 && minor >= 1 && minor <= 4) return 'modern';
    if (major === 16 && minor >= 1 && minor <= 2) return 'modern';
    if (major === 15 && minor >= 2 && minor <= 5) return 'modern';
    if (major === 14 && minor >= 2 && minor <= 5) return 'classic';
    if (major === 14 && minor >= 7 && minor <= 8) return 'classic';
    return 'minimal';
  }

  // The rim's padding percentages are relative to its WIDTH. This formula
  // makes the *inner* opening match the canvas ratio exactly after padding.
  function geometry(width, height, style) {
    const ratio = width > 0 && height > 0 ? width / height : 71.5 / 146.7;
    const landscape = ratio > 1;
    const insets = style === 'screen' ? [0, 0]
      : style === 'home' ? (landscape ? [0.083, 0.019] : [0.019, 0.108])
      : style === 'tablet' ? [0.022, 0.022]
      : style === 'minimal' ? [0.018, 0.018]
      : [0.023, 0.023];
    const [x, y] = insets;
    return { ratio: ratio / (1 - 2 * x + 2 * ratio * y), x, y, landscape };
  }

  function read(storage) {
    try { return normalize(JSON.parse(storage.getItem(STORAGE_KEY))); }
    catch (_) { return normalize(null); }
  }

  function createController(doc, browser) {
    const shell = doc.getElementById('phone-shell');
    const pane = doc.querySelector('.mirror-pane');
    if (!shell || !pane) return null;
    let prefs = read(browser.localStorage);
    let productType = null;
    let display = null;
    let panel = null;
    let queued = false;

    function effectiveStyle() { return prefs.style === 'auto' ? resolveAuto(productType) : prefs.style; }
    function layout() {
      queued = false;
      const style = effectiveStyle();
      const fallback = style === 'tablet' ? [3, 4] : [71.5, 146.7];
      const [width, height] = display ? [display.width, display.height] : fallback;
      const g = geometry(width, height, style);
      const composition = shell.closest('.device-composition');
      const dock = doc.getElementById('pane-dock');
      const side = composition?.dataset.dock === 'side';
      const paneW = pane.clientWidth || browser.innerWidth - 36;
      const paneH = pane.clientHeight || browser.innerHeight - 160;
      const dockW = side ? (dock?.offsetWidth || 54) + 20 : 0;
      const dockH = side ? 0 : (dock?.offsetHeight || 48) + 18;
      const metaH = doc.querySelector('.stage-meta')?.offsetHeight || 0;
      const noteH = doc.getElementById('screen-note')?.offsetHeight || 0;
      const maxW = Math.max(100, paneW - dockW - 24);
      const maxH = Math.max(100, Math.min(900, paneH - dockH - metaH - noteH - 36));
      const h = Math.min(maxH, maxW / g.ratio);
      shell.style.width = `${Math.floor(h * g.ratio)}px`;
      shell.style.height = `${Math.floor(h)}px`;
      shell.style.setProperty('--inset-x', `${g.x * 100}%`);
      shell.style.setProperty('--inset-y', `${g.y * 100}%`);
      const radius = style === 'tablet' ? 0.047 : style === 'screen' ? 0 : 0.065;
      shell.style.setProperty('--frame-radius', `${Math.min(56, h * radius)}px`);
      shell.style.setProperty('--screen-radius', `${Math.min(46, h * radius * 0.72)}px`);
      shell.dataset.orientation = g.landscape ? (display?.side || 'left') : 'portrait';
      browser.PaneDock?.layout();
    }
    function scheduleLayout() {
      if (!queued) { queued = true; browser.requestAnimationFrame(layout); }
    }
    function apply() {
      shell.dataset.frame = effectiveStyle();
      shell.dataset.material = prefs.material;
      shell.dataset.buttons = String(prefs.buttons);
      shell.dataset.shadow = String(prefs.shadow);
      scheduleLayout();
      refreshPanel();
    }
    function save() {
      try { browser.localStorage.setItem(STORAGE_KEY, JSON.stringify(prefs)); } catch (_) {}
    }
    function setPreference(key, value) {
      prefs = normalize({ ...prefs, [key]: value });
      save();
      apply();
    }
    function reset() {
      prefs = normalize(null);
      save();
      apply();
    }
    function setDevice(value) {
      if (productType === value) return;
      productType = typeof value === 'string' ? value : null;
      if (prefs.style === 'auto') apply();
    }
    function setDisplay(width, height, side) {
      if (!Number.isFinite(width) || !Number.isFinite(height) || width < 1 || height < 1 || width > 10000 || height > 10000) return;
      const nextSide = side === 'right' ? 'right' : 'left';
      if (display?.width === width && display?.height === height && display?.side === nextSide) return;
      display = { width, height, side: nextSide };
      scheduleLayout();
    }
    function clearDisplay() { display = null; scheduleLayout(); }

    function refreshPanel() {
      if (!panel) return;
      panel.querySelectorAll('[data-frame-choice]').forEach((node) => {
        const active = node.dataset.frameChoice === prefs.style;
        node.setAttribute('aria-checked', String(active));
        node.classList.toggle('is-selected', active);
      });
      panel.querySelectorAll('[data-material-choice]').forEach((node) => {
        const active = node.dataset.materialChoice === prefs.material;
        node.setAttribute('aria-checked', String(active));
        node.classList.toggle('is-selected', active);
      });
      for (const key of ['buttons', 'shadow']) panel.querySelector(`[data-appearance-toggle="${key}"]`).checked = prefs[key];
      panel.querySelector('[data-auto-result]').textContent = `Auto currently uses ${STYLES[resolveAuto(productType)]}.`;
    }
    function mount(panelNode) {
      panel = panelNode;
      const section = doc.createElement('div');
      section.className = 'appearance-settings';
      const heading = doc.createElement('h3');
      heading.textContent = 'Device frame';
      const hint = doc.createElement('p');
      hint.className = 'appearance-hint';
      hint.dataset.autoResult = '';
      const cards = doc.createElement('div');
      cards.className = 'appearance-choices';
      cards.setAttribute('role', 'radiogroup');
      cards.setAttribute('aria-label', 'Device frame style');
      for (const [id, label] of Object.entries(STYLES)) {
        const button = doc.createElement('button');
        button.type = 'button';
        button.className = 'appearance-choice';
        button.dataset.frameChoice = id;
        button.setAttribute('role', 'radio');
        const preview = doc.createElement('span');
        preview.className = `appearance-preview preview-${id}`;
        preview.setAttribute('aria-hidden', 'true');
        const caption = doc.createElement('span');
        caption.textContent = label;
        button.append(preview, caption);
        button.addEventListener('click', () => setPreference('style', id));
        cards.append(button);
      }
      const materialTitle = doc.createElement('h3');
      materialTitle.textContent = 'Finish';
      const swatches = doc.createElement('div');
      swatches.className = 'appearance-materials';
      swatches.setAttribute('role', 'radiogroup');
      swatches.setAttribute('aria-label', 'Frame finish');
      for (const [id, label] of Object.entries(MATERIALS)) {
        const button = doc.createElement('button');
        button.type = 'button';
        button.className = 'appearance-swatch';
        button.dataset.materialChoice = id;
        button.setAttribute('role', 'radio');
        button.setAttribute('aria-label', label);
        button.title = label;
        button.addEventListener('click', () => setPreference('material', id));
        swatches.append(button);
      }
      const toggles = doc.createElement('div');
      toggles.className = 'appearance-toggles';
      for (const [id, label] of [['buttons', 'Show hardware buttons'], ['shadow', 'Device shadow']]) {
        const row = doc.createElement('label');
        const input = doc.createElement('input');
        input.type = 'checkbox';
        input.dataset.appearanceToggle = id;
        input.addEventListener('change', () => setPreference(id, input.checked));
        row.append(input, doc.createTextNode(label));
        toggles.append(row);
      }
      const resetButton = doc.createElement('button');
      resetButton.type = 'button';
      resetButton.className = 'appearance-reset';
      resetButton.textContent = 'Reset appearance';
      resetButton.addEventListener('click', reset);
      section.append(heading, hint, cards, materialTitle, swatches, toggles, resetButton);
      panel.append(section);
      refreshPanel();
    }

    browser.addEventListener('resize', scheduleLayout);
    new browser.ResizeObserver(scheduleLayout).observe(pane);
    apply();
    return { setDevice, setDisplay, clearDisplay, setPreference, reset, mount, layout: scheduleLayout, getPreferences: () => ({ ...prefs }), effectiveStyle };
  }

  const api = { STYLES, MATERIALS, DEFAULTS, normalize, resolveAuto, geometry, read, createController };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (root?.document) root.PaneAppearance = createController(root.document, root);
})(typeof window === 'undefined' ? globalThis : window);
