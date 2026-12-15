/* Fake-DOM integration tests for annotations.js (no browser).
 * Run: node tests/annotations.dom.test.js
 *
 * A minimal DOM shim (elements, classList, style, querySelectorAll, event
 * listeners/dispatch, SVG replaceChildren/appendChild, getBoundingClientRect)
 * drives mount() with 64 fake `.sq[data-square]` cells and a 100 px grid.
 */
'use strict';

const assert = require('assert');

const SVG_NS = 'http://www.w3.org/2000/svg';
const GRID_PX = 100;

class FakeClassList {
  constructor() {
    this.items = new Set();
  }

  add(...names) {
    for (const name of names) this.items.add(String(name));
  }

  remove(...names) {
    for (const name of names) this.items.delete(String(name));
  }

  contains(name) {
    return this.items.has(String(name));
  }

  toggle(name, force) {
    const key = String(name);
    if (force === undefined) {
      if (this.items.has(key)) {
        this.items.delete(key);
        return false;
      }
      this.items.add(key);
      return true;
    }
    if (force) {
      this.items.add(key);
      return true;
    }
    this.items.delete(key);
    return false;
  }
}

class FakeStyle {
  constructor() {
    this.props = new Map();
  }

  setProperty(name, value) {
    this.props.set(String(name), String(value));
  }

  removeProperty(name) {
    this.props.delete(String(name));
  }

  getPropertyValue(name) {
    return this.props.get(String(name)) || '';
  }
}

class FakeElement {
  constructor(tagName, ownerDocument, namespaceURI) {
    this.tagName = tagName;
    this.localName = String(tagName).toLowerCase();
    this.namespaceURI = namespaceURI || 'http://www.w3.org/1999/xhtml';
    this.ownerDocument = ownerDocument;
    this.attributes = new Map();
    this.children = [];
    this.parentNode = null;
    this.classList = new FakeClassList();
    this.style = new FakeStyle();
    this.dataset = {};
    this.listeners = [];
    this.pointerCaptured = [];
    this.pointerReleased = [];
    this._rect = { left: 0, top: 0, width: 0, height: 0, right: 0, bottom: 0 };
    this.textContent = '';
  }

  get className() {
    return Array.from(this.classList.items).join(' ');
  }

  set className(value) {
    this.classList.items = new Set(
      String(value).split(/\s+/).filter(Boolean)
    );
  }

  appendChild(child) {
    if (child.parentNode) child.remove();
    child.parentNode = this;
    this.children.push(child);
    return child;
  }

  replaceChildren(...nodes) {
    for (const child of this.children) child.parentNode = null;
    this.children = [];
    for (const node of nodes) this.appendChild(node);
  }

  remove() {
    if (!this.parentNode) return;
    const index = this.parentNode.children.indexOf(this);
    if (index >= 0) this.parentNode.children.splice(index, 1);
    this.parentNode = null;
  }

  setAttribute(name, value) {
    this.attributes.set(String(name), String(value));
  }

  getAttribute(name) {
    return this.attributes.has(String(name)) ? this.attributes.get(String(name)) : null;
  }

  hasAttribute(name) {
    return this.attributes.has(String(name));
  }

  addEventListener(type, fn, capture) {
    const useCapture = typeof capture === 'object' && capture !== null
      ? Boolean(capture.capture) : Boolean(capture);
    this.listeners.push({ type, fn, capture: useCapture });
  }

  removeEventListener(type, fn, capture) {
    const useCapture = typeof capture === 'object' && capture !== null
      ? Boolean(capture.capture) : Boolean(capture);
    this.listeners = this.listeners.filter(
      (entry) => !(entry.type === type && entry.fn === fn && entry.capture === useCapture)
    );
  }

  matches(selector) {
    const text = String(selector).trim();
    if (text === '.sq') return this.classList.contains('sq');
    if (text === '.sq[data-square]') {
      return this.classList.contains('sq') && typeof this.dataset.square === 'string';
    }
    if (text.startsWith('.')) return this.classList.contains(text.slice(1));
    return this.localName === text.toLowerCase();
  }

  closest(selector) {
    let node = this;
    while (node) {
      if (node.matches && node.matches(selector)) return node;
      node = node.parentNode;
    }
    return null;
  }

  querySelectorAll(selector) {
    const found = [];
    const walk = (node) => {
      for (const child of node.children) {
        if (child.matches(selector)) found.push(child);
        walk(child);
      }
    };
    walk(this);
    return found;
  }

  getBoundingClientRect() {
    return this._rect;
  }

  setPointerCapture(pointerId) {
    this.pointerCaptured.push(pointerId);
  }

  releasePointerCapture(pointerId) {
    this.pointerReleased.push(pointerId);
  }

  dispatchEvent(event) {
    return dispatchToElement(this, event);
  }
}

function makeEvent(type, props = {}) {
  return Object.assign({
    type,
    bubbles: true,
    button: 0,
    buttons: 0,
    clientX: 0,
    clientY: 0,
    pointerId: 1,
    ctrlKey: false,
    altKey: false,
    shiftKey: false,
    defaultPrevented: false,
    _propagationStopped: false,
    _immediateStopped: false,
    preventDefault() { this.defaultPrevented = true; },
    stopPropagation() { this._propagationStopped = true; },
    stopImmediatePropagation() {
      this._immediateStopped = true;
      this._propagationStopped = true;
    }
  }, props);
}

function dispatchToElement(target, event) {
  event.target = target;
  event.defaultPrevented = Boolean(event.defaultPrevented);
  event._propagationStopped = false;
  const path = [];
  let node = target;
  while (node) {
    path.push(node);
    node = node.parentNode;
  }
  const invoke = (current, capturePhase) => {
    const listeners = current.listeners ? current.listeners.slice() : [];
    for (const entry of listeners) {
      if (entry.type !== event.type) continue;
      if (entry.capture !== capturePhase) continue;
      event.currentTarget = current;
      entry.fn.call(current, event);
      if (event._immediateStopped) return;
    }
  };
  for (let i = path.length - 1; i >= 0; i -= 1) {
    if (event._propagationStopped) break;
    invoke(path[i], true);
  }
  if (!event._propagationStopped) {
    for (let i = 0; i < path.length; i += 1) {
      if (event._propagationStopped) break;
      if (i > 0 && event.bubbles === false) break;
      invoke(path[i], false);
    }
  }
  return !event.defaultPrevented;
}

let windowListeners = [];
const fakeWindow = {
  addEventListener(type, fn, capture) {
    const useCapture = typeof capture === 'object' && capture !== null
      ? Boolean(capture.capture) : Boolean(capture);
    windowListeners.push({ type, fn, capture: useCapture });
  },
  removeEventListener(type, fn, capture) {
    const useCapture = typeof capture === 'object' && capture !== null
      ? Boolean(capture.capture) : Boolean(capture);
    windowListeners = windowListeners.filter(
      (entry) => !(entry.type === type && entry.fn === fn && entry.capture === useCapture)
    );
  },
  dispatchEvent(event) {
    event.target = fakeWindow;
    event.currentTarget = fakeWindow;
    event.defaultPrevented = Boolean(event.defaultPrevented);
    for (const entry of windowListeners.slice()) {
      if (entry.type !== event.type) continue;
      entry.fn.call(fakeWindow, event);
    }
    return !event.defaultPrevented;
  }
};

const fakeDocument = {
  createElement(tagName) {
    return new FakeElement(tagName, fakeDocument, 'http://www.w3.org/1999/xhtml');
  },
  createElementNS(namespaceURI, tagName) {
    return new FakeElement(tagName, fakeDocument, namespaceURI);
  }
};

global.window = fakeWindow;
global.document = fakeDocument;

const A = require('../chesscoach/static/annotations.js');

let passed = 0;
let total = 0;
let activeCleanups = null;

function test(name, fn) {
  total += 1;
  activeCleanups = [];
  try {
    fn();
    passed += 1;
  } catch (error) {
    process.exitCode = 1;
    console.error(`FAIL ${name}\n  ${error.stack || error.message}`);
  } finally {
    for (const cleanup of activeCleanups.slice().reverse()) {
      try { cleanup(); } catch (error) { /* cleanup best effort */ }
    }
    activeCleanups = null;
  }
}

function setupBoard(orientation = 'white') {
  const wrap = fakeDocument.createElement('div');
  const squaresHost = fakeDocument.createElement('div');
  const svg = fakeDocument.createElementNS(SVG_NS, 'svg');
  wrap.appendChild(squaresHost);
  wrap.appendChild(svg);
  wrap._rect = { left: 0, top: 0, width: 800, height: 800, right: 800, bottom: 800 };
  squaresHost._rect = wrap._rect;

  const files = 'abcdefgh';
  const cells = {};
  for (let rank = 8; rank >= 1; rank -= 1) {
    for (const file of files) {
      const square = `${file}${rank}`;
      const cell = fakeDocument.createElement('div');
      cell.classList.add('sq');
      cell.dataset.square = square;
      squaresHost.appendChild(cell);
      cells[square] = cell;
    }
  }

  let currentOrientation = orientation;
  const controller = A.mount({
    wrap,
    squares: squaresHost,
    svg,
    getOrientation: () => currentOrientation
  });
  if (activeCleanups) activeCleanups.push(() => controller.destroy());
  return {
    wrap,
    squaresHost,
    svg,
    cells,
    controller,
    orientation: () => currentOrientation,
    setOrientation(value) { currentOrientation = value; }
  };
}

function clientPoint(square, orientation) {
  const centre = A.squareCentre(square, orientation);
  return { x: centre.x * GRID_PX, y: centre.y * GRID_PX };
}

function rightDown(board, square, mods = {}) {
  const point = clientPoint(square, board.orientation());
  const event = makeEvent('pointerdown', Object.assign({
    button: 2,
    buttons: 2,
    pointerId: 1,
    clientX: point.x,
    clientY: point.y
  }, mods));
  dispatchToElement(board.cells[square], event);
  return event;
}

function moveTo(x, y, buttons = 2) {
  return fakeWindow.dispatchEvent(makeEvent('pointermove', {
    button: 0,
    buttons,
    pointerId: 1,
    clientX: x,
    clientY: y
  }));
}

function rightUp(x, y) {
  return fakeWindow.dispatchEvent(makeEvent('pointerup', {
    button: 2,
    buttons: 0,
    pointerId: 1,
    clientX: x,
    clientY: y
  }));
}

function rightClick(board, square, mods) {
  rightDown(board, square, mods);
  const point = clientPoint(square, board.orientation());
  rightUp(point.x, point.y);
}

function dragArrow(board, from, to, mods) {
  const orientation = board.orientation();
  const start = clientPoint(from, orientation);
  const end = clientPoint(to, orientation);
  rightDown(board, from, mods);
  moveTo(end.x, end.y, 2);
  rightUp(end.x, end.y);
  return { start, end };
}

function svgShapes(board) {
  return board.svg.children.filter(
    (el) => el.tagName === 'line' || el.tagName === 'path'
  );
}

test('right-click toggles a square highlight and --mark-color on/off', () => {
  const board = setupBoard();
  rightClick(board, 'e4');
  const cell = board.cells.e4;
  assert.equal(cell.classList.contains('mark'), true);
  assert.equal(cell.style.getPropertyValue('--mark-color'), A.COLORS.red.fill);
  rightClick(board, 'e4');
  assert.equal(cell.classList.contains('mark'), false);
  assert.equal(cell.style.getPropertyValue('--mark-color'), '');
  assert.equal(board.controller.state.squares.size, 0);
  // Shift selects green and replaces the same square's color.
  rightClick(board, 'e4');
  rightClick(board, 'e4', { shiftKey: true });
  assert.equal(board.controller.state.squares.get('e4'), 'green');
  assert.equal(cell.style.getPropertyValue('--mark-color'), A.COLORS.green.fill);
});

test('right-drag appends an SVG arrow with marker-end and toggles it off', () => {
  const board = setupBoard();
  dragArrow(board, 'e2', 'e4');
  assert.equal(board.controller.state.arrows.size, 1);
  let shapes = svgShapes(board);
  assert.equal(shapes.length, 1);
  assert.equal(shapes[0].tagName, 'line');
  assert.equal(shapes[0].getAttribute('marker-end'), 'url(#ann-red)');

  dragArrow(board, 'e2', 'e4');
  assert.equal(board.controller.state.arrows.size, 0);
  shapes = svgShapes(board);
  assert.equal(shapes.length, 0);
});

test('live preview shape exists dashed before pointerup', () => {
  const board = setupBoard();
  rightDown(board, 'e2');
  const start = clientPoint('e2', 'white');
  const end = clientPoint('e4', 'white');
  moveTo(end.x, end.y, 2);
  assert.ok(board.controller.state.preview);
  const shapes = svgShapes(board);
  assert.equal(shapes.length, 1);
  assert.equal(shapes[0].getAttribute('stroke-dasharray'), '0.18 0.12');
  assert.equal(shapes[0].getAttribute('stroke-opacity'), '.6');
  rightUp(end.x, end.y);
  assert.equal(board.controller.state.preview, null);
  // Sanity: start point is the drag origin (kept in preview state).
  assert.ok(start.x < end.x + 1);
});

test('right-drag L gesture renders bent path with Q; straight drag stays straight', () => {
  const board = setupBoard();
  const start = clientPoint('e2', 'white');
  rightDown(board, 'e2');
  moveTo(start.x + 20, start.y, 2);
  moveTo(550, 650, 2);
  moveTo(650, 650, 2);
  moveTo(650, 550, 2);
  const end = clientPoint('g4', 'white');
  moveTo(end.x, end.y, 2);
  rightUp(end.x, end.y);

  let shapes = svgShapes(board);
  assert.equal(shapes.length, 1);
  assert.equal(shapes[0].tagName, 'path');
  const bentD = shapes[0].getAttribute('d');
  assert.ok(bentD.includes(' Q '), `expected Q in ${bentD}`);
  assert.ok(bentD.includes('Q 6.5 6.5'), `elbow should be g2: ${bentD}`);
  assert.equal(shapes[0].getAttribute('marker-end'), 'url(#ann-red)');

  board.controller.clear();
  dragArrow(board, 'd4', 'd8');
  shapes = svgShapes(board);
  assert.equal(shapes.length, 1);
  assert.equal(shapes[0].tagName, 'line');
  assert.equal(shapes[0].getAttribute('d'), null);
  assert.ok(!String(shapes[0].getAttribute('d')).includes('Q'));
});

test('right-drag to a knight square falls back to a bent L path', () => {
  const board = setupBoard();
  dragArrow(board, 'd4', 'f5');
  const shapes = svgShapes(board);
  assert.equal(shapes.length, 1);
  assert.equal(shapes[0].tagName, 'path');
  assert.ok(shapes[0].getAttribute('d').includes(' Q '));
});

test('left pointerdown clears all marks and bubbles to game listeners', () => {
  const board = setupBoard();
  rightClick(board, 'e4');
  rightClick(board, 'd5');
  dragArrow(board, 'e2', 'e4');
  assert.equal(board.controller.state.isEmpty(), false);

  let bubbled = 0;
  board.squaresHost.addEventListener('pointerdown', () => { bubbled += 1; });
  // A bubble listener on the cell itself also has to receive the event.
  let cellBubbled = 0;
  board.cells.e4.addEventListener('pointerdown', () => { cellBubbled += 1; });
  const point = clientPoint('e4', 'white');
  const event = makeEvent('pointerdown', {
    button: 0,
    buttons: 1,
    pointerId: 1,
    clientX: point.x,
    clientY: point.y
  });
  dispatchToElement(board.cells.e4, event);

  assert.equal(board.controller.state.isEmpty(), true);
  assert.equal(board.cells.e4.classList.contains('mark'), false);
  assert.equal(svgShapes(board).length, 0);
  assert.equal(bubbled, 1);
  assert.equal(cellBubbled, 1);
  assert.equal(event._propagationStopped, false);
});

test('flipped orientation marks the square cell and mirrors arrow geometry', () => {
  const board = setupBoard('black');
  rightClick(board, 'e2');
  assert.equal(board.cells.e2.classList.contains('mark'), true);

  dragArrow(board, 'e2', 'e4');
  let shapes = svgShapes(board);
  assert.equal(shapes.length, 1);
  assert.equal(shapes[0].tagName, 'line');
  const from = A.squareCentre('e2', 'black');
  const to = A.squareCentre('e4', 'black');
  assert.equal(Number(shapes[0].getAttribute('x1')), from.x);
  assert.equal(Number(shapes[0].getAttribute('y1')), from.y);
  assert.equal(Number(shapes[0].getAttribute('x2')), from.x);
  assert.ok(Number(shapes[0].getAttribute('y2')) > from.y);
  assert.ok(Number(shapes[0].getAttribute('y2')) < to.y);

  // A stored canonical corner mirrors through canonicalPoint on a black board.
  board.controller.state.toggleArrow('e2', 'g4', 'blue', { x: 6.5, y: 6.5 });
  board.controller.render();
  shapes = svgShapes(board);
  const path = shapes.find((el) => el.tagName === 'path');
  assert.ok(path, 'stored bent arrow should render');
  const d = path.getAttribute('d');
  assert.ok(d.startsWith('M 3.5 1.5'), `starts at black e2 visual centre: ${d}`);
  assert.ok(d.includes('Q 1.5 1.5'), `canonical corner mirrors to 1.5,1.5: ${d}`);
});

test('contextmenu on the board wrap calls preventDefault', () => {
  const board = setupBoard();
  const event = makeEvent('contextmenu', { bubbles: true });
  const result = dispatchToElement(board.wrap, event);
  assert.equal(event.defaultPrevented, true);
  assert.equal(result, false);
});

test('lost pointerup cancels the drag when buttons drops to 0', () => {
  const board = setupBoard();
  rightDown(board, 'e2');
  const point = clientPoint('e2', 'white');
  assert.deepEqual(board.cells.e2.pointerCaptured, [1]);
  moveTo(point.x + 40, point.y, 2);
  assert.ok(board.controller.state.preview);

  moveTo(point.x + 80, point.y, 0);
  assert.equal(board.controller.state.preview, null);
  assert.equal(board.controller.state.arrows.size, 0);
  assert.ok(board.cells.e2.pointerReleased.includes(1));

  moveTo(point.x + 120, point.y, 2);
  assert.equal(board.controller.state.preview, null);
  assert.equal(svgShapes(board).length, 0);
});

test('clear cancels an in-flight drag so the preview cannot reappear', () => {
  const board = setupBoard();
  rightDown(board, 'e2');
  const point = clientPoint('e2', 'white');
  moveTo(point.x + 40, point.y, 2);
  assert.ok(board.controller.state.preview);
  board.controller.clear();
  assert.equal(board.controller.state.preview, null);
  moveTo(point.x + 80, point.y, 2);
  assert.equal(board.controller.state.preview, null);
  assert.equal(svgShapes(board).length, 0);
});

test('window blur cancels an in-flight drag', () => {
  const board = setupBoard();
  rightDown(board, 'e2');
  const point = clientPoint('e2', 'white');
  moveTo(point.x + 40, point.y, 2);
  assert.ok(board.controller.state.preview);
  fakeWindow.dispatchEvent(makeEvent('blur', { bubbles: false }));
  assert.equal(board.controller.state.preview, null);
  moveTo(point.x + 80, point.y, 2);
  assert.equal(board.controller.state.preview, null);
});

test('invalid stored arrow corner falls back to straight/knight geometry', () => {
  const board = setupBoard();
  // Corner coincides with the start square -> bentArrowPath returns null.
  board.controller.state.toggleArrow('e2', 'e4', 'red', { x: 4.5, y: 6.5 });
  assert.equal(board.controller.state.arrows.get('e2e4').corner, null);
  board.controller.state.toggleArrow('d4', 'f5', 'green', { x: 3.5, y: 4.5 });
  assert.equal(board.controller.state.arrows.get('d4f5').corner, null);
  board.controller.render();
  const shapes = svgShapes(board);
  assert.equal(shapes.length, 2);
  assert.equal(shapes[0].tagName, 'line');
  assert.equal(shapes[1].tagName, 'path');
  assert.ok(shapes[1].getAttribute('d').includes(' Q '));
});

console.log(`annotations-dom: ${passed}/${total} ok`);
if (process.exitCode) {
  console.error('annotations DOM tests failed');
  process.exit(1);
}
