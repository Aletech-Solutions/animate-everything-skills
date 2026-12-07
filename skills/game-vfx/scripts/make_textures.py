#!/usr/bin/env python3
"""Generate the procedural particle textures shipped with game-vfx (deterministic, seed 7).

uv run -q --with numpy --with pillow python3 make_textures.py [out_dir]

Writes 128x128 white-on-alpha RGBA PNGs (tint them with particle colour):
  soft.png spark.png smoke.png star.png ring.png flare.png drop.png flake.png
plus noise.png (256x256 tileable grayscale value-noise fBm, used by dissolve/water/shield shaders),
scorch.png / footprint.png (decals, 256x256) and atlas.png (4x2 grid of the 8 particle textures, 512x256,
used by the three.js particle system so every particle draws in 1-2 draw calls).
Cell order in the atlas == ATLAS_ORDER below == `tex` index in presets.
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

N = 128
ATLAS_ORDER = ["soft", "spark", "smoke", "star", "ring", "flare", "drop", "flake"]
rng = np.random.default_rng(7)


def grid(n=N):
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    x = (x + 0.5) / n * 2 - 1
    y = (y + 0.5) / n * 2 - 1
    return x, y


def tile_noise(n, cells, seed):
    """Tileable value noise: random lattice wraps around."""
    r = np.random.default_rng(seed)
    lat = r.random((cells, cells)).astype(np.float32)
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / n * cells
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int)
    fx = x - x0; fy = y - y0
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy)
    x1 = (x0 + 1) % cells; y1 = (y0 + 1) % cells
    x0 %= cells; y0 %= cells
    a = lat[y0, x0]; b = lat[y0, x1]; c = lat[y1, x0]; d = lat[y1, x1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def fbm(n, base_cells, octaves, seed):
    acc = np.zeros((n, n), np.float32); amp = 1.0; tot = 0.0
    for o in range(octaves):
        acc += amp * tile_noise(n, base_cells * 2 ** o, seed + o)
        tot += amp; amp *= 0.5
    return acc / tot


def rgba(alpha):
    a = np.clip(alpha, 0, 1)
    img = np.zeros(a.shape + (4,), np.uint8)
    img[..., :3] = 255
    img[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(img, "RGBA")


def soft():
    x, y = grid(); r = np.sqrt(x * x + y * y)
    return np.clip(1 - r, 0, 1) ** 2.2


def spark():   # vertical streak, bright core: stretched along velocity by the engines
    x, y = grid()
    w = np.exp(-(x / 0.16) ** 2) * np.clip(1 - np.abs(y), 0, 1) ** 1.2
    return np.clip(w * 1.3, 0, 1)


def smoke():
    x, y = grid(); r = np.sqrt(x * x + y * y)
    n = fbm(N, 4, 4, 11)
    base = np.clip(1 - r * 1.15, 0, 1) ** 1.3
    return np.clip(base * (0.45 + 0.9 * n) * 1.15, 0, 1)


def star():
    x, y = grid(); r = np.sqrt(x * x + y * y) + 1e-6
    ang = np.arctan2(y, x)
    rays = np.abs(np.cos(ang * 2)) ** 24  # 4 rays
    core = np.clip(1 - r * 3.0, 0, 1) ** 1.5
    star = rays * np.clip(1 - r, 0, 1) ** 2
    return np.clip(core + star + 0.4 * np.clip(1 - r * 1.6, 0, 1) ** 3, 0, 1)


def ring():
    x, y = grid(); r = np.sqrt(x * x + y * y)
    return np.exp(-((r - 0.78) / 0.09) ** 2) * (r < 1.0)


def flare():   # bright core + wide glow (fireball, muzzle flash, light sprite)
    x, y = grid(); r = np.sqrt(x * x + y * y)
    return np.clip(np.clip(1 - r, 0, 1) ** 4 + 0.9 * np.exp(-(r / 0.18) ** 2), 0, 1)


def drop():    # thin rain streak
    x, y = grid()
    return np.exp(-(x / 0.07) ** 2) * np.clip(1 - np.abs(y) * 1.05, 0, 1) ** 0.6


def flake():   # 6-arm snowflake-ish soft dot
    x, y = grid(); r = np.sqrt(x * x + y * y) + 1e-6
    ang = np.arctan2(y, x)
    arms = np.abs(np.cos(ang * 3)) ** 16 * np.clip(1 - r, 0, 1) ** 1.5
    return np.clip(arms * 0.8 + np.clip(1 - r * 2.2, 0, 1) ** 1.2, 0, 1)


def scorch(n=256):
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    x = (x + 0.5) / n * 2 - 1; y = (y + 0.5) / n * 2 - 1
    r = np.sqrt(x * x + y * y)
    nz = fbm(n, 4, 5, 21)
    a = np.clip((1 - r * (0.8 + 0.6 * nz)) * 1.6, 0, 1) ** 1.2
    img = np.zeros((n, n, 4), np.uint8)
    dark = (12 + 30 * nz).astype(np.uint8)
    img[..., 0] = dark; img[..., 1] = dark; img[..., 2] = dark
    img[..., 3] = (a * 235).astype(np.uint8)
    return Image.fromarray(img, "RGBA")


def footprint(n=256):  # simple stylised paw/boot print, dark
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    x = (x + 0.5) / n * 2 - 1; y = (y + 0.5) / n * 2 - 1
    sole = ((x / 0.42) ** 2 + ((y - 0.18) / 0.62) ** 2) < 1
    heel = ((x / 0.34) ** 2 + ((y + 0.62) / 0.26) ** 2) < 1
    a = np.where(sole | heel, 1.0, 0.0).astype(np.float32)
    # soften edges
    from PIL import ImageFilter
    im = Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
    a = np.asarray(im).astype(np.float32) / 255 * (0.7 + 0.3 * fbm(n, 8, 3, 33))
    img = np.zeros((n, n, 4), np.uint8)
    img[..., :3] = 30
    img[..., 3] = (np.clip(a, 0, 1) * 200).astype(np.uint8)
    return Image.fromarray(img, "RGBA")


def grass(n=128):  # demo foliage card: a tuft of blades, base at the bottom edge (UV.y = 1)
    img = np.zeros((n, n, 4), np.float32)
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    r = np.random.default_rng(5)
    for i in range(14):
        bx = r.uniform(0.15, 0.85) * n; lean = r.uniform(-0.35, 0.35); h = r.uniform(0.55, 0.98) * n
        t = np.clip((n - y) / h, 0, 1)                       # 0 at base, 1 at tip
        cx = bx + lean * (n - y) * t
        w = (1 - t) * 4.5 + 0.6
        m = (np.abs(x - cx) < w) & ((n - y) < h)
        g = 0.35 + 0.5 * t
        img[m, 0] = 0.25 * g[m]; img[m, 1] = 0.75 * g[m] + 0.1; img[m, 2] = 0.2 * g[m]; img[m, 3] = 1
    return Image.fromarray((img * 255).astype(np.uint8), "RGBA")


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "textures")
    out.mkdir(parents=True, exist_ok=True)
    funcs = dict(soft=soft, spark=spark, smoke=smoke, star=star, ring=ring, flare=flare, drop=drop, flake=flake)
    atlas = Image.new("RGBA", (N * 4, N * 2), (255, 255, 255, 0))
    for i, name in enumerate(ATLAS_ORDER):
        im = rgba(funcs[name]())
        im.save(out / f"{name}.png")
        atlas.paste(im, ((i % 4) * N, (i // 4) * N))
    atlas.save(out / "atlas.png")
    nz = fbm(256, 4, 5, 3)
    nz = (nz - nz.min()) / (nz.max() - nz.min())
    Image.fromarray((nz * 255).astype(np.uint8), "L").save(out / "noise.png")
    scorch().save(out / "scorch.png")
    footprint().save(out / "footprint.png")
    grass().save(out / "grass.png")
    print("wrote", sorted(p.name for p in out.glob("*.png")), "to", out)


if __name__ == "__main__":
    main()
