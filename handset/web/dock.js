// SPDX-License-Identifier: GPL-3.0-only
// One registry drives the dock, More tray, display controls, and customization.
(function () {
  if (window.PaneDock) return;
  const api = window.PaneActions;
  const $ = (selector) => document.querySelector(selector);
  const $$ = (selector) => [...document.querySelectorAll(selector)];
  const live = () => $('#workspace').classList.contains('is-live');
  const icons = {
    home: '<path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/>',
    switcher: '<rect x="3" y="4" width="14" height="16" rx="2"/><path d="M21 7v10"/>',
    gesture: '<path d="M8 13V7a2 2 0 0 1 4 0v5-8a2 2 0 0 1 4 0v8-5a2 2 0 0 1 4 0v9c0 3-2 5-5 5h-4c-2 0-3-1-4-3l-3-4a2 2 0 0 1 3-2l1 1z"/>',
    camera: '<path d="M4 7h4l2-3h4l2 3h4a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2z"/><circle cx="12" cy="13" r="3"/>',
    record: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/>',
    keyboard: '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M5 9h.01M9 9h.01M13 9h.01M17 9h.01M5 12h.01M9 12h.01M13 12h.01M17 12h.01M7 16h10"/>',
    audio: '<path d="M4 9H2v6h2l6 4V5L4 9zM14 9a4 4 0 0 1 0 6M17 6a8 8 0 0 1 0 12"/>',
    volumeUp: '<path d="M4 9H2v6h2l6 4V5L4 9zM14 9a4 4 0 0 1 0 6M18 8v8m-4-4h8"/>',
    volumeDown: '<path d="M4 9H2v6h2l6 4V5L4 9zM14 9a4 4 0 0 1 0 6M17 12h5"/>',
    mute: '<path d="M4 9H2v6h2l6 4V5L4 9zM15 9l6 6m0-6-6 6"/>',
    lock: '<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
    siri: '<path d="M3 12h2m2-5v10m3-14v18m3-14v10m3-13v16m3-10v4m2-2h1"/>',
    clipboardOut: '<rect x="5" y="5" width="13" height="16" rx="2"/><path d="M9 5V3h5v2m1 8h7m-3-3 3 3-3 3"/>',
    clipboardIn: '<rect x="6" y="5" width="13" height="16" rx="2"/><path d="M10 5V3h5v2M2 13h8m-3-3-3 3 3 3"/>',
    refresh: '<path d="M20 11a8 8 0 1 0-2 6M20 4v7h-7"/>',
    help: '<circle cx="12" cy="12" r="10"/><path d="M9 9a3 3 0 1 1 5 2c-2 1-2 2-2 3m0 4h.01"/>',
    display: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M8 8h8v8H8z"/>',
    zoomIn: '<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6M10 7v6M7 10h6"/>',
    zoomOut: '<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6M7 10h6"/>',
    fit: '<path d="M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5M7 7h10v10H7z"/>',
    rotateCcw: '<path d="M3 11a9 9 0 1 0 3-6M3 4v7h7"/>',
    rotateCw: '<path d="M21 11a9 9 0 1 1-3-6m3-1v7h-7"/>',
    compact: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M10 11h9v7h-9z"/>',
    fullscreen: '<path d="M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5"/>',
    more: '<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
    orient: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 14h18"/>',
    settings: '<path d="M4 7h16M4 12h16M4 17h16"/><circle cx="9" cy="7" r="2" fill="#151c27"/><circle cx="15" cy="12" r="2" fill="#151c27"/>',
    bell: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9zM10 21h4"/>',
    left: '<path d="M20 12H4m7-7-7 7 7 7"/>',
    right: '<path d="M4 12h16m-7-7 7 7-7 7"/>',
  };
  const svg = (name) => `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name] || icons.more}</svg>`;
  const buttonCommand = (name) => api.mirrorPost('/button', { name, state: 'press' });
  let recording = false;
  let audioConnected = false;
  const actions = [
    { id: 'home', label: 'Home', icon: 'home', execute: () => api.gesture('home'), isDisabled: () => !live() },
    { id: 'switcher', label: 'App switcher', icon: 'switcher', execute: () => api.gesture('switcher'), isDisabled: () => !live() },
    { id: 'gestures', label: 'Gestures', icon: 'gesture', popover: 'gestures', isDisabled: () => !live() },
    { id: 'screenshot', label: 'Screenshot', icon: 'camera', execute: () => api.mirrorMessage('screenshot'), isDisabled: () => !live() },
    { id: 'record', label: 'Record screen', icon: 'record', execute: () => api.mirrorMessage('record'), isDisabled: () => !live(), isActive: () => recording },
    { id: 'keyboard', label: 'Keyboard input', icon: 'keyboard', execute: () => api.setKeyboard(!window.handsetKeyboardOn), isDisabled: () => !live(), isActive: () => live() && !!window.handsetKeyboardOn },
    { id: 'audio', label: 'AirPlay audio setup', icon: 'audio', popover: 'audio', isActive: () => audioConnected },
    { id: 'volume-up', label: 'Volume up', icon: 'volumeUp', execute: () => buttonCommand('volume-up'), isDisabled: () => !live() },
    { id: 'volume-down', label: 'Volume down', icon: 'volumeDown', execute: () => buttonCommand('volume-down'), isDisabled: () => !live() },
    { id: 'mute', label: 'Mute button', icon: 'mute', execute: () => buttonCommand('mute'), isDisabled: () => !live() },
    { id: 'lock', label: 'Lock iPhone', icon: 'lock', execute: () => buttonCommand('lock'), isDisabled: () => !live() },
    { id: 'siri', label: 'Siri button', icon: 'siri', execute: () => buttonCommand('siri'), isDisabled: () => !live() },
    { id: 'clip-to', label: 'Send clipboard text to iPhone', icon: 'clipboardOut', execute: () => api.syncClipboard('to-device'), isDisabled: () => !live() },
    { id: 'clip-from', label: 'Get clipboard text from iPhone', icon: 'clipboardIn', execute: () => api.syncClipboard('from-device'), isDisabled: () => !live() },
    { id: 'refresh', label: 'Refresh connection', icon: 'refresh', execute: api.load },
    { id: 'help', label: 'How to run Pane', icon: 'help', execute: api.toggleRunGuide },
    { id: 'display', label: 'Display controls', icon: 'display', popover: 'display' },
    { id: 'zoom-out', label: 'Zoom out', icon: 'zoomOut', execute: () => api.mirrorMessage('zoom-out'), isDisabled: () => !live() },
    { id: 'zoom-fit', label: 'Fit view', icon: 'fit', execute: () => api.mirrorMessage('zoom-reset'), isDisabled: () => !live() },
    { id: 'zoom-in', label: 'Zoom in', icon: 'zoomIn', execute: () => api.mirrorMessage('zoom-in'), isDisabled: () => !live() },
    { id: 'rotate-ccw', label: 'Rotate view counterclockwise', icon: 'rotateCcw', execute: () => api.mirrorMessage('rotate', { deg: -90 }), isDisabled: () => !live() },
    { id: 'rotate-cw', label: 'Rotate view clockwise', icon: 'rotateCw', execute: () => api.mirrorMessage('rotate', { deg: 90 }), isDisabled: () => !live() },
    { id: 'compact', label: 'Toggle compact window', icon: 'compact', execute: () => api.setCompact(!document.body.classList.contains('is-compact')), isActive: () => document.body.classList.contains('is-compact') },
    { id: 'fullscreen', label: 'Toggle fullscreen', icon: 'fullscreen', execute: api.toggleFullscreen, isDisabled: () => !live(), isActive: () => !!document.fullscreenElement },
    { id: 'notifications', label: 'Notifications', icon: 'bell', execute: () => api.gesture('notifications'), isDisabled: () => !live() },
    { id: 'control-center', label: 'Control Center', icon: 'settings', execute: () => api.gesture('control'), isDisabled: () => !live() },
    { id: 'swipe-left', label: 'Swipe left', icon: 'left', execute: () => api.swipe('left'), isDisabled: () => !live() },
    { id: 'swipe-right', label: 'Swipe right', icon: 'right', execute: () => api.swipe('right'), isDisabled: () => !live() },
    { id: 'more', label: 'More tools', icon: 'more', system: true, popover: 'more' },
    { id: 'orientation', label: 'Switch toolbar orientation', icon: 'orient', system: true, execute: toggleOrientation },
  ];
  const byId = new Map(actions.map((action) => [action.id, action]));
  if (byId.size !== actions.length) throw new Error('Duplicate dock action ID');
  const customizable = actions.filter((action) => !action.system).map((action) => action.id);
  const defaultPinned = ['home', 'switcher', 'gestures', 'screenshot', 'record', 'keyboard', 'audio', 'volume-up', 'volume-down', 'mute', 'display'];
  const configKey = 'handset-toolbar-config';
  function readPinned() {
    try {
      const stored = JSON.parse(localStorage.getItem(configKey));
      if (stored?.version !== 1 || !Array.isArray(stored.pinnedActions)) return [...defaultPinned];
      return [...new Set(stored.pinnedActions.filter((id) => typeof id === 'string' && customizable.includes(id)))];
    } catch (_) { return [...defaultPinned]; }
  }
  let pinned = readPinned();
  let preferred = localStorage.getItem('handset-dock') === 'side' ? 'side' : 'bottom';
  let effective = 'bottom';
  let renderedOrientation = '';
  let renderedCapacity = -1;
  let visible = [];
  let overflow = [];
  let editing = false;
  let dragId = null;
  let dropIndex = null;
  let openName = null;
  let trigger = null;
  let initialized = false;
  const dock = document.createElement('div');
  dock.id = 'pane-dock';
  dock.className = 'pane-dock';
  dock.setAttribute('role', 'toolbar');
  dock.setAttribute('aria-label', 'iPhone controls');
  const composition = document.createElement('div');
  composition.className = 'device-composition';
  const panels = document.createElement('div');
  panels.id = 'pane-popovers';
  panels.dataset.paneUi = '';
  const pop = {};

  function savePinned() {
    try { localStorage.setItem(configKey, JSON.stringify({ version: 1, pinnedActions: pinned })); } catch (_) {}
  }
  function makePanel(name, title) {
    const panel = document.createElement('section');
    panel.className = 'pane-popover';
    panel.id = `pane-popover-${name}`;
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-label', title);
    panel.hidden = true;
    panel.innerHTML = `<div class="popover-head"><h2>${title}</h2><button type="button" class="popover-close" data-close-popover aria-label="Close ${title}">×</button></div>`;
    panels.append(panel);
    pop[name] = panel;
    return panel;
  }
  function buttonFor(id, kind = 'dock') {
    const action = byId.get(id);
    const button = document.createElement('button');
    button.type = 'button';
    button.className = kind === 'dock' ? 'dock-action' : 'tool-tile';
    button.dataset.action = id;
    button.setAttribute('aria-label', action.label);
    button.setAttribute('data-tooltip', action.label);
    button.title = action.label;
    button.innerHTML = svg(action.icon);
    if (action.popover) {
      button.setAttribute('aria-haspopup', 'dialog');
      button.setAttribute('aria-controls', `pane-popover-${action.popover}`);
    }
    if (editing && !action.system && kind !== 'display') {
      button.draggable = true;
      button.dataset.toolId = id;
      button.title = `Move ${action.label}`;
    }
    return button;
  }
  function capacity() {
    const space = effective === 'side' ? window.innerHeight - 100 : window.innerWidth - 24;
    return Math.max(0, Math.floor((space - 112) / 43));
  }
  function renderDock() {
    const count = capacity();
    renderedOrientation = effective;
    renderedCapacity = count;
    visible = pinned.slice(0, count);
    overflow = pinned.slice(count);
    dock.replaceChildren(...visible.map((id) => buttonFor(id)));
    if (visible.length) {
      const separator = document.createElement('span');
      separator.className = 'dock-separator';
      separator.setAttribute('aria-hidden', 'true');
      dock.append(separator);
    }
    dock.append(buttonFor('more'), buttonFor('orientation'));
    dock.dataset.orientation = effective;
    dock.classList.toggle('is-editing', editing);
    if (trigger?.dataset.action && !trigger.isConnected) {
      trigger = dock.querySelector(`[data-action="${trigger.dataset.action}"]`) || dock.querySelector('[data-action="more"]');
    }
    if (editing) renderCustomize();
    if (openName === 'more') renderMore();
    refresh();
  }
  function layout() {
    const phoneWidth = $('#phone-shell').getBoundingClientRect().width;
    const available = (window.innerWidth - phoneWidth) / 2;
    const next = preferred === 'side' && !document.body.classList.contains('is-compact') && available >= 96 && window.innerHeight >= 560 ? 'side' : 'bottom';
    if (next !== effective && openName && openName !== 'customize') close(false);
    effective = next;
    composition.dataset.dock = effective;
    if (next !== renderedOrientation) window.PaneAppearance?.layout();
    if (renderedOrientation !== effective || renderedCapacity !== capacity()) renderDock();
    if (openName) requestAnimationFrame(() => place(pop[openName], trigger));
    requestAnimationFrame(positionSpotlight);
  }
  function positionSpotlight() {
    const area = $('#workspace').getBoundingClientRect();
    const phone = $('#phone-shell').getBoundingClientRect();
    if (!area.width || !area.height) return;
    $('#workspace').style.setProperty('--spot-x', `${phone.left + phone.width / 2 - area.left}px`);
    $('#workspace').style.setProperty('--spot-y', `${phone.top + phone.height / 2 - area.top}px`);
  }
  function toggleOrientation() {
    preferred = preferred === 'side' ? 'bottom' : 'side';
    localStorage.setItem('handset-dock', preferred);
    if (!editing) close(false);
    layout();
  }
  function refresh() {
    $$('#pane-dock [data-action], #pane-popovers [data-action]').forEach((button) => {
      const action = byId.get(button.dataset.action);
      if (!action) return;
      const inEditTray = !!button.closest('#pane-popover-customize');
      button.disabled = !inEditTray && !editing && !!action.isDisabled?.();
      button.classList.toggle('is-active', !editing && (!!action.isActive?.() || !!(action.popover && openName === action.popover)));
      button.classList.toggle('is-recording', action.id === 'record' && recording);
      if (action.popover) button.setAttribute('aria-expanded', String(openName === action.popover));
    });
    $('#connection-entry')?.setAttribute('aria-expanded', String(openName === 'connection'));
  }
  function place(panel, anchor) {
    if (!panel || !anchor) return;
    const r = anchor.getBoundingClientRect();
    const p = panel.getBoundingClientRect();
    const pad = 10;
    let left = effective === 'side' ? r.right + 12 : r.left + r.width / 2 - p.width / 2;
    if (effective === 'side' && left + p.width > innerWidth - pad) left = r.left - p.width - 12;
    left = Math.max(pad, Math.min(left, innerWidth - p.width - pad));
    let top = effective === 'bottom' ? r.top - p.height - 12 : r.top + r.height / 2 - p.height / 2;
    if (top < pad) top = r.bottom + 12;
    top = Math.max(pad, Math.min(top, innerHeight - p.height - pad));
    const phone = $('#phone-shell').getBoundingClientRect();
    if (top < phone.bottom && top + p.height > phone.top && left < phone.right && left + p.width > phone.left) {
      if (phone.right + 12 + p.width <= innerWidth - pad) left = phone.right + 12;
      else if (phone.left - 12 - p.width >= pad) left = phone.left - 12 - p.width;
    }
    panel.style.left = `${left}px`;
    panel.style.top = `${top}px`;
  }
  function close(restore = true) {
    if (!openName) return;
    pop[openName].hidden = true;
    const old = trigger;
    const wasEditing = openName === 'customize';
    openName = null;
    trigger = null;
    if (wasEditing) {
      editing = false;
      clearDrag();
      renderDock();
    }
    refresh();
    if (restore) old?.focus();
  }
  async function open(name, anchor) {
    if (openName === name) return close();
    close(false);
    if (anchor.closest('.pane-popover')) anchor = dock.querySelector(`[data-action="${name}"]`) || dock.querySelector('[data-action="more"]');
    if (anchor && getComputedStyle(anchor).display === 'none') anchor = dock.querySelector('[data-action="more"]');
    if (name === 'more') renderMore();
    openName = name;
    trigger = anchor;
    pop[name].hidden = false;
    pop[name].querySelector('.popover-close')?.focus();
    requestAnimationFrame(() => place(pop[name], anchor));
    if (name === 'audio') {
      $('#audio-popup').hidden = false;
      await api.enableAirPlay?.();
      await api.refreshAirPlayUi();
    }
    refresh();
  }
  async function run(id, button) {
    const action = byId.get(id);
    if (!action) return;
    if (editing) {
      if (id === 'orientation') return toggleOrientation();
      if (button.closest('#customize-available')) return pinAt(id, pinned.length);
      return;
    }
    if (action.isDisabled?.()) return;
    if (action.popover) return open(action.popover, button);
    button.dataset.loading = 'true';
    try { await action.execute?.(); }
    finally { delete button.dataset.loading; refresh(); }
  }
  function renderMore() {
    const panel = pop.more;
    const grid = panel.querySelector('.more-grid');
    if (!grid) return;
    const ids = [...overflow, ...customizable.filter((id) => !pinned.includes(id))];
    grid.replaceChildren(...ids.map((id) => buttonFor(id, 'tray')));
    grid.hidden = ids.length === 0;
    panel.querySelector('.more-empty').hidden = ids.length !== 0;
    refresh();
  }
  function renderCustomize() {
    const panel = pop.customize;
    if (!panel) return;
    const available = panel.querySelector('#customize-available');
    const unpinned = customizable.filter((id) => !pinned.includes(id));
    available.replaceChildren(...unpinned.map((id) => buttonFor(id, 'tray')));
    available.classList.toggle('is-empty', unpinned.length === 0);
    const overflowGrid = panel.querySelector('#customize-overflow');
    overflowGrid.replaceChildren(...overflow.map((id) => buttonFor(id, 'tray')));
    panel.querySelector('.customize-overflow-wrap').hidden = overflow.length === 0;
    const select = panel.querySelector('#pinned-select');
    const previous = select.value;
    select.replaceChildren(...pinned.map((id) => new Option(byId.get(id).label, id)));
    if (pinned.includes(previous)) select.value = previous;
    panel.querySelector('.pinned-controls').hidden = pinned.length === 0;
    panel.querySelector('.customize-instruction').textContent = unpinned.length ? 'Drag tools onto the dock, or select a tool to pin it.' : 'All available tools are pinned.';
    if (openName === 'customize') requestAnimationFrame(() => place(panel, trigger));
  }
  function enterCustomize() {
    close(false);
    editing = true;
    openName = 'customize';
    trigger = dock.querySelector('[data-action="more"]');
    pop.customize.hidden = false;
    renderDock();
    trigger = dock.querySelector('[data-action="more"]');
    pop.customize.querySelector('.popover-close')?.focus();
    requestAnimationFrame(() => place(pop.customize, trigger));
  }
  function setPinned(next) {
    pinned = [...new Set(next.filter((id) => customizable.includes(id)))];
    savePinned();
    renderDock();
  }
  function pinAt(id, index) {
    if (!customizable.includes(id)) return;
    const next = pinned.filter((value) => value !== id);
    const original = pinned.indexOf(id);
    if (original >= 0 && original < index) index--;
    next.splice(Math.max(0, Math.min(index, next.length)), 0, id);
    if (next.join('|') !== pinned.join('|')) setPinned(next);
  }
  function unpin(id) {
    if (pinned.includes(id)) setPinned(pinned.filter((value) => value !== id));
  }
  function moveSelected(delta) {
    const id = $('#pinned-select').value;
    const index = pinned.indexOf(id);
    const to = index + delta;
    if (index < 0 || to < 0 || to >= pinned.length) return;
    const next = [...pinned];
    [next[index], next[to]] = [next[to], next[index]];
    setPinned(next);
    $('#pinned-select').value = id;
  }
  function clearDrag() {
    dragId = null;
    dropIndex = null;
    dock.classList.remove('drag-target', 'drop-empty');
    pop.customize?.querySelector('#customize-available')?.classList.remove('drag-target');
    $$('.dock-action').forEach((button) => button.classList.remove('drop-before', 'drop-after'));
  }
  function markDockDrop(index) {
    dropIndex = index;
    $$('.dock-action').forEach((button) => button.classList.remove('drop-before', 'drop-after'));
    dock.classList.add('drag-target');
    const items = [...dock.querySelectorAll('.dock-action[data-tool-id]')];
    if (!items.length) dock.classList.add('drop-empty');
    else if (index < items.length) items[index].classList.add('drop-before');
    else items.at(-1).classList.add('drop-after');
  }
  function onDragOver(event) {
    if (!editing || !dragId) return;
    if (dock.contains(event.target)) {
      event.preventDefault();
      event.dataTransfer.dropEffect = 'move';
      const axis = effective === 'side' ? 'y' : 'x';
      const point = axis === 'x' ? event.clientX : event.clientY;
      const items = [...dock.querySelectorAll('.dock-action[data-tool-id]')];
      const index = items.findIndex((item) => {
        const rect = item.getBoundingClientRect();
        return point < (axis === 'x' ? rect.left + rect.width / 2 : rect.top + rect.height / 2);
      });
      markDockDrop(index < 0 ? items.length : index);
      $('#customize-available').classList.remove('drag-target');
    } else if ($('#customize-available').contains(event.target)) {
      event.preventDefault();
      event.dataTransfer.dropEffect = 'move';
      $('#customize-available').classList.add('drag-target');
      dock.classList.remove('drag-target');
    }
  }
  function onDrop(event) {
    if (!editing || !dragId) return;
    if (dock.contains(event.target)) {
      event.preventDefault();
      pinAt(dragId, dropIndex ?? visible.length);
    } else if ($('#customize-available').contains(event.target)) {
      event.preventDefault();
      unpin(dragId);
    }
    clearDrag();
  }
  function build() {
    if (initialized) return;
    initialized = true;
    const phone = $('#phone-shell');
    phone.parentNode.insertBefore(composition, phone);
    composition.append(phone, dock);
    document.body.append(panels);
    const gestures = makePanel('gestures', 'Gestures');
    const gestureGrid = $('.control-grid');
    gestures.append(gestureGrid);
    gestureGrid.querySelectorAll('button').forEach((button) => {
      const id = button.dataset.gesture === 'home' ? 'home' : button.dataset.gesture === 'switcher' ? 'switcher' : button.dataset.gesture === 'notifications' ? 'notifications' : button.dataset.gesture === 'control' ? 'control-center' : `swipe-${button.dataset.swipe}`;
      button.dataset.action = id;
      button.removeAttribute('data-gesture');
      button.removeAttribute('data-swipe');
      button.textContent = byId.get(id).label;
      button.insertAdjacentHTML('afterbegin', svg(byId.get(id).icon));
    });
    const display = makePanel('display', 'Display');
    const displayPrimary = document.createElement('div');
    displayPrimary.className = 'display-icon-row';
    displayPrimary.append(...['zoom-out', 'zoom-fit', 'zoom-in', 'rotate-ccw', 'rotate-cw'].map((id) => buttonFor(id, 'display')));
    const displaySecondary = document.createElement('div');
    displaySecondary.className = 'display-icon-row secondary';
    displaySecondary.append(...['compact', 'fullscreen'].map((id) => buttonFor(id, 'display')));
    display.append(displayPrimary, displaySecondary);
    window.PaneAppearance?.mount(display);
    const connection = makePanel('connection', 'Connection');
    connection.append($('.panel-start'), $('#device-card'), $('.card-details'));
    $('#kb-toggle')?.remove();
    const audio = makePanel('audio', 'AirPlay audio');
    const audioPopup = $('#audio-popup');
    audio.append(audioPopup);
    audioPopup.hidden = false;
    const more = makePanel('more', 'More');
    const moreGrid = document.createElement('div');
    moreGrid.className = 'more-grid';
    const empty = document.createElement('p');
    empty.className = 'more-empty';
    empty.textContent = 'All tools are on the toolbar.';
    const customizeEntry = document.createElement('button');
    customizeEntry.type = 'button';
    customizeEntry.className = 'customize-entry';
    customizeEntry.dataset.customize = '';
    customizeEntry.innerHTML = `${svg('settings')}<span>Customize toolbar</span>`;
    more.append(moreGrid, empty, customizeEntry);
    const customize = makePanel('customize', 'Customize');
    customize.classList.add('customize-panel');
    customize.querySelector('.popover-close').textContent = 'Done';
    customize.querySelector('.popover-close').setAttribute('aria-label', 'Done customizing toolbar');
    const instruction = document.createElement('p');
    instruction.className = 'customize-instruction';
    const available = document.createElement('div');
    available.id = 'customize-available';
    available.className = 'customize-grid';
    available.setAttribute('aria-label', 'Available tools');
    const overflowWrap = document.createElement('div');
    overflowWrap.className = 'customize-overflow-wrap';
    overflowWrap.innerHTML = '<p class="customize-label">Pinned, temporarily in More</p><div class="customize-grid" id="customize-overflow"></div>';
    const controls = document.createElement('div');
    controls.className = 'pinned-controls';
    controls.innerHTML = '<label for="pinned-select">Pinned order</label><select id="pinned-select" aria-label="Choose a pinned tool"></select><div class="pin-buttons"><button type="button" data-edit="earlier" aria-label="Move selected tool earlier">↑</button><button type="button" data-edit="later" aria-label="Move selected tool later">↓</button><button type="button" data-edit="remove" aria-label="Remove selected tool from toolbar">Remove</button></div>';
    const reset = document.createElement('button');
    reset.type = 'button';
    reset.className = 'reset-toolbar';
    reset.dataset.edit = 'reset';
    reset.textContent = 'Reset to default';
    customize.append(instruction, available, overflowWrap, controls, reset);
    $('#tool-note') && $('.mirror-pane').append($('#tool-note'));
    connection.append($('#control-hint'));
    const bar = $('.bar');
    const entry = document.createElement('button');
    entry.id = 'connection-entry';
    entry.className = 'connection-entry';
    entry.type = 'button';
    entry.dataset.action = 'connection';
    entry.setAttribute('aria-haspopup', 'dialog');
    entry.setAttribute('aria-controls', 'pane-popover-connection');
    entry.setAttribute('aria-label', 'Connection and device settings');
    const islandIcon = document.createElement('span');
    islandIcon.className = 'island-icon';
    islandIcon.setAttribute('aria-hidden', 'true');
    islandIcon.innerHTML = '<svg viewBox="0 0 20 20" fill="none"><rect x="5.5" y="2" width="9" height="16" rx="2" stroke="currentColor" stroke-width="1.5"/><circle cx="10" cy="15.5" r=".75" fill="currentColor"/></svg>';
    const indicator = document.createElement('span');
    indicator.className = 'island-indicator';
    indicator.setAttribute('aria-hidden', 'true');
    const chevron = document.createElement('span');
    chevron.className = 'island-chevron';
    chevron.setAttribute('aria-hidden', 'true');
    chevron.innerHTML = '<svg viewBox="0 0 20 20" fill="none"><path d="m5 7.5 5 5 5-5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    entry.append(islandIcon, indicator, $('.stage-meta'), chevron);
    bar.insertBefore(entry, $('.bar-actions'));
    byId.set('connection', { id: 'connection', popover: 'connection' });
    $('.bar-actions').querySelectorAll('#toggle-compact, #open-audio, #toggle-guide, #refresh').forEach((el) => el.remove());
    $('#remote-panel').remove();
    $('.control-pane').remove();
    $('.foot').hidden = true;
    const guideClose = document.createElement('button');
    guideClose.type = 'button';
    guideClose.className = 'guide-close';
    guideClose.textContent = 'Close guide';
    guideClose.addEventListener('click', api.toggleRunGuide);
    $('#run-guide').prepend(guideClose);

    document.addEventListener('click', (event) => {
      const target = event.target;
      if (target.closest('[data-close-popover], #audio-popup-ok')) return close();
      if (target.closest('[data-customize]')) return enterCustomize();
      const editButton = target.closest('[data-edit]');
      if (editButton && editing) {
        const id = $('#pinned-select').value;
        if (editButton.dataset.edit === 'earlier') moveSelected(-1);
        if (editButton.dataset.edit === 'later') moveSelected(1);
        if (editButton.dataset.edit === 'remove') unpin(id);
        if (editButton.dataset.edit === 'reset') setPinned(defaultPinned);
        return;
      }
      const button = target.closest('[data-action]');
      if (button) return run(button.dataset.action, button);
      if (openName && !target.closest('.pane-popover')) close(false);
    });
    document.addEventListener('keydown', (event) => {
      if (event.key !== 'Escape') return;
      if (dragId) { event.preventDefault(); event.stopPropagation(); clearDrag(); return; }
      if (openName) { event.preventDefault(); event.stopPropagation(); close(); }
    }, true);
    document.addEventListener('dragstart', (event) => {
      const tile = event.target.closest('[data-tool-id]');
      if (!editing || !tile || !customizable.includes(tile.dataset.toolId)) { event.preventDefault(); return; }
      dragId = tile.dataset.toolId;
      event.dataTransfer.effectAllowed = 'move';
      event.dataTransfer.setData('text/plain', dragId);
      tile.classList.add('is-dragging');
    });
    document.addEventListener('dragover', onDragOver);
    document.addEventListener('drop', onDrop);
    document.addEventListener('dragend', () => { $$('.is-dragging').forEach((node) => node.classList.remove('is-dragging')); clearDrag(); });
    $('#screen-view')?.addEventListener('focus', () => close(false));
    window.addEventListener('blur', () => { if (document.activeElement === $('#screen-view')) close(false); });
    window.addEventListener('resize', layout);
    new ResizeObserver(positionSpotlight).observe($('#phone-shell'));
    document.addEventListener('fullscreenchange', refresh);
    new MutationObserver(() => { refresh(); layout(); }).observe($('#workspace'), { attributes: true, attributeFilter: ['class'] });
    layout();
  }
  window.PaneDock = {
    build, layout, refresh,
    setRecording(value) { recording = value; refresh(); },
    setAudio(value) { audioConnected = value; refresh(); },
  };
  build();
})();
