#!/usr/bin/env node
// ktx2ify.mjs - convert every texture of a glTF/GLB to KTX2 (Basis ETC1S, or UASTC with --uastc) with mipmaps.
// Needs npm packages (NOT stdlib), installed once in any scratch dir:
//   mkdir -p ~/.cache/threejs-game/ktxtool && cd ~/.cache/threejs-game/ktxtool && npm init -y >/dev/null && \
//   npm i @gltf-transform/core@4.5.1 @gltf-transform/extensions@4.5.1 ktx2-encoder@0.6.0 sharp
// then:  node ktx2ify.mjs in.glb out.glb [--uastc]   (packages found in ~/.cache/threejs-game/ktxtool, $NODE_PATH or ./node_modules)
// (the npm `gltfpack` build cannot do -tc: "built without BasisU support").
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';
import path from 'node:path';
import os from 'node:os';

const args = process.argv.slice(2);
if (args.length < 2 || args.includes('--help')) {
  console.log('usage: node ktx2ify.mjs in.glb|in.gltf out.glb [--uastc]   (see header for the npm install line)');
  process.exit(args.includes('--help') ? 0 : 2);
}
const [inp, out] = args;
const roots = [...(process.env.NODE_PATH || '').split(path.delimiter).filter(Boolean),
  path.join(os.homedir(), '.cache/threejs-game/ktxtool/node_modules'), path.join(process.cwd(), 'node_modules')];
// Resolve the ESM entry ourselves: mixing the CJS and ESM builds of @gltf-transform/core breaks instanceof checks.
function esmEntry(dir) {
  const pj = JSON.parse(fs.readFileSync(path.join(dir, 'package.json'), 'utf8'));
  const e = pj.exports?.['.'] ?? pj.exports;
  const pick = (x) => (typeof x === 'string' ? x : x?.import?.default ?? x?.import ?? x?.default?.default ?? x?.default);
  return path.join(dir, pick(e) || pj.module || pj.main || 'index.js');
}
async function load(name, sub = '') {
  for (const r of roots) {
    const dir = path.join(r, name);
    if (!fs.existsSync(path.join(dir, 'package.json'))) continue;
    return import(pathToFileURL(sub ? path.join(dir, sub) : esmEntry(dir)).href);
  }
  console.error(`error: cannot find ${name}. Install the packages listed at the top of this file.`);
  process.exit(2);
}
const { NodeIO } = await load('@gltf-transform/core');
const { ALL_EXTENSIONS } = await load('@gltf-transform/extensions');
const { ktx2 } = await load('ktx2-encoder', 'dist/gltf-transform/index.js');
const sharp = (await load('sharp')).default;

const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const doc = await io.read(inp);
const imageDecoder = async (buf) => {
  const { data, info } = await sharp(buf).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  return { data: new Uint8Array(data), width: info.width, height: info.height };
};
await doc.transform(ktx2({ isUASTC: args.includes('--uastc'), generateMipmap: true, imageDecoder }));
await io.write(out, doc);
console.log(`wrote ${out}`);
