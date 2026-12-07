// physics.js - optional Rapier setup (vendored @dimforge/rapier3d-compat, no bundler): world, static colliders from
// glTF extras, a kinematic capsule character controller, raycasts. Added to a project by `tjs.mjs add rapier <dir>`.
//
//   const physics = await Physics.create();                    // ALWAYS await: RAPIER.init() loads the wasm
//   physics.addStaticFromGltf(level.scene);                     // nodes with extras.collider = "box" (scenario-kit)
//   const ctl = physics.createCharacter({ radius: 0.3, height: 1.7, position: [0, 0, 0] });
//   // fixed tick:
//   ctl.move(velocity, dt);  physics.step(dt);  player.position.copy(ctl.position);
//   const hit = physics.raycast(origin, dir, 10);               // { point, normal, distance, collider } | null
import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';

export { RAPIER };

export class Physics {
  static async create({ gravity = [0, -9.81, 0] } = {}) {
    await RAPIER.init();          // touching RAPIER.World before this resolves throws "RAPIER is not initialized"-style errors
    return new Physics(gravity);
  }

  constructor(gravity) {
    this.world = new RAPIER.World(new RAPIER.Vector3(...gravity));
    this.statics = [];
    this.dirty = false;
  }

  step(dt) { this.world.timestep = dt; this.world.step(); this.dirty = false; }

  // Rapier scene queries (raycast, intersectionWithShape, character controller) only see colliders after a
  // world.step() has updated the broad phase. Queries call this so freshly added colliders are never missed.
  sync() { if (this.dirty) { this.world.timestep = 0; this.world.step(); this.dirty = false; } }

  /** Static box collider centred at `center` (THREE.Vector3/array) with half extents, optional quaternion. */
  addBox(center, half, quat = null) {
    const c = Array.isArray(center) ? center : [center.x, center.y, center.z];
    const h = Array.isArray(half) ? half : [half.x, half.y, half.z];
    const desc = RAPIER.ColliderDesc.cuboid(Math.max(h[0], 0.001), Math.max(h[1], 0.001), Math.max(h[2], 0.001))
      .setTranslation(c[0], c[1], c[2]);
    if (quat) desc.setRotation({ x: quat.x, y: quat.y, z: quat.z, w: quat.w });
    const col = this.world.createCollider(desc);
    this.statics.push(col);
    this.dirty = true;
    return col;
  }

  /**
   * Walk a glTF scene and add an oriented box for every node whose extras (three.js puts them in
   * object.userData) say collider: "box". Uses the node's own geometry bounds; falls back to the world AABB
   * of its subtree. `filter(obj)` can force-include other nodes. Returns the list of {name, center, half}.
   */
  addStaticFromGltf(root, { filter = (o) => o.userData?.collider === 'box' } = {}) {
    root.updateMatrixWorld(true);
    const added = [];
    root.traverse((o) => {
      if (!filter(o)) return;
      const pos = new THREE.Vector3(), quat = new THREE.Quaternion(), scl = new THREE.Vector3();
      o.matrixWorld.decompose(pos, quat, scl);
      let center, half;
      if (o.isMesh && o.geometry) {
        o.geometry.computeBoundingBox();
        const bb = o.geometry.boundingBox;
        half = bb.getSize(new THREE.Vector3()).multiply(scl).multiplyScalar(0.5);
        center = bb.getCenter(new THREE.Vector3()).applyMatrix4(o.matrixWorld);
      } else {                                         // group node: world AABB of everything under it
        const bb = new THREE.Box3().setFromObject(o);
        if (bb.isEmpty()) return;
        half = bb.getSize(new THREE.Vector3()).multiplyScalar(0.5);
        center = bb.getCenter(new THREE.Vector3());
        quat.identity();
      }
      this.addBox(center, half, quat);
      added.push({ name: o.name, center: center.toArray().map((v) => +v.toFixed(3)), half: half.toArray().map((v) => +v.toFixed(3)) });
    });
    return added;
  }

  /**
   * Kinematic capsule + Rapier KinematicCharacterController (slides along walls, climbs small steps, snaps to ground).
   * height = total height incl. caps; position = feet position.
   */
  createCharacter({ radius = 0.3, height = 1.7, position = [0, 0, 0], offset = 0.02, maxSlope = 50, step = 0.25 } = {}) {
    const halfH = Math.max(0.01, height / 2 - radius);
    const feetToCenter = halfH + radius;
    const body = this.world.createRigidBody(RAPIER.RigidBodyDesc.kinematicPositionBased()
      .setTranslation(position[0], position[1] + feetToCenter, position[2]));
    const collider = this.world.createCollider(RAPIER.ColliderDesc.capsule(halfH, radius), body);
    const ctl = this.world.createCharacterController(offset);
    ctl.setUp({ x: 0, y: 1, z: 0 });
    ctl.setSlideEnabled(true);
    ctl.setMaxSlopeClimbAngle(THREE.MathUtils.degToRad(maxSlope));
    ctl.setMinSlopeSlideAngle(THREE.MathUtils.degToRad(maxSlope + 10));
    ctl.enableAutostep(step, radius * 0.5, false);
    ctl.enableSnapToGround(0.3);
    const world = this.world;
    const state = { vy: 0, grounded: false };
    return {
      body, collider, controller: ctl, radius, height,
      position: new THREE.Vector3(...position),          // feet position, updated by move()
      get grounded() { return state.grounded; },
      /** velocity: THREE.Vector3 m/s (horizontal part used; gravity handled here). jump: m/s upward impulse. */
      move(velocity, dt, { jump = 0, gravity = -9.81 } = {}) {
        if (state.grounded && jump > 0) state.vy = jump;
        state.vy = state.grounded && state.vy <= 0 ? -1 : state.vy + gravity * dt;   // -1 keeps us pressed to the floor
        const desired = { x: velocity.x * dt, y: state.vy * dt, z: velocity.z * dt };
        ctl.computeColliderMovement(collider, desired);
        const m = ctl.computedMovement();
        const t = body.translation();
        const next = { x: t.x + m.x, y: t.y + m.y, z: t.z + m.z };
        body.setNextKinematicTranslation(next);
        state.grounded = ctl.computedGrounded();
        if (state.grounded && state.vy < 0) state.vy = 0;
        this.position.set(next.x, next.y - feetToCenter, next.z);
        return m;
      },
      teleport(x, y, z) {
        body.setTranslation({ x, y: y + feetToCenter, z }, true);
        this.position.set(x, y, z); state.vy = 0;
      },
      dispose() { world.removeCharacterController(ctl); world.removeRigidBody(body); },
    };
  }

  /**
   * Nearest spot to (x, z) where a standing capsule fits without touching any collider (spiral search, 0.2 m steps).
   * Use it for spawn points so the player does not start inside a prop. Returns [x, y, z] (feet) or null.
   */
  findFreeSpot(x, z, { radius = 0.3, height = 1.7, y = 0, maxRadius = 6, exclude = null } = {}) {
    this.sync();
    const halfH = Math.max(0.01, height / 2 - radius);
    const shape = new RAPIER.Capsule(halfH, radius + 0.05);
    const rot = { x: 0, y: 0, z: 0, w: 1 };
    const free = (px, pz) => !this.world.intersectionWithShape({ x: px, y: y + halfH + radius + 0.1, z: pz }, rot, shape,
      undefined, undefined, exclude ?? undefined);
    if (free(x, z)) return [x, y, z];
    for (let r = 0.2; r <= maxRadius; r += 0.2) {
      const n = Math.ceil((2 * Math.PI * r) / 0.2);
      for (let i = 0; i < n; i++) {
        const a = (i / n) * Math.PI * 2, px = x + Math.cos(a) * r, pz = z + Math.sin(a) * r;
        if (free(px, pz)) return [+px.toFixed(3), y, +pz.toFixed(3)];
      }
    }
    return null;
  }

  /** Ray cast against all colliders. exclude: a collider to ignore (the player's capsule); predicate(collider) -> false skips it. */
  raycast(origin, dir, maxDist = 100, { exclude = null, solid = true, predicate = undefined } = {}) {
    this.sync();
    const d = dir.clone().normalize();
    const ray = new RAPIER.Ray({ x: origin.x, y: origin.y, z: origin.z }, { x: d.x, y: d.y, z: d.z });
    const hit = this.world.castRayAndGetNormal(ray, maxDist, solid, undefined, undefined, exclude ?? undefined, undefined, predicate);
    if (!hit) return null;
    const toi = hit.timeOfImpact ?? hit.toi;
    return {
      distance: toi,
      point: new THREE.Vector3(origin.x + d.x * toi, origin.y + d.y * toi, origin.z + d.z * toi),
      normal: new THREE.Vector3(hit.normal.x, hit.normal.y, hit.normal.z),
      collider: hit.collider,
    };
  }

  /** Wireframe boxes of every static collider - add to the scene to SEE what the physics sees (?debug=physics). */
  debugMesh() {
    const { vertices } = this.world.debugRender();
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(vertices), 3));
    const lines = new THREE.LineSegments(geo, new THREE.LineBasicMaterial({ color: 0x00ff66, depthTest: false }));
    lines.renderOrder = 999;
    lines.name = 'PhysicsDebug';
    return lines;
  }
}
