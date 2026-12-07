"""Sizes of the full board, from docs/plans/2026-12-06_board-design.md and the parts plan (mm).

Board coordinates: square (r, c) has its centre at x = c * SQUARE, y = r * SQUARE
(r = -1 is the machine's reserve row, r = 7 the human's). z = 0 is the top of the base plate.
"""

SQUARE = 33.3
N = 7
BED = (255.0, 205.0)          # AFINIA H+1 build plate
OVERHANG_MAX = 120.0          # mm2 of flat ceiling allowed in a printed part

# Board outline.
BOARD_X0, BOARD_X1 = -SQUARE / 2, (N - 0.5) * SQUARE        # -16.65, 216.45
BOARD_Y0, BOARD_Y1 = BOARD_X0, BOARD_X1                     # the 7 x 7 squares
RESERVE_Y0, RESERVE_Y1 = -1.5 * SQUARE, (N + 0.5) * SQUARE  # -49.95, 249.75
BOARD_CX = 3 * SQUARE                                       # 99.9
BOARD_CY = (RESERVE_Y0 + RESERVE_Y1) / 2                    # 99.9
ACRYLIC_MARGIN = 10.0
ACRYLIC_W, ACRYLIC_H = 253.0, 320.0                         # as cut on the 1st lab day
ACRYLIC_X0, ACRYLIC_X1 = BOARD_CX - ACRYLIC_W / 2, BOARD_CX + ACRYLIC_W / 2  # -26.6, 226.4
ACRYLIC_Y0, ACRYLIC_Y1 = BOARD_CY - ACRYLIC_H / 2, BOARD_CY + ACRYLIC_H / 2  # -60.1, 259.9

# Stack.
GAP = 1.5
PCB_T = 1.6
PARTITION_T = 2.5
ACRYLIC_T = 2.0
Z_PCB_BOTTOM = 105.0
Z_PCB_TOP = Z_PCB_BOTTOM + PCB_T                 # 106.6
Z_ACRYLIC_BOTTOM = Z_PCB_TOP + PARTITION_T       # 109.1
Z_BOARD_TOP = Z_ACRYLIC_BOTTOM + ACRYLIC_T       # 111.1
MAGNET_D, MAGNET_H = 25.0, 20.0                  # ZYE1-P25/20
WASHER_T = 0.8                                   # M4 washer
Z_MAGNET_SEAT = Z_PCB_BOTTOM - GAP - MAGNET_H - 2 * WASHER_T  # 81.9

# センサー基板（JLCPCB 2層 FR-4 1.6mm、292.0 x 33.0 mm × 10枚発注: 7枚使用＋2枚を控駒スペーサー流用＋1枚予備）
# 左右受け棒（-39.5..-24.5, +224.5..+239.5）の外側へ軒先を出し、J1/J2 スルーホールの干渉を防ぐ
PCB_X0, PCB_X1 = -47.0, 245.0
RESERVE_STRIP_W = SQUARE + ACRYLIC_MARGIN        # 43.3

# XY stage.
SHAFT_D, SHAFT_L = 8.0, 402.0
SHAFT_HOLE = 8.2         # printed hole a shaft is clamped in
SHAFT_FREE = 8.6         # printed hole a shaft may slide in
Z_Y_SHAFT = 20.0
Z_X_SHAFT = 73.0
Z_TUBE0, Z_TUBE1 = 50.0, 60.0    # ヒノキ工作角材 10 x 10（ブリッジのクロスバー）
TUBE = 10.0
TUBE_HOLE = 10.4
TUBE_Y = 30.0                    # cross bar centre from the bridge centre (clear of the X motor)
Z_Y_BELT = 41.0
BELT_W, BELT_T = 6.0, 1.4        # GT2, standing on edge
BELT_RUN = 6.1                   # each run of a belt is 6.1 off the pulley axis (pitch dia 12.2)
Y_RAIL_X = (BOARD_CX - 188.0, BOARD_CX + 188.0)   # -88.1, 287.9
X_SHAFT_DY = 20.0                # X shafts at y = +-20 from the bridge centre
BLOCK_W, BLOCK_L = 22.0, 80.0    # bridge end blocks: x width, y length
Y_HOME = -SQUARE - 3.0           # -36.3: bridge centre when the Y switch trips
Y_FAR = N * SQUARE               # 233.1: bridge centre at row 7
Y_RAIL_Y0 = (Y_HOME + Y_FAR) / 2 - SHAFT_L / 2 - 4.0    # -106.6: front end of the Y shafts (4 forward: room for the Y switch)
SUPPORT_GRIP = 10.0

# Bushings.
BUSHING_OD, BUSHING_L, BUSHING_BORE = 15.0, 24.0, 8.4
BUSHING_POCKET = 15.3
BUSHING_CHAMFER_BOTTOM, BUSHING_CHAMFER_TOP = 1.5, 0.8

# Head.
HEAD_LX = 50.0
HEAD_HALF_Y = X_SHAFT_DY + BUSHING_POCKET / 2 + 2.5   # 30.15
Z_HEAD_BOTTOM = Z_X_SHAFT - 10.0  # 63.0
X_HOME = -3.0                     # head centre when the X switch trips

# Motors, idlers, switches, hardware.
MOTOR = 42.3
MOTOR_H = 23.0
MOTOR_HOLES = 31.0
MOTOR_BOSS = 22.0
MOTOR_SHAFT_L = 22.0
MOUNT_T = 4.0                    # printed plate a motor hangs under
PULLEY_TEETH_UP = MOUNT_T + 1.0 + 10.7   # 15.7: teeth centre above the motor face
PULLEY_LEN, PULLEY_D = 15.5, 16.0
X_MOTOR_DX = 36.5                # X motor axis from the left rail (board x -51.6)
X_IDLER_DX = -30.0               # X idler bolt from the right rail (board x 257.9)
X_SWITCH_DX, X_SWITCH_DY = 51.6, -31.4   # X switch body centre from the left rail / bridge centre (clear of the pulley, the belt, and its screw heads clear of the X shaft)
Y_MOTOR_Y = -80.6                # Y motor axis, front end of the base
Y_IDLER_Y = 292.4                # Y idler bolt, back end of the base (clear of the belt clamp at Y_FAR with the bolt at either slot end)
Y_SWITCH_XY = (-80.0, -84.8)     # body centre; it trips when the left block's front face is SWITCH_REACH from it
Z_Y_SWITCH = 8.0                 # the Y switch lies on a block this tall: the left block's front face (z >= 8) meets it
IDLER_D, IDLER_FLANGE, IDLER_H = 12.2, 18.0, 10.7
IDLER_BORE = 7.4                 # the pulley turns on a printed sleeve, not on the bolt
SLEEVE_OD = 7.0
SLEEVE_L = IDLER_H + 0.3         # the bolt clamps the sleeve, so the pulley stays free
M3_CLEAR, M3_TAP = 3.4, 2.6
M3_COUNTERBORE = 6.5             # sinks an M3 pan head
M2_TAP = 1.7                     # M2 self-tapping screws into the plastic
M4_CLEAR = 4.5
M5_CLEAR = 5.4
M5_NUT_AF = 8.4                  # slot a nut slides in without turning (8 across flats)
WOOD_SCREW = 3.6
SWITCH = (19.8, 10.2, 6.4)       # Omron SS-10GL13: length, height (the lever acts across it), thickness
SWITCH_HOLES = 9.5               # its two 2.35 holes through the thickness, pitch, along the length
SWITCH_HOLE_UP = 2.9             # the holes sit 2.9 up from the terminal side (not mid-height)
SWITCH_OP = 10.7                 # operating position from the holes (hinge lever, 10.7 +- 0.8)
SWITCH_REACH = SWITCH_OP - (SWITCH[1] - SWITCH_HOLE_UP)   # 3.4: lever trips this far beyond the body
SWITCH_TERMINALS = 6.0           # terminals and soldered wires behind the body's terminal side

# Frame (wood: 9 mm plywood already on hand).
FRAME_T = 9.0
Z_WALL_TOP = 111.0
FRAME_IN_X = (-110.1, 309.9)
FRAME_IN_Y = (-111.6, 308.4)
BASE_CORNER = (FRAME_IN_X[0] - FRAME_T, FRAME_IN_Y[0] - FRAME_T)   # (-119.1, -120.6)
BAR = 15.0
BAR_X = (-32.0, 232.0)

# Partition.
WALL = 1.6
RIM = 4.0
TAPE_W, TAPE_NOTCH = 10.6, 1.0
TAPE_DY = -9.5                   # tape centre from the row centre: clear of the sensor and the row edge
