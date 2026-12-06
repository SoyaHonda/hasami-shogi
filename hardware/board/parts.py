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
    x = 0; its end face at y = 0. A slit over the hole and an M3 x 12 screw across it clamp
    the shaft: its pan head sinks in a counterbore to x = -4, it passes the slit and taps into
    the plastic up to x = 8 (no nut). Two wood screws at x = +-14; slots +-3 along x on the
    right rail, so the support follows the bridge before it is tightened."""
    z, g = Z_Y_SHAFT, SUPPORT_GRIP
    part = box(-20, 0, 0, 20, g, 4) + box(-9, 0, 0, 9, g, z + 12)
    part -= cyl_y(0, z, -1, g + 1, SHAFT_HOLE)
    part -= box(-0.75, -1, z, 0.75, g + 1, z + 13)
    part -= cyl_x(g / 2, z + 7, -10, -4, M3_COUNTERBORE)
    part -= cyl_x(g / 2, z + 7, -4.5, 0, M3_CLEAR)
    part -= cyl_x(g / 2, z + 7, 0, 8, M3_TAP)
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
        part += box(-hw, -hl - 3, zf, mx + 21.5, 22, zf + MOUNT_T)       # from the outer face: no bridge; to -43 for the switch
        part -= cyl(mx, 0, zf - 1, zf + MOUNT_T + 1, MOTOR_BOSS + 1)
        for dx in (-MOTOR_HOLES / 2, MOTOR_HOLES / 2):
            for dy in (-MOTOR_HOLES / 2, MOTOR_HOLES / 2):
                part -= cyl(mx + dx, dy, zf - 1, zf + MOUNT_T + 1, M3_CLEAR)
        # X switch lying on the plate beside the motor (y -41.3..-21.5, clear of the pulley,
        # the belt and the motor screws, and its screw heads clear of the X shaft above): its
        # length along y, its lever face towards +x (the head), its holes 2.9 in from the
        # terminal side (-x). M2 x 10 tapping screws through the switch into the plate.
        hx = X_SWITCH_DX - SWITCH[1] / 2 + SWITCH_HOLE_UP
        for dy in (-SWITCH_HOLES / 2, SWITCH_HOLES / 2):
            part -= cyl(hx, X_SWITCH_DY + dy, zf - 1, zf + MOUNT_T + 1, M2_TAP)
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
    held by an M4 flat-head screw from below into its back; the screw's 90 degree head seats
    in the recess's cone (which is also what lets the recess print without support)."""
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


def y_motor_mount():
    """Table the Y motor hangs under, shaft up, at the front end of the base (y = Y_MOTOR_Y,
    outside the bridge's travel). Frame: x = y = 0 on the motor shaft, z as on the base.
    Printed upside down. A 40 long wood screw goes down through each corner post."""
    zf = Z_Y_BELT - PULLEY_TEETH_UP
    part = box(-29, -29, zf, 29, 29, zf + MOUNT_T)
    for sx in (-1, 1):
        for sy in (-1, 1):
            xa, xb = sorted((sx * 21.5, sx * 29))
            ya, yb = sorted((sy * 21.5, sy * 29))
            part += box(xa, ya, 0, xb, yb, zf + 0.01)
            part -= cyl(sx * 25.25, sy * 25.25, -1, zf + MOUNT_T + 1, WOOD_SCREW)
    part -= cyl(0, 0, zf - 1, zf + MOUNT_T + 1, MOTOR_BOSS + 1)
    for dx in (-MOTOR_HOLES / 2, MOTOR_HOLES / 2):
        for dy in (-MOTOR_HOLES / 2, MOTOR_HOLES / 2):
            part -= cyl(dx, dy, zf - 1, zf + MOUNT_T + 1, M3_CLEAR)
    return part


def idler_pulley():
    """Plain pulley for a belt's far end. It turns on idler_sleeve (bore IDLER_BORE), so the
    M5 bolt can be tightened without clamping it. The upper flange is a 45 degree cone so it
    prints without support. Belt centre 4.5 above z = 0."""
    part = cyl(0, 0, 0, 1.2, IDLER_FLANGE) + cyl(0, 0, 1.2, 7.8, IDLER_D)
    part += cone(0, 0, 7.8 - 0.01, IDLER_H, IDLER_D, IDLER_FLANGE)
    return part - cyl(0, 0, -1, IDLER_H + 1, IDLER_BORE)


def idler_sleeve():
    """Tube through an idler pulley, on the M5 bolt's smooth shank, 0.3 longer than the
    pulley: the bolt head and the washer under the pulley clamp the sleeve, and the pulley
    turns freely on it. Axis along z from z = 0."""
    return cyl(0, 0, 0, SLEEVE_L, SLEEVE_OD) - cyl(0, 0, -1, SLEEVE_L + 1, M5_CLEAR)


def y_idler_mount():
    """Stand for the Y idler's M5 x 30 bolt at the back end of the base (y = Y_IDLER_Y);
    pulley centre at Z_Y_BELT. The bolt goes in from the top (its head on the sleeve in the
    pulley) into a nut in a pocket half way up the post, pushed in from the front (-y) face.
    The pocket is 8.4 wide so the nut cannot turn; bolt and nut slide +-4 along y to tension
    the belt. Frame: x = y = 0 at the slot's middle, z as on the base."""
    zb = Z_Y_BELT - 4.5 - 1
    part = box(-15, -14, 0, 15, 14, 4) + box(-7, -11, 0, 7, 11, zb)
    part -= slot(0, 0, -1, zb + 1, M5_CLEAR, 8, "y")
    zn = 25.0                                      # pocket ceiling: the nut is pulled up against it
    part -= box(-M5_NUT_AF / 2, -12, zn - 4.4, M5_NUT_AF / 2, 4 + 4.62 + 0.3, zn)   # nut corners point along y
    for x in (-11, 11):
        part -= cyl(x, 0, -1, 5, WOOD_SCREW)
    return part


def y_belt_clamp():
    """Collar on the 10 x 10 cross bar at the board's centre line with a tongue that holds
    the two ends of the Y belt's run at x = +6.1 (folded back, pushed up into slots); the
    run at x = -6.1 passes through a diamond channel. Slid onto the tube before the tube goes
    into the blocks; an M3 x 8 pan screw from the +y side (its head in a counterbore from y =
    12) presses on the tube and holds it. Frame: x = 0 at x = 99.9 on the board, y = 0 on the
    tube's axis, z as on the base. Printed upside down."""
    part = box(-12.5, -14, Z_Y_BELT - 6, 14, 14, Z_TUBE1 + 2)       # closes round the free run's channel
    part -= box(-14, -TUBE_HOLE / 2, Z_TUBE0 - 0.2, 15, TUBE_HOLE / 2, Z_TUBE1 + 0.2)
    part -= diamond_x(0, Z_TUBE0 - 0.2, -14, 15, TUBE_HOLE / 2)
    zs = (Z_TUBE0 + Z_TUBE1) / 2
    part -= cyl_y(2, zs, TUBE_HOLE / 2 - 0.5, 12.5, M3_TAP)
    part -= cyl_y(2, zs, 12, 15, M3_COUNTERBORE)
    part -= diamond_y(-BELT_RUN, Z_Y_BELT, -15, 15, 4.95)
    zb0, zb1 = Z_Y_BELT - 7, Z_Y_BELT + BELT_W / 2 + 1
    for sy in (-1, 1):
        a, b = sorted((sy * 10, sy * 15))
        part -= box(BELT_RUN - 0.8, a, zb0, BELT_RUN + 0.8, b, zb1)
        a, b = sorted((sy * 1, sy * 10))
        part -= box(BELT_RUN - 0.8, a, zb0, BELT_RUN + 2.0, b, zb1)
    return part


def y_switch_mount():
    """Block the Y home switch lies on at Y_SWITCH_XY: the switch's length along x, its lever
    face towards +y (pressed by the left block's front face at Y_HOME), its top at
    Z_Y_SWITCH + 6.4. Blind M2 tapping holes (6 deep) 2.9 in from the terminal side (-y). Two
    wood-screw holes at x = +-11.3 with a 90 degree countersink opening upward, so flat-head
    screws sit flush with the top. Frame: x = y = 0 under the switch body's centre, z as on
    the base."""
    l, h, t = SWITCH
    part = box(-16, -h / 2, 0, 16, h / 2, Z_Y_SWITCH)
    for dx in (-SWITCH_HOLES / 2, SWITCH_HOLES / 2):
        part -= cyl(dx, -h / 2 + SWITCH_HOLE_UP, 2, Z_Y_SWITCH + 1, M2_TAP)
    for x in (-11.3, 11.3):
        part -= cyl(x, 0, -1, Z_Y_SWITCH + 1, WOOD_SCREW)
        part -= cone(x, 0, Z_Y_SWITCH - (7.2 - WOOD_SCREW) / 2, Z_Y_SWITCH + 0.01, WOOD_SCREW, 7.2 + 0.02)
    return part


def partition(i):
    """One of four pieces of the 2.5 partition between the sensor boards and the acrylic:
    a rim under the acrylic's edge, row walls from rim to rim, column walls on the 7 board
    rows, and 1.0 deep notches from below where the LED tape crosses. Board coordinates,
    z = 0 on the boards. i = 0 (x < 99.9, y < 99.9), 1 (x >= 99.9, y < 99.9), 2 (x < 99.9,
    y >= 99.9), 3 (x >= 99.9, y >= 99.9); the pieces butt together. Printed upside down."""
    t, s, w = PARTITION_T, SQUARE, WALL
    walls = box(ACRYLIC_X0, ACRYLIC_Y0, 0, ACRYLIC_X1, ACRYLIC_Y1, t) - box(
        ACRYLIC_X0 + RIM, ACRYLIC_Y0 + RIM, -1, ACRYLIC_X1 - RIM, ACRYLIC_Y1 - RIM, t + 1)
    for r in range(-1, N + 2):
        y = (r - 0.5) * s
        walls += box(ACRYLIC_X0 + 1, y - w / 2, 0, ACRYLIC_X1 - 1, y + w / 2, t)
    for c in range(N + 1):
        x = (c - 0.5) * s
        walls += box(x - w / 2, BOARD_Y0, 0, x + w / 2, BOARD_Y1, t)
    for r in range(N):
        y = r * s + TAPE_DY
        walls -= box(ACRYLIC_X0 - 1, y - TAPE_W / 2, -1, ACRYLIC_X1 + 1, y + TAPE_W / 2, TAPE_NOTCH)
    x0, x1 = (ACRYLIC_X0 - 1, BOARD_CX) if i in (0, 2) else (BOARD_CX, ACRYLIC_X1 + 1)
    y0, y1 = (ACRYLIC_Y0 - 1, BOARD_CY) if i in (0, 1) else (BOARD_CY, ACRYLIC_Y1 + 1)
    return walls ^ box(x0, y0, -1, x1, y1, t + 1)


def partition_test():
    """Corner of the partition (two squares and a tape notch) to print first on the lab day:
    lay the LED tape and the acrylic on it and check the acrylic does not rock."""
    return partition(0) ^ box(BOARD_X0 - 1, -SQUARE / 2 - 1, -1, BOARD_X0 + 2 * SQUARE + 1, SQUARE / 2 + 1, PARTITION_T + 1)
