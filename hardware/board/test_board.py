"""Checks of the full board's parts: python -m pytest hardware/board"""
import os
import sys

import numpy as np
import pytest
import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dims  # noqa: E402
import assembly  # noqa: E402
import make_board  # noqa: E402
import parts  # noqa: E402


def mesh(m):
    t = m.to_mesh()
    return trimesh.Trimesh(vertices=t.vert_properties[:, :3], faces=t.tri_verts)


def contains(m, pts):
    """True where the point is inside the part's material."""
    return list(mesh(m).contains(np.array(pts, dtype=float)))


def extent(m):
    b = m.bounding_box()
    return np.array(b[3:]) - np.array(b[:3])


def fits_bed(m):
    ex = extent(m)
    return (ex[0] <= dims.BED[0] and ex[1] <= dims.BED[1]) or (ex[1] <= dims.BED[0] and ex[0] <= dims.BED[1])


def overhang_area(t):
    """Area of flat downward faces (ceilings) above the first layer: these need support."""
    down = t.face_normals[:, 2] < -0.9999
    high = t.triangles_center[:, 2] > 0.3
    return float(t.area_faces[down & high].sum())


@pytest.mark.parametrize("name", list(make_board.PARTS))
def test_printable(name):
    m = make_board.printed(name)
    t = mesh(m)
    assert t.is_watertight, name
    assert len(t.split(only_watertight=False)) == 1, f"{name} falls apart"
    assert fits_bed(m), f"{name} is {extent(m)} for a {dims.BED} bed"
    a = overhang_area(t)
    assert a < dims.OVERHANG_MAX, f"{name} has {a:.0f} mm2 of ceiling to print over air"


def test_bushing_shape():
    b = parts.bushing()
    assert np.allclose(extent(b), [15.0, 15.0, 24.0], atol=0.05)
    assert contains(b, [[0, 0, 12], [6, 0, 12], [4.4, 0, 12]]) == [False, True, True]
    assert contains(b, [[5.0, 0, 0.5], [5.0, 0, 2.0]]) == [False, True]     # bottom chamfer 1.5
    assert contains(b, [[4.6, 0, 23.8], [4.6, 0, 22.0]]) == [False, True]   # top chamfer 0.8


@pytest.mark.parametrize("slotted", [False, True])
def test_shaft_support(slotted):
    s = parts.shaft_support(slotted)
    z = dims.Z_Y_SHAFT
    assert contains(s, [[0, 5, z], [0, 5, z - 6]]) == [False, True]   # shaft hole, material under it
    assert contains(s, [[0, 5, z + 8]]) == [False]                    # clamp slit
    assert contains(s, [[14, 5, 1.5]]) == [False]                     # wood screw hole
    assert contains(s, [[16.5, 5, 1.5]]) == [not slotted]             # slot +-3 along x on the right rail


@pytest.mark.parametrize("left", [True, False])
def test_y_block(left):
    b = parts.y_block(left)
    s = 1 if left else -1
    ty = dims.TUBE_Y
    assert contains(b, [[0, 25, 20], [0, -25, 20], [0, 25, 20 - 9]]) == [False, False, True]   # Y bushings
    assert contains(b, [[0, 20, 73], [0, -20, 73], [0, 20, 67]]) == [False, False, True]      # X shafts in the pillars
    assert contains(b, [[s * 6, ty, 55], [s * -4, ty, 55]]) == [False, True]                  # cross bar socket, 10 deep
    if left:
        zf = dims.Z_X_SHAFT - dims.PULLEY_TEETH_UP
        assert contains(b, [[36.5, 0, zf + 2], [36.5 + 18, 0, zf + 2]]) == [False, True]   # motor plate
    else:
        zi = dims.Z_X_SHAFT - 4.5 - 1.0
        assert contains(b, [[-30, 0, zi - 2], [-38, 0, zi - 2]]) == [False, True]          # idler slot
        assert contains(b, [[0, 0, zi - 2]]) == [True]                                    # plate from the outer face


def test_y_block_shaft_holes_differ():
    l, r = parts.y_block(True), parts.y_block(False)
    assert contains(l, [[0, 24.2, 72.5]]) == [True]    # 8.2: clamps
    assert contains(r, [[0, 24.2, 72.5]]) == [False]   # 8.6: slides


def test_head():
    h = parts.head()
    assert abs(h.bounding_box()[2] - dims.Z_HEAD_BOTTOM) < 0.01
    ex = extent(h)
    assert ex[0] <= 50.01 and ex[1] <= 2 * dims.HEAD_HALF_Y + 0.01
    assert contains(h, [[-12, 20, 73], [12, -20, 73], [0, 20, 73 + 5.5]]) == [False, False, True]  # pockets, web
    assert contains(h, [[8, 0, 84], [8, 0, 81.0]]) == [False, True]       # magnet seat at 81.9
    assert contains(h, [[0, 0, 70]]) == [False]                           # M4 hole
    r = dims.BELT_RUN
    assert contains(h, [[0, -r, 73], [0, -r, 70.5], [0, -r, 75.5]]) == [False, False, False]  # free run, 6 tall
    assert contains(h, [[23, r, 73], [15, r + 1.6, 73], [23, r + 1.6, 73]]) == [False, False, True]  # entry 1.6, fold 2.8


def test_y_drive_parts():
    zf = dims.Z_Y_BELT - dims.PULLEY_TEETH_UP          # 25.3
    m = parts.y_motor_mount()
    assert contains(m, [[0, 0, zf + 2], [20, 0, zf + 2]]) == [False, True]
    assert contains(m, [[0, 0, zf - 5], [25.25, 25.25, 10]]) == [False, False]   # room for the motor, screw hole
    p = parts.idler_pulley()
    assert contains(p, [[0, 0, 4.5], [5, 0, 4.5]]) == [False, True]
    i = parts.y_idler_mount()
    assert contains(i, [[0, 0, 2], [0, 3.5, 20], [0, 8, 20]]) == [False, False, True]   # nut pocket, slot +-4
    assert contains(i, [[4.0, 0, 2], [4.6, 0, 2], [0, 0, 4.8]]) == [False, True, False]  # nut slot 8.4 wide, 5 deep
    c = parts.y_belt_clamp()
    assert contains(c, [[0, 0, 55], [0, 0, 47]]) == [False, False]   # tube hole and its diamond roof
    assert contains(c, [[12, 0, 40]]) == [True]                      # the tongue
    assert contains(c, [[-6.1, 0, 41]]) == [False]                   # free run passes
    assert c.bounding_box()[5] <= dims.Z_HEAD_BOTTOM - 1 + 0.01      # the head passes over it
    assert contains(c, [[2, 0, 61.5]]) == [True]                     # the top is closed
    assert contains(c, [[2, 10, 55]]) == [False]                     # the set screw hole opens on the +y side
    w = parts.y_switch_mount()
    assert abs(extent(w)[2] - dims.Z_Y_SWITCH) < 0.01
    assert contains(w, [[11.3 + 3.0, 0, 7.9]]) == [False]            # countersink open near the top
    assert contains(w, [[11.3 + 3.0, 0, 5.0]]) == [True]             # material lower down


CORNERS = [(dims.X_HOME, dims.Y_HOME), (6 * dims.SQUARE, dims.Y_HOME),
           (dims.X_HOME, dims.Y_FAR), (6 * dims.SQUARE, dims.Y_FAR), (3 * dims.SQUARE, 3 * dims.SQUARE)]


@pytest.mark.parametrize("x,y", CORNERS)
def test_no_collisions(x, y):
    """Every pair of parts, moving and fixed, at the corners of the travel."""
    ps = {**assembly.moving(x, y), **assembly.fixed()}
    names = sorted(ps)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            v = (ps[a] ^ ps[b]).volume()
            assert v < 1.0, f"{a} hits {b} ({v:.0f} mm3) at x={x}, y={y}"


def test_magnet_top_under_board():
    m = assembly.moving(0, 0)["magnet"]
    assert m.bounding_box()[5] <= dims.Z_PCB_BOTTOM - dims.GAP + 0.01


def test_switches_trip_at_home():
    """SS-10GL13: the hinge lever trips SWITCH_REACH (3.4) beyond the body's lever side."""
    r = dims.SWITCH_REACH
    assert abs(r - 3.4) < 0.01
    # X: the head's left face at X_HOME is SWITCH_REACH from the switch body.
    sw = assembly.moving(dims.X_HOME, 0)["x_switch"]
    assert abs(sw.bounding_box()[3] - (dims.X_HOME - dims.HEAD_LX / 2 - r)) < 0.01
    # Its length runs along y (the lever acts along x, across the switch's height), within
    # the head's width so the head's face meets the lever.
    b = sw.bounding_box()
    assert abs(b[3] - b[0] - dims.SWITCH[1]) < 0.01 and abs(b[4] - b[1] - dims.SWITCH[0]) < 0.01
    assert b[4] > -dims.HEAD_HALF_Y
    # Y: the left block's front face at Y_HOME is SWITCH_REACH from the switch body, at a
    # height the block's face covers (the block starts at z = 8).
    swy = assembly.fixed()["y_switch"]
    assert abs(swy.bounding_box()[4] - (dims.Y_HOME - dims.BLOCK_L / 2 - r)) < 0.01
    assert swy.bounding_box()[2] >= 8.0 - 0.01


@pytest.mark.parametrize("i", range(4))
def test_partition_piece(i):
    p = parts.partition(i)
    assert abs(extent(p)[2] - dims.PARTITION_T) < 0.01


def test_partition_pieces_do_not_overlap():
    ps = [parts.partition(i) for i in range(4)]
    for a in range(4):
        for b in range(a + 1, 4):
            assert (ps[a] ^ ps[b]).volume() < 0.1, (a, b)


def test_partition_walls_and_tape_notch():
    p = parts.partition(0)
    s, ty = dims.SQUARE, dims.TAPE_DY
    assert contains(p, [[0, 0, 1.2], [s / 2, 0, 1.2]]) == [False, True]          # square empty, column wall
    assert contains(p, [[s / 2, ty, 0.5], [s / 2, ty, 1.8]]) == [False, True]    # tape notch 1.0 deep
    assert contains(p, [[s / 2, -s, 1.2]]) == [False]                            # no column walls in row -1
    assert contains(p, [[-20, -s / 2, 1.2]]) == [True]                           # row wall reaches the rim


def test_engrave_lines():
    lines = make_board.engrave_lines()
    s = dims.SQUARE
    xs = sorted({round(x1, 2) for x1, y1, x2, y2 in lines if abs(x1 - x2) < 1e-6})
    ys = sorted({round(y1, 2) for x1, y1, x2, y2 in lines if abs(y1 - y2) < 1e-6})
    assert len(xs) == 8 and len(ys) == 10
    mx, my = (253 - 7 * s) / 2, (320 - 9 * s) / 2   # 9.95, 10.15: centred on the sheet
    assert abs(xs[0] - mx) < 0.01 and abs(xs[-1] - (253 - mx)) < 0.01
    assert abs(ys[0] - my) < 0.01 and abs(ys[-1] - (320 - my)) < 0.01
    assert all(abs(b - a - s) < 0.01 for a, b in zip(xs, xs[1:]))
