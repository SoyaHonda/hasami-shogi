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
