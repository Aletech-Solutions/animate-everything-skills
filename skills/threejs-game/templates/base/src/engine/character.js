// character.js - an animated glTF character: AnimationMixer, play / crossfade by clip name, and a locomotion
// state machine (idle / walk / run / action) whose ground speed is locked to the walk cycle so feet do not skate.
//
//   const ch = await Character.load(assets, 'assets/Fox.glb', { metaUrl: null, height: 1.7 });
//   scene.add(ch.root);
//   // every fixed tick:
//   const vel = ch.locomote(dt, moveDirWorld /* Vector3, length 0..1 */, runHeld);   // returns m/s velocity
//   ch.root.position.addScaledVector(vel, dt);   // or feed vel*dt to a physics character controller
//   ch.update(dt);                                // advances the mixer - forget this and nothing animates
//   if (input.pressed('action')) ch.action('Wave');
//
// Works with Mixamo-style rigs (Hips/LeftFoot/RightFoot...) and the voxel rigs (hips/footL/footR...).
// Clip speed: clips.json `speed_mps` if given (rpg-character / animated-asset output), otherwise measured from the
// planted foot. Root motion in clips is removed (in-place) so the game moves the character, not the animation.
import * as THREE from 'three';
import { clone as cloneSkinned } from 'three/addons/utils/SkeletonUtils.js';

const _v = new THREE.Vector3(), _a = new THREE.Vector3(), _b = new THREE.Vector3(), _h = new THREE.Vector3();

function angleLerp(a, b, t) {
  let d = ((b - a + Math.PI) % (Math.PI * 2)) - Math.PI;
  if (d < -Math.PI) d += Math.PI * 2;
  return a + d * t;
}

export class Character {
  /**
   * @param {object} assets  an Assets instance (or anything with gltf(url) / optionalJson(url))
   * @param {string} url     .glb path
   * @param {object} opts    metaUrl: clips.json path (rpg-character / animated-asset sidecar) or null;
   *                         clone: true when spawning several copies of the same glb; plus constructor options
   */
  static async load(assets, url, opts = {}) {
    const [gltf, meta] = await Promise.all([
      assets.gltf(url),
      opts.metaUrl ? assets.optionalJson(opts.metaUrl) : Promise.resolve(null),
    ]);
    return new Character(gltf, { ...opts, meta: meta || opts.meta || {} });
  }

  /**
   * opts: height (m, rescale to this height), clone, walkSpeed / runSpeed (m/s the game asks for),
   *       maxTempo (fastest a cycle may play, default 2.5), minTempo (0.6), turnRate (rad/s-ish, 12),
   *       inPlace (strip root motion, default true), yawOffset (rad, if the model does not face +Z),
   *       clipMap: { idle: 'Idle', walk: 'Walk', run: 'Run' } to rename the locomotion clips
   */
  constructor(gltf, opts = {}) {
    const o = this.opts = {
      height: null, clone: false, walkSpeed: 1.4, runSpeed: 3.5, maxTempo: 2.5, minTempo: 0.6, turnRate: 12,
      inPlace: true, yawOffset: 0, fade: 0.25, meta: {}, clipMap: {}, ...opts,
    };
    this.meta = o.meta || {};
    this.model = o.clone ? cloneSkinned(gltf.scene) : gltf.scene;
    this.root = new THREE.Group();
    this.root.name = 'Character';
    this.root.add(this.model);
    this.model.rotation.y = o.yawOffset;
    this.model.traverse((m) => {
      if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; }
      if (m.isSkinnedMesh) m.frustumCulled = false;   // bounds are the bind pose; animated limbs get culled otherwise
    });

    // voxel rigs (rpg-character) carry every weapon as a hidden-able child "Prop_<name>": show none by default
    this.props = {};
    this.model.traverse((m) => { if (/^Prop_/.test(m.name)) { this.props[m.name.slice(5)] = m; m.visible = false; } });
    this.heldProp = null;

    this.mixer = new THREE.AnimationMixer(this.model);
    this.clips = {};
    for (const c of gltf.animations) this.clips[c.name] = o.clone ? c.clone() : c;
    this.bones = this._findBones();
    if (o.inPlace) for (const c of Object.values(this.clips)) this._stripRootMotion(c);

    const map = { idle: 'Idle', walk: 'Walk', run: 'Run', ...o.clipMap };
    this.names = {
      idle: this.clips[map.idle] ? map.idle : null,
      walk: this.clips[map.walk] ? map.walk : this._firstMatch(/walk/i),
      run: this.clips[map.run] ? map.run : this._firstMatch(/run|jog|sprint/i),
    };
    this.speeds = {};                                    // clip name -> ground m/s at timeScale 1
    this.poseTime = {};                                  // clip name -> frozen time (synthesized idle)
    for (const k of ['walk', 'run']) if (this.names[k]) this.speeds[this.names[k]] = this.clipSpeed(this.names[k]);
    if (!this.names.idle && this.names.walk) {           // no Idle clip: freeze the walk at its feet-together frame
      const name = 'Idle(pose)';
      this.clips[name] = this.clips[this.names.walk].clone();
      this.clips[name].name = name;
      this.poseTime[name] = this._feetTogetherTime(this.names.walk);
      this.names.idle = name;
    }

    this.actions = {};
    this.current = null; this.currentName = '';
    this.state = 'idle'; this.speed = 0; this.yaw = 0;
    this._onDone = null;
    this.mixer.addEventListener('finished', (e) => {
      if (e.action === this.current && this.state === 'action') {
        this.state = 'idle';
        const cb = this._onDone; this._onDone = null; cb?.();
      }
    });

    if (this.names.idle) this.play(this.names.idle, { fade: 0 });
    this.mixer.update(0);
    this._ground(o.height);
  }

  // ---------------------------------------------------------------- public API
  get clipNames() { return Object.keys(this.clips); }

  /** Play a clip by name with a crossfade. Returns the AnimationAction or null (and warns) if the name is wrong. */
  play(name, { fade = this.opts.fade, loop = true, timeScale = 1, restart = false } = {}) {
    const clip = this.clips[name];
    if (!clip) { this._warnMissing(name); return null; }
    const a = this.actions[name] || (this.actions[name] = this.mixer.clipAction(clip));
    if (this.current === a && !restart) { if (!(name in this.poseTime)) a.setEffectiveTimeScale(timeScale); return a; }
    a.reset();
    a.setLoop(loop ? THREE.LoopRepeat : THREE.LoopOnce, loop ? Infinity : 1);
    a.clampWhenFinished = !loop;
    a.setEffectiveWeight(1);
    a.setEffectiveTimeScale(name in this.poseTime ? 0 : timeScale);
    if (name in this.poseTime) a.time = this.poseTime[name];
    a.play();
    if (this.current && this.current !== a && fade > 0) a.crossFadeFrom(this.current, fade, false);
    else if (this.current && this.current !== a) this.current.stop();
    this.current = a; this.currentName = name;
    if (Object.keys(this.props).length) this.setProp(this.meta[name]?.prop ?? this.heldProp, { hold: false });   // clips.json "prop"
    return a;
  }

  /** Show one Prop_<name> child (sword, axe...) or none (null). hold: keep it during locomotion too. */
  setProp(name, { hold = true } = {}) {
    for (const [k, o] of Object.entries(this.props)) o.visible = k === name;
    if (hold) this.heldProp = name;
  }

  /** One-shot clip (attack, wave...). Locomotion is suspended until it finishes. Returns a Promise. */
  action(name, { fade = 0.15, timeScale = 1 } = {}) {
    if (!this.clips[name]) { this._warnMissing(name); return Promise.resolve(false); }
    this.state = 'action'; this.speed = 0;
    this.play(name, { fade, loop: false, timeScale, restart: true });
    return new Promise((res) => { this._onDone = () => res(true); });
  }

  /** Cancel a running action and go back to locomotion. */
  cancelAction() { if (this.state === 'action') { this.state = 'idle'; this._onDone = null; } }

  /**
   * Locomotion state machine. dir: world-space Vector3 (y ignored), length 0..1 = how hard the stick is pushed.
   * Returns the velocity (m/s, a reused Vector3) the game should apply. During an action it returns zero.
   */
  locomote(dt, dir, run = false) {
    const out = this._vel || (this._vel = new THREE.Vector3());
    out.set(0, 0, 0);
    if (this.state === 'action') return out;
    const mag = Math.min(1, Math.hypot(dir.x, dir.z));
    if (mag < 0.1) {
      this.state = 'idle'; this.speed = 0;
      if (this.names.idle) this.play(this.names.idle);
      return out;
    }
    const useRun = run && !!this.names.run;
    const clip = useRun ? this.names.run : this.names.walk;
    const want = (run ? this.opts.runSpeed : this.opts.walkSpeed) * mag;
    let speed = want, tempo = 1;
    const cs = this.speeds[clip];
    if (cs) {   // foot lock: play the cycle faster/slower so the planted foot covers exactly the distance we move
      tempo = THREE.MathUtils.clamp(want / cs, this.opts.minTempo, this.opts.maxTempo);
      speed = cs * tempo;
    }
    if (clip) this.play(clip, { timeScale: tempo });
    this.state = run ? 'run' : 'walk';
    this.speed = speed;
    this.yaw = angleLerp(this.yaw, Math.atan2(dir.x, dir.z), Math.min(1, dt * this.opts.turnRate));
    this.root.rotation.y = this.yaw;
    return out.set(dir.x / mag, 0, dir.z / mag).multiplyScalar(speed);
  }

  update(dt) { this.mixer.update(dt); }

  /** Ground speed (m/s at timeScale 1) of a cycle: clips.json speed_mps if present, else measured from the feet. */
  clipSpeed(name) {
    const m = this.meta[name];
    if (m && m.speed_mps) return m.speed_mps;
    return this._measure(name).speed;
  }

  /** Serializable summary for __game.state(). */
  snapshot() {
    const p = this.root.position;
    return { pos: [+p.x.toFixed(3), +p.y.toFixed(3), +p.z.toFixed(3)], yaw: +this.yaw.toFixed(3), state: this.state,
      clip: this.currentName, speed: +this.speed.toFixed(3), timeScale: +(this.current?.getEffectiveTimeScale() ?? 0).toFixed(3) };
  }

  dispose() {
    this.mixer.stopAllAction();
    this.mixer.uncacheRoot(this.model);
    this.root.removeFromParent();
  }

  // ---------------------------------------------------------------- internals
  _warnMissing(name) {
    this._warned = this._warned || new Set();
    if (!this._warned.has(name)) {
      this._warned.add(name);
      console.warn(`[character] no clip "${name}". Available: ${this.clipNames.join(', ')}`);
    }
  }

  _firstMatch(re) { return Object.keys(this.clips).find((n) => re.test(n)) || null; }

  _findBones() {
    const bones = [];
    this.model.traverse((o) => { if (o.isBone) bones.push(o); });
    const side = (n, s) => (s === 'L'
      ? /left/i.test(n) || /(^|[^a-z])l$|[._-]l([._-]|$)|[a-z]L$/.test(n)
      : /right/i.test(n) || /(^|[^a-z])r$|[._-]r([._-]|$)|[a-z]R$/.test(n));
    const foot = (s) => bones.find((b) => /foot|ankle/i.test(b.name) && side(b.name, s)) ||
      bones.find((b) => /toe/i.test(b.name) && side(b.name, s));
    const hips = bones.find((b) => /hips|pelvis/i.test(b.name)) || bones[0];
    return { all: bones, hips, footL: foot('L'), footR: foot('R') };
  }

  // Remove root motion from the hips position track: keep vertical bob and sway, drop the constant offset from the
  // bind pose and the per-cycle drift (travel). Up is measured in the hips' parent space, so Z-up armatures work.
  _stripRootMotion(clip) {
    const hips = this.bones.hips;
    if (!hips) return;
    const track = clip.tracks.find((t) => t.name === `${hips.name}.position`);
    if (!track || track.times.length < 2) return;
    this.model.updateMatrixWorld(true);
    const up = new THREE.Vector3(0, 1, 0);
    if (hips.parent) up.transformDirection(hips.parent.matrixWorld.clone().invert());
    const rest = hips.position.clone();
    const horiz = (v) => v.clone().addScaledVector(up, -v.dot(up));
    const vals = track.values, n = track.times.length;
    const first = horiz(_a.fromArray(vals, 0)), last = horiz(_b.fromArray(vals, (n - 1) * 3));
    const mean = new THREE.Vector3();
    for (let i = 0; i < n; i++) mean.add(horiz(_v.fromArray(vals, i * 3)));
    mean.divideScalar(n);
    const drift = last.clone().sub(first), restH = horiz(rest);
    const t0 = track.times[0], dur = Math.max(1e-6, track.times[n - 1] - t0);
    for (let i = 0; i < n; i++) {
      _v.fromArray(vals, i * 3);
      const h = horiz(_v), vert = _v.dot(up);
      const f = (track.times[i] - t0) / dur - 0.5;
      h.sub(mean).addScaledVector(drift, -f).add(restH);
      h.addScaledVector(up, vert).toArray(vals, i * 3);
    }
  }

  // Sample a clip and record feet/hips positions in model space.
  _sample(name, samples = 48) {
    const { hips, footL, footR, all } = this.bones;
    const clip = this.clips[name];
    if (!clip || !footL || !footR) return null;
    const saved = all.map((b) => [b.position.clone(), b.quaternion.clone(), b.scale.clone()]);
    const mixer = new THREE.AnimationMixer(this.model);
    const act = mixer.clipAction(clip); act.play();
    const inv = new THREE.Matrix4();
    const out = [];
    for (let i = 0; i <= samples; i++) {
      const t = (i / samples) * clip.duration;
      mixer.setTime(t);
      this.model.updateMatrixWorld(true);
      inv.copy(this.model.matrixWorld).invert();
      out.push({ t, l: footL.getWorldPosition(new THREE.Vector3()).applyMatrix4(inv),
        r: footR.getWorldPosition(new THREE.Vector3()).applyMatrix4(inv),
        h: hips.getWorldPosition(new THREE.Vector3()).applyMatrix4(inv) });
    }
    act.stop(); mixer.uncacheRoot(this.model);
    all.forEach((b, i) => { b.position.copy(saved[i][0]); b.quaternion.copy(saved[i][1]); b.scale.copy(saved[i][2]); });
    this.model.updateMatrixWorld(true);
    return out;
  }

  // Ground speed = how fast the planted (lower) foot slides backwards relative to the hips. Median over the cycle.
  _measure(name) {
    this._measured = this._measured || {};
    if (this._measured[name]) return this._measured[name];
    const s = this._sample(name);
    let speed = 0;
    if (s) {
      const minY = Math.min(...s.map((p) => Math.min(p.l.y, p.r.y)));
      const maxY = Math.max(...s.map((p) => Math.max(p.l.y, p.r.y)));
      const tol = minY + (maxY - minY) * 0.25;
      const v = [];
      for (let i = 0; i + 1 < s.length; i++) {
        for (const k of ['l', 'r']) {
          const a = s[i][k], b = s[i + 1][k];
          if (a.y > tol || b.y > tol) continue;                 // only feet on the ground
          _h.copy(b).sub(s[i + 1].h).sub(_v.copy(a).sub(s[i].h)); // foot motion relative to hips
          _h.y = 0;
          v.push(_h.length() / (s[i + 1].t - s[i].t));
        }
      }
      v.sort((x, y) => x - y);
      speed = v.length ? v[Math.floor(v.length / 2)] : 0;
    }
    return (this._measured[name] = { speed: +speed.toFixed(3), samples: s });
  }

  _feetTogetherTime(name) {
    const s = this._measure(name).samples;
    if (!s) return 0;
    let best = 0, bd = Infinity;
    for (const p of s) { const d = Math.hypot(p.l.x - p.r.x, p.l.z - p.r.z) + Math.abs(p.l.y - p.r.y); if (d < bd) { bd = d; best = p.t; } }
    return best;
  }

  // Put the feet on y = 0 (and optionally rescale to a height) using the skinned, posed vertices.
  _ground(height) {
    this.model.updateMatrixWorld(true);
    let box = new THREE.Box3().setFromObject(this.model, true);
    if (height && box.max.y > box.min.y) {
      this.model.scale.multiplyScalar(height / (box.max.y - box.min.y));
      const k = height / (box.max.y - box.min.y);       // a bigger body has a longer stride: scale the speeds too
      for (const n in this.speeds) this.speeds[n] *= k;
      this.model.updateMatrixWorld(true);
      box = new THREE.Box3().setFromObject(this.model, true);
    }
    this.model.position.y -= box.min.y;
    this.height = box.max.y - box.min.y;
  }
}
