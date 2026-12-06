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


def y_block(left):
    """One end of the bridge: rides a Y shaft on two bushings, holds the X shafts and the
    cross bar. Frame: x = 0 on the Y shaft, y = 0 at the bridge centre, z as on the base.
    Inward is +x on the left block, -x on the right. A frame, not a solid block (to save
    printing time): a bushing housing along the Y shaft, a pillar under each X shaft and a
    boss round the cross bar's socket, all BLOCK_W wide in x, so they print flat on the outer
    face with the inner face up. The left block carries the X motor (hung under a plate,
    shaft up) and the X switch; the right one the X idler."""
    s = 1 if left else -1
    hw, hl = BLOCK_W / 2, BLOCK_L / 2
    top = Z_X_SHAFT + 10
    part = box(-hw, -hl, 8, hw, hl, Z_Y_SHAFT + 12)                    # bushing housing
    for y in (-X_SHAFT_DY, X_SHAFT_DY):
        part += box(-hw, y - 7, 8, hw, y + 7, top)                    # pillars
    part += box(-hw, TUBE_Y - 8, Z_TUBE0 - 5, hw, TUBE_Y + 8, Z_TUBE1 + 5)   # socket boss
    for y0, y1 in ((-hl - 1, -hl + 25), (hl - 25, hl + 1)):
        part -= cyl_y(0, Z_Y_SHAFT, y0, y1, BUSHING_POCKET)
    part -= cyl_y(0, Z_Y_SHAFT, -hl - 1, hl + 1, 10.0)
    zc = Z_X_SHAFT + 6
    for y in (-X_SHAFT_DY, X_SHAFT_DY):
        if left:
            part -= cyl_x(y, Z_X_SHAFT, -hw - 1, hw + 1, SHAFT_HOLE)
            part -= box(-hw - 1, y - 0.75, Z_X_SHAFT, hw + 1, y + 0.75, top + 1)
            face = y + 8 if y > 0 else y - 8            # screw head on the pillar's outer face
            a, b = sorted((face, y))
            part -= cyl_y(0, zc, a, b, M3_CLEAR)
            a, b = sorted((y, y - 6 if y > 0 else y + 6))
            part -= cyl_y(0, zc, a, b, M3_TAP)
        else:
            part -= cyl_x(y, Z_X_SHAFT, -hw - 1, hw + 1, SHAFT_FREE)
    xa, xb = sorted((s * hw, s * (hw - 10)))
    part -= box(xa - (1 if s < 0 else 0), TUBE_Y - TUBE_HOLE / 2, Z_TUBE0 - 0.2,
                xb + (1 if s > 0 else 0), TUBE_Y + TUBE_HOLE / 2, Z_TUBE1 + 0.2)
    if left:
        zf = Z_X_SHAFT - PULLEY_TEETH_UP
        mx = X_MOTOR_DX
        part += box(-hw, -hl, zf, mx + 21.5, 22, zf + MOUNT_T)           # from the outer face: no bridge; to -40 for the switch
        part -= cyl(mx, 0, zf - 1, zf + MOUNT_T + 1, MOTOR_BOSS + 1)
        for dx in (-MOTOR_HOLES / 2, MOTOR_HOLES / 2):
            for dy in (-MOTOR_HOLES / 2, MOTOR_HOLES / 2):
                part -= cyl(mx + dx, dy, zf - 1, zf + MOUNT_T + 1, M3_CLEAR)
        # X switch lying on the plate beside the motor (y -38.3..-18.5, clear of the pulley,
        # the belt and the motor screws): its length along y, its lever face towards +x (the
        # head), its holes 2.9 in from the terminal side (-x), through the plate outside the
        # motor's outline so M2 nuts fit underneath.
        hx = X_SWITCH_DX - SWITCH[1] / 2 + SWITCH_HOLE_UP
        for dy in (-SWITCH_HOLES / 2, SWITCH_HOLES / 2):
            part -= cyl(hx, X_SWITCH_DY + dy, zf - 1, zf + MOUNT_T + 1, M2_CLEAR)
    else:
        zi = Z_X_SHAFT - 4.5 - 1.0                                    # 67.5: under the pulley and a washer
        part += box(-40, -14, zi - MOUNT_T, hw, 14, zi)                # from the outer face; reaches the pillars
        part -= slot(X_IDLER_DX, 0, zi - MOUNT_T - 1, zi + 1, M5_CLEAR, 8, "x")
    return part


def head():
    """Carriage on the X shafts carrying the electromagnet. Frame: x = y = 0 on the magnet's
    axis, z as on the base; printed as it stands. The X belt stands on edge (z 70..76): its
    two ends are folded back teeth to teeth and pushed up into slots open at the bottom (1.6
    at the faces, 2.8 inside, so the fold cannot pull out); the other run passes through a
    diamond channel. The magnet rests on a ledge at Z_MAGNET_SEAT (washers raise it) and is
    held by an M4 screw from below into its back."""
    hx, hy = HEAD_LX / 2, HEAD_HALF_Y
    top = Z_MAGNET_SEAT + 1.6
    zb0, zb1 = Z_HEAD_BOTTOM - 1, Z_X_SHAFT + BELT_W / 2 + 1
    part = box(-hx, -hy, Z_HEAD_BOTTOM, hx, hy, top)
    for y in (-X_SHAFT_DY, X_SHAFT_DY):
        part -= cyl_x(y, Z_X_SHAFT, -hx - 1, -1, BUSHING_POCKET)
        part -= cyl_x(y, Z_X_SHAFT, 1, hx + 1, BUSHING_POCKET)
        part -= cyl_x(y, Z_X_SHAFT, -hx - 1, hx + 1, 10.0)
    part -= diamond_x(-BELT_RUN, Z_X_SHAFT, -hx - 1, hx + 1, 4.95)
    for sx in (-1, 1):
        a, b = sorted((sx * 10, sx * (hx + 1)))
        part -= box(a, BELT_RUN - 0.8, zb0, b, BELT_RUN + 0.8, zb1)
        a, b = sorted((sx * 10, sx * (hx - 4)))
        part -= box(a, BELT_RUN - 0.8, zb0, b, BELT_RUN + 2.0, zb1)
    part += cyl(0, 0, top - 0.01, Z_MAGNET_SEAT + 6.1, MAGNET_D + 5.6)
    part -= cyl(0, 0, Z_MAGNET_SEAT, Z_MAGNET_SEAT + 7, MAGNET_D + 0.6)
    part -= box(-MAGNET_D / 2 - 4, -3, Z_MAGNET_SEAT, -MAGNET_D / 2 + 1, 3, Z_MAGNET_SEAT + 7)
    part -= cyl(0, 0, Z_HEAD_BOTTOM - 1, Z_MAGNET_SEAT + 1, M4_CLEAR)
    part -= cyl(0, 0, Z_HEAD_BOTTOM - 1, Z_HEAD_BOTTOM + 3, 9.5)
    part -= cone(0, 0, Z_HEAD_BOTTOM + 3 - 0.01, Z_HEAD_BOTTOM + 5.5, 9.5, 4.4)
    return part
