"""Parts placed in board coordinates, to check that nothing collides over the travel and
to say where each fixed part goes on the base."""
from dims import *  # noqa: F401,F403
from geom import box, cyl, cyl_x, cyl_y
import parts

L_RAIL, R_RAIL = Y_RAIL_X


def moving(x, y):
    """The bridge with its centre at y, the head with its centre at (x, y)."""
    zfx = Z_X_SHAFT - PULLEY_TEETH_UP
    mx = L_RAIL + X_MOTOR_DX
    swx = L_RAIL + X_SWITCH_DX
    out = {
        "y_block_left": parts.y_block(True).translate([L_RAIL, y, 0]),
        "y_block_right": parts.y_block(False).translate([R_RAIL, y, 0]),
        "x_motor": box(mx - MOTOR / 2, y - MOTOR / 2, zfx - MOTOR_H, mx + MOTOR / 2, y + MOTOR / 2, zfx),
        "x_pulley": cyl(mx, y, zfx + MOUNT_T + 1, zfx + MOUNT_T + 1 + PULLEY_LEN, PULLEY_D),
        "x_switch": box(swx - SWITCH[1] / 2, y + X_SWITCH_DY - SWITCH[0] / 2, zfx + MOUNT_T,
                        swx + SWITCH[1] / 2, y + X_SWITCH_DY + SWITCH[0] / 2, zfx + MOUNT_T + SWITCH[2]),
        "x_switch_terminals": box(swx - SWITCH[1] / 2 - SWITCH_TERMINALS, y + X_SWITCH_DY - SWITCH[0] / 2, zfx + MOUNT_T,
                                  swx - SWITCH[1] / 2, y + X_SWITCH_DY + SWITCH[0] / 2, zfx + MOUNT_T + SWITCH[2]),
        "x_idler": parts.idler_pulley().translate([R_RAIL + X_IDLER_DX, y, Z_X_SHAFT - 4.5]),
        "x_idler_washer": cyl(R_RAIL + X_IDLER_DX, y, Z_X_SHAFT - 5.5, Z_X_SHAFT - 4.5, 10.0),
        "x_idler_sleeve": parts.idler_sleeve().translate([R_RAIL + X_IDLER_DX, y, Z_X_SHAFT - 4.5]),
        "cross_bar": box(L_RAIL + BLOCK_W / 2 - 10, y + TUBE_Y - TUBE / 2, Z_TUBE0,
                         R_RAIL - BLOCK_W / 2 + 10, y + TUBE_Y + TUBE / 2, Z_TUBE1),
        "y_belt_clamp": parts.y_belt_clamp().translate([BOARD_CX, y + TUBE_Y, 0]),
        # M3 x 8 pan screw: its tip on the tube's side, the shank at its core diameter (so it
        # does not overlap its own tapped hole), the head (6 x 2.4) partly in the counterbore.
        "y_belt_clamp_screw": cyl_y(BOARD_CX + 2, (Z_TUBE0 + Z_TUBE1) / 2, y + TUBE_Y + TUBE / 2,
                                    y + TUBE_Y + TUBE / 2 + 8, M3_TAP)
        + cyl_y(BOARD_CX + 2, (Z_TUBE0 + Z_TUBE1) / 2, y + TUBE_Y + TUBE / 2 + 8,
                y + TUBE_Y + TUBE / 2 + 10.4, 6.0),
        "head": parts.head().translate([x, y, 0]),
        "magnet": cyl(x, y, Z_MAGNET_SEAT + 2 * WASHER_T, Z_MAGNET_SEAT + 2 * WASHER_T + MAGNET_H, MAGNET_D),
    }
    for k, yy in enumerate((-X_SHAFT_DY, X_SHAFT_DY)):
        out[f"x_shaft_{k}"] = cyl_x(y + yy, Z_X_SHAFT, BOARD_CX - SHAFT_L / 2, BOARD_CX + SHAFT_L / 2, SHAFT_D)
    return out


def base_layout():
    """(name, x, y, turn about z in degrees) of the parts screwed to the base. A shaft
    support's (x, y) is where its outer face (the one near the wall) meets the shaft axis;
    the part is the same front to back, so its turn only sets the side of its clamp screw,
    which faces inward (a screwdriver does not fit between the support and the wall)."""
    y0, y1 = Y_RAIL_Y0, Y_RAIL_Y0 + SHAFT_L
    return [
        ("shaft_support_fixed (left front)", L_RAIL, y0, 180.0),
        ("shaft_support_fixed (left back)", L_RAIL, y1, 180.0),
        ("shaft_support_slotted (right front)", R_RAIL, y0, 0.0),
        ("shaft_support_slotted (right back)", R_RAIL, y1, 0.0),
        ("y_motor_mount", BOARD_CX, Y_MOTOR_Y, 0.0),
        ("y_idler_mount", BOARD_CX, Y_IDLER_Y, 0.0),
        ("y_switch_mount", Y_SWITCH_XY[0], Y_SWITCH_XY[1], 0.0),
    ]


def fixed(idler_shift=0.0):
    """Everything screwed to the base or the frame, and the board above. idler_shift moves
    the Y idler's bolt (pulley, sleeve, washer) along its tension slot (+-4)."""
    zfy = Z_Y_BELT - PULLEY_TEETH_UP
    makers = {"shaft_support_fixed": lambda: parts.shaft_support(False),
              "shaft_support_slotted": lambda: parts.shaft_support(True),
              "y_motor_mount": parts.y_motor_mount, "y_idler_mount": parts.y_idler_mount,
              "y_switch_mount": parts.y_switch_mount}
    out = {}
    for name, x, y, turn in base_layout():
        part = makers[name.split(" ")[0]]().rotate([0, 0, turn])
        if name.startswith("shaft_support"):
            # After the turn the body spans y = lo .. lo + SUPPORT_GRIP; it goes inward from y.
            lo = 0.0 if turn == 0.0 else -SUPPORT_GRIP
            y += -lo if "front" in name else -SUPPORT_GRIP - lo
        out[name] = part.translate([x, y, 0])
    out["y_motor"] = box(BOARD_CX - MOTOR / 2, Y_MOTOR_Y - MOTOR / 2, zfy - MOTOR_H,
                         BOARD_CX + MOTOR / 2, Y_MOTOR_Y + MOTOR / 2, zfy)
    out["y_pulley"] = cyl(BOARD_CX, Y_MOTOR_Y, zfy + MOUNT_T + 1, zfy + MOUNT_T + 1 + PULLEY_LEN, PULLEY_D)
    iy = Y_IDLER_Y + idler_shift
    out["y_idler"] = parts.idler_pulley().translate([BOARD_CX, iy, Z_Y_BELT - 4.5])
    out["y_idler_sleeve"] = parts.idler_sleeve().translate([BOARD_CX, iy, Z_Y_BELT - 4.5])
    sx, sy = Y_SWITCH_XY
    out["y_switch"] = box(sx - SWITCH[0] / 2, sy - SWITCH[1] / 2, Z_Y_SWITCH, sx + SWITCH[0] / 2, sy + SWITCH[1] / 2, Z_Y_SWITCH + SWITCH[2])
    out["y_switch_terminals"] = box(sx - SWITCH[0] / 2, sy - SWITCH[1] / 2 - SWITCH_TERMINALS, Z_Y_SWITCH,
                                    sx + SWITCH[0] / 2, sy - SWITCH[1] / 2, Z_Y_SWITCH + SWITCH[2])
    out["y_idler_washer"] = cyl(BOARD_CX, iy, Z_Y_BELT - 5.5, Z_Y_BELT - 4.5, 10.0)
    for k, rail in enumerate((L_RAIL, R_RAIL)):
        out[f"y_shaft_{k}"] = cyl_y(rail, Z_Y_SHAFT, Y_RAIL_Y0, Y_RAIL_Y0 + SHAFT_L, SHAFT_D)
    for k, bx in enumerate(BAR_X):
        out[f"bar_{k}"] = box(bx - BAR / 2, FRAME_IN_Y[0], Z_PCB_BOTTOM - BAR, bx + BAR / 2, FRAME_IN_Y[1], Z_PCB_BOTTOM)
    zt = Z_WALL_TOP
    for k, (a, b) in enumerate(((FRAME_IN_Y[0] - FRAME_T, FRAME_IN_Y[0]), (FRAME_IN_Y[1], FRAME_IN_Y[1] + FRAME_T))):
        out[f"frame_{'front' if k == 0 else 'back'}"] = box(BASE_CORNER[0], a, 0, FRAME_IN_X[1] + FRAME_T, b, zt)
    for k, (a, b) in enumerate(((FRAME_IN_X[0] - FRAME_T, FRAME_IN_X[0]), (FRAME_IN_X[1], FRAME_IN_X[1] + FRAME_T))):
        out[f"frame_{'left' if k == 0 else 'right'}"] = box(a, FRAME_IN_Y[0], 0, b, FRAME_IN_Y[1], zt)
    out["board"] = box(PCB_X0, ACRYLIC_Y0, Z_PCB_BOTTOM, PCB_X1, ACRYLIC_Y1, Z_BOARD_TOP)
    return out
