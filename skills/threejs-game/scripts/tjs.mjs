#!/usr/bin/env node
// tjs.mjs - scaffold, vendor, inspect and serve no-build three.js games. Node >= 18, stdlib only (uses `npm pack`
// once per library version to fill ~/.cache/threejs-game). Run `node tjs.mjs --help`.
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import os from 'node:os';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SKILL = path.resolve(HERE, '..');
const TEMPLATES = path.join(SKILL, 'templates');
const CACHE = path.join(process.env.XDG_CACHE_HOME || path.join(os.homedir(), '.cache'), 'threejs-game');
export const THREE_VERSION = '0.186.1';
export const RAPIER_VERSION = '0.21.0';

const HELP = `tjs.mjs - no-build three.js game tool (three ${THREE_VERSION}, rapier ${RAPIER_VERSION})

usage: node tjs.mjs <command> [args]

  new <dir> [--template basic|third-person] [--title T] [--three VER] [--rapier] [--force]
            [--model file.glb] [--meta clips.json] [--level file.glb]
      Scaffold a game: index.html + import map, vendor/three (pinned), src/engine/*, src/main.js.
      third-person needs --model (rigged GLB) and --level (scene GLB); it always adds Rapier.
  add rapier <dir>               Vendor @dimforge/rapier3d-compat, add it to the import map, copy src/engine/physics.js
  add asset <dir> <file> [--name N]
      Copy a .glb/.gltf/texture into <dir>/assets/ (plus a sibling clips.json as <name>.clips.json) and print the
      line of JS that loads it.
  inspect <file.glb>             Print nodes, extras, animations (+duration), skins/bones, materials, textures,
                                 extensions and bounds - use it to get exact clip and node names.
  serve <dir> [--port 8080] [--host 127.0.0.1] [--for SECONDS]
      Static server with correct MIME types (.js .wasm .glb .ktx2), no caching. --port 0 = any free port.
      --for stops it after SECONDS (use it in agent sessions so no server is left running).
  vendor <dir> [--three VER]     (Re)copy three.js into <dir>/vendor/three and rewrite the import map.
  versions                       Print the pinned versions and the cache dir.

exit code: 0 ok, 1 error, 2 bad usage`;

// ------------------------------------------------------------------ helpers
function die(msg, code = 1) { console.error('error: ' + msg); process.exit(code); }
const BOOL = new Set(['force', 'rapier', 'all', 'help']);
function parseArgs(argv) {
  const pos = [], opt = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith('--')) {
      const [k, v] = a.slice(2).split('=');
      if (v !== undefined) opt[k] = v;
      else if (BOOL.has(k)) opt[k] = true;
      else if (argv[i + 1] !== undefined && !argv[i + 1].startsWith('--')) opt[k] = argv[++i];
      else opt[k] = true;
    } else pos.push(a);
  }
  return { pos, opt };
}
function copyDir(src, dst, filter = () => true) {
  fs.mkdirSync(dst, { recursive: true });
  for (const e of fs.readdirSync(src, { withFileTypes: true })) {
    const s = path.join(src, e.name), d = path.join(dst, e.name);
    if (!filter(s)) continue;
    if (e.isDirectory()) copyDir(s, d, filter); else fs.copyFileSync(s, d);
  }
}
function dirSize(p) {
  let n = 0;
  for (const e of fs.readdirSync(p, { withFileTypes: true })) {
    const f = path.join(p, e.name);
    n += e.isDirectory() ? dirSize(f) : fs.statSync(f).size;
  }
  return n;
}
const mb = (n) => (n / 1048576).toFixed(1) + ' MB';

/** npm package -> ~/.cache/threejs-game/<name>-<ver>/package (downloaded once with `npm pack`). */
function npmPackage(name, version) {
  const dir = path.join(CACHE, `${name.replace(/[@/]/g, '_')}-${version}`);
  const pkg = path.join(dir, 'package');
  if (fs.existsSync(path.join(pkg, 'package.json'))) return pkg;
  fs.mkdirSync(dir, { recursive: true });
  console.log(`downloading ${name}@${version} (once) into ${dir}`);
  try {
    const out = execFileSync('npm', ['pack', `${name}@${version}`, '--silent', '--pack-destination', dir], { encoding: 'utf8' }).trim().split('\n').pop();
    execFileSync('tar', ['-xzf', path.join(dir, out), '-C', dir]);
    fs.rmSync(path.join(dir, out));
  } catch (e) {
    die(`could not fetch ${name}@${version} with npm pack (offline?): ${e.message}`);
  }
  return pkg;
}

function importMap(dir) {
  const imports = {
    three: './vendor/three/three.module.js',
    'three/webgpu': './vendor/three/three.webgpu.js',
    'three/tsl': './vendor/three/three.tsl.js',
    'three/addons/': './vendor/three/addons/',
  };
  if (fs.existsSync(path.join(dir, 'vendor/rapier/rapier.mjs'))) imports['@dimforge/rapier3d-compat'] = './vendor/rapier/rapier.mjs';
  return JSON.stringify({ imports }, null, 2);
}
function writeImportMap(dir) {
  const f = path.join(dir, 'index.html');
  const html = fs.readFileSync(f, 'utf8');
  const re = /(<script type="importmap">)[\s\S]*?(<\/script>)/;
  if (!re.test(html)) die(`${f} has no <script type="importmap"> block`);
  fs.writeFileSync(f, html.replace(re, `$1\n${importMap(dir)}\n$2`));
}

function vendorThree(dir, version = THREE_VERSION) {
  const pkg = npmPackage('three', version);
  const dst = path.join(dir, 'vendor/three');
  fs.rmSync(dst, { recursive: true, force: true });
  fs.mkdirSync(dst, { recursive: true });
  for (const f of fs.readdirSync(path.join(pkg, 'build'))) {
    if (f.endsWith('.js') && !f.endsWith('.min.js')) fs.copyFileSync(path.join(pkg, 'build', f), path.join(dst, f));
  }
  // all addons: they import each other, so a partial copy means 404s the first time you use a new one
  copyDir(path.join(pkg, 'examples/jsm'), path.join(dst, 'addons'), (s) => !s.endsWith('.d.ts'));
  fs.copyFileSync(path.join(pkg, 'LICENSE'), path.join(dst, 'LICENSE'));
  fs.writeFileSync(path.join(dst, 'VERSION'), version + '\n');
  return { version, size: dirSize(dst) };
}

function vendorRapier(dir, version = RAPIER_VERSION) {
  const pkg = npmPackage('@dimforge/rapier3d-compat', version);
  const dst = path.join(dir, 'vendor/rapier');
  fs.mkdirSync(dst, { recursive: true });
  fs.copyFileSync(path.join(pkg, 'dist/rapier.mjs'), path.join(dst, 'rapier.mjs'));   // single file, wasm inlined
  fs.copyFileSync(path.join(pkg, 'LICENSE'), path.join(dst, 'LICENSE'));
  fs.writeFileSync(path.join(dst, 'VERSION'), version + '\n');
  fs.mkdirSync(path.join(dir, 'src/engine'), { recursive: true });
  fs.copyFileSync(path.join(TEMPLATES, 'addons/physics.js'), path.join(dir, 'src/engine/physics.js'));
  writeImportMap(dir);
  return { version };
}

function copyAsset(dir, file, name) {
  if (!fs.existsSync(file)) die(`no such file: ${file}`);
  const ext = path.extname(file);
  const stem = name || path.basename(file, ext);
  const adir = path.join(dir, 'assets');
  fs.mkdirSync(adir, { recursive: true });
  const dst = path.join(adir, stem + ext);
  fs.copyFileSync(file, dst);
  let meta = null;
  const sib = path.join(path.dirname(file), 'clips.json');
  if (/\.(glb|gltf)$/i.test(ext) && fs.existsSync(sib)) { meta = `assets/${stem}.clips.json`; fs.copyFileSync(sib, path.join(dir, meta)); }
  if (ext === '.gltf') {   // copy referenced .bin / textures too
    const j = JSON.parse(fs.readFileSync(file, 'utf8'));
    for (const u of [...(j.buffers || []), ...(j.images || [])].map((x) => x.uri).filter((u) => u && !u.startsWith('data:'))) {
      const s = path.join(path.dirname(file), decodeURIComponent(u)), d = path.join(adir, decodeURIComponent(u));
      fs.mkdirSync(path.dirname(d), { recursive: true }); fs.copyFileSync(s, d);
    }
  }
  return { url: `assets/${stem}${ext}`, meta, size: fs.statSync(dst).size };
}

// ------------------------------------------------------------------ commands
function cmdNew(pos, opt) {
  const dir = pos[0] && path.resolve(pos[0]);
  if (!dir) die('usage: new <dir> [--template basic|third-person]', 2);
  const template = opt.template || 'basic';
  if (!['basic', 'third-person'].includes(template)) die(`unknown template ${template}`, 2);
  if (fs.existsSync(dir) && fs.readdirSync(dir).length && !opt.force) die(`${dir} is not empty (use --force to overwrite template files)`);
  if (template === 'third-person' && (!opt.model || !opt.level)) die('third-person needs --model <rigged.glb> and --level <scene.glb>', 2);

  copyDir(path.join(TEMPLATES, 'base'), dir);
  const title = opt.title || path.basename(dir);
  const html = path.join(dir, 'index.html');
  fs.writeFileSync(html, fs.readFileSync(html, 'utf8').replace('{{TITLE}}', title).replace('{{IMPORTMAP}}', importMap(dir)));
  const v = vendorThree(dir, opt.three || THREE_VERSION);
  console.log(`vendored three ${v.version} (${mb(v.size)}) -> vendor/three`);

  if (template === 'third-person' || opt.rapier) {
    const r = vendorRapier(dir);
    console.log(`vendored rapier ${r.version} -> vendor/rapier, src/engine/physics.js`);
  }
  if (template === 'third-person') {
    copyDir(path.join(TEMPLATES, 'third-person'), dir);
    const m = copyAsset(dir, path.resolve(opt.model), 'player');
    if (opt.meta) { fs.copyFileSync(path.resolve(opt.meta), path.join(dir, 'assets/player.clips.json')); m.meta = 'assets/player.clips.json'; }
    const l = copyAsset(dir, path.resolve(opt.level), 'level');
    fs.writeFileSync(path.join(dir, 'src/config.js'),
      `// Generated by tjs.mjs new --template third-person. Edit freely.\n` +
      `export const CONFIG = ${JSON.stringify({ model: m.url, modelMeta: m.meta, level: l.url, title }, null, 2)};\n`);
    console.log(`assets: ${m.url} (${mb(m.size)})${m.meta ? ' + ' + m.meta : ''}, ${l.url} (${mb(l.size)})`);
  }
  fs.writeFileSync(path.join(dir, '.gitignore'), 'node_modules/\nshots/\n');
  console.log(`created ${template} game in ${dir}`);
  console.log(`next: node ${path.join(HERE, 'tjs.mjs')} serve ${dir} --for 600`);
  console.log(`check: node ${path.resolve(SKILL, '../threejs-debug/scripts/tdbg.mjs')} check ${dir}`);
}

function cmdAdd(pos, opt) {
  const [what, d, file] = pos;
  const dir = d && path.resolve(d);
  if (!dir || !fs.existsSync(path.join(dir, 'index.html'))) die('usage: add rapier <dir> | add asset <dir> <file>  (dir must contain index.html)', 2);
  if (what === 'rapier') {
    const r = vendorRapier(dir);
    console.log(`vendored rapier ${r.version}; import map updated; src/engine/physics.js written`);
    console.log(`use: import { Physics } from './engine/physics.js'; const physics = await Physics.create();`);
  } else if (what === 'asset') {
    if (!file) die('usage: add asset <dir> <file> [--name N]', 2);
    const a = copyAsset(dir, path.resolve(file), opt.name);
    console.log(`copied -> ${a.url} (${mb(a.size)})${a.meta ? `, ${a.meta}` : ''}`);
    if (/\.(glb|gltf)$/.test(a.url)) {
      console.log(`load it:  const gltf = await assets.gltf('${a.url}'); scene.add(gltf.scene);`);
      console.log(`character: const ch = await Character.load(assets, '${a.url}', { metaUrl: ${a.meta ? `'${a.meta}'` : 'null'} });`);
    } else console.log(`load it:  const tex = await assets.texture('${a.url}', { srgb: true });`);
  } else die(`unknown add target "${what}"`, 2);
}

function readGlb(file) {
  const b = fs.readFileSync(file);
  if (file.endsWith('.gltf')) return { json: JSON.parse(b.toString('utf8')), bin: null };
  if (b.readUInt32LE(0) !== 0x46546c67) die(`${file} is not a GLB (bad magic)`);
  let off = 12, json = null, bin = null;
  while (off < b.length) {
    const len = b.readUInt32LE(off), type = b.readUInt32LE(off + 4);
    const chunk = b.subarray(off + 8, off + 8 + len);
    if (type === 0x4e4f534a) json = JSON.parse(chunk.toString('utf8'));
    else if (type === 0x004e4942) bin = chunk;
    off += 8 + len;
  }
  return { json, bin };
}

function pngSize(buf) {
  if (buf && buf.length > 24 && buf.readUInt32BE(0) === 0x89504e47) return [buf.readUInt32BE(16), buf.readUInt32BE(20)];
  if (buf && buf[0] === 0xff && buf[1] === 0xd8) {                 // JPEG: walk to SOF
    let i = 2;
    while (i < buf.length) {
      if (buf[i] !== 0xff) { i++; continue; }
      const m = buf[i + 1], len = buf.readUInt16BE(i + 2);
      if (m >= 0xc0 && m <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(m)) return [buf.readUInt16BE(i + 7), buf.readUInt16BE(i + 5)];
      i += 2 + len;
    }
  }
  return null;
}

function cmdInspect(pos, opt) {
  const file = pos[0];
  if (!file || !fs.existsSync(file)) die('usage: inspect <file.glb|file.gltf>', 2);
  const { json: j, bin } = readGlb(file);
  const out = [];
  out.push(`file: ${file} (${mb(fs.statSync(file).size)})  generator: ${j.asset?.generator || '?'}`);
  out.push(`extensionsUsed: ${(j.extensionsUsed || []).join(', ') || '-'}   required: ${(j.extensionsRequired || []).join(', ') || '-'}`);
  const need = (j.extensionsRequired || []).concat(j.extensionsUsed || []);
  const hints = { KHR_draco_mesh_compression: 'DRACOLoader', EXT_meshopt_compression: 'MeshoptDecoder', KHR_texture_basisu: 'KTX2Loader', KHR_mesh_quantization: 'built-in' };
  for (const k of Object.keys(hints)) if (need.includes(k)) out.push(`  needs ${hints[k]} (engine/assets.js already sets it up)`);
  // bounds from POSITION accessors (local space, not node transforms)
  const anims = j.animations || [];
  out.push(`animations (${anims.length}):`);
  for (const a of anims) {
    let dur = 0;
    for (const s of a.samplers) { const acc = j.accessors[s.input]; if (acc.max) dur = Math.max(dur, acc.max[0]); }
    out.push(`  "${a.name}"  ${dur.toFixed(2)} s, ${a.channels.length} channels`);
  }
  // root-motion check: mean hips/root translation per clip vs the rest pose. A big offset means the character
  // teleports when it crossfades between clips (e.g. idle <-> walk).
  const readVec = (ai) => {
    const a = j.accessors[ai]; if (!bin || a.bufferView == null || a.componentType !== 5126) return null;
    if (j.bufferViews[a.bufferView].extensions?.EXT_meshopt_compression) return null;   // compressed: cannot read raw
    const bv = j.bufferViews[a.bufferView], n = { SCALAR: 1, VEC3: 3, VEC4: 4 }[a.type], stride = bv.byteStride || n * 4;
    const base = (bv.byteOffset || 0) + (a.byteOffset || 0), out = [];
    for (let k = 0; k < a.count; k++) { const r = []; for (let c = 0; c < n; c++) r.push(bin.readFloatLE(base + k * stride + c * 4)); out.push(r); }
    return out;
  };
  const skinJoints = new Set((j.skins || []).flatMap((sk) => sk.joints));
  for (const a of anims) {
    const ch = a.channels.find((c) => c.target.path === 'translation' && skinJoints.has(c.target.node) && /hips|pelvis|root/i.test(j.nodes[c.target.node].name || ''))
      || a.channels.find((c) => c.target.path === 'translation' && skinJoints.has(c.target.node));
    if (!ch) continue;
    const node = j.nodes[ch.target.node], v = readVec(a.samplers[ch.sampler].output);
    if (!v || !v.length) continue;
    const rest = node.translation || [0, 0, 0];
    const mean = [0, 1, 2].map((k) => v.reduce((s2, r) => s2 + r[k], 0) / v.length);
    const off = Math.hypot(...mean.map((m, k) => m - rest[k]));
    const travel = Math.hypot(...v[v.length - 1].map((x, k) => x - v[0][k]));
    const flag = off > 0.15 ? '  <- WARNING: clip is offset from the rest pose; the character jumps when switching to/from it' : '';
    out.push(`  root "${node.name}" in "${a.name}": mean offset from rest ${off.toFixed(3)}, start->end travel ${travel.toFixed(3)} (node units)${flag}`);
  }
  for (const [i, s] of (j.skins || []).entries()) {
    const names = s.joints.map((n) => j.nodes[n].name);
    out.push(`skin ${i}: ${names.length} joints: ${names.slice(0, opt.all ? 999 : 40).join(', ')}${names.length > 40 && !opt.all ? ' ...' : ''}`);
  }
  out.push(`meshes: ${(j.meshes || []).length}, materials: ${(j.materials || []).map((m) => m.name || '?').join(', ') || '-'}`);
  for (const [i, im] of (j.images || []).entries()) {
    let size = null;
    if (im.bufferView != null && bin) { const bv = j.bufferViews[im.bufferView]; size = pngSize(bin.subarray(bv.byteOffset || 0, (bv.byteOffset || 0) + bv.byteLength)); }
    out.push(`  image ${i}: ${im.name || im.uri || ''} ${im.mimeType || ''} ${size ? size.join('x') : ''}`);
  }
  const lights = j.extensions?.KHR_lights_punctual?.lights || [];
  for (const l of lights) out.push(`  light "${l.name}": ${l.type} intensity ${(+l.intensity).toFixed(1)} ${l.type === 'directional' ? 'lux' : 'cd'}`);
  out.push(`nodes (${j.nodes.length}):`);
  const lim = opt.all ? Infinity : 60;
  j.nodes.slice(0, lim).forEach((n, i) => {
    const bits = [];
    if (n.mesh != null) {
      const m = j.meshes[n.mesh]; let mn = [Infinity, Infinity, Infinity], mx = [-Infinity, -Infinity, -Infinity];
      for (const p of m.primitives) { const a = j.accessors[p.attributes.POSITION]; if (a?.min) for (let k = 0; k < 3; k++) { mn[k] = Math.min(mn[k], a.min[k]); mx[k] = Math.max(mx[k], a.max[k]); } }
      bits.push(`mesh size ${mx.map((v, k) => (v - mn[k]).toFixed(2)).join('x')}`);
    }
    if (n.skin != null) bits.push('skinned');
    if (n.translation) bits.push(`t=[${n.translation.map((v) => +v.toFixed(3))}]`);
    if (n.scale) bits.push(`s=[${n.scale.map((v) => +v.toFixed(3))}]`);
    if (n.rotation) bits.push('rotated');
    if (n.extensions?.KHR_lights_punctual) bits.push('light');
    if (n.extras) bits.push(`extras=${JSON.stringify(n.extras)}`);
    out.push(`  ${i} "${n.name || ''}" ${bits.join(' ')}`);
  });
  if (j.nodes.length > lim) out.push(`  ... ${j.nodes.length - lim} more (--all)`);
  console.log(out.join('\n'));
}

const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json', '.wasm': 'application/wasm', '.glb': 'model/gltf-binary',
  '.gltf': 'model/gltf+json', '.bin': 'application/octet-stream', '.png': 'image/png', '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.ktx2': 'image/ktx2', '.hdr': 'application/octet-stream',
  '.svg': 'image/svg+xml', '.mp3': 'audio/mpeg', '.ogg': 'audio/ogg', '.wav': 'audio/wav', '.mp4': 'video/mp4', '.txt': 'text/plain',
};

/** Start a static server; resolves to { server, url, port }. Exported so other scripts can reuse it. */
export function startServer(root, { port = 8080, host = '127.0.0.1', quiet = false } = {}) {
  root = path.resolve(root);
  const server = http.createServer((req, res) => {
    let p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    let f = path.join(root, p);
    if (!f.startsWith(root)) { res.writeHead(403).end(); return; }
    if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
    fs.stat(f, (err, st) => {
      if (err) { res.writeHead(404, { 'Content-Type': 'text/plain' }).end('404 ' + p); if (!quiet) console.log(`404 ${p}`); return; }
      res.writeHead(200, { 'Content-Type': MIME[path.extname(f).toLowerCase()] || 'application/octet-stream',
        'Content-Length': st.size, 'Cache-Control': 'no-store', 'Access-Control-Allow-Origin': '*' });
      fs.createReadStream(f).pipe(res);
    });
  });
  return new Promise((resolve, reject) => {
    server.on('error', reject);
    server.listen(port, host, () => {
      const a = server.address();
      resolve({ server, port: a.port, url: `http://${host === '0.0.0.0' ? 'localhost' : host}:${a.port}/` });
    });
  });
}

async function cmdServe(pos, opt) {
  const dir = pos[0] || '.';
  if (!fs.existsSync(path.join(dir, 'index.html'))) console.warn(`warning: ${dir}/index.html not found`);
  let s;
  try { s = await startServer(dir, { port: opt.port !== undefined ? +opt.port : 8080, host: opt.host || '127.0.0.1' }); }
  catch (e) { die(e.code === 'EADDRINUSE' ? `port ${opt.port || 8080} is busy - try --port 0` : e.message); }
  console.log(`serving ${path.resolve(dir)} at ${s.url}`);
  if (opt.for) {
    console.log(`stopping in ${opt.for} s`);
    setTimeout(() => { s.server.close(); process.exit(0); }, +opt.for * 1000).unref?.();
    setTimeout(() => process.exit(0), +opt.for * 1000 + 500);
  }
  process.on('SIGINT', () => process.exit(0));
  process.on('SIGTERM', () => process.exit(0));
}

function cmdVendor(pos, opt) {
  const dir = pos[0] && path.resolve(pos[0]);
  if (!dir || !fs.existsSync(path.join(dir, 'index.html'))) die('usage: vendor <dir> [--three VER]', 2);
  const v = vendorThree(dir, opt.three || THREE_VERSION);
  writeImportMap(dir);
  console.log(`vendored three ${v.version} (${mb(v.size)}); import map rewritten`);
}

// ------------------------------------------------------------------ main
const isMain = process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) {
  const [cmd, ...rest] = process.argv.slice(2);
  const { pos, opt } = parseArgs(rest);
  if (!cmd || cmd === '--help' || cmd === '-h' || cmd === 'help' || opt.help) { console.log(HELP); process.exit(cmd ? 0 : 2); }
  try {
    if (cmd === 'new') cmdNew(pos, opt);
    else if (cmd === 'add') cmdAdd(pos, opt);
    else if (cmd === 'inspect') cmdInspect(pos, opt);
    else if (cmd === 'serve') await cmdServe(pos, opt);
    else if (cmd === 'vendor') cmdVendor(pos, opt);
    else if (cmd === 'versions') console.log(`three ${THREE_VERSION}\nrapier3d-compat ${RAPIER_VERSION}\ncache ${CACHE}`);
    else die(`unknown command "${cmd}" (see --help)`, 2);
  } catch (e) { die(e.stack || e.message); }
}
