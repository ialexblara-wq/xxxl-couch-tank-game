"""
Generates a 1024x1024 seamless PBR texture set for Map 3: RAIL YARD
(dry packed dusty earth + curved swirling tank tread ruts + damp muddy strips + subtle gravel)
into godot_project/assets/textures/realism/.
"""
import os
import numpy as np
from PIL import Image

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'godot_project', 'assets', 'textures', 'realism')
os.makedirs(OUT_DIR, exist_ok=True)
N = 1024


def tile_noise(res, freq, seed):
    rng = np.random.default_rng(seed)
    g = rng.random((freq, freq)).astype(np.float32)
    # Periodic bilinear upscale
    yy, xx = np.mgrid[0:res, 0:res]
    fy = (yy / res) * freq
    fx = (xx / res) * freq
    y0 = np.floor(fy).astype(np.int32) % freq
    x0 = np.floor(fx).astype(np.int32) % freq
    y1 = (y0 + 1) % freq
    x1 = (x0 + 1) % freq
    ty = (fy - np.floor(fy))
    tx = (fx - np.floor(fx))
    sy = ty * ty * (3.0 - 2.0 * ty)
    sx = tx * tx * (3.0 - 2.0 * tx)
    a = g[y0, x0] * (1.0 - sx) + g[y0, x1] * sx
    b = g[y1, x0] * (1.0 - sx) + g[y1, x1] * sx
    return (a * (1.0 - sy) + b * sy).astype(np.float32)


def fbm(seed):
    h = np.zeros((N, N), dtype=np.float32)
    amp, tot = 0.5, 0.0
    for f, s in [(4, 1), (8, 2), (16, 3), (32, 4), (64, 5), (128, 6)]:
        h += tile_noise(N, f, seed + s * 17) * amp
        tot += amp
        amp *= 0.52
    return h / tot


def main():
    base = fbm(101)
    fine = tile_noise(N, 256, 303) * 0.5 + tile_noise(N, 128, 404) * 0.5
    scrub = np.clip((fbm(202) - 0.56) * 3.4, 0.0, 1.0)

    # Organic swirling mud/tread ruts (subtle periodic sine bands + grouser ticks)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / N
    a1 = np.abs(np.sin((xx * 2.0 + np.sin(yy * 2.0 * np.pi) * 0.22) * 2.0 * np.pi))
    a2 = np.abs(np.sin((yy * 2.0 + np.cos(xx * 2.0 * np.pi) * 0.20) * 2.0 * np.pi))
    rut_pair_1 = np.exp(-((a1 - 0.14) / 0.045) ** 2) + np.exp(-((a1 - 0.28) / 0.045) ** 2)
    rut_pair_2 = np.exp(-((a2 - 0.16) / 0.045) ** 2) + np.exp(-((a2 - 0.30) / 0.045) ** 2)
    ruts = np.clip(rut_pair_1 * 0.55 + rut_pair_2 * 0.45, 0.0, 1.0)
    grouser = (np.sin(yy * 140.0 * 2.0 * np.pi) * 0.5 + 0.5) * rut_pair_1 * 0.35 + \
              (np.sin(xx * 140.0 * 2.0 * np.pi) * 0.5 + 0.5) * rut_pair_2 * 0.30

    # Height map
    height = base * 0.65 + fine * 0.22 - ruts * 0.20 - grouser * 0.08

    # Albedo: warm dusty khaki-brown earth + darker damp ruts + sparse dry olive-straw patches
    r = 0.43 + base * 0.14 + (fine - 0.5) * 0.08 - ruts * 0.11 - scrub * 0.08
    g = 0.37 + base * 0.12 + (fine - 0.5) * 0.07 - ruts * 0.10 - scrub * 0.03
    b = 0.28 + base * 0.09 + (fine - 0.5) * 0.06 - ruts * 0.08 - scrub * 0.07
    alb = np.clip(np.stack([r, g, b], axis=-1) * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(alb, "RGB").save(os.path.join(OUT_DIR, "railyard_albedo.png"))

    # Roughness: dry dirt ~0.92, damp tread ruts ~0.58
    rough = np.clip(0.92 - ruts * 0.32 + (fine - 0.5) * 0.08, 0.42, 0.98)
    r_u8 = (rough * 255.0).astype(np.uint8)
    Image.fromarray(r_u8, "L").save(os.path.join(OUT_DIR, "railyard_roughness.png"))

    # Normal map from wrapped finite differences
    strength = 4.2
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    nx, ny, nz = -dx, dy, np.ones_like(height)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nrm = np.stack([(nx * inv_len * 0.5 + 0.5), (ny * inv_len * 0.5 + 0.5), (nz * inv_len * 0.5 + 0.5)], axis=-1)
    nrm_u8 = np.clip(nrm * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(nrm_u8, "RGB").save(os.path.join(OUT_DIR, "railyard_normal.png"))
    print("OK generated railyard PBR texture set in", OUT_DIR)


if __name__ == "__main__":
    main()
