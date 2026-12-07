// input.js - keyboard + gamepad behind an action map. Poll it from the fixed update, never from event handlers.
//   const input = new Input(DEFAULT_ACTIONS);
//   app.onUpdate(() => { input.update(); if (input.pressed('jump')) ...; const m = input.vector('moveX', 'moveY'); });
// Keys are KeyboardEvent.code values ('KeyW', 'ArrowUp', 'Space', 'ShiftLeft'), so layouts (AZERTY) do not matter.
// Gamepad buttons/axes use the W3C "standard" mapping (0 = A/Cross, 1 = B, 2 = X, 3 = Y, 12-15 = d-pad).

export const DEFAULT_ACTIONS = {
  buttons: {
    jump: { keys: ['Space'], pad: [0] },
    run: { keys: ['ShiftLeft', 'ShiftRight'], pad: [10, 7] },     // L3 or right trigger
    action: { keys: ['KeyE'], pad: [2] },
    alt: { keys: ['KeyQ'], pad: [1] },
    pause: { keys: ['KeyP', 'Escape'], pad: [9] },
  },
  axes: {   // value = (pos keys) - (neg keys), or the gamepad axis if it is outside the dead zone
    moveX: { neg: ['KeyA', 'ArrowLeft'], pos: ['KeyD', 'ArrowRight'], padAxis: 0, padNeg: [14], padPos: [15] },
    moveY: { neg: ['KeyS', 'ArrowDown'], pos: ['KeyW', 'ArrowUp'], padAxis: 1, invert: true, padNeg: [13], padPos: [12] },
    lookX: { neg: [], pos: [], padAxis: 2 },
    lookY: { neg: [], pos: [], padAxis: 3, invert: true },
  },
};

export class Input {
  constructor(map = DEFAULT_ACTIONS, { target = window, deadZone = 0.18 } = {}) {
    this.map = map;
    this.deadZone = deadZone;
    this.keys = new Set();          // codes held right now
    this.tapped = new Set();        // codes that went down since the last update() (catches taps shorter than a tick)
    this.virtual = new Set();       // codes held by tests / touch UI (setVirtual)
    this.pad = null;
    this.prev = {}; this.cur = {};
    const gameCodes = new Set();
    for (const b of Object.values(map.buttons)) b.keys.forEach((k) => gameCodes.add(k));
    for (const a of Object.values(map.axes)) [...a.neg, ...a.pos].forEach((k) => gameCodes.add(k));
    target.addEventListener('keydown', (e) => {
      if (gameCodes.has(e.code)) e.preventDefault();       // stop arrows/space from scrolling the page
      if (!e.repeat) this.tapped.add(e.code);
      this.keys.add(e.code);
    });
    target.addEventListener('keyup', (e) => this.keys.delete(e.code));
    window.addEventListener('blur', () => this.keys.clear());   // alt-tab must not leave keys stuck
  }

  isHeld(code) { return this.keys.has(code) || this.virtual.has(code); }
  setVirtual(code, down) { if (down) { this.virtual.add(code); this.tapped.add(code); } else this.virtual.delete(code); }

  /** Call once at the start of every fixed tick. */
  update() {
    const pads = navigator.getGamepads ? navigator.getGamepads() : [];
    this.pad = [...pads].find((p) => p && p.connected) || null;
    this.prev = this.cur; this.cur = {};
    for (const [name, b] of Object.entries(this.map.buttons)) {
      this.cur[name] = b.keys.some((k) => this.isHeld(k) || this.tapped.has(k)) ||
        (this.pad && (b.pad || []).some((i) => this.pad.buttons[i]?.pressed));
    }
    this.tapped.clear();
  }

  down(name) { return !!this.cur[name]; }
  pressed(name) { return !!this.cur[name] && !this.prev[name]; }   // true only on the first tick it is down
  released(name) { return !this.cur[name] && !!this.prev[name]; }

  axis(name) {
    const a = this.map.axes[name];
    let v = (a.pos.some((k) => this.isHeld(k)) ? 1 : 0) - (a.neg.some((k) => this.isHeld(k)) ? 1 : 0);
    if (this.pad) {
      if ((a.padPos || []).some((i) => this.pad.buttons[i]?.pressed)) v = 1;
      if ((a.padNeg || []).some((i) => this.pad.buttons[i]?.pressed)) v = -1;
      const raw = a.padAxis != null ? this.pad.axes[a.padAxis] ?? 0 : 0;
      if (Math.abs(raw) > this.deadZone) v = (a.invert ? -raw : raw);
    }
    return Math.max(-1, Math.min(1, v));
  }

  /** Two axes as {x, y} with length <= 1 (diagonals are not faster). */
  vector(xName = 'moveX', yName = 'moveY') {
    let x = this.axis(xName), y = this.axis(yName);
    const l = Math.hypot(x, y);
    if (l > 1) { x /= l; y /= l; }
    return { x, y };
  }

  /** Serializable snapshot, handy inside __game.state(). */
  snapshot() { return { held: [...this.keys, ...this.virtual], pad: this.pad ? this.pad.id : null }; }
}
