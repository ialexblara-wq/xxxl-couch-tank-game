"""
Generates seamless high-res photorealistic PBR texture sets (1024x1024 ground maps,
512x512 universal surface detail/weathering maps, and 256x256 turbulent VFX maps)
directly into godot_project/assets/textures/realism/.
"""

import os
import math
import numpy as np
import bpy

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'godot_project', 'assets', 'textures', 'realism')
os.makedirs(OUT_DIR, exist_ok=True)


def _tile_noise(h, w, gh, gw, seed=0):
    rng = np.random.default_rng(seed)
    grid = rng.random((gh, gw), dtype=np.float32)
    yy = (np.arange(h, dtype=np.float32) / h) * gh
    xx = (np.arange(w, dtype=np.float32) / w) * gw
    y0 = np.floor(yy).astype(np.int32) % gh
    x0 = np.floor(xx).astype(np.int32) % gw
    y1 = (y0 + 1) % gh
    x1 = (x0 + 1) % gw
    fy = (yy - np.floor(yy))[:, None]
    fx = (xx - np.floor(xx))[None, :]
    fy = fy * fy * (3.0 - 2.0 * fy)
    fx = fx * fx * (3.0 - 2.0 * fx)
    v00 = grid[y0[:, None], x0[None, :]]
    v10 = grid[y0[:, None], x1[None, :]]
    v01 = grid[y1[:, None], x0[None, :]]
    v11 = grid[y1[:, None], x1[None, :]]
    return (v00 * (1 - fx) + v10 * fx) * (1 - fy) + (v01 * (1 - fx) + v11 * fx) * fy


def _fbm(sz, octaves=(4, 8, 16, 32, 64, 128), weights=(0.30, 0.24, 0.18, 0.13, 0.09, 0.06), seed=10):
    out = np.zeros((sz, sz), dtype=np.float32)
    wsum = 0.0
    for i, (g, wt) in enumerate(zip(octaves, weights)):
        out += _tile_noise(sz, sz, g, g, seed + i * 31) * wt
        wsum += wt
    return out / max(wsum, 1e-6)


def _normal_from_height(height, strength=4.0):
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = dy
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1).astype(np.float32)


def _save_png(filename, arr, is_color=True):
    h, w = arr.shape[:2]
    if arr.ndim == 2:
        rgb = np.stack([arr, arr, arr], axis=-1)
        alpha = np.ones((h, w, 1), dtype=np.float32)
        rgba = np.concatenate([rgb, alpha], axis=-1)
    elif arr.shape[2] == 3:
        alpha = np.ones((h, w, 1), dtype=np.float32)
        rgba = np.concatenate([arr, alpha], axis=-1)
    else:
        rgba = arr
    rgba = np.clip(rgba, 0.0, 1.0).astype(np.float32)
    img = bpy.data.images.new(name="_tmp_gen", width=w, height=h, alpha=True)
    img.pixels.foreach_set(np.flipud(rgba).ravel())
    path = os.path.join(OUT_DIR, filename)
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    return path


def gen_asphalt_1024():
    sz = 1024
    macro = _fbm(sz, (4, 8, 16), (0.5, 0.3, 0.2), seed=101)
    mid = _fbm(sz, (16, 32, 64), (0.45, 0.35, 0.20), seed=202)
    grain = _tile_noise(sz, sz, 256, 256, seed=303)
    fine = _tile_noise(sz, sz, 512, 512, seed=404)
    oil = np.clip((_fbm(sz, (4, 8, 16), (0.55, 0.3, 0.15), seed=505) - 0.62) * 3.8, 0.0, 1.0)
    # Subtle broken hairline cracks (no continuous looping contour squiggles!)
    crack_mask = np.clip((_fbm(sz, (6, 12, 24), (0.5, 0.3, 0.2), seed=606) - 0.66) * 5.0, 0.0, 1.0)
    crack_hi = _fbm(sz, (16, 32, 64), (0.45, 0.35, 0.20), seed=617)
    cracks = np.clip(1.0 - np.abs(crack_hi - 0.5) * 28.0, 0.0, 1.0) * crack_mask * 0.65
    # Subtle worn concrete expansion joints (2x2 slabs, softer & grittier)
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / float(sz)
    dx = np.minimum((xx * 2.0) % 1.0, 1.0 - ((xx * 2.0) % 1.0))
    dy = np.minimum((yy * 2.0) % 1.0, 1.0 - ((yy * 2.0) % 1.0))
    joint = np.clip(1.0 - np.minimum(dx, dy) / 0.0032, 0.0, 1.0) ** 2.2
    moss = np.clip(joint * (_fbm(sz, (12, 24), (0.6, 0.4), seed=707) - 0.48) * 2.2, 0.0, 1.0)

    # Heightfield for crisp normal map
    height = 0.58 + (mid - 0.5) * 0.16 + (grain - 0.5) * 0.26 + (fine - 0.5) * 0.18 - cracks * 0.25 - joint * 0.38
    # Photorealistic asphalt/concrete albedo (cool charcoal with warm dusty patches & aggregate)
    base = np.array([0.24, 0.245, 0.255], dtype=np.float32)
    dust = np.array([0.38, 0.35, 0.30], dtype=np.float32)
    dust_m = np.clip((macro - 0.42) * 1.9, 0.0, 1.0)
    rgb = base[None, None, :] * (1.0 - dust_m[..., None] * 0.44) + dust[None, None, :] * (dust_m[..., None] * 0.44)
    rgb += (grain[..., None] - 0.5) * 0.10 + (mid[..., None] - 0.5) * 0.07 + (fine[..., None] - 0.5) * 0.055
    # Darken oil stains, subtle cracks, and slab joints
    rgb *= (1.0 - oil[..., None] * 0.42)
    rgb *= (1.0 - cracks[..., None] * 0.42)
    rgb *= (1.0 - joint[..., None] * 0.52)
    # Subtle earthy moss/grime in slab seams
    moss_col = np.array([0.19, 0.23, 0.15], dtype=np.float32)
    rgb = rgb * (1.0 - moss[..., None] * 0.55) + moss_col[None, None, :] * (moss[..., None] * 0.55)

    rough = 0.84 + (grain - 0.5) * 0.14 + dust_m * 0.08 - oil * 0.46 + cracks * 0.10 + joint * 0.12
    p_bc = _save_png("asphalt_albedo.png", rgb, True)
    p_nm = _save_png("asphalt_normal.png", _normal_from_height(height, strength=5.5), False)
    p_rg = _save_png("asphalt_roughness.png", np.clip(rough, 0.34, 0.98), False)
    return [p_bc, p_nm, p_rg]


def gen_dirt_1024():
    sz = 1024
    macro = _fbm(sz, (4, 8, 16), (0.52, 0.30, 0.18), seed=808)
    clumps = _fbm(sz, (16, 32, 64), (0.45, 0.35, 0.20), seed=909)
    pebbles = np.clip((_tile_noise(sz, sz, 128, 128, seed=1010) - 0.72) * 3.8, 0.0, 1.0)
    grit = _tile_noise(sz, sz, 256, 256, seed=1111)
    fine = _tile_noise(sz, sz, 512, 512, seed=1212)
    mud = np.clip((0.46 - macro) * 3.2, 0.0, 1.0)
    ash = np.clip((_fbm(sz, (4, 8), (0.6, 0.4), seed=1313) - 0.66) * 3.0, 0.0, 1.0)
    grass = np.clip((macro - 0.60) * 3.2, 0.0, 1.0) * np.clip((clumps - 0.46) * 2.8, 0.0, 1.0)

    # Rich layered heightfield for real rocky earth relief
    height = 0.48 + (macro - 0.5) * 0.22 + (clumps - 0.5) * 0.32 + pebbles * 0.34 + (grit - 0.5) * 0.18 + (fine - 0.5) * 0.10
    dry_soil = np.array([0.41, 0.31, 0.21], dtype=np.float32)
    dust_loam = np.array([0.50, 0.39, 0.27], dtype=np.float32)
    mud_col = np.array([0.19, 0.14, 0.095], dtype=np.float32)
    stone_col = np.array([0.46, 0.44, 0.41], dtype=np.float32)
    ash_col = np.array([0.16, 0.15, 0.14], dtype=np.float32)
    grass_col = np.array([0.27, 0.30, 0.16], dtype=np.float32)

    rgb = dry_soil[None, None, :] * (1.0 - clumps[..., None] * 0.45) + dust_loam[None, None, :] * (clumps[..., None] * 0.45)
    rgb = rgb * (1.0 - mud[..., None] * 0.72) + mud_col[None, None, :] * (mud[..., None] * 0.72)
    rgb = rgb * (1.0 - pebbles[..., None] * 0.65) + stone_col[None, None, :] * (pebbles[..., None] * 0.65)
    rgb = rgb * (1.0 - ash[..., None] * 0.52) + ash_col[None, None, :] * (ash[..., None] * 0.52)
    rgb = rgb * (1.0 - grass[..., None] * 0.55) + grass_col[None, None, :] * (grass[..., None] * 0.55)
    rgb += (grit[..., None] - 0.5) * 0.08 + (fine[..., None] - 0.5) * 0.05

    rough = 0.94 - mud * 0.42 - pebbles * 0.12 + (grit - 0.5) * 0.10
    p_bc = _save_png("dirt_albedo.png", rgb, True)
    p_nm = _save_png("dirt_normal.png", _normal_from_height(height, strength=7.5), False)
    p_rg = _save_png("dirt_roughness.png", np.clip(rough, 0.44, 0.99), False)
    return [p_bc, p_nm, p_rg]


def gen_universal_detail_512():
    sz = 512
    # Vertical rain/grime streaks + micro scratches + subtle hammered paint bump
    streak_x = _tile_noise(sz, sz, 4, 64, seed=1414)
    grime = _fbm(sz, (4, 8, 16, 32), (0.4, 0.3, 0.2, 0.1), seed=1515)
    micro = _tile_noise(sz, sz, 128, 128, seed=1616)
    scratches = np.clip((_tile_noise(sz, sz, 16, 256, seed=1717) - 0.88) * 9.0, 0.0, 1.0)
    # Neutral-centered around 0.5 for Godot detail_blend_mode = Overlay/Soft Light (or 1.0 for Mul)
    val = 0.88 + (grime - 0.5) * 0.26 + (streak_x - 0.5) * 0.14 + (micro - 0.5) * 0.09 + scratches * 0.14
    p_alb = _save_png("detail_grunge_albedo.png", np.clip(val, 0.52, 1.0), True)
    height = 0.5 + (grime - 0.5) * 0.22 + (micro - 0.5) * 0.28 + scratches * 0.18
    p_nm = _save_png("detail_surface_normal.png", _normal_from_height(height, strength=3.4), False)
    return [p_alb, p_nm]


def gen_fx_256():
    sz = 256
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / float(sz - 1)
    u = xx * 2.0 - 1.0
    v = yy * 2.0 - 1.0
    d = np.sqrt(u * u + v * v)
    # Multi-octave turbulent billow cloud (not a flat smooth dot!)
    n = _fbm(sz, (4, 8, 16, 32, 64), (0.34, 0.26, 0.18, 0.13, 0.09), seed=1818)
    edge = np.clip(1.0 - (d / (0.64 + n * 0.42)), 0.0, 1.0)
    alpha = (edge ** 1.35) * np.clip(0.55 + n * 0.65, 0.0, 1.0)
    # Internal volumetric top-lit shading
    shade = np.clip(0.62 - v * 0.22 + (n - 0.5) * 0.52, 0.26, 1.0)
    smoke_rgba = np.stack([shade, shade * 0.98, shade * 0.95, alpha], axis=-1)
    p_smk = _save_png("fx_smoke_256.png", smoke_rgba, True)

    # Irregular blast crater & soot scorch decal (isotropic radial soot streaks!)
    ang = np.arctan2(v, u)
    cr_n = _fbm(sz, (6, 12, 24, 48), (0.4, 0.3, 0.2, 0.1), seed=2020)
    ang_mod = 0.09 * np.sin(ang * 7.0 + 0.4) + 0.06 * np.cos(ang * 13.0 - 0.8) + 0.04 * np.sin(ang * 23.0 + 1.9)
    rad_mask = 0.56 + 0.32 * cr_n + ang_mod
    sc_edge = np.clip(1.0 - (d / np.maximum(0.1, rad_mask)), 0.0, 1.0)
    core = np.clip(1.0 - d * 2.1, 0.0, 1.0)
    sc_a = (sc_edge ** 1.35) * (0.62 + 0.38 * cr_n)
    sc_r = 0.15 * (1.0 - core) + 0.025 * core
    sc_g = 0.13 * (1.0 - core) + 0.022 * core
    sc_b = 0.11 * (1.0 - core) + 0.020 * core
    sc_rgba = np.stack([sc_r, sc_g, sc_b, sc_a], axis=-1)
    p_scr = _save_png("fx_scorch_256.png", sc_rgba, True)

    # Soft dark contact shadow ellipse under tanks
    cs_a = np.clip(1.0 - d, 0.0, 1.0) ** 1.85 * 0.62
    cs_rgba = np.stack([np.zeros_like(cs_a), np.zeros_like(cs_a), np.zeros_like(cs_a), cs_a], axis=-1)
    p_cs = _save_png("fx_contact_shadow.png", cs_rgba, True)
    return [p_smk, p_scr, p_cs]


def run_all():
    out = []
    out += gen_asphalt_1024()
    out += gen_dirt_1024()
    out += gen_universal_detail_512()
    out += gen_fx_256()
    return {"generated": len(out), "out_dir": OUT_DIR, "files": [os.path.basename(x) for x in out]}
