"""センサー基板（1行 7マス × 7枚共通）の KiCad プロジェクト・ガーバー・確認用 SVG 生成スクリプト。

hardware/board/dims.py の寸法を直接参照して、盤全体と 100% 整合する片面基板データを生成する。
使い方:
    python hardware/pcb/make_pcb.py
"""
from __future__ import annotations

import json
import math
import os
import sys
import uuid
from dataclasses import dataclass

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD_DIR = os.path.normpath(os.path.join(HERE, "..", "board"))
sys.path.insert(0, BOARD_DIR)
import dims  # noqa: E402

# ---------------------------------------------------------------------------
# 基板の設計定数（単位: mm）
# ローカル座標系（基板を銅面＝上から見たとき）:
#   lx: 0.0 (左端, 盤 x = PCB_X0 = -40.0) .. 280.0 (右端, 盤 x = PCB_X1 = 240.0)
#   dy: -16.5 (手前端) .. +16.5 (奥端), dy = 0 が行の中心
# ---------------------------------------------------------------------------
PCB_LEN = dims.PCB_X1 - dims.PCB_X0          # 280.0
PCB_H = 33.0                                 # 33.3mm ピッチに対して 0.3mm の加工・組立逃げ
RESERVE_H = 43.0                             # 取った駒の置き場（43.3mm に対して 0.3mm 逃げ）
PCB_T = dims.PCB_T                           # 1.6

# LPKF ProtoMat デザインルール（初心者向け安全値）
MIN_CLEARANCE = 0.60                         # 最小銅間隔（24mil）
MIN_EDGE_CLEARANCE = 0.50                    # 基板外形からの最小銅間隔
W_SIG = 0.60                                 # センサー信号線幅
W_PWR = 1.40                                 # センサー 3.3V / GND 線幅（間隔 1.14mm <= 2*0.60mm とし間の浮き銅を消す）
W_LED_PWR = 1.50                             # LED テープ 5V / GND 線幅
W_LED_DATA = 1.00                            # LED テープ DATA 線幅

# センサー（DRV5053OAQLPG: TO-92S / LPG パッケージ）
# マーク面を上、足を +x（右）に向けて寝かせる。
# ピン番号（下から上へ）: 1=VCC (dy=-2.54), 2=GND (dy=0.0), 3=OUT (dy=+2.54)
SENSOR_PITCH = 2.54
SENSOR_BODY_X = 3.15                         # X 方向長さ
SENSOR_BODY_Y = 4.00                         # Y 方向幅（足の並び方向）
SENSOR_PAD_X0 = 2.00                         # 本体端(+1.575)の際まで伸ばし、足下の浮き銅を防ぐ
SENSOR_PAD_X1 = 7.50
SENSOR_PAD_DX = (SENSOR_PAD_X0 + SENSOR_PAD_X1) / 2.0  # 4.75: マス中心からのパッド中心 X オフセット
SENSOR_PAD_W = SENSOR_PAD_X1 - SENSOR_PAD_X0           # 5.50: パッド長さ（X）
SENSOR_PAD_H = 1.50                          # パッド幅（Y、パッド間 1.04mm <= 2*0.60mm で間の浮き銅を消す）

# 出力レーン Y 座標（dy）: OUT0..OUT6
# OUT1 をパッド上端(+3.24)から 1.0mm 以上離すため +4.54 開始にする（全体最小間隔 1.00mm 達成）
OUT_LANE_PITCH = 1.60                        # 線幅 0.60 + 間隔 1.00（LPKF 0.60 に十分な余裕）
OUT_LANES = [SENSOR_PITCH] + [SENSOR_PITCH + 2.00 + (c - 1) * OUT_LANE_PITCH for c in range(1, dims.N)]
# [+2.54, +4.54, +6.14, +7.74, +9.34, +10.94, +12.54]

# LED テープ帯（dims.py から取得）
TAPE_Y0 = dims.TAPE_DY - dims.TAPE_W / 2.0   # -14.8
TAPE_Y1 = dims.TAPE_DY + dims.TAPE_W / 2.0   # -4.2
TAPE_X0 = dims.BOARD_X0 - dims.PCB_X0        # 23.35（c=0 左壁中心）
TAPE_X1 = dims.BOARD_X1 - dims.PCB_X0        # 256.45（c=6 右壁中心）
LED_PAD_YS = [dims.TAPE_DY + 3.30, dims.TAPE_DY, dims.TAPE_DY - 3.30]  # [-6.2, -9.5, -12.8]
LED_CONN_L_X = 20.25                         # 左リム(17.4)と左列壁(22.55)の間の接続パッド中心
LED_CONN_R_X = 259.75                        # 右列壁(257.25)と右リム(262.4)の間の接続パッド中心
LED_CONN_W = 3.50
LED_CONN_HS = [1.80, 1.40, 1.80]             # LED_A, LED_D, LED_B

# 左端 12 パッド（J1: アクリルの外 lx = 0..13.4、2.54mm ピッチ）
J1_X = 5.00                                  # lx = 1.5..8.5（幅 7.0mm、手はんだ・L字ヘッダ兼用）
J1_PAD_W = 7.00
J1_PAD_H = 1.50
J1_PITCH = 2.54
# ピン 1（最上段）.. 12（最下段）の dy とネット名
J1_PINS = [
    (1, "OUT6"),
    (2, "OUT5"),
    (3, "OUT4"),
    (4, "OUT3"),
    (5, "OUT2"),
    (6, "OUT1"),
    (7, "OUT0"),
    (8, "GND_S"),
    (9, "3V3"),
    (10, "LED_A"),
    (11, "LED_D"),
    (12, "LED_B"),
]
J1_Y = {pin: (6.5 - pin) * J1_PITCH for pin, _ in J1_PINS}
# pin 1: +13.97 .. pin 12: -13.97

# 右端 LED 渡り 3 パッド（J2: アクリルの外 lx = 266.4..280.0）
J2_X = 273.50                                # lx = 269.5..277.5
J2_PAD_W = 8.00
J2_PAD_HS = [1.80, 1.40, 1.80]
J2_NETS = ["LED_RA", "LED_RD", "LED_RB"]

# 200 x 300 mm 生基板の面付け寸法（LPKF 加工範囲 229 x 305 mm に収まる）
STOCK_X = 300.0
STOCK_Y = 200.0
PANEL_GAP = 4.0                              # 外形加工エンドミル φ2mm を含む切りしろ間隔

# 電源分岐基板（生基板 2 枚目の余白から追加 0 円で切り出す、22.0 x 180.0 mm）
# 上段: +12V (5) / +5V (10) / +3V3 (9)、下段: 共通 GND バス (24)。上下隙間 5.0mm。
PWR_LEN = 180.0
PWR_H = 22.0
PWR_BUS_Y = 5.50                             # 上段 +5.50、下段 -5.50（幅 6.0 -> 内側隙間 5.0mm）
PWR_BUS_W = 6.00
PWR_NET_NAMES = ["", "12V", "5V", "3V3", "GND"]
PWR_NET_ID = {name: i for i, name in enumerate(PWR_NET_NAMES)}
PWR_12V_XS = [8.0, 18.0, 28.0, 38.0, 48.0]
PWR_5V_XS = [60.0 + 7.0 * i for i in range(10)]     # 60.0 .. 123.0
PWR_3V3_XS = [134.0 + 5.0 * i for i in range(9)]    # 134.0 .. 174.0
PWR_12V_PAD_W = 6.0
PWR_5V_PAD_W = 5.0
PWR_3V3_PAD_W = 4.0

# KiCad キャンバス上の基板左上オフセット（A4 横 297x210 の中央に収める）
KICAD_OX = 8.5
KICAD_OY = 88.5

NET_NAMES = [
    "",
    "3V3",
    "GND_S",
    "OUT0",
    "OUT1",
    "OUT2",
    "OUT3",
    "OUT4",
    "OUT5",
    "OUT6",
    "LED_A",
    "LED_D",
    "LED_B",
    "LED_RA",
    "LED_RD",
    "LED_RB",
]
NET_ID = {name: i for i, name in enumerate(NET_NAMES)}


def det_uuid(key: str) -> str:
    """再現性のある決定論的 UUID（差分を安定させるため）。"""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"hasami-shogi/pcb/{key}"))


def to_kicad(lx: float, dy: float) -> tuple[float, float]:
    """基板ローカル (lx, dy) -> KiCad 座標 (kx, ky)。KiCad は +Y が下。"""
    return (round(KICAD_OX + lx, 4), round(KICAD_OY + (PCB_H / 2.0 - dy), 4))


def to_gerber(lx: float, dy: float) -> tuple[float, float]:
    """基板ローカル (lx, dy) -> ガーバー座標 (gx, gy)。左下 (0, 0)、+Y が上。"""
    return (round(lx, 4), round(dy + PCB_H / 2.0, 4))


@dataclass(frozen=True)
class Pad:
    ref: str
    num: str
    net: str
    lx: float
    dy: float
    w: float
    h: float


@dataclass(frozen=True)
class Track:
    net: str
    width: float
    x1: float
    y1: float
    x2: float
    y2: float


@dataclass
class BoardData:
    pads: list[Pad]
    tracks: list[Track]
    sensor_centers: list[tuple[int, float, float]]  # (c, lx, dy)


def cell_x(c: int) -> float:
    """列 c (0..6) のマス中心の基板ローカル X 座標。"""
    return c * dims.SQUARE - dims.PCB_X0


def build_board() -> BoardData:
    """パッドと配線の全ジオメトリを構築する。"""
    pads: list[Pad] = []
    tracks: list[Track] = []
    sensor_centers: list[tuple[int, float, float]] = []

    def add_poly(net: str, width: float, pts: list[tuple[float, float]]) -> None:
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            if math.hypot(x2 - x1, y2 - y1) > 1e-6:
                tracks.append(Track(net, width, round(x1, 4), round(y1, 4), round(x2, 4), round(y2, 4)))

    # 1. 左端 12 パッド (J1)
    for pin, net in J1_PINS:
        pads.append(Pad("J1", str(pin), net, J1_X, J1_Y[pin], J1_PAD_W, J1_PAD_H))

    # 2. LED 左端・右端接続パッドと右端渡りパッド (J_LED_L, J_LED_R, J2)
    for idx, (net_l, net_r, y, h) in enumerate(
        zip(["LED_A", "LED_D", "LED_B"], J2_NETS, LED_PAD_YS, LED_CONN_HS), start=1
    ):
        pads.append(Pad("J_LED_L", str(idx), net_l, LED_CONN_L_X, y, LED_CONN_W, h))
        pads.append(Pad("J_LED_R", str(idx), net_r, LED_CONN_R_X, y, LED_CONN_W, h))
        pads.append(Pad("J2", str(idx), net_r, J2_X, y, J2_PAD_W, J2_PAD_HS[idx - 1]))
        w = W_LED_DATA if idx == 2 else W_LED_PWR
        add_poly(net_r, w, [(LED_CONN_R_X, y), (J2_X, y)])

    # 3. センサー 7 個 (U1..U7)
    for c in range(dims.N):
        cx = cell_x(c)
        sensor_centers.append((c, cx, 0.0))
        px = cx + SENSOR_PAD_DX
        ref = f"U{c + 1}"
        pads.append(Pad(ref, "1", "3V3", px, -SENSOR_PITCH, SENSOR_PAD_W, SENSOR_PAD_H))
        pads.append(Pad(ref, "2", "GND_S", px, 0.0, SENSOR_PAD_W, SENSOR_PAD_H))
        pads.append(Pad(ref, "3", f"OUT{c}", px, +SENSOR_PITCH, SENSOR_PAD_W, SENSOR_PAD_H))

    # 4. ファンアウト折り曲げ位置（J1 右端からの相対オフセットで算出）
    # 上へ曲がる線群は上の線ほど先に曲げ、下へ曲がる線群は下の線ほど先に曲げる。
    j1_right = J1_X + J1_PAD_W / 2.0
    fan_base = j1_right + 1.0                 # 9.5: パッド端から 1.0mm で曲げ開始
    fan_step = MIN_CLEARANCE + 0.9            # 1.5: 隣り合う斜め線間の X シフト

    # LED 左側配線（J1-10..12 -> J_LED_L 1..3）
    x_bend_gnd = fan_base + 0.7               # 10.2
    x_bend_3v3 = x_bend_gnd + 1.2             # 11.4
    x_bend_led_a = x_bend_3v3 + 1.6           # 13.0
    led_routes = [
        ("LED_A", W_LED_PWR, J1_Y[10], LED_PAD_YS[0], x_bend_led_a),
        ("LED_D", W_LED_DATA, J1_Y[11], LED_PAD_YS[1], x_bend_led_a + fan_step),
        ("LED_B", W_LED_PWR, J1_Y[12], LED_PAD_YS[2], x_bend_led_a + 2.0 * fan_step),
    ]
    for net, w, y_src, y_dst, x_bend in led_routes:
        dy_diff = abs(y_dst - y_src)
        add_poly(net, w, [
            (J1_X, y_src),
            (x_bend, y_src),
            (x_bend + dy_diff, y_dst),
            (LED_CONN_L_X, y_dst),
        ])

    # 5. センサー電源・GND バス（J1-9, J1-8 -> U1..U7）
    last_px = cell_x(dims.N - 1) + SENSOR_PAD_DX
    dy_gnd = 0.0 - J1_Y[8]
    add_poly("GND_S", W_PWR, [
        (J1_X, J1_Y[8]),
        (x_bend_gnd, J1_Y[8]),
        (x_bend_gnd + dy_gnd, 0.0),
        (last_px, 0.0),
    ])
    dy_3v3 = (-SENSOR_PITCH) - J1_Y[9]
    add_poly("3V3", W_PWR, [
        (J1_X, J1_Y[9]),
        (x_bend_3v3, J1_Y[9]),
        (x_bend_3v3 + dy_3v3, -SENSOR_PITCH),
        (last_px, -SENSOR_PITCH),
    ])

    # 6. センサー出力 7 本（U1..U7 の Pad 3 -> 専用レーン -> J1-7..J1-1）
    # OUT0..OUT4 は上方向、OUT5..OUT6 は下方向（OUT6 を 1.0mm 後で曲げる）
    out_bend_x = {c: (fan_base if c <= 5 else fan_base + 1.0) for c in range(dims.N)}
    for c in range(dims.N):
        net = f"OUT{c}"
        pin = 7 - c
        y_src = J1_Y[pin]
        y_lane = OUT_LANES[c]
        px = cell_x(c) + SENSOR_PAD_DX
        xb = out_bend_x[c]
        dy_fan = abs(y_lane - y_src)
        pts = [(J1_X, y_src), (xb, y_src)]
        if dy_fan > 1e-4:
            pts.append((xb + dy_fan, y_lane))
        if c == 0:
            pts.append((px, y_lane))
        else:
            # レーンからセンサー Pad 3 (px, +2.54) へ、角を 45° (1.0mm) 面取りして降りる
            chamfer = 1.0
            pts.append((px - chamfer, y_lane))
            pts.append((px, y_lane - chamfer))
            pts.append((px, +SENSOR_PITCH))
        add_poly(net, W_SIG, pts)

    return BoardData(pads=pads, tracks=tracks, sensor_centers=sensor_centers)


def build_power_board() -> BoardData:
    """電源分岐基板（12V / 5V / 3.3V / GND スター接地、22.0 x 180.0 mm）のジオメトリを構築する。"""
    pads: list[Pad] = []
    tracks: list[Track] = []

    for i, x in enumerate(PWR_12V_XS, start=1):
        pads.append(Pad("J_12V", str(i), "12V", x, +PWR_BUS_Y, PWR_12V_PAD_W, PWR_BUS_W))
    tracks.append(Track("12V", PWR_BUS_W, PWR_12V_XS[0], +PWR_BUS_Y, PWR_12V_XS[-1], +PWR_BUS_Y))

    for i, x in enumerate(PWR_5V_XS, start=1):
        pads.append(Pad("J_5V", str(i), "5V", x, +PWR_BUS_Y, PWR_5V_PAD_W, PWR_BUS_W))
    tracks.append(Track("5V", PWR_BUS_W, PWR_5V_XS[0], +PWR_BUS_Y, PWR_5V_XS[-1], +PWR_BUS_Y))

    for i, x in enumerate(PWR_3V3_XS, start=1):
        pads.append(Pad("J_3V3", str(i), "3V3", x, +PWR_BUS_Y, PWR_3V3_PAD_W, PWR_BUS_W))
    tracks.append(Track("3V3", PWR_BUS_W, PWR_3V3_XS[0], +PWR_BUS_Y, PWR_3V3_XS[-1], +PWR_BUS_Y))

    gnd_specs = (
        [(x, PWR_12V_PAD_W) for x in PWR_12V_XS]
        + [(x, PWR_5V_PAD_W) for x in PWR_5V_XS]
        + [(x, PWR_3V3_PAD_W) for x in PWR_3V3_XS]
    )
    for i, (x, w) in enumerate(gnd_specs, start=1):
        pads.append(Pad("J_GND", str(i), "GND", x, -PWR_BUS_Y, w, PWR_BUS_W))
    tracks.append(Track("GND", PWR_BUS_W, gnd_specs[0][0], -PWR_BUS_Y, gnd_specs[-1][0], -PWR_BUS_Y))

    return BoardData(pads=pads, tracks=tracks, sensor_centers=[])


# ---------------------------------------------------------------------------
# 1. KiCad プロジェクト (.kicad_pro)
# ---------------------------------------------------------------------------
def write_kicad_pro(path: str) -> None:
    """LPKF 0.6mm ルールを設定済みの KiCad 8/9 プロジェクトファイルを書き出す。"""
    pro = {
        "board": {
            "design_settings": {
                "defaults": {
                    "board_outline_line_width": 0.15,
                    "copper_line_width": W_SIG,
                    "copper_text_size_h": 1.5,
                    "copper_text_size_v": 1.5,
                    "copper_text_thickness": 0.3,
                    "silk_line_width": 0.15,
                    "silk_text_size_h": 1.2,
                    "silk_text_size_v": 1.2,
                    "silk_text_thickness": 0.15,
                },
                "rules": {
                    "min_clearance": MIN_CLEARANCE,
                    "min_copper_edge_clearance": MIN_EDGE_CLEARANCE,
                    "min_hole_clearance": 0.6,
                    "min_hole_to_hole": 0.6,
                    "min_microvia_diameter": 0.6,
                    "min_microvia_drill": 0.6,
                    "min_resolved_spokes": 1,
                    "min_silk_clearance": 0.0,
                    "min_text_height": 0.8,
                    "min_text_thickness": 0.1,
                    "min_through_hole_diameter": 0.6,
                    "min_track_width": W_SIG,
                    "min_via_annular_width": 0.4,
                    "min_via_diameter": 1.4,
                    "solder_mask_clearance": 0.0,
                    "solder_mask_min_width": 0.0,
                },
            },
            "layer_presets": [],
        },
        "boards": [],
        "cvpcb": {"equivalence_files": []},
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "meta": {"filename": "sensor_row.kicad_pro", "version": 1},
        "net_settings": {
            "classes": [
                {
                    "bus_width": 12,
                    "clearance": MIN_CLEARANCE,
                    "diff_pair_gap": 0.6,
                    "diff_pair_via_gap": 0.6,
                    "diff_pair_width": 0.6,
                    "line_style": 0,
                    "microvia_diameter": 0.6,
                    "microvia_drill": 0.6,
                    "name": "Default",
                    "pcb_color": "rgba(0, 0, 0, 0.000)",
                    "schematic_color": "rgba(0, 0, 0, 0.000)",
                    "track_width": W_SIG,
                    "via_diameter": 1.4,
                    "via_drill": 0.6,
                    "wire_width": 6,
                },
                {
                    "clearance": MIN_CLEARANCE,
                    "name": "Power_Hall",
                    "track_width": W_PWR,
                    "via_diameter": 1.6,
                    "via_drill": 0.8,
                },
                {
                    "clearance": MIN_CLEARANCE,
                    "name": "Power_LED",
                    "track_width": W_LED_PWR,
                    "via_diameter": 1.8,
                    "via_drill": 0.8,
                },
            ],
            "meta": {"version": 3},
            "net_colors": None,
            "netclass_assignments": {
                "3V3": ["Power_Hall"],
                "GND_S": ["Power_Hall"],
                "LED_A": ["Power_LED"],
                "LED_B": ["Power_LED"],
                "LED_RA": ["Power_LED"],
                "LED_RB": ["Power_LED"],
            },
            "netclass_patterns": [],
        },
        "pcbnew": {"last_paths": {}, "page_layout_descr_file": ""},
        "schematic": {
            "legacy_lib_dir": "",
            "legacy_lib_list": [],
            "meta": {"version": 1},
        },
        "sheets": [[det_uuid("sch_root"), ""]],
        "text_variables": {},
    }
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(pro, f, indent=2, ensure_ascii=False)
        f.write("\n")


# ---------------------------------------------------------------------------
# 2. KiCad 回路図 (.kicad_sch, version 20231120 = KiCad 8/9 互換)
# ---------------------------------------------------------------------------
def write_kicad_sch(path: str) -> None:
    """7 個の DRV5053OAQLPG・左端 12 パッド・LED 接続パッドの回路図を生成する。"""
    lines: list[str] = [
        f'(kicad_sch (version 20231120) (generator "hasami_make_pcb") (uuid "{det_uuid("sch_root")}")',
        '  (paper "A4")',
        '  (title_block',
        '    (title "Hasami Shogi Sensor Row (7x DRV5053OAQLPG + WS2812B)")',
        '    (date "2026-12-06")',
        '    (rev "1.0")',
        '    (comment 1 "Single-sided F.Cu (copper UP), Sunhayato No.18 1.6mm, 33.0 x 280.0 mm")',
        '    (comment 2 "7 identical boards for rows r=0..6; LPKF min clearance 0.6mm")',
        '  )',
        '  (lib_symbols',
        # --- DRV5053OAQLPG シンボル ---
        '    (symbol "Hasami:DRV5053OAQLPG" (in_bom yes) (on_board yes)',
        '      (property "Reference" "U" (at 0 5.08 0) (effects (font (size 1.27 1.27))))',
        '      (property "Value" "DRV5053OAQLPG" (at 0 -5.08 0) (effects (font (size 1.27 1.27))))',
        '      (property "Footprint" "Hasami:DRV5053_LPG_SMD_2.54" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        '      (property "Datasheet" "https://www.ti.com/lit/ds/symlink/drv5053.pdf" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        '      (symbol "DRV5053OAQLPG_0_1"',
        '        (rectangle (start -5.08 3.81) (end 5.08 -3.81) (stroke (width 0.254) (type default)) (fill (type background)))',
        '      )',
        '      (symbol "DRV5053OAQLPG_1_1"',
        '        (pin power_in line (at -7.62 2.54 0) (length 2.54) (name "VCC" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))',
        '        (pin power_in line (at -7.62 -2.54 0) (length 2.54) (name "GND" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))',
        '        (pin output line (at 7.62 0 180) (length 2.54) (name "OUT" (effects (font (size 1.0 1.0)))) (number "3" (effects (font (size 1.0 1.0)))))',
        '      )',
        '    )',
        # --- 12 パッド端子 (J1) シンボル ---
        '    (symbol "Hasami:Conn_Edge_12" (in_bom no) (on_board yes)',
        '      (property "Reference" "J" (at 0 17.78 0) (effects (font (size 1.27 1.27))))',
        '      (property "Value" "Edge_Pads_12" (at 0 -17.78 0) (effects (font (size 1.27 1.27))))',
        '      (property "Footprint" "Hasami:Edge_Pads_12_P2.54" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        '      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        '      (symbol "Conn_Edge_12_0_1"',
        '        (rectangle (start -3.81 16.51) (end 3.81 -16.51) (stroke (width 0.254) (type default)) (fill (type background)))',
        '      )',
        '      (symbol "Conn_Edge_12_1_1"',
    ]
    for pin, net in J1_PINS:
        py = round((6.5 - pin) * 2.54, 4)
        ptype = "power_out" if net in ("3V3", "GND_S") else "passive"
        lines.append(
            f'        (pin {ptype} line (at 6.35 {py} 180) (length 2.54) '
            f'(name "{net}" (effects (font (size 1.0 1.0)))) (number "{pin}" (effects (font (size 1.0 1.0)))))'
        )
    lines.extend([
        '      )',
        '    )',
        # --- 3 パッド LED 端子 (J_LED_L, J_LED_R, J2) シンボル ---
        '    (symbol "Hasami:Conn_LED_3" (in_bom no) (on_board yes)',
        '      (property "Reference" "J" (at 0 5.08 0) (effects (font (size 1.27 1.27))))',
        '      (property "Value" "LED_Pads_3" (at 0 -5.08 0) (effects (font (size 1.27 1.27))))',
        '      (property "Footprint" "Hasami:LED_Strip_Pads_3" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        '      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        '      (symbol "Conn_LED_3_0_1"',
        '        (rectangle (start -3.81 3.81) (end 3.81 -3.81) (stroke (width 0.254) (type default)) (fill (type background)))',
        '      )',
        '      (symbol "Conn_LED_3_1_1"',
        '        (pin passive line (at -6.35 2.54 0) (length 2.54) (name "A" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))',
        '        (pin passive line (at -6.35 0 0) (length 2.54) (name "D" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))',
        '        (pin passive line (at -6.35 -2.54 0) (length 2.54) (name "B" (effects (font (size 1.0 1.0)))) (number "3" (effects (font (size 1.0 1.0)))))',
        '      )',
        '    )',
        '  )',
    ])

    def add_label(name: str, x: float, y: float, angle: int = 0) -> None:
        lines.append(
            f'  (label "{name}" (at {x:.2f} {y:.2f} {angle}) '
            f'(effects (font (size 1.27 1.27)) (justify left bottom)) '
            f'(uuid "{det_uuid(f"lbl_{name}_{x:.2f}_{y:.2f}")}"))'
        )

    def add_wire(x1: float, y1: float, x2: float, y2: float) -> None:
        lines.append(
            f'  (wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f})) '
            f'(stroke (width 0) (type default)) '
            f'(uuid "{det_uuid(f"wire_{x1:.2f}_{y1:.2f}_{x2:.2f}_{y2:.2f}")}"))'
        )

    # 左端コネクタ J1 配置
    j1_sx, j1_sy = 45.72, 91.44
    lines.extend([
        f'  (symbol (lib_id "Hasami:Conn_Edge_12") (at {j1_sx:.2f} {j1_sy:.2f} 0) (unit 1) (in_bom no) (on_board yes) (dnp no)',
        f'    (uuid "{det_uuid("sch_J1")}")',
        f'    (property "Reference" "J1" (at {j1_sx:.2f} {j1_sy - 19.05:.2f} 0) (effects (font (size 1.27 1.27))))',
        f'    (property "Value" "Edge_Pads_12" (at {j1_sx:.2f} {j1_sy + 19.05:.2f} 0) (effects (font (size 1.27 1.27))))',
        f'    (property "Footprint" "Hasami:Edge_Pads_12_P2.54" (at {j1_sx:.2f} {j1_sy:.2f} 0) (effects (font (size 1.27 1.27)) hide))',
        f'    (property "Datasheet" "~" (at {j1_sx:.2f} {j1_sy:.2f} 0) (effects (font (size 1.27 1.27)) hide))',
    ])
    for pin, _ in J1_PINS:
        lines.append(f'    (pin "{pin}" (uuid "{det_uuid(f"sch_J1_p{pin}")}"))')
    lines.append('    (instances (project "sensor_row" (path "/" (reference "J1") (unit 1))))')
    lines.append('  )')
    for pin, net in J1_PINS:
        # 回路図座標は +Y が下なので、シンボルの +Y ピンは j1_sy - py に位置する
        py = j1_sy - (6.5 - pin) * 2.54
        add_wire(j1_sx + 6.35, py, j1_sx + 16.51, py)
        add_label(net, j1_sx + 16.51, py, 0)

    # センサー U1..U7 配置
    for c in range(dims.N):
        ref = f"U{c + 1}"
        col = c // 4
        row = c % 4
        ux = 114.30 + col * 63.50
        uy = 45.72 + row * 25.40
        lines.extend([
            f'  (symbol (lib_id "Hasami:DRV5053OAQLPG") (at {ux:.2f} {uy:.2f} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no)',
            f'    (uuid "{det_uuid(f"sch_{ref}")}")',
            f'    (property "Reference" "{ref}" (at {ux:.2f} {uy - 5.08:.2f} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Value" "DRV5053OAQLPG" (at {ux:.2f} {uy + 5.08:.2f} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Footprint" "Hasami:DRV5053_LPG_SMD_2.54" (at {ux:.2f} {uy:.2f} 0) (effects (font (size 1.27 1.27)) hide))',
            f'    (property "Datasheet" "https://www.ti.com/lit/ds/symlink/drv5053.pdf" (at {ux:.2f} {uy:.2f} 0) (effects (font (size 1.27 1.27)) hide))',
            f'    (pin "1" (uuid "{det_uuid(f"sch_{ref}_p1")}"))',
            f'    (pin "2" (uuid "{det_uuid(f"sch_{ref}_p2")}"))',
            f'    (pin "3" (uuid "{det_uuid(f"sch_{ref}_p3")}"))',
            f'    (instances (project "sensor_row" (path "/" (reference "{ref}") (unit 1))))',
            '  )',
        ])
        add_wire(ux - 7.62, uy - 2.54, ux - 15.24, uy - 2.54)
        add_label("3V3", ux - 15.24, uy - 2.54, 0)
        add_wire(ux - 7.62, uy + 2.54, ux - 15.24, uy + 2.54)
        add_label("GND_S", ux - 15.24, uy + 2.54, 0)
        add_wire(ux + 7.62, uy, ux + 15.24, uy)
        add_label(f"OUT{c}", ux + 15.24, uy, 0)

    # LED 左端・右端・渡り端子 (J_LED_L, J_LED_R, J2)
    led_blocks = [
        ("J_LED_L", "LED_Strip_Left", "Hasami:LED_Strip_Pads_3", 114.30, 152.40, ["LED_A", "LED_D", "LED_B"]),
        ("J_LED_R", "LED_Strip_Right", "Hasami:LED_Strip_Pads_3", 177.80, 152.40, J2_NETS),
        ("J2", "Right_Bridge_3", "Hasami:LED_Edge_Pads_3", 228.60, 152.40, J2_NETS),
    ]
    for ref, val, fp_name, sx, sy, nets in led_blocks:
        lines.extend([
            f'  (symbol (lib_id "Hasami:Conn_LED_3") (at {sx:.2f} {sy:.2f} 0) (unit 1) (in_bom no) (on_board yes) (dnp no)',
            f'    (uuid "{det_uuid(f"sch_{ref}")}")',
            f'    (property "Reference" "{ref}" (at {sx:.2f} {sy - 5.08:.2f} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Value" "{val}" (at {sx:.2f} {sy + 5.08:.2f} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Footprint" "{fp_name}" (at {sx:.2f} {sy:.2f} 0) (effects (font (size 1.27 1.27)) hide))',
            f'    (property "Datasheet" "~" (at {sx:.2f} {sy:.2f} 0) (effects (font (size 1.27 1.27)) hide))',
            f'    (pin "1" (uuid "{det_uuid(f"sch_{ref}_p1")}"))',
            f'    (pin "2" (uuid "{det_uuid(f"sch_{ref}_p2")}"))',
            f'    (pin "3" (uuid "{det_uuid(f"sch_{ref}_p3")}"))',
            f'    (instances (project "sensor_row" (path "/" (reference "{ref}") (unit 1))))',
            '  )',
        ])
        for i, net in enumerate(nets):
            py = sy + (i - 1) * 2.54
            add_wire(sx - 6.35, py, sx - 13.97, py)
            add_label(net, sx - 13.97, py, 0)

    lines.extend([
        '  (sheet_instances',
        '    (path "/" (page "1"))',
        '  )',
        ')',
    ])
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# 3. KiCad 基板 (.kicad_pcb, version 20240108 = KiCad 8/9 互換)
# ---------------------------------------------------------------------------
def write_kicad_pcb(path: str, board: BoardData) -> None:
    """片面 F.Cu（銅面＝上）・LPKF 加工向け KiCad 基板ファイルを書き出す。"""
    lines: list[str] = [
        '(kicad_pcb (version 20240108) (generator "hasami_make_pcb") (generator_version "1.0")',
        '  (general',
        f'    (thickness {PCB_T})',
        '    (legacy_teardrops no)',
        '  )',
        '  (paper "A4")',
        '  (title_block',
        '    (title "Hasami Shogi Sensor Row (33.0 x 280.0 mm)")',
        '    (date "2026-12-06")',
        '    (rev "1.0")',
        '    (comment 1 "Single-sided F.Cu (copper UP); 7 identical boards")',
        '    (comment 2 "LPKF S62/S103: min clearance 0.6mm, track 0.6/1.0/1.5mm")',
        '  )',
        '  (layers',
        '    (0 "F.Cu" signal)',
        '    (31 "B.Cu" signal)',
        '    (32 "B.Adhes" user "B.Adhesive")',
        '    (33 "F.Adhes" user "F.Adhesive")',
        '    (34 "B.Paste" user)',
        '    (35 "F.Paste" user)',
        '    (36 "B.SilkS" user "F.Silkscreen")',
        '    (37 "F.SilkS" user "F.Silkscreen")',
        '    (38 "B.Mask" user)',
        '    (39 "F.Mask" user)',
        '    (40 "Dwgs.User" user "User.Drawings")',
        '    (41 "Cmts.User" user "User.Comments")',
        '    (42 "Eco1.User" user "Eco1.User")',
        '    (43 "Eco2.User" user "Eco2.User")',
        '    (44 "Edge.Cuts" user)',
        '    (45 "Margin" user)',
        '    (46 "B.CrtYd" user "B.Courtyard")',
        '    (47 "F.CrtYd" user "F.Courtyard")',
        '    (48 "B.Fab" user)',
        '    (49 "F.Fab" user)',
        '  )',
        '  (setup',
        '    (pad_to_mask_clearance 0)',
        '    (allow_soldermask_bridges_in_footprints no)',
        '    (pcbplotparams',
        '      (layerselection 0x00010fc_ffffffff)',
        '      (plot_on_all_layers_selection 0x0000000_00000000)',
        '      (disableapertmacros no)',
        '      (usegerberextensions yes)',
        '      (usegerberattributes yes)',
        '      (usegerberadvancedattributes yes)',
        '      (creategerberjobfile no)',
        '      (svgprecision 4)',
        '      (excludeedgelayer yes)',
        '      (plotframeref no)',
        '      (viasonmask no)',
        '      (mode 1)',
        '      (useauxorigin no)',
        '      (hpglpennumber 1)',
        '      (hpglpenspeed 20)',
        '      (hpglpendiameter 15.000000)',
        '      (outputformat 1)',
        '      (mirror no)',
        '      (drillshape 1)',
        '      (scaleselection 1)',
        '      (outputdirectory "../gerber/")',
        '    )',
        '  )',
    ]

    for nid, name in enumerate(NET_NAMES):
        lines.append(f'  (net {nid} "{name}")')

    # 外形 (Edge.Cuts)
    x0, y0 = to_kicad(0.0, +PCB_H / 2.0)
    x1, y1 = to_kicad(PCB_LEN, -PCB_H / 2.0)
    edges = [
        (x0, y0, x1, y0, "top"),
        (x1, y0, x1, y1, "right"),
        (x1, y1, x0, y1, "bottom"),
        (x0, y1, x0, y0, "left"),
    ]
    for sx, sy, ex, ey, tag in edges:
        lines.append(
            f'  (gr_line (start {sx} {sy}) (end {ex} {ey}) (stroke (width 0.15) (type solid)) '
            f'(layer "Edge.Cuts") (uuid "{det_uuid(f"edge_{tag}")}"))'
        )

    # 参照線（Cmts.User: マスの境目・アクリル縁・LED テープ帯・受け棒）
    def add_ref_line(lx1: float, dy1: float, lx2: float, dy2: float, tag: str, layer: str = "Cmts.User") -> None:
        kx1, ky1 = to_kicad(lx1, dy1)
        kx2, ky2 = to_kicad(lx2, dy2)
        lines.append(
            f'  (gr_line (start {kx1} {ky1}) (end {kx2} {ky2}) (stroke (width 0.12) (type dash)) '
            f'(layer "{layer}") (uuid "{det_uuid(f"ref_{tag}")}"))'
        )

    for c in range(dims.N + 1):
        bx = (c - 0.5) * dims.SQUARE - dims.PCB_X0
        add_ref_line(bx, -PCB_H / 2.0, bx, +PCB_H / 2.0, f"col_{c}")
    for tag, ax in [("acr_l", dims.ACRYLIC_X0 - dims.PCB_X0), ("acr_r", dims.ACRYLIC_X1 - dims.PCB_X0)]:
        add_ref_line(ax, -PCB_H / 2.0, ax, +PCB_H / 2.0, tag, "Dwgs.User")

    # LED テープ帯の Keepout（銅禁止領域: ルールゾーン）
    kx_t0, ky_t0 = to_kicad(TAPE_X0, TAPE_Y1)
    kx_t1, ky_t1 = to_kicad(TAPE_X1, TAPE_Y0)
    lines.extend([
        '  (zone (net 0) (net_name "") (layer "F.Cu")',
        f'    (uuid "{det_uuid("keepout_led_tape")}")',
        '    (name "LED_TAPE_KEEPOUT")',
        '    (hatch edge 0.5)',
        '    (connect_pads (clearance 0))',
        '    (min_thickness 0.25)',
        '    (keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed) (copperpour not_allowed) (footprints allowed))',
        '    (fill (thermal_gap 0.5) (thermal_bridge_width 0.5))',
        '    (polygon (pts',
        f'      (xy {kx_t0} {ky_t0}) (xy {kx_t1} {ky_t0}) (xy {kx_t1} {ky_t1}) (xy {kx_t0} {ky_t1})',
        '    ))',
        '  )',
    ])
    # LED テープ帯の注記枠（Cmts.User）
    add_ref_line(TAPE_X0, TAPE_Y1, TAPE_X1, TAPE_Y1, "tape_top")
    add_ref_line(TAPE_X0, TAPE_Y0, TAPE_X1, TAPE_Y0, "tape_bot")

    # センサー足元の LPKF Rubout（全面銅削り）推奨枠（Eco1.User）
    for c, cx, _ in board.sensor_centers:
        rx0, ry0 = cx + 1.2, -3.5
        rx1, ry1 = cx + SENSOR_PAD_X1 + 0.5, +3.5
        add_ref_line(rx0, ry1, rx1, ry1, f"rub_{c}_t", "Eco1.User")
        add_ref_line(rx1, ry1, rx1, ry0, f"rub_{c}_r", "Eco1.User")
        add_ref_line(rx1, ry0, rx0, ry0, f"rub_{c}_b", "Eco1.User")
        add_ref_line(rx0, ry0, rx0, ry1, f"rub_{c}_l", "Eco1.User")

    # フットプリント出力ヘルパー
    def emit_footprint(
        lib: str,
        ref: str,
        val: str,
        org_lx: float,
        org_dy: float,
        fp_pads: list[Pad],
        ref_y: float = -3.6,
        val_y: float = 4.2,
        body_rect: tuple[float, float, float, float] | None = None,
    ) -> None:
        ox, oy = to_kicad(org_lx, org_dy)
        lines.extend([
            f'  (footprint "{lib}" (layer "F.Cu") (at {ox} {oy})',
            f'    (uuid "{det_uuid(f"fp_{ref}")}")',
            f'    (property "Reference" "{ref}" (at 0 {ref_y:.2f} 0) (layer "F.SilkS") (uuid "{det_uuid(f"fp_{ref}_ref")}") (effects (font (size 0.9 0.9) (thickness 0.15))))',
            f'    (property "Value" "{val}" (at 0 {val_y:.2f} 0) (layer "F.Fab") (uuid "{det_uuid(f"fp_{ref}_val")}") (effects (font (size 0.9 0.9) (thickness 0.15))))',
            '    (attr smd)',
        ])
        if body_rect is not None:
            # body_rect = (dx0, dy0, dx1, dy1) in board-local relative to footprint origin
            rx0, ry0, rx1, ry1 = body_rect
            lines.append(
                f'    (fp_rect (start {rx0:.3f} {-ry1:.3f}) (end {rx1:.3f} {-ry0:.3f}) '
                f'(stroke (width 0.15) (type solid)) (fill none) (layer "F.Fab") '
                f'(uuid "{det_uuid(f"fp_{ref}_body")}"))'
            )
            # ピン1 (VCC) 目印の点（下側 -y = KiCad +y）
            lines.append(
                f'    (fp_circle (center {rx1 + 0.6:.3f} {SENSOR_PITCH:.3f}) (end {rx1 + 0.9:.3f} {SENSOR_PITCH:.3f}) '
                f'(stroke (width 0.15) (type solid)) (fill solid) (layer "F.Fab") '
                f'(uuid "{det_uuid(f"fp_{ref}_pin1")}"))'
            )
        for p in fp_pads:
            # フットプリント原点からの相対座標（KiCad: +Y 下）
            px = round(p.lx - org_lx, 4)
            py = round(-(p.dy - org_dy), 4)
            nid = NET_ID[p.net]
            lines.append(
                f'    (pad "{p.num}" smd rect (at {px} {py}) (size {p.w:.3f} {p.h:.3f}) '
                f'(layers "F.Cu" "F.Mask") (net {nid} "{p.net}") '
                f'(uuid "{det_uuid(f"pad_{ref}_{p.num}")}"))'
            )
        lines.append('  )')

    # フットプリント群をまとめて出力
    by_ref: dict[str, list[Pad]] = {}
    for p in board.pads:
        by_ref.setdefault(p.ref, []).append(p)

    emit_footprint("Hasami:Edge_Pads_12_P2.54", "J1", "Edge_Pads_12", J1_X, 0.0, by_ref["J1"], ref_y=-15.6, val_y=15.6)
    emit_footprint("Hasami:LED_Strip_Pads_3", "J_LED_L", "LED_Strip_Left", LED_CONN_L_X, dims.TAPE_DY, by_ref["J_LED_L"], ref_y=-5.3, val_y=5.3)
    emit_footprint("Hasami:LED_Strip_Pads_3", "J_LED_R", "LED_Strip_Right", LED_CONN_R_X, dims.TAPE_DY, by_ref["J_LED_R"], ref_y=-5.3, val_y=5.3)
    emit_footprint("Hasami:LED_Edge_Pads_3", "J2", "Right_Bridge_3", J2_X, dims.TAPE_DY, by_ref["J2"], ref_y=-5.3, val_y=5.3)
    for c, cx, cy in board.sensor_centers:
        ref = f"U{c + 1}"
        emit_footprint(
            "Hasami:DRV5053_LPG_SMD_2.54",
            ref,
            "DRV5053OAQLPG",
            cx,
            cy,
            by_ref[ref],
            ref_y=-3.6,
            val_y=4.2,
            body_rect=(-SENSOR_BODY_X / 2.0, -SENSOR_BODY_Y / 2.0, SENSOR_BODY_X / 2.0, SENSOR_BODY_Y / 2.0),
        )

    # 配線セグメント (F.Cu)
    for idx, t in enumerate(board.tracks):
        sx, sy = to_kicad(t.x1, t.y1)
        ex, ey = to_kicad(t.x2, t.y2)
        lines.append(
            f'  (segment (start {sx} {sy}) (end {ex} {ey}) (width {t.width:.3f}) '
            f'(layer "F.Cu") (net {NET_ID[t.net]}) (uuid "{det_uuid(f"seg_{idx}")}"))'
        )

    lines.append(')')
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def write_kicad_fp_lib(proj_dir: str, board: BoardData) -> None:
    """プロジェクトローカルのフットプリントライブラリ Hasami.pretty と fp-lib-table を書き出す。"""
    lib_dir = os.path.join(proj_dir, "Hasami.pretty")
    os.makedirs(lib_dir, exist_ok=True)

    by_ref: dict[str, list[Pad]] = {}
    for p in board.pads:
        by_ref.setdefault(p.ref, []).append(p)

    # (フットプリント名, 参考参照子, 原点 lx, 原点 dy, ref_y, val_y, body_rect)
    specs = [
        ("Edge_Pads_12_P2.54", "J1", J1_X, 0.0, -15.6, 15.6, None),
        ("LED_Strip_Pads_3", "J_LED_L", LED_CONN_L_X, dims.TAPE_DY, -5.3, 5.3, None),
        ("LED_Edge_Pads_3", "J2", J2_X, dims.TAPE_DY, -5.3, 5.3, None),
        (
            "DRV5053_LPG_SMD_2.54",
            "U1",
            cell_x(0),
            0.0,
            -3.6,
            4.2,
            (-SENSOR_BODY_X / 2.0, -SENSOR_BODY_Y / 2.0, SENSOR_BODY_X / 2.0, SENSOR_BODY_Y / 2.0),
        ),
    ]
    for name, ref, org_lx, org_dy, ref_y, val_y, body_rect in specs:
        mod_lines = [
            f'(footprint "{name}" (version 20240108) (generator "hasami_make_pcb") (generator_version "1.0")',
            '  (layer "F.Cu")',
            f'  (property "Reference" "REF**" (at 0 {ref_y:.2f} 0) (layer "F.SilkS") (uuid "{det_uuid(f"mod_{name}_ref")}") (effects (font (size 0.9 0.9) (thickness 0.15))))',
            f'  (property "Value" "{name}" (at 0 {val_y:.2f} 0) (layer "F.Fab") (uuid "{det_uuid(f"mod_{name}_val")}") (effects (font (size 0.9 0.9) (thickness 0.15))))',
            '  (attr smd)',
        ]
        if body_rect is not None:
            rx0, ry0, rx1, ry1 = body_rect
            mod_lines.append(
                f'  (fp_rect (start {rx0:.3f} {-ry1:.3f}) (end {rx1:.3f} {-ry0:.3f}) '
                f'(stroke (width 0.15) (type solid)) (fill none) (layer "F.Fab") '
                f'(uuid "{det_uuid(f"mod_{name}_body")}"))'
            )
            mod_lines.append(
                f'  (fp_circle (center {rx1 + 0.6:.3f} {SENSOR_PITCH:.3f}) (end {rx1 + 0.9:.3f} {SENSOR_PITCH:.3f}) '
                f'(stroke (width 0.15) (type solid)) (fill solid) (layer "F.Fab") '
                f'(uuid "{det_uuid(f"mod_{name}_pin1")}"))'
            )
        for p in by_ref[ref]:
            px = round(p.lx - org_lx, 4)
            py = round(-(p.dy - org_dy), 4)
            mod_lines.append(
                f'  (pad "{p.num}" smd rect (at {px} {py}) (size {p.w:.3f} {p.h:.3f}) '
                f'(layers "F.Cu" "F.Mask") (uuid "{det_uuid(f"mod_{name}_p{p.num}")}"))'
            )
        mod_lines.append(')')
        with open(os.path.join(lib_dir, f"{name}.kicad_mod"), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(mod_lines) + "\n")

    fp_table = (
        '(fp_lib_table\n'
        '  (version 7)\n'
        '  (lib (name "Hasami")(type "KiCad")(uri "${KIPRJMOD}/Hasami.pretty")(options "")(descr "Hasami Shogi board local footprints"))\n'
        ')\n'
    )
    with open(os.path.join(proj_dir, "fp-lib-table"), "w", encoding="utf-8", newline="\n") as f:
        f.write(fp_table)


def write_kicad_sym_lib(proj_dir: str) -> None:
    """プロジェクトローカルのシンボルライブラリ Hasami.kicad_sym と sym-lib-table を書き出す。"""
    sym_lines = [
        '(kicad_symbol_lib (version 20231120) (generator "hasami_make_pcb") (generator_version "1.0")',
        '  (symbol "DRV5053OAQLPG" (in_bom yes) (on_board yes)',
        '    (property "Reference" "U" (at 0 5.08 0) (effects (font (size 1.27 1.27))))',
        '    (property "Value" "DRV5053OAQLPG" (at 0 -5.08 0) (effects (font (size 1.27 1.27))))',
        '    (property "Footprint" "Hasami:DRV5053_LPG_SMD_2.54" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        '    (property "Datasheet" "https://www.ti.com/lit/ds/symlink/drv5053.pdf" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        '    (symbol "DRV5053OAQLPG_0_1"',
        '      (rectangle (start -5.08 3.81) (end 5.08 -3.81) (stroke (width 0.254) (type default)) (fill (type background)))',
        '    )',
        '    (symbol "DRV5053OAQLPG_1_1"',
        '      (pin power_in line (at -7.62 2.54 0) (length 2.54) (name "VCC" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))',
        '      (pin power_in line (at -7.62 -2.54 0) (length 2.54) (name "GND" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))',
        '      (pin output line (at 7.62 0 180) (length 2.54) (name "OUT" (effects (font (size 1.0 1.0)))) (number "3" (effects (font (size 1.0 1.0)))))',
        '    )',
        '  )',
        '  (symbol "Conn_Edge_12" (in_bom no) (on_board yes)',
        '    (property "Reference" "J" (at 0 17.78 0) (effects (font (size 1.27 1.27))))',
        '    (property "Value" "Edge_Pads_12" (at 0 -17.78 0) (effects (font (size 1.27 1.27))))',
        '    (property "Footprint" "Hasami:Edge_Pads_12_P2.54" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        '    (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        '    (symbol "Conn_Edge_12_0_1"',
        '      (rectangle (start -3.81 16.51) (end 3.81 -16.51) (stroke (width 0.254) (type default)) (fill (type background)))',
        '    )',
        '    (symbol "Conn_Edge_12_1_1"',
    ]
    for pin, net in J1_PINS:
        py = round((6.5 - pin) * 2.54, 4)
        ptype = "power_out" if net in ("3V3", "GND_S") else "passive"
        sym_lines.append(
            f'      (pin {ptype} line (at 6.35 {py} 180) (length 2.54) '
            f'(name "{net}" (effects (font (size 1.0 1.0)))) (number "{pin}" (effects (font (size 1.0 1.0)))))'
        )
    sym_lines.extend([
        '    )',
        '  )',
        '  (symbol "Conn_LED_3" (in_bom no) (on_board yes)',
        '    (property "Reference" "J" (at 0 5.08 0) (effects (font (size 1.27 1.27))))',
        '    (property "Value" "LED_Pads_3" (at 0 -5.08 0) (effects (font (size 1.27 1.27))))',
        '    (property "Footprint" "Hasami:LED_Strip_Pads_3" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        '    (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        '    (symbol "Conn_LED_3_0_1"',
        '      (rectangle (start -3.81 3.81) (end 3.81 -3.81) (stroke (width 0.254) (type default)) (fill (type background)))',
        '    )',
        '    (symbol "Conn_LED_3_1_1"',
        '      (pin passive line (at -6.35 2.54 0) (length 2.54) (name "A" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))',
        '      (pin passive line (at -6.35 0 0) (length 2.54) (name "D" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))',
        '      (pin passive line (at -6.35 -2.54 0) (length 2.54) (name "B" (effects (font (size 1.0 1.0)))) (number "3" (effects (font (size 1.0 1.0)))))',
        '    )',
        '  )',
        ')',
    ])
    with open(os.path.join(proj_dir, "Hasami.kicad_sym"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(sym_lines) + "\n")

    sym_table = (
        '(sym_lib_table\n'
        '  (version 7)\n'
        '  (lib (name "Hasami")(type "KiCad")(uri "${KIPRJMOD}/Hasami.kicad_sym")(options "")(descr "Hasami Shogi board local symbols"))\n'
        ')\n'
    )
    with open(os.path.join(proj_dir, "sym-lib-table"), "w", encoding="utf-8", newline="\n") as f:
        f.write(sym_table)


def write_power_kicad_project(proj_dir: str, pwr: BoardData) -> None:
    """電源分岐基板（22.0 x 180.0 mm）の KiCad プロジェクト一式を書き出す。"""
    os.makedirs(proj_dir, exist_ok=True)
    lib_dir = os.path.join(proj_dir, "HasamiPwr.pretty")
    os.makedirs(lib_dir, exist_ok=True)

    # 1. .kicad_pro
    pro = {
        "board": {
            "design_settings": {
                "rules": {
                    "min_clearance": MIN_CLEARANCE,
                    "min_copper_edge_clearance": MIN_EDGE_CLEARANCE,
                    "min_track_width": W_SIG,
                },
            },
            "layer_presets": [],
        },
        "boards": [],
        "cvpcb": {"equivalence_files": []},
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "meta": {"filename": "power_dist.kicad_pro", "version": 1},
        "net_settings": {
            "classes": [{"clearance": MIN_CLEARANCE, "name": "Default", "track_width": PWR_BUS_W}],
            "meta": {"version": 3},
            "net_colors": None,
            "netclass_assignments": {},
            "netclass_patterns": [],
        },
        "pcbnew": {"last_paths": {}, "page_layout_descr_file": ""},
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": [], "meta": {"version": 1}},
        "sheets": [[det_uuid("pwr_sch_root"), ""]],
        "text_variables": {},
    }
    with open(os.path.join(proj_dir, "power_dist.kicad_pro"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(pro, f, indent=2, ensure_ascii=False)
        f.write("\n")

    by_ref: dict[str, list[Pad]] = {}
    for p in pwr.pads:
        by_ref.setdefault(p.ref, []).append(p)

    # 2. フットプリントライブラリ + fp-lib-table
    fp_specs = [
        ("Power_Rail_12V", "J_12V", PWR_12V_XS[0], +PWR_BUS_Y, -4.0, 4.0),
        ("Power_Rail_5V", "J_5V", PWR_5V_XS[0], +PWR_BUS_Y, -4.0, 4.0),
        ("Power_Rail_3V3", "J_3V3", PWR_3V3_XS[0], +PWR_BUS_Y, -4.0, 4.0),
        ("Power_Rail_GND", "J_GND", PWR_12V_XS[0], -PWR_BUS_Y, 4.0, -4.0),
    ]
    for name, ref, ox, oy, ref_y, val_y in fp_specs:
        mlines = [
            f'(footprint "{name}" (version 20240108) (generator "hasami_make_pcb") (generator_version "1.0")',
            '  (layer "F.Cu")',
            f'  (property "Reference" "REF**" (at 0 {ref_y:.2f} 0) (layer "F.SilkS") (uuid "{det_uuid(f"pmod_{name}_ref")}") (effects (font (size 0.9 0.9) (thickness 0.15))))',
            f'  (property "Value" "{name}" (at 0 {val_y:.2f} 0) (layer "F.Fab") (uuid "{det_uuid(f"pmod_{name}_val")}") (effects (font (size 0.9 0.9) (thickness 0.15))))',
            '  (attr smd)',
        ]
        for p in by_ref[ref]:
            px = round(p.lx - ox, 4)
            py = round(-(p.dy - oy), 4)
            mlines.append(
                f'  (pad "{p.num}" smd rect (at {px} {py}) (size {p.w:.3f} {p.h:.3f}) '
                f'(layers "F.Cu" "F.Mask") (uuid "{det_uuid(f"pmod_{name}_p{p.num}")}"))'
            )
        mlines.append(')')
        with open(os.path.join(lib_dir, f"{name}.kicad_mod"), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(mlines) + "\n")
    with open(os.path.join(proj_dir, "fp-lib-table"), "w", encoding="utf-8", newline="\n") as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "HasamiPwr")(type "KiCad")(uri "${KIPRJMOD}/HasamiPwr.pretty")(options "")(descr "Power dist footprints"))\n)\n')

    # 3. シンボルライブラリ + sym-lib-table + .kicad_sch
    sym_defs: list[str] = []
    for name, ref, _, _, _, _ in fp_specs:
        n_pins = len(by_ref[ref])
        h_half = round((n_pins / 2.0) * 2.54 + 1.27, 4)
        sym_defs.extend([
            f'  (symbol "{name}" (in_bom no) (on_board yes)',
            f'    (property "Reference" "J" (at 0 {h_half + 1.27:.2f} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Value" "{name}" (at 0 {-(h_half + 1.27):.2f} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Footprint" "HasamiPwr:{name}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
            '    (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
            f'    (symbol "{name}_0_1"',
            f'      (rectangle (start -3.81 {h_half:.2f}) (end 3.81 {-h_half:.2f}) (stroke (width 0.254) (type default)) (fill (type background)))',
            '    )',
            f'    (symbol "{name}_1_1"',
        ])
        for i, p in enumerate(by_ref[ref], start=1):
            py = round(((n_pins + 1) / 2.0 - i) * 2.54, 4)
            sym_defs.append(
                f'      (pin passive line (at 6.35 {py} 180) (length 2.54) (name "{p.net}" (effects (font (size 0.9 0.9)))) (number "{i}" (effects (font (size 0.9 0.9)))))'
            )
        sym_defs.extend(['    )', '  )'])

    with open(os.path.join(proj_dir, "HasamiPwr.kicad_sym"), "w", encoding="utf-8", newline="\n") as f:
        f.write('(kicad_symbol_lib (version 20231120) (generator "hasami_make_pcb") (generator_version "1.0")\n')
        f.write("\n".join(sym_defs) + "\n)\n")
    with open(os.path.join(proj_dir, "sym-lib-table"), "w", encoding="utf-8", newline="\n") as f:
        f.write('(sym_lib_table\n  (version 7)\n  (lib (name "HasamiPwr")(type "KiCad")(uri "${KIPRJMOD}/HasamiPwr.kicad_sym")(options "")(descr "Power dist symbols"))\n)\n')

    # .kicad_sch（各レールのピンを 1 本のバス線で結ぶ）
    sch = [
        f'(kicad_sch (version 20231120) (generator "hasami_make_pcb") (uuid "{det_uuid("pwr_sch_root")}")',
        '  (paper "A4")',
        '  (lib_symbols',
    ]
    for line in sym_defs:
        if line.startswith('  (symbol "'):
            line = line.replace('  (symbol "', '  (symbol "HasamiPwr:', 1)
        sch.append("  " + line)
    sch.append('  )')
    for idx, (name, ref, _, _, _, _) in enumerate(fp_specs):
        sx = 45.72 + idx * 55.88
        sy = 101.60
        n_pins = len(by_ref[ref])
        net = by_ref[ref][0].net
        sch.extend([
            f'  (symbol (lib_id "HasamiPwr:{name}") (at {sx:.2f} {sy:.2f} 0) (unit 1) (in_bom no) (on_board yes) (dnp no)',
            f'    (uuid "{det_uuid(f"psch_{ref}")}")',
            f'    (property "Reference" "{ref}" (at {sx:.2f} {sy - 35.56:.2f} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Value" "{net}_RAIL" (at {sx:.2f} {sy + 35.56:.2f} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Footprint" "HasamiPwr:{name}" (at {sx:.2f} {sy:.2f} 0) (effects (font (size 1.27 1.27)) hide))',
            f'    (property "Datasheet" "~" (at {sx:.2f} {sy:.2f} 0) (effects (font (size 1.27 1.27)) hide))',
        ])
        for i in range(1, n_pins + 1):
            sch.append(f'    (pin "{i}" (uuid "{det_uuid(f"psch_{ref}_p{i}")}"))')
        sch.append(f'    (instances (project "power_dist" (path "/" (reference "{ref}") (unit 1))))')
        sch.append('  )')
        ys = [round(sy - ((n_pins + 1) / 2.0 - i) * 2.54, 4) for i in range(1, n_pins + 1)]
        bus_x = sx + 12.70
        for y in ys:
            sch.append(f'  (wire (pts (xy {sx + 6.35:.2f} {y:.2f}) (xy {bus_x:.2f} {y:.2f})) (stroke (width 0) (type default)) (uuid "{det_uuid(f"pw_{ref}_{y:.2f}")}"))')
        for y_a, y_b in zip(ys, ys[1:]):
            sch.append(f'  (wire (pts (xy {bus_x:.2f} {y_a:.2f}) (xy {bus_x:.2f} {y_b:.2f})) (stroke (width 0) (type default)) (uuid "{det_uuid(f"pbus_{ref}_{y_a:.2f}")}"))')
        for y in ys[1:-1]:
            sch.append(f'  (junction (at {bus_x:.2f} {y:.2f}) (diameter 0) (color 0 0 0 0) (uuid "{det_uuid(f"pj_{ref}_{y:.2f}")}"))')
        sch.append(f'  (label "{net}" (at {bus_x:.2f} {ys[0]:.2f} 0) (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid "{det_uuid(f"plbl_{ref}")}"))')
    sch.extend(['  (sheet_instances (path "/" (page "1")))', ')'])
    with open(os.path.join(proj_dir, "power_dist.kicad_sch"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(sch) + "\n")

    # 4. .kicad_pcb
    pk_ox, pk_oy = 58.5, 94.0

    def p_to_k(lx: float, dy: float) -> tuple[float, float]:
        return (round(pk_ox + lx, 4), round(pk_oy + (PWR_H / 2.0 - dy), 4))

    plines = [
        '(kicad_pcb (version 20240108) (generator "hasami_make_pcb") (generator_version "1.0")',
        f'  (general (thickness {PCB_T}) (legacy_teardrops no))',
        '  (paper "A4")',
        '  (layers (0 "F.Cu" signal) (31 "B.Cu" signal) (36 "B.SilkS" user "B.Silkscreen") (37 "F.SilkS" user "F.Silkscreen") (38 "B.Mask" user) (39 "F.Mask" user) (44 "Edge.Cuts" user) (49 "F.Fab" user))',
        '  (setup (pad_to_mask_clearance 0))',
    ]
    for nid, nname in enumerate(PWR_NET_NAMES):
        plines.append(f'  (net {nid} "{nname}")')
    x0, y0 = p_to_k(0.0, +PWR_H / 2.0)
    x1, y1 = p_to_k(PWR_LEN, -PWR_H / 2.0)
    for sx, sy, ex, ey, tag in [(x0, y0, x1, y0, "t"), (x1, y0, x1, y1, "r"), (x1, y1, x0, y1, "b"), (x0, y1, x0, y0, "l")]:
        plines.append(f'  (gr_line (start {sx} {sy}) (end {ex} {ey}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{det_uuid(f"pedge_{tag}")}"))')
    for name, ref, ox, oy, ref_y, val_y in fp_specs:
        kx, ky = p_to_k(ox, oy)
        net = by_ref[ref][0].net
        plines.extend([
            f'  (footprint "HasamiPwr:{name}" (layer "F.Cu") (at {kx} {ky})',
            f'    (uuid "{det_uuid(f"pfp_{ref}")}")',
            f'    (property "Reference" "{ref}" (at 0 {ref_y:.2f} 0) (layer "F.SilkS") (uuid "{det_uuid(f"pfp_{ref}_ref")}") (effects (font (size 0.9 0.9) (thickness 0.15))))',
            f'    (property "Value" "{net}_RAIL" (at 0 {val_y:.2f} 0) (layer "F.Fab") (uuid "{det_uuid(f"pfp_{ref}_val")}") (effects (font (size 0.9 0.9) (thickness 0.15))))',
            '    (attr smd)',
        ])
        for p in by_ref[ref]:
            px = round(p.lx - ox, 4)
            py = round(-(p.dy - oy), 4)
            plines.append(
                f'    (pad "{p.num}" smd rect (at {px} {py}) (size {p.w:.3f} {p.h:.3f}) '
                f'(layers "F.Cu" "F.Mask") (net {PWR_NET_ID[p.net]} "{p.net}") (uuid "{det_uuid(f"ppad_{ref}_{p.num}")}"))'
            )
        plines.append('  )')
    for idx, t in enumerate(pwr.tracks):
        sx, sy = p_to_k(t.x1, t.y1)
        ex, ey = p_to_k(t.x2, t.y2)
        plines.append(
            f'  (segment (start {sx} {sy}) (end {ex} {ey}) (width {t.width:.3f}) (layer "F.Cu") (net {PWR_NET_ID[t.net]}) (uuid "{det_uuid(f"pseg_{idx}")}"))'
        )
    plines.append(')')
    with open(os.path.join(proj_dir, "power_dist.kicad_pcb"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(plines) + "\n")


# ---------------------------------------------------------------------------
# 4. RS-274X ガーバー出力（単板 & 200x300 生基板パネル）
# ---------------------------------------------------------------------------
def _gcoord(v: float) -> int:
    """mm -> 4.6 フォーマットの整数（10^-6 mm 単位）。"""
    return int(round(v * 1_000_000))


def write_gerber_copper(
    path: str,
    instances: list[tuple[BoardData, float, float, float]],
    title: str,
) -> None:
    """F.Cu ガーバー（RS-274X）を書き出す。instances は (board, board_h, ox_mm, oy_mm) のリスト。"""
    circles: list[float] = sorted({round(t.width, 4) for b, _, _, _ in instances for t in b.tracks})
    rects: list[tuple[float, float]] = sorted(
        {(round(p.w, 4), round(p.h, 4)) for b, _, _, _ in instances for p in b.pads}
    )
    ap_circle: dict[float, int] = {}
    ap_rect: dict[tuple[float, float], int] = {}
    dcode = 10
    header = [
        f"G04 {title}*",
        "G04 Generated by hardware/pcb/make_pcb.py*",
        "%TF.GenerationSoftware,hasami-shogi,make_pcb,1.0*%",
        "%TF.FileFunction,Copper,L1,Top*%",
        "%TF.FilePolarity,Positive*%",
        "%FSLAX46Y46*%",
        "%MOMM*%",
        "%LPD*%",
    ]
    for w in circles:
        ap_circle[w] = dcode
        header.append(f"%ADD{dcode}C,{w:.6f}*%")
        dcode += 1
    for w, h in rects:
        ap_rect[(w, h)] = dcode
        header.append(f"%ADD{dcode}R,{w:.6f}X{h:.6f}*%")
        dcode += 1

    body: list[str] = ["G01*"]
    cur_d = -1
    for b, bh, ox, oy in instances:
        # パッド（フラッシュ D03）
        for p in b.pads:
            dc = ap_rect[(round(p.w, 4), round(p.h, 4))]
            if dc != cur_d:
                body.append(f"D{dc}*")
                cur_d = dc
            gx, gy = round(p.lx, 4), round(p.dy + bh / 2.0, 4)
            body.append(f"X{_gcoord(ox + gx)}Y{_gcoord(oy + gy)}D03*")
        # 配線（移動 D02 -> 描画 D01）
        for t in b.tracks:
            dc = ap_circle[round(t.width, 4)]
            if dc != cur_d:
                body.append(f"D{dc}*")
                cur_d = dc
            gx1, gy1 = round(t.x1, 4), round(t.y1 + bh / 2.0, 4)
            gx2, gy2 = round(t.x2, 4), round(t.y2 + bh / 2.0, 4)
            body.append(f"X{_gcoord(ox + gx1)}Y{_gcoord(oy + gy1)}D02*")
            body.append(f"X{_gcoord(ox + gx2)}Y{_gcoord(oy + gy2)}D01*")
    body.append("M02*")

    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(header + body) + "\n")


def write_gerber_outline(
    path: str,
    rects_mm: list[tuple[float, float, float, float]],
    title: str,
) -> None:
    """Edge.Cuts ガーバー（RS-274X）を書き出す。rects_mm は (x0, y0, w, h) のリスト。"""
    lines = [
        f"G04 {title}*",
        "G04 Generated by hardware/pcb/make_pcb.py*",
        "%TF.FileFunction,Profile,NP*%",
        "%TF.FilePolarity,Positive*%",
        "%FSLAX46Y46*%",
        "%MOMM*%",
        "%LPD*%",
        "%ADD10C,0.150000*%",
        "G01*",
        "D10*",
    ]
    for x0, y0, w, h in rects_mm:
        pts = [(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h), (x0, y0)]
        lines.append(f"X{_gcoord(pts[0][0])}Y{_gcoord(pts[0][1])}D02*")
        for px, py in pts[1:]:
            lines.append(f"X{_gcoord(px)}Y{_gcoord(py)}D01*")
    lines.append("M02*")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# 5. 視覚確認用 SVG（全体図・拡大図・200x300 生基板取り図）
# ---------------------------------------------------------------------------
def _svg_y(dy: float) -> float:
    return round(PCB_H / 2.0 - dy, 3)


def write_preview_svgs(out_dir: str, board: BoardData) -> None:
    os.makedirs(out_dir, exist_ok=True)
    net_color = {
        "3V3": "#e05a47",
        "GND_S": "#4a90e2",
        "LED_A": "#f59e0b",
        "LED_D": "#10b981",
        "LED_B": "#6366f1",
        "LED_RA": "#f59e0b",
        "LED_RD": "#10b981",
        "LED_RB": "#6366f1",
    }

    def color_of(net: str) -> str:
        return net_color.get(net, "#d97706")

    def render_board_svg(vb_x: float, vb_y: float, vb_w: float, vb_h: float, scale: float, label_pads: bool) -> str:
        w_px = round(vb_w * scale, 1)
        h_px = round(vb_h * scale, 1)
        out = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_px}" height="{h_px}" '
            f'viewBox="{vb_x} {vb_y} {vb_w} {vb_h}" style="background:#111827;font-family:sans-serif">',
            # 基板外形（FR-4 緑ベース）
            f'  <rect x="0" y="0" width="{PCB_LEN}" height="{PCB_H}" fill="#14532d" stroke="#86efac" stroke-width="0.25"/>',
            # 受け棒（裏側、点線参考）
            f'  <rect x="{dims.BAR_X[0] - dims.BAR / 2 - dims.PCB_X0:.2f}" y="0" width="{dims.BAR}" height="{PCB_H}" fill="#ffffff" fill-opacity="0.06" stroke="#9ca3af" stroke-width="0.15" stroke-dasharray="1,1"/>',
            f'  <rect x="{dims.BAR_X[1] - dims.BAR / 2 - dims.PCB_X0:.2f}" y="0" width="{dims.BAR}" height="{PCB_H}" fill="#ffffff" fill-opacity="0.06" stroke="#9ca3af" stroke-width="0.15" stroke-dasharray="1,1"/>',
            # アクリル縁
            f'  <line x1="{dims.ACRYLIC_X0 - dims.PCB_X0:.2f}" y1="-3" x2="{dims.ACRYLIC_X0 - dims.PCB_X0:.2f}" y2="{PCB_H + 3}" stroke="#38bdf8" stroke-width="0.2" stroke-dasharray="1.5,1"/>',
            f'  <line x1="{dims.ACRYLIC_X1 - dims.PCB_X0:.2f}" y1="-3" x2="{dims.ACRYLIC_X1 - dims.PCB_X0:.2f}" y2="{PCB_H + 3}" stroke="#38bdf8" stroke-width="0.2" stroke-dasharray="1.5,1"/>',
            # LED テープ帯（銅禁止領域）
            f'  <rect x="{TAPE_X0:.2f}" y="{_svg_y(TAPE_Y1):.2f}" width="{TAPE_X1 - TAPE_X0:.2f}" height="{TAPE_Y1 - TAPE_Y0:.2f}" fill="#fbbf24" fill-opacity="0.14" stroke="#fbbf24" stroke-width="0.2" stroke-dasharray="1.5,1"/>',
            f'  <text x="{PCB_LEN / 2:.1f}" y="{_svg_y(dims.TAPE_DY) + 1.0:.2f}" fill="#fde68a" font-size="2.6" text-anchor="middle">LED テープ帯（銅禁止 / Keepout） 14 LED × 16.7mm</text>',
        ]
        # マス境目（仕切り列壁）
        for c in range(dims.N + 1):
            bx = (c - 0.5) * dims.SQUARE - dims.PCB_X0
            out.append(
                f'  <line x1="{bx:.2f}" y1="0" x2="{bx:.2f}" y2="{PCB_H}" stroke="#94a3b8" stroke-width="0.2" stroke-dasharray="1,1"/>'
            )
        # 配線
        for t in board.tracks:
            out.append(
                f'  <line x1="{t.x1:.3f}" y1="{_svg_y(t.y1):.3f}" x2="{t.x2:.3f}" y2="{_svg_y(t.y2):.3f}" '
                f'stroke="{color_of(t.net)}" stroke-width="{t.width:.3f}" stroke-linecap="round"/>'
            )
        # パッド
        for p in board.pads:
            out.append(
                f'  <rect x="{p.lx - p.w / 2:.3f}" y="{_svg_y(p.dy) - p.h / 2:.3f}" '
                f'width="{p.w:.3f}" height="{p.h:.3f}" fill="{color_of(p.net)}" stroke="#fef08a" stroke-width="0.08"/>'
            )
            if label_pads and p.ref == "J1":
                out.append(
                    f'  <text x="-1.2" y="{_svg_y(p.dy) + 0.55:.2f}" '
                    f'fill="#e5e7eb" font-size="1.5" text-anchor="end">{p.num}:{p.net}</text>'
                )
        # センサー本体外形
        for c, cx, cy in board.sensor_centers:
            out.append(
                f'  <rect x="{cx - SENSOR_BODY_X / 2:.2f}" y="{_svg_y(cy) - SENSOR_BODY_Y / 2:.2f}" '
                f'width="{SENSOR_BODY_X:.2f}" height="{SENSOR_BODY_Y:.2f}" fill="#1f2937" fill-opacity="0.85" '
                f'stroke="#f8fafc" stroke-width="0.2"/>'
            )
            out.append(
                f'  <text x="{cx - 2.3:.2f}" y="{_svg_y(cy) - 0.5:.2f}" fill="#f8fafc" font-size="2.0" text-anchor="end">U{c + 1}</text>'
            )
            out.append(
                f'  <text x="{cx - 2.3:.2f}" y="{_svg_y(cy) + 1.4:.2f}" fill="#cbd5e1" font-size="1.5" text-anchor="end">(c={c})</text>'
            )
            if label_pads:
                lx_lbl = cx + SENSOR_PAD_X1 + 0.6
                out.append(f'  <text x="{lx_lbl:.2f}" y="{_svg_y(SENSOR_PITCH) + 0.4:.2f}" fill="#fde68a" font-size="1.3">3:OUT{c}</text>')
                out.append(f'  <text x="{lx_lbl:.2f}" y="{_svg_y(0.0) + 0.4:.2f}" fill="#93c5fd" font-size="1.3">2:GND</text>')
                out.append(f'  <text x="{lx_lbl:.2f}" y="{_svg_y(-SENSOR_PITCH) + 0.4:.2f}" fill="#fca5a5" font-size="1.3">1:3V3</text>')
        out.append("</svg>")
        return "\n".join(out) + "\n"

    # 全体図
    with open(os.path.join(out_dir, "sensor_row.svg"), "w", encoding="utf-8", newline="\n") as f:
        f.write(render_board_svg(-10, -5, PCB_LEN + 20, PCB_H + 10, scale=3.2, label_pads=True))

    # 左端〜c=1 拡大図
    with open(os.path.join(out_dir, "sensor_cell_detail.svg"), "w", encoding="utf-8", newline="\n") as f:
        f.write(render_board_svg(-12, -4, 102, PCB_H + 8, scale=8.0, label_pads=True))

    # 200x300 生基板 2 枚の取り図
    p1_y, p2_y = panel_layouts()
    svg_p = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="580" viewBox="-10 -15 320 440" style="background:#0f172a;font-family:sans-serif">',
        '  <text x="0" y="-4" fill="#e2e8f0" font-size="7">生基板 1枚目（サンハヤト No.18 紙フェノール片面 200×300×1.6mm）: センサー基板 5枚</text>',
        f'  <rect x="0" y="0" width="{STOCK_X}" height="{STOCK_Y}" fill="#1e293b" stroke="#94a3b8" stroke-width="0.8"/>',
    ]
    ox = (STOCK_X - PCB_LEN) / 2.0
    for i, y0 in enumerate(p1_y):
        svg_p.append(
            f'  <rect x="{ox}" y="{y0}" width="{PCB_LEN}" height="{PCB_H}" fill="#14532d" stroke="#86efac" stroke-width="0.6"/>'
        )
        svg_p.append(
            f'  <text x="{STOCK_X / 2}" y="{y0 + PCB_H / 2 + 2}" fill="#dcfce7" font-size="6.5" text-anchor="middle">センサー基板 #{i + 1} (33.0 × 280.0 mm)</text>'
        )

    y_off = 220.0
    svg_p.append(f'  <text x="0" y="{y_off - 4}" fill="#e2e8f0" font-size="7">生基板 2枚目（サンハヤト No.18 紙フェノール片面 200×300×1.6mm）: センサー 2枚 ＋ 置き場 2枚 ＋ 電源分岐基板 1枚</text>')
    svg_p.append(f'  <rect x="0" y="{y_off}" width="{STOCK_X}" height="{STOCK_Y}" fill="#1e293b" stroke="#94a3b8" stroke-width="0.8"/>')
    for kind, idx_label, y0, h, w in p2_y:
        fill = "#14532d" if kind == "sensor" else ("#7c2d12" if kind == "power" else "#334155")
        stroke = "#86efac" if kind == "sensor" else ("#fdba74" if kind == "power" else "#cbd5e1")
        svg_p.append(
            f'  <rect x="{ox}" y="{y_off + y0}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="0.6"/>'
        )
        svg_p.append(
            f'  <text x="{ox + w / 2}" y="{y_off + y0 + h / 2 + 2}" fill="#f8fafc" font-size="6.0" text-anchor="middle">{idx_label} ({h:.1f} × {w:.1f} mm)</text>'
        )
    svg_p.append("</svg>")
    with open(os.path.join(out_dir, "panels_200x300.svg"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(svg_p) + "\n")

    # 電源分岐基板の単独プレビュー SVG
    pwr = build_power_board()
    pwr_colors = {"12V": "#ef4444", "5V": "#f59e0b", "3V3": "#ec4899", "GND": "#3b82f6"}
    psvg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="760" height="145" viewBox="-5 -6 {PWR_LEN + 10} {PWR_H + 12}" style="background:#111827;font-family:sans-serif">',
        f'  <rect x="0" y="0" width="{PWR_LEN}" height="{PWR_H}" fill="#14532d" stroke="#86efac" stroke-width="0.3"/>',
    ]
    for t in pwr.tracks:
        y1 = round(PWR_H / 2.0 - t.y1, 3)
        y2 = round(PWR_H / 2.0 - t.y2, 3)
        psvg.append(
            f'  <line x1="{t.x1}" y1="{y1}" x2="{t.x2}" y2="{y2}" stroke="{pwr_colors[t.net]}" stroke-width="{t.width}" stroke-linecap="butt"/>'
        )
    for p in pwr.pads:
        py = round(PWR_H / 2.0 - p.dy, 3)
        psvg.append(
            f'  <rect x="{p.lx - p.w / 2:.2f}" y="{py - p.h / 2:.2f}" width="{p.w:.2f}" height="{p.h:.2f}" fill="{pwr_colors[p.net]}" stroke="#fef08a" stroke-width="0.12"/>'
        )
    psvg.extend([
        f'  <text x="28" y="{PWR_H / 2.0 - PWR_BUS_Y + 1.1:.2f}" fill="#ffffff" font-size="3.2" font-weight="bold" text-anchor="middle">+12V (DC入力 / TB67 / A4988×2 / 降圧)</text>',
        f'  <text x="91.5" y="{PWR_H / 2.0 - PWR_BUS_Y + 1.1:.2f}" fill="#111827" font-size="3.0" font-weight="bold" text-anchor="middle">+5V (降圧 / 1000µF / 74AHCT / LED×7)</text>',
        f'  <text x="154" y="{PWR_H / 2.0 - PWR_BUS_Y + 1.1:.2f}" fill="#ffffff" font-size="2.9" font-weight="bold" text-anchor="middle">+3.3V (ESP32 / MUX / センサー×7)</text>',
        f'  <text x="90" y="{PWR_H / 2.0 + PWR_BUS_Y + 1.2:.2f}" fill="#ffffff" font-size="3.4" font-weight="bold" text-anchor="middle">共通 GND バス（12V / 5V / 3.3V / LED×7 / センサー×7 スター接地）</text>',
        '</svg>',
    ])
    with open(os.path.join(out_dir, "power_dist.svg"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(psvg) + "\n")


def panel_layouts() -> tuple[list[float], list[tuple[str, str, float, float, float]]]:
    """200x300mm 生基板 2 枚の配置を返す。p2 は (kind, label, y0, h, w)。"""
    # 1枚目: センサー基板 5枚
    total1 = 5 * PCB_H + 4 * PANEL_GAP  # 181.0
    m1 = (STOCK_Y - total1) / 2.0       # 9.5
    p1 = [round(m1 + i * (PCB_H + PANEL_GAP), 3) for i in range(5)]

    # 2枚目: センサー基板 2枚 + 取った駒置き場 2枚 + 電源分岐基板 1枚（合計 190.0mm、上下余白各 5.0mm）
    items2 = [
        ("sensor", "センサー基板 #6", PCB_H, PCB_LEN),
        ("sensor", "センサー基板 #7", PCB_H, PCB_LEN),
        ("reserve", "取った駒置き場（r=-1 機械側）", RESERVE_H, PCB_LEN),
        ("reserve", "取った駒置き場（r=7 人間側）", RESERVE_H, PCB_LEN),
        ("power", "電源分岐基板 (12V/5V/3.3V/GND)", PWR_H, PWR_LEN),
    ]
    total2 = sum(h for _, _, h, _ in items2) + (len(items2) - 1) * PANEL_GAP  # 190.0
    y = (STOCK_Y - total2) / 2.0  # 5.0
    p2: list[tuple[str, str, float, float, float]] = []
    for kind, label, h, w in items2:
        p2.append((kind, label, round(y, 3), h, w))
        y += h + PANEL_GAP
    return p1, p2


def main() -> None:
    board = build_board()
    pwr = build_power_board()

    proj_dir = os.path.join(HERE, "sensor_row")
    pwr_dir = os.path.join(HERE, "power_dist")
    gerb_dir = os.path.join(HERE, "gerber")
    prev_dir = os.path.join(HERE, "preview")
    os.makedirs(proj_dir, exist_ok=True)
    os.makedirs(pwr_dir, exist_ok=True)
    os.makedirs(gerb_dir, exist_ok=True)
    os.makedirs(prev_dir, exist_ok=True)

    # KiCad プロジェクト一式（センサー基板 + 電源分岐基板）
    write_kicad_pro(os.path.join(proj_dir, "sensor_row.kicad_pro"))
    write_kicad_sch(os.path.join(proj_dir, "sensor_row.kicad_sch"))
    write_kicad_pcb(os.path.join(proj_dir, "sensor_row.kicad_pcb"), board)
    write_kicad_fp_lib(proj_dir, board)
    write_kicad_sym_lib(proj_dir)
    write_power_kicad_project(pwr_dir, pwr)

    # 単板ガーバー（センサー基板・電源分岐基板）
    write_gerber_copper(
        os.path.join(gerb_dir, "sensor_row-F_Cu.gbr"),
        [(board, PCB_H, 0.0, 0.0)],
        "Hasami Shogi Sensor Row - Single Board F.Cu",
    )
    write_gerber_outline(
        os.path.join(gerb_dir, "sensor_row-Edge_Cuts.gbr"),
        [(0.0, 0.0, PCB_LEN, PCB_H)],
        "Hasami Shogi Sensor Row - Single Board Edge.Cuts",
    )
    write_gerber_copper(
        os.path.join(gerb_dir, "power_dist-F_Cu.gbr"),
        [(pwr, PWR_H, 0.0, 0.0)],
        "Hasami Shogi Power Dist - Single Board F.Cu",
    )
    write_gerber_outline(
        os.path.join(gerb_dir, "power_dist-Edge_Cuts.gbr"),
        [(0.0, 0.0, PWR_LEN, PWR_H)],
        "Hasami Shogi Power Dist - Single Board Edge.Cuts",
    )

    # 200x300 生基板パネル 1 & 2 ガーバー
    p1_y, p2_y = panel_layouts()
    ox = (STOCK_X - PCB_LEN) / 2.0
    write_gerber_copper(
        os.path.join(gerb_dir, "panel1_5rows-F_Cu.gbr"),
        [(board, PCB_H, ox, y0) for y0 in p1_y],
        "Panel 1 (200x300): 5x Sensor Rows F.Cu",
    )
    write_gerber_outline(
        os.path.join(gerb_dir, "panel1_5rows-Edge_Cuts.gbr"),
        [(ox, y0, PCB_LEN, PCB_H) for y0 in p1_y],
        "Panel 1 (200x300): 5x Sensor Rows Edge.Cuts",
    )
    p2_copper = []
    for kind, _, y0, h, _ in p2_y:
        if kind == "sensor":
            p2_copper.append((board, PCB_H, ox, y0))
        elif kind == "power":
            p2_copper.append((pwr, PWR_H, ox, y0))
    write_gerber_copper(
        os.path.join(gerb_dir, "panel2_2rows_2res-F_Cu.gbr"),
        p2_copper,
        "Panel 2 (200x300): 2x Sensor Rows + 2x Reserve Strips + 1x Power Dist F.Cu",
    )
    write_gerber_outline(
        os.path.join(gerb_dir, "panel2_2rows_2res-Edge_Cuts.gbr"),
        [(ox, y0, w, h) for _, _, y0, h, w in p2_y],
        "Panel 2 (200x300): 2x Sensor Rows + 2x Reserve Strips + 1x Power Dist Edge.Cuts",
    )

    # 確認用 SVG
    write_preview_svgs(prev_dir, board)

    print(f"生成完了: sensor_row(pads={len(board.pads)}, segs={len(board.tracks)}), power_dist(pads={len(pwr.pads)}, segs={len(pwr.tracks)})")
    print(f"  KiCad:  {proj_dir}, {pwr_dir}")
    print(f"  Gerber: {gerb_dir}")
    print(f"  SVG:    {prev_dir}")


if __name__ == "__main__":
    main()
