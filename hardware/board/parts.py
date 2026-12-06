"""Printed parts of the full board. Every function returns a Manifold as the part sits in
the assembled board (z as on the base), in the frame its docstring gives; make_board.py
turns each one to its printing pose."""
from dims import *  # noqa: F401,F403
from geom import box, cone, cyl, cyl_x, cyl_y, diamond_x, diamond_y, slot  # noqa: F401


def bushing():
    """Sliding sleeve (B5: bore 8.4). Axis along z; z = 0 is the end printed on the bed,
    chamfered 1.5 so the first layers' squeeze-out stays out of the bore; the top 0.8."""
    b, cb, ct = BUSHING_BORE, BUSHING_CHAMFER_BOTTOM, BUSHING_CHAMFER_TOP
    part = cyl(0, 0, 0, BUSHING_L, BUSHING_OD) - cyl(0, 0, -1, BUSHING_L + 1, b)
    part -= cone(0, 0, -0.01, cb, b + 2 * cb + 0.02, b)
    part -= cone(0, 0, BUSHING_L - ct, BUSHING_L + 0.01, b, b + 2 * ct + 0.02)
    return part


def shaft_support(slotted):
    """Holds one end of a Y shaft (SUPPORT_GRIP of it) at z = Z_Y_SHAFT. Shaft along y at
    x = 0; its end face at y = 0. A slit over the hole and an M3 screw with a nut across it
    clamp the shaft. Two wood screws at x = +-14; slots +-3 along x on the right rail, so the
    support follows the bridge before it is tightened."""
    z, g = Z_Y_SHAFT, SUPPORT_GRIP
    part = box(-20, 0, 0, 20, g, 4) + box(-9, 0, 0, 9, g, z + 11)
    part -= cyl_y(0, z, -1, g + 1, SHAFT_HOLE)
    part -= box(-0.75, -1, z, 0.75, g + 1, z + 12)
    part -= cyl_x(g / 2, z + 7, -10, 10, M3_CLEAR)
    part -= cyl_x(g / 2, z + 7, 6, 10, M3_NUT)
    for x in (-14, 14):
        part -= slot(x, g / 2, -1, 5, WOOD_SCREW, 6, "x") if slotted else cyl(x, g / 2, -1, 5, WOOD_SCREW)
    return part
