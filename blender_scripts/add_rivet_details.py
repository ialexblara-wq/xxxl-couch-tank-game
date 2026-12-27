"""
Precision 3D industrial rivet & bolt placement pass for all 10 tanks.
Parented cleanly under existing Hull / Turret / Barrel nodes — ZERO pivot changes.
"""

import math
import bpy
import tank_common as tc


def _row(p0, p1, n):
    if n <= 1:
        return [p0]
    return [
        (
            p0[0] + (p1[0] - p0[0]) * i / (n - 1),
            p0[1] + (p1[1] - p0[1]) * i / (n - 1),
            p0[2] + (p1[2] - p0[2]) * i / (n - 1),
        )
        for i in range(n)
    ]


def _sym_x(pts):
    out = list(pts)
    for (x, y, z) in pts:
        if abs(x) > 1e-4:
            out.append((-x, y, z))
    return out


def _ring_xy(cx, cy, z, radius, count, phase=0.0):
    return [
        (
            cx + math.cos(phase + 2.0 * math.pi * i / count) * radius,
            cy + math.sin(phase + 2.0 * math.pi * i / count) * radius,
            z,
        )
        for i in range(count)
    ]


def _ring_xz(cx, y, cz, radius, count, phase=0.0):
    return [
        (
            cx + math.cos(phase + 2.0 * math.pi * i / count) * radius,
            y,
            cz + math.sin(phase + 2.0 * math.pi * i / count) * radius,
        )
        for i in range(count)
    ]


def _ring_yz(x, cy, cz, radius, count, phase=0.0):
    return [
        (
            x,
            cy + math.cos(phase + 2.0 * math.pi * i / count) * radius,
            cz + math.sin(phase + 2.0 * math.pi * i / count) * radius,
        )
        for i in range(count)
    ]


def _rivet_mat(tank_name, rgb=(0.30, 0.31, 0.33)):
    return tc.make_metal_mat(f"Mat_{tank_name}_Rivet", rgb, metallic=0.78, roughness=0.34, grime=0.08, seed=199)


def apply_rivets(tank_name):
    hull = bpy.data.objects.get("Hull")
    turret = bpy.data.objects.get("Turret")
    barrel = bpy.data.objects.get("Barrel")
    if not hull or not turret:
        return

    h_pts = []
    t_pts = []
    b_pts = []
    r_mat = _rivet_mat(tank_name)

    if tank_name == "Cowboy":
        r_mat = _rivet_mat(tank_name, (0.34, 0.25, 0.17))
        # Fender seams + front nose plate corners
        h_pts += _sym_x(_row((0.83, -1.08, 0.822), (0.83, 1.08, 0.822), 7))
        h_pts += _sym_x([(0.60, 0.78, 0.86), (0.60, 1.24, 0.65), (0.42, 1.24, 0.65)])
        h_pts += _sym_x(_row((0.675, -1.00, 0.76), (0.675, 0.56, 0.76), 5))
        # Turret bustle corners
        t_pts += _sym_x([(0.34, -0.915, 0.44), (0.34, -0.915, 0.24)])

    elif tank_name == "Pyro":
        r_mat = _rivet_mat(tank_name, (0.44, 0.25, 0.14))
        # Pale yellow glacis + fender seams + side skirts
        h_pts += _sym_x([(0.58, 0.76, 0.87), (0.58, 1.22, 0.66), (0.28, 1.22, 0.66)])
        h_pts += _sym_x(_row((1.07, -0.98, 0.74), (1.07, 0.96, 0.74), 7))
        h_pts += _sym_x(_row((0.84, -1.08, 0.822), (0.84, 1.06, 0.822), 6))
        # Wedge turret front & mantlet border
        t_pts += _sym_x([(0.44, 0.54, 0.25), (0.34, 0.46, 0.56)])
        t_pts += _sym_x([(0.20, 0.56, 0.48), (0.20, 0.56, 0.28)])

    elif tank_name == "Slugger":
        r_mat = _rivet_mat(tank_name, (0.28, 0.32, 0.36))
        # Signature front bulldozer plow rivets (snapped flush to concave blade profile!)
        # Blade local Y at z=0.84 is ~0.04 (world 1.66); at z=0.10 is ~0.16 (world 1.78)
        h_pts += _row((-1.12, 1.685, 0.82), (1.12, 1.685, 0.82), 9)
        h_pts += _row((-1.12, 1.775, 0.11), (1.12, 1.775, 0.11), 11)
        h_pts += _sym_x([(1.12, 1.71, 0.22), (1.12, 1.60, 0.36), (1.12, 1.565, 0.60), (1.12, 1.635, 0.78)])
        # Push-arm bolts + rear fender/skirt seams
        h_pts += _sym_x(_row((1.13, -0.02, 0.52), (1.13, 1.28, 0.36), 5))
        h_pts += _sym_x(_row((1.10, -1.16, 0.84), (1.10, -0.18, 0.84), 5))
        # Yellow turret mantlet + rear hazard panel border
        t_pts += _sym_x([(0.54, 0.54, 0.54), (0.54, 0.54, 0.22)])
        t_pts += _row((-0.38, -0.71, 0.50), (0.38, -0.71, 0.50), 5)

    elif tank_name == "Ninja":
        r_mat = _rivet_mat(tank_name, (0.32, 0.28, 0.42))
        # Sleek charcoal fender + skirt rivets
        h_pts += _sym_x(_row((1.05, -0.98, 0.62), (1.05, 0.98, 0.62), 7))
        h_pts += _sym_x(_row((0.82, -1.08, 0.738), (0.82, 1.04, 0.738), 6))
        t_pts += _ring_xy(0.04, -0.14, 0.58, 0.23, 8)

    elif tank_name == "Spectre":
        r_mat = _rivet_mat(tank_name, (0.64, 0.74, 0.84))
        # Quad-track pod blue fender edge bolts
        for tag, y0, y1 in (("F", 0.26, 1.12), ("R", -1.12, -0.26)):
            h_pts += _sym_x(_row((1.145, y0, 0.61), (1.145, y1, 0.61), 4))
            h_pts += _sym_x([(0.92, y0 + 0.04, 0.682), (0.92, y1 - 0.04, 0.682)])
        # Rear white turret plate corners
        t_pts += _sym_x([(0.28, -0.812, 0.38), (0.28, -0.812, 0.18)])
        t_pts += _sym_x([(0.16, 0.54, 0.38), (0.16, 0.54, 0.18)])

    elif tank_name == "Boomer":
        r_mat = _rivet_mat(tank_name, (0.48, 0.16, 0.14))
        # Hull fender seams + front mudguard corners
        h_pts += _sym_x(_row((0.82, -1.04, 0.782), (0.82, 1.02, 0.782), 6))
        h_pts += _sym_x(_row((1.055, -0.92, 0.66), (1.055, 0.92, 0.66), 6))
        h_pts += _sym_x([(0.62, 1.12, 0.72), (0.98, 1.12, 0.72)])
        # Turret ring collar subtle bolts
        t_pts += _ring_xy(0, 0, 0.085, 0.58, 12)

    elif tank_name == "Artillery":
        r_mat = _rivet_mat(tank_name, (0.28, 0.31, 0.20))
        # Long M109 hull fenders + deck plate
        h_pts += _sym_x(_row((0.90, -1.42, 0.822), (0.90, 1.38, 0.822), 9))
        h_pts += _sym_x([(0.68, 1.48, 0.62), (0.42, 1.48, 0.62)])
        # Massive rear SPG turret front & rear door seam bolts + mantlet bolts
        t_pts += _sym_x([(0.66, 0.64, 0.76), (0.66, 0.64, 0.22)])
        t_pts += _sym_x(_row((0.40, -0.995, 0.24), (0.40, -0.995, 0.72), 4))
        b_pts += _sym_x([(0.20, 0.215, 0.17), (0.20, 0.215, -0.17)])

    elif tank_name == "Atomic":
        r_mat = _rivet_mat(tank_name, (0.26, 0.38, 0.44))
        # Signature cyan radiation shield perimeter rivets + recess panel rivets
        h_pts += _row((-1.04, 1.40, 0.80), (1.04, 1.40, 0.80), 9)
        h_pts += _row((-1.04, 1.545, 0.20), (1.04, 1.545, 0.20), 9)
        h_pts += _sym_x(_row((1.06, 1.52, 0.28), (1.06, 1.42, 0.74), 4))
        h_pts += _sym_x([(0.64, 1.495, 0.72), (0.64, 1.495, 0.26)])
        # Side armor panel seam rivets
        h_pts += _sym_x(_row((1.105, -1.12, 0.94), (1.105, 0.96, 0.94), 7))
        # Rear stanchion hinge collars + oversized cannon flange ring bolts!
        t_pts += _ring_yz(-0.72, 0.0, 0.58, 0.11, 6)
        t_pts += _ring_yz(0.72, 0.0, 0.58, 0.11, 6)
        b_pts += _ring_xz(0.0, 0.355, 0.0, 0.41, 14)

    elif tank_name == "Toxic":
        r_mat = _rivet_mat(tank_name, (0.42, 0.36, 0.40))
        # Red-orange riveted side skirts & fenders
        h_pts += _sym_x(_row((1.132, -1.16, 0.72), (1.132, 1.12, 0.72), 8))
        h_pts += _sym_x(_row((1.132, -1.16, 0.52), (1.132, 1.12, 0.52), 8))
        # Wedge turret front & cheek bolts + mantlet bolts
        t_pts += _sym_x([(0.56, 0.65, 0.16), (0.34, 0.55, 0.80)])
        t_pts += _sym_x([(0.20, 0.67, 0.68), (0.20, 0.67, 0.32)])
        # Signature acid vat upper & lower silver collar ring bolts (16 bolts/ring!)
        t_pts += _ring_xy(0.0, -0.92, 1.145, 0.505, 16)
        t_pts += _ring_xy(0.0, -0.92, 0.165, 0.525, 16)

    elif tank_name == "Burster":
        r_mat = _rivet_mat(tank_name, (0.36, 0.38, 0.16))
        # Paneled side skirts + fender deck rivets
        h_pts += _sym_x(_row((1.192, -1.26, 0.73), (1.192, 1.24, 0.73), 9))
        h_pts += _sym_x(_row((1.192, -1.26, 0.55), (1.192, 1.24, 0.55), 9))
        h_pts += _sym_x([(0.66, 1.38, 0.76), (0.32, 1.38, 0.76)])
        # Hydraulic lifting arm pivot bolts (left & right!)
        b_pts += _ring_yz(-0.825, -0.56, 0.66, 0.075, 6)
        b_pts += _ring_yz(0.825, -0.56, 0.66, 0.075, 6)
        # Massive 8-tube rocket pod front face perimeter + rear X-brace frame bolts
        b_pts += _row((-0.58, 0.685, 1.07), (0.58, 0.685, 1.07), 7)
        b_pts += _row((-0.58, 0.685, 0.49), (0.58, 0.685, 0.49), 7)
        b_pts += _sym_x([(0.61, 0.685, 0.90), (0.61, 0.685, 0.66)])
        b_pts += _sym_x([(0.54, -0.915, 1.02), (0.54, -0.915, 0.54)])

    if h_pts:
        tc.add_rivets("Hull_Rivets", h_pts, radius=0.017, mat=r_mat, parent=hull)
    if t_pts:
        tc.add_rivets("Turret_Rivets", t_pts, radius=0.017, mat=r_mat, parent=turret)
    if b_pts and barrel:
        tc.add_rivets("Barrel_Rivets", b_pts, radius=0.016, mat=r_mat, parent=barrel)
