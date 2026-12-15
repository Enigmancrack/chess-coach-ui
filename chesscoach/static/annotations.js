/* Board annotations — chess.com-style right-click square highlights and arrows.
 *
 * Standalone module: state lives here (separate from game state), coordinates
 * are square coordinates on an 8x8 viewBox (never pixels), so annotations stay
 * correct when the board is flipped or resized. The DOM layer only renders
 * state and translates pointer events; it never touches move logic.
 *
 * Usage: const ann = ChessAnnotations.mount({ wrap, squares, svg, getOrientation });
 *        ann.clear(); ann.render();
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (root) root.ChessAnnotations = api;
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';

  const FILES = 'abcdefgh';

  /* One config object for every annotation color (arrow stroke + square fill). */
  const COLORS = Object.freeze({
    red: Object.freeze({ stroke: '#b02a2a', fill: 'rgba(190, 38, 38, .55)' }),
    green: Object.freeze({ stroke: '#15781B', fill: 'rgba(21, 120, 27, .55)' }),
    blue: Object.freeze({ stroke: '#1b4fc4', fill: 'rgba(30, 79, 196, .55)' }),
    yellow: Object.freeze({ stroke: '#d9a400', fill: 'rgba(255, 204, 0, .58)' })
  });

  const DEFAULT_COLOR = 'red';
  const MIN_DRAG_PX = 3;
  const ARROW_CLEARANCE = 0.12;

  /** Modifier keys -> color name. No modifier: red; Shift: green; Ctrl: blue; Alt: yellow.
   *  If several modifiers are held, Ctrl wins over Alt, which wins over Shift. */
  function colorFor(mods = {}) {
    if (mods.ctrl) return 'blue';
    if (mods.alt) return 'yellow';
    if (mods.shift) return 'green';
    return DEFAULT_COLOR;
  }

  function isSquare(square) {
    return /^[a-h][1-8]$/.test(String(square || ''));
  }

  /** Visual grid coordinates for a square in an 8x8 viewBox (flip-aware). */
  function squareCentre(square, orientation) {
    const file = FILES.indexOf(square[0]);
    const rank = Number(square[1]) - 1;
    const fx = orientation === 'black' ? 7 - file : file;
    const ry = orientation === 'black' ? rank : 7 - rank;
    return { x: fx + 0.5, y: ry + 0.5 };
  }

  /** Square under a client point (flip-aware); null when off the board. */
  function squareAtPoint(clientX, clientY, rect, orientation) {
    if (!rect || !rect.width || !rect.height) return null;
    const fx = Math.floor(((clientX - rect.left) / rect.width) * 8);
    const ry = Math.floor(((clientY - rect.top) / rect.height) * 8);
    if (fx < 0 || fx > 7 || ry < 0 || ry > 7) return null;
    const file = orientation === 'black' ? 7 - fx : fx;
    const rank = orientation === 'black' ? ry : 7 - ry;
    return `${FILES[file]}${rank + 1}`;
  }

  /** Normalised 8x8 viewBox point for a client point (clamped to the board). */
  function pointFromClient(clientX, clientY, rect) {
    if (!rect || !rect.width || !rect.height) return { x: 0, y: 0 };
    const x = ((clientX - rect.left) / rect.width) * 8;
    const y = ((clientY - rect.top) / rect.height) * 8;
    return { x: Math.max(0, Math.min(8, x)), y: Math.max(0, Math.min(8, y)) };
  }

  /** Line endpoints in viewBox units from center a to center b, shortened at the head. */
  function arrowLine(fromPoint, toPoint) {
    const dx = toPoint.x - fromPoint.x;
    const dy = toPoint.y - fromPoint.y;
    const length = Math.hypot(dx, dy);
    if (length < 0.05) return null;
    const ux = dx / length;
    const uy = dy / length;
    const end = length - ARROW_CLEARANCE;
    if (end <= 0.05) return null;
    return {
      x1: fromPoint.x,
      y1: fromPoint.y,
      x2: fromPoint.x + ux * end,
      y2: fromPoint.y + uy * end
    };
  }

  /** True for any of the eight knight moves (1x2 or 2x1 in square coordinates). */
  function isKnightMove(from, to) {
    if (!isSquare(from) || !isSquare(to)) return false;
    const dx = Math.abs(FILES.indexOf(from[0]) - FILES.indexOf(to[0]));
    const dy = Math.abs(Number(from[1]) - Number(to[1]));
    return (dx === 1 && dy === 2) || (dx === 2 && dy === 1);
  }

  /**
   * L-shaped arrow path: from start through an elbow to target, shortened at
   * the head and rounded around the corner. Without an explicit corner the
   * classic knight L is used (long leg first); with a corner any freehand L
   * gesture can be snapped to the same rounded shape.
   */
  function bentArrowPath(fromPoint, toPoint, cornerPoint) {
    const dx = toPoint.x - fromPoint.x;
    const dy = toPoint.y - fromPoint.y;
    if (Math.hypot(dx, dy) < 0.5) return null;
    const explicit = cornerPoint && Number.isFinite(cornerPoint.x)
      && Number.isFinite(cornerPoint.y);
    const corner = explicit
      ? { x: cornerPoint.x, y: cornerPoint.y }
      : (Math.abs(dx) > Math.abs(dy)
        ? { x: toPoint.x, y: fromPoint.y }
        : { x: fromPoint.x, y: toPoint.y });
    // Shorten the last leg (corner -> target centre) so the head sits on the square.
    const ldx = toPoint.x - corner.x;
    const ldy = toPoint.y - corner.y;
    const llen = Math.hypot(ldx, ldy);
    const flen = Math.hypot(corner.x - fromPoint.x, corner.y - fromPoint.y);
    if (llen < 0.05 || flen < 0.05) return null;
    const ux = ldx / llen;
    const uy = ldy / llen;
    const endLen = Math.max(0.05, llen - ARROW_CLEARANCE);
    const end = { x: corner.x + ux * endLen, y: corner.y + uy * endLen };
    // Rounded elbow: line to just before the corner, quadratic arc around it.
    const radius = Math.min(0.22, flen / 2, llen / 2);
    const fux = (corner.x - fromPoint.x) / flen;
    const fuy = (corner.y - fromPoint.y) / flen;
    const before = { x: corner.x - fux * radius, y: corner.y - fuy * radius };
    const after = { x: corner.x + ux * radius, y: corner.y + uy * radius };
    const fmt = (n) => Number(n.toFixed(4));
    const d = `M ${fmt(fromPoint.x)} ${fmt(fromPoint.y)} `
      + `L ${fmt(before.x)} ${fmt(before.y)} `
      + `Q ${fmt(corner.x)} ${fmt(corner.y)} ${fmt(after.x)} ${fmt(after.y)} `
      + `L ${fmt(end.x)} ${fmt(end.y)}`;
    return {
      d,
      x1: fromPoint.x,
      y1: fromPoint.y,
      x2: end.x,
      y2: end.y,
      corner
    };
  }

  /** Map visual 8x8 coordinates to canonical white-grid coordinates (involution on flip). */
  function canonicalPoint(point, orientation) {
    return orientation === 'black'
      ? { x: 8 - point.x, y: 8 - point.y }
      : { x: point.x, y: point.y };
  }

  /** True when the pointer path bent enough to be an L gesture; returns elbow point. */
  function detectElbow(startPoint, endPoint, points, options = {}) {
    if (!Array.isArray(points) || !points.length) return null;
    const straight = Math.hypot(endPoint.x - startPoint.x, endPoint.y - startPoint.y);
    if (straight < 0.25) return null;
    const minLeg = options.minLeg || 0.25;
    const minDetour = options.minDetour || 0.35;
    let best = null;
    let bestSum = -1;
    for (const point of points) {
      const d1 = Math.hypot(point.x - startPoint.x, point.y - startPoint.y);
      const d2 = Math.hypot(point.x - endPoint.x, point.y - endPoint.y);
      if (d1 < minLeg || d2 < minLeg) continue;
      const sum = d1 + d2;
      if (sum > bestSum) {
        bestSum = sum;
        best = point;
      }
    }
    if (!best) return null;
    const detour = bestSum - straight;
    if (detour < minDetour) return null;
    // Reject sharp zigzags where the two legs fold back onto each other.
    const cos = ((startPoint.x - best.x) * (endPoint.x - best.x)
      + (startPoint.y - best.y) * (endPoint.y - best.y))
      / ((Math.hypot(startPoint.x - best.x, startPoint.y - best.y)
        * Math.hypot(endPoint.x - best.x, endPoint.y - best.y)) || 1);
    if (cos < -0.35) return null;
    return { corner: { x: best.x, y: best.y }, detour };
  }

  /** Annotation state, independent of the game. */
  function createState() {
    const arrows = new Map();
    const squares = new Map();
    let preview = null;
    const keyOf = (from, to) => `${from}${to}`;
    return {
      arrows,
      squares,
      get preview() { return preview; },
      setPreview(value) { preview = value; },
      clearPreview() { preview = null; },
      toggleSquare(square, color) {
        if (!isSquare(square) || !COLORS[color]) return;
        if (squares.get(square) === color) squares.delete(square);
        else squares.set(square, color);
      },
      toggleArrow(from, to, color, corner = null) {
        if (!isSquare(from) || !isSquare(to) || from === to || !COLORS[color]) return false;
        const key = keyOf(from, to);
        if (arrows.has(key)) { arrows.delete(key); return false; }
        let bend = null;
        if (corner && Number.isFinite(corner.x) && Number.isFinite(corner.y)) {
          const candidate = { x: corner.x, y: corner.y };
          // Drop a corner that would make bentArrowPath return null (too close
          // to an endpoint): renderArrows then falls back to straight/knight.
          if (bentArrowPath(squareCentre(from, 'white'), squareCentre(to, 'white'), candidate)) {
            bend = candidate;
          }
        }
        arrows.set(key, { from, to, color, corner: bend });
        return true;
      },
      clear() {
        arrows.clear();
        squares.clear();
        preview = null;
      },
      isEmpty() {
        return !arrows.size && !squares.size && !preview;
      }
    };
  }

  /** Mount the DOM layer on a board. Returns a small controller. */
  function mount(options = {}) {
    const wrap = options.wrap;
    const squaresHost = options.squares;
    const svg = options.svg;
    const getOrientation = typeof options.getOrientation === 'function'
      ? options.getOrientation : () => 'white';
    if (!wrap || !squaresHost || !svg) {
      return { state: createState(), clear() {}, render() {} };
    }
    const state = createState();
    const NS = 'http://www.w3.org/2000/svg';
    let drag = null;

    function ensureDefs() {
      const defs = document.createElementNS(NS, 'defs');
      for (const name of Object.keys(COLORS)) {
        const marker = document.createElementNS(NS, 'marker');
        marker.setAttribute('id', `ann-${name}`);
        marker.setAttribute('markerWidth', '4');
        marker.setAttribute('markerHeight', '4');
        marker.setAttribute('markerUnits', 'strokeWidth');
        marker.setAttribute('viewBox', '0 0 4 4');
        marker.setAttribute('refX', '2.05');
        marker.setAttribute('refY', '2');
        marker.setAttribute('orient', 'auto');
        const path = document.createElementNS(NS, 'path');
        path.setAttribute('d', 'M0,0 V4 L3,2 Z');
        path.setAttribute('fill', COLORS[name].stroke);
        path.setAttribute('fill-opacity', '.9');
        marker.appendChild(path);
        defs.appendChild(marker);
      }
      svg.appendChild(defs);
    }

    function addArrowLine(fromPoint, toPoint, colorName, previewStyle, bent, corner) {
      const color = COLORS[colorName] || COLORS[DEFAULT_COLOR];
      const geo = bent
        ? bentArrowPath(fromPoint, toPoint, corner)
        : arrowLine(fromPoint, toPoint);
      if (!geo) return;
      const shape = document.createElementNS(NS, bent ? 'path' : 'line');
      if (bent) {
        shape.setAttribute('d', geo.d);
        shape.setAttribute('fill', 'none');
        shape.setAttribute('stroke-linejoin', 'round');
      } else {
        shape.setAttribute('x1', String(geo.x1));
        shape.setAttribute('y1', String(geo.y1));
        shape.setAttribute('x2', String(geo.x2));
        shape.setAttribute('y2', String(geo.y2));
      }
      shape.setAttribute('stroke', color.stroke);
      shape.setAttribute('stroke-width', previewStyle ? '0.12' : '0.14');
      shape.setAttribute('stroke-linecap', 'round');
      shape.setAttribute('stroke-opacity', previewStyle ? '.6' : '.82');
      if (previewStyle) shape.setAttribute('stroke-dasharray', '0.18 0.12');
      const name = COLORS[colorName] ? colorName : DEFAULT_COLOR;
      shape.setAttribute('marker-end', `url(#ann-${name})`);
      svg.appendChild(shape);
    }

    function renderSquares() {
      const cells = squaresHost.querySelectorAll('.sq[data-square]');
      for (const cell of cells) {
        const square = cell.dataset.square;
        const colorName = state.squares.get(square);
        const color = colorName && COLORS[colorName];
        cell.classList.toggle('mark', Boolean(color));
        if (color) cell.style.setProperty('--mark-color', color.fill);
        else cell.style.removeProperty('--mark-color');
      }
    }

    function renderArrows() {
      svg.replaceChildren();
      const orientation = getOrientation();
      const hasContent = state.arrows.size || state.preview;
      if (!hasContent) return;
      ensureDefs();
      for (const arrow of state.arrows.values()) {
        const corner = arrow.corner
          ? canonicalPoint(arrow.corner, orientation)
          : null;
        addArrowLine(
          squareCentre(arrow.from, orientation),
          squareCentre(arrow.to, orientation),
          arrow.color,
          false,
          Boolean(corner) || isKnightMove(arrow.from, arrow.to),
          corner
        );
      }
      if (state.preview) {
        const from = squareCentre(state.preview.from, orientation);
        const previewCorner = state.preview.corner
          ? canonicalPoint(state.preview.corner, orientation)
          : null;
        addArrowLine(
          from,
          state.preview.point,
          state.preview.color,
          true,
          Boolean(state.preview.bent),
          previewCorner
        );
      }
    }

    function render() {
      renderSquares();
      renderArrows();
    }

    function releaseCapture(current) {
      if (!current || !current.captureEl
        || typeof current.captureEl.releasePointerCapture !== 'function'
        || current.pointerId === undefined || current.pointerId === null) return;
      try { current.captureEl.releasePointerCapture(current.pointerId); } catch (error) { /* ignore */ }
    }

    function cancelDrag() {
      if (!drag) return false;
      const current = drag;
      drag = null;
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      window.removeEventListener('pointercancel', onCancel);
      releaseCapture(current);
      state.clearPreview();
      return true;
    }

    function clear() {
      const hadDrag = cancelDrag();
      if (state.isEmpty() && !hadDrag) return;
      state.clear();
      render();
    }

    function modsOf(event) {
      return {
        ctrl: Boolean(event.ctrlKey),
        alt: Boolean(event.altKey),
        shift: Boolean(event.shiftKey)
      };
    }

    function startDrag(square, event) {
      if (!isSquare(square)) return;
      if (drag) cancelDrag();
      const color = colorFor(modsOf(event));
      const captureEl = event.target && typeof event.target.setPointerCapture === 'function'
        ? event.target : null;
      drag = {
        from: square,
        color,
        startX: event.clientX,
        startY: event.clientY,
        moved: false,
        points: [],
        startCanonical: squareCentre(square, 'white'),
        pointerId: event.pointerId,
        captureEl
      };
      if (captureEl && event.pointerId !== undefined && event.pointerId !== null) {
        try { captureEl.setPointerCapture(event.pointerId); } catch (error) { drag.captureEl = null; }
      }
      event.preventDefault();
      event.stopPropagation();
      window.addEventListener('pointermove', onMove);
      window.addEventListener('pointerup', onUp);
      window.addEventListener('pointercancel', onCancel);
    }

    function onMove(event) {
      if (!drag) return;
      // A lost pointerup (release outside the window / OS gesture) leaves the
      // drag armed; the browser reports buttons===0 on the next move.
      if (event.buttons === 0) { finishDrag(event, true); return; }
      const rect = wrap.getBoundingClientRect();
      const dist = Math.hypot(event.clientX - drag.startX, event.clientY - drag.startY);
      if (!drag.moved && dist < MIN_DRAG_PX) return;
      drag.moved = true;
      const orientation = getOrientation();
      const target = squareAtPoint(event.clientX, event.clientY, rect, orientation);
      const visualPoint = pointFromClient(event.clientX, event.clientY, rect);
      const canonical = canonicalPoint(visualPoint, orientation);
      const last = drag.points[drag.points.length - 1];
      if (!last || Math.hypot(canonical.x - last.x, canonical.y - last.y) >= 0.04) {
        drag.points.push(canonical);
      }
      const elbow = detectElbow(drag.startCanonical, canonical, drag.points);
      const knightBend = !elbow && target && isKnightMove(drag.from, target);
      const endPoint = elbow || knightBend
        ? (target ? squareCentre(target, orientation) : visualPoint)
        : visualPoint;
      state.setPreview({
        from: drag.from,
        color: drag.color,
        point: endPoint,
        bent: Boolean(elbow) || Boolean(knightBend),
        corner: elbow ? elbow.corner : null
      });
      render();
    }

    function finishDrag(event, cancelled) {
      if (!drag) return;
      const current = drag;
      cancelDrag();
      if (cancelled) { render(); return; }
      const rect = wrap.getBoundingClientRect();
      const orientation = getOrientation();
      const to = squareAtPoint(event.clientX, event.clientY, rect, orientation);
      const moved = Math.hypot(event.clientX - current.startX, event.clientY - current.startY)
        >= MIN_DRAG_PX;
      if (moved && to && to !== current.from) {
        const visualPoint = pointFromClient(event.clientX, event.clientY, rect);
        const canonical = canonicalPoint(visualPoint, orientation);
        const last = current.points[current.points.length - 1];
        if (!last || Math.hypot(canonical.x - last.x, canonical.y - last.y) >= 0.04) {
          current.points.push(canonical);
        }
        const elbow = detectElbow(current.startCanonical, canonical, current.points);
        state.toggleArrow(current.from, to, current.color, elbow ? elbow.corner : null);
      } else if (!moved || to === current.from) {
        state.toggleSquare(current.from, current.color);
      }
      render();
    }

    function onUp(event) { finishDrag(event, false); }
    function onCancel(event) { finishDrag(event, true); }
    function onBlur() { finishDrag(null, true); }

    function onPointerDown(event) {
      if (event.button === 2) {
        const cell = event.target.closest && event.target.closest('.sq');
        if (cell) startDrag(cell.dataset.square, event);
        return;
      }
      if (event.button === 0) clear();
    }

    function onContextMenu(event) {
      event.preventDefault();
    }

    // Capture phase: right-click annotations are handled before the board's
    // move-selection listener; left clicks still bubble to the game.
    squaresHost.addEventListener('pointerdown', onPointerDown, true);
    wrap.addEventListener('contextmenu', onContextMenu);
    window.addEventListener('blur', onBlur);

    return {
      state,
      render,
      clear,
      destroy() {
        cancelDrag();
        squaresHost.removeEventListener('pointerdown', onPointerDown, true);
        wrap.removeEventListener('contextmenu', onContextMenu);
        window.removeEventListener('blur', onBlur);
        window.removeEventListener('pointermove', onMove);
        window.removeEventListener('pointerup', onUp);
        window.removeEventListener('pointercancel', onCancel);
        svg.replaceChildren();
      }
    };
  }

  return {
    COLORS,
    DEFAULT_COLOR,
    MIN_DRAG_PX,
    colorFor,
    squareCentre,
    squareAtPoint,
    pointFromClient,
    arrowLine,
    isKnightMove,
    bentArrowPath,
    canonicalPoint,
    detectElbow,
    createState,
    mount
  };
});
