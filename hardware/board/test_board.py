"""Checks of the full board's parts: python -m pytest hardware/board"""
import os
import sys

import numpy as np
import pytest
import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dims  # noqa: E402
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
