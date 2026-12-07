"""センサー基板（1行 7マス × 10枚発注）および電源分岐基板の KiCad・JLCPCB ガーバー ZIP・確認用 SVG 生成スクリプト。

hardware/board/dims.py の寸法を直接参照し、JLCPCB 公式ガイド
(https://jlcpcb.com/jp/help/article/instructions-for-ordering) に準拠した
2 層 FR-4 (1.6 mm) 基板データと、そのまま発注画面にアップロードできる ZIP を生成する。

使い方:
    python hardware/pcb/make_pcb.py
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
import zipfile
from dataclasses import dataclass

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD_DIR = os.path.normpath(os.path.join(HERE, "..", "board"))
sys.path.insert(0, BOARD_DIR)
import dims  # noqa: E402

# ---------------------------------------------------------------------------
# 共通デザインルール（JLCPCB 2層 FR-4 1.6mm・ご注文方法ガイド準拠）
# ---------------------------------------------------------------------------
PCB_T = dims.PCB_T                           # 1.6 mm
MIN_CLEARANCE = 0.60                         # 最小銅間隔（JLCPCB 最小 0.127mm・ソルダーマスクブリッジ 0.254mm に大余裕）
MIN_EDGE_CLEARANCE = 0.50                    # 基板外形からの最小銅間隔（JLCPCB 最小 0.30mm に余裕）
EDGE_LINE_W = 0.15                           # 基板外形線幅（JLCPCB 推奨 0.15mm 厳守）
SILK_MIN_H = 1.00                            # シルク文字最小高さ（JLCPCB 推奨 >= 1.0mm）
SILK_MIN_W = 0.17                            # シルク線幅（JLCPCB 推奨 >= 0.15mm、高さ1.0〜1.2mmに対し約1:6）

# ---------------------------------------------------------------------------
# センサー基板の設計定数（単位: mm）
# ローカル座標系（基板を上面＝F.Cu から見たとき）:
#   lx: 0.0 (左端, 盤 x = PCB_X0 = -47.0) .. 292.0 (右端, 盤 x = PCB_X1 = +245.0)
#   dy: -16.5 (手前端) .. +16.5 (奥端), dy = 0 が行の中心
# ---------------------------------------------------------------------------
PCB_LEN = dims.PCB_X1 - dims.PCB_X0          # 292.0
PCB_H = 33.0                                 # 33.3mm ピッチに対して 0.3mm の組立逃げ

W_SIG = 0.60                                 # センサー信号線幅
W_PWR = 1.40                                 # センサー 3.3V / GND 線幅
W_LED_PWR = 1.50                             # LED テープ 5V / GND 線幅
W_LED_DATA = 1.00                            # LED テープ DATA 線幅

# センサー（DRV5053OAQLPG: TO-92S / LPG パッケージ）
# マーク面（平らな面）を上、足を +x（右）に向けて寝かせる。
# 表面 SMD パッド実装により基板裏面（電磁石側）の突起を 0.0mm に抑え、電磁石との干渉を完全に防ぐ。
# ピン番号（下から上へ）: 1=VCC (dy=-2.54), 2=GND (dy=0.0), 3=OUT (dy=+2.54)
SENSOR_PITCH = 2.54
SENSOR_BODY_X = 3.15
SENSOR_BODY_Y = 4.00
SENSOR_PAD_X0 = 2.00
SENSOR_PAD_X1 = 7.50
SENSOR_PAD_DX = (SENSOR_PAD_X0 + SENSOR_PAD_X1) / 2.0  # 4.75
SENSOR_PAD_W = SENSOR_PAD_X1 - SENSOR_PAD_X0           # 5.50
SENSOR_PAD_H = 1.50                                    # ギャップ 1.04mm（緑レジストダム幅 0.94mm 以上）

# 出力レーン Y 座標（dy）: OUT0..OUT6
OUT_LANE_PITCH = 1.60
OUT_LANES = [SENSOR_PITCH] + [SENSOR_PITCH + 2.00 + (c - 1) * OUT_LANE_PITCH for c in range(1, dims.N)]
# [+2.54, +4.54, +6.14, +7.74, +9.34, +10.94, +12.54]

# LED テープ帯（dims.py から取得）
TAPE_Y0 = dims.TAPE_DY - dims.TAPE_W / 2.0   # -14.8
TAPE_Y1 = dims.TAPE_DY + dims.TAPE_W / 2.0   # -4.2
TAPE_X0 = dims.BOARD_X0 - dims.PCB_X0        # 30.35（c=0 左壁中心）
TAPE_X1 = dims.BOARD_X1 - dims.PCB_X0        # 263.45（c=6 右壁中心）
LED_PAD_YS = [dims.TAPE_DY + 3.30, dims.TAPE_DY, dims.TAPE_DY - 3.30]  # [-6.2, -9.5, -12.8]
LED_CONN_L_X = -19.75 - dims.PCB_X0          # 27.25（左リムと左列壁の中央）
LED_CONN_R_X = 219.75 - dims.PCB_X0          # 266.75（右列壁と右リムの中央）
LED_CONN_W = 3.50
LED_CONN_HS = [1.80, 1.40, 1.80]             # LED_A, LED_D, LED_B

# 左端 12 ピン L 字ピンヘッダ（J1: スルーホール、左受け棒 x=-39.5 の外側 lx=0..7.5 の軒先に配置）
J1_X = 3.50                                  # 盤 x = -43.5（受け棒左端から 4.0mm 外側で干渉ゼロ）
J1_PAD_W = 2.20
J1_PAD_H = 1.75                              # 2.54mm ピッチでギャップ 0.79mm（レジストダム余裕）
J1_DRILL = 1.00                              # 2.54mm L 字ピンヘッダ & AWG22 対応スルーホール
J1_PITCH = 2.54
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

# 右端 LED 渡り 3 ピン（J2: スルーホール、右受け棒 x=+239.5 の外側 lx=286.5..292.0 の軒先に配置）
J2_X = 289.00                                # 盤 x = +242.0（受け棒右端から 2.5mm 外側で干渉ゼロ）
J2_PAD_W = 2.20
J2_PAD_HS = [1.80, 1.80, 1.80]
J2_DRILL = 1.00
J2_NETS = ["LED_RA", "LED_RD", "LED_RB"]

# ---------------------------------------------------------------------------
# 電源分岐基板（JLCPCB 100x100 特価枠かつ 50x50 超過で安定加工: 65.0 x 52.0 mm）
# 3 系統 (+12V / +5V / +3.3V) それぞれ真下に専用 GND レールを対向配置（計 66 穴、全 φ1.0mm TH）。
#   - +12V / GND: 間隔 7.62mm（AE-DC-POWER-JACK-DIP を直挿し可）
#   - +5V  / GND: 間隔 5.08mm、右端 lx=53.5 に 1000uF (φ10mm) 専用ペア穴（他ピンと非干渉）
#   - +3.3V/ GND: 間隔 5.08mm（0.1uF コンデンサー・センサー 7 行のペア配線に最適）
# 3 本の GND レールは裏面 (B.Cu) の 3.0mm 縦バス 1 本で完全 1 点スター接地。
# ---------------------------------------------------------------------------
PWR_LEN = 65.0
PWR_H = 52.0
PWR_PITCH = 2.54
PWR_PAD_D = 1.80                             # 2.54mm ピッチでギャップ 0.74mm（レジストダム余裕）
PWR_DRILL = 1.00                             # ピンヘッダ・AWG22 線・コンデンサー足すべて挿せる 1.0mm 穴
PWR_PIN_X0 = 18.00
PWR_CAP_X = 53.50                            # 1000uF (φ10mm) 専用穴 X（右端ピン 45.94 から 7.56mm 離れ）
PWR_MOUNT_DRILL = 3.20                       # M3 固定穴（NPTH）
PWR_MOUNT_HOLES = [
    (4.5, +21.5),
    (PWR_LEN - 4.5, +21.5),
    (4.5, -21.5),
    (PWR_LEN - 4.5, -21.5),
]
PWR_NET_NAMES = ["", "12V", "5V", "3V3", "GND"]
PWR_NET_ID = {name: i for i, name in enumerate(PWR_NET_NAMES)}
# (フットプリント名, 参照子, ネット名, dy, ピン数, バス幅, シルク表示名, 5V 1000uF 追加穴あり)
PWR_RAILS = [
    ("Power_Rail_12V", "J_12V", "12V", +18.50, 8, 2.50, "+12V", False),
    ("Power_Rail_GND12", "J_GND12", "GND", +10.88, 8, 2.50, "GND", False),
    ("Power_Rail_5V", "J_5V", "5V", +2.50, 12, 2.50, "+5V", True),
    ("Power_Rail_GND5", "J_GND5", "GND", -2.58, 12, 2.50, "GND", True),
    ("Power_Rail_3V3", "J_3V3", "3V3", -11.50, 12, 2.00, "+3.3V", False),
    ("Power_Rail_GND3", "J_GND3", "GND", -16.58, 12, 2.50, "GND", False),
]

# KiCad キャンバス上の基板左上オフセット（sensor_row は A3 横 420x297 の中央）
KICAD_OX = 64.0
KICAD_OY = 132.0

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


@dataclass(frozen=True)
class Pad:
    ref: str
    num: str
    net: str
    lx: float
    dy: float
    w: float
    h: float
    pad_type: str = "smd"      # "smd" | "thru_hole"
    shape: str = "rect"        # "rect" | "oval" | "circle"
    drill: float = 0.0         # スルーホール時の穴径 (mm)


@dataclass(frozen=True)
class Track:
    net: str
    width: float
    x1: float
    y1: float
    x2: float
    y2: float
    layer: str = "F.Cu"        # "F.Cu" | "B.Cu"


@dataclass
class BoardData:
    pads: list[Pad]
    tracks: list[Track]
    sensor_centers: list[tuple[int, float, float]]  # (c, lx, dy)
    mount_holes: list[tuple[float, float, float]]   # (lx, dy, drill)


def cell_x(c: int) -> float:
    """列 c (0..6) のマス中心の基板ローカル X 座標。"""
    return c * dims.SQUARE - dims.PCB_X0


def build_board() -> BoardData:
    """センサー基板（292.0 x 33.0 mm）のパッドと配線の全ジオメトリを構築する。"""
    pads: list[Pad] = []
    tracks: list[Track] = []
    sensor_centers: list[tuple[int, float, float]] = []

    def add_poly(net: str, width: float, pts: list[tuple[float, float]], layer: str = "F.Cu") -> None:
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            if math.hypot(x2 - x1, y2 - y1) > 1e-6:
                tracks.append(Track(net, width, round(x1, 4), round(y1, 4), round(x2, 4), round(y2, 4), layer))

    # 1. 左端 12 ピン L 字ピンヘッダ (J1: スルーホール)
    for pin, net in J1_PINS:
        shape = "rect" if pin == 1 else "oval"
        pads.append(Pad("J1", str(pin), net, J1_X, J1_Y[pin], J1_PAD_W, J1_PAD_H, "thru_hole", shape, J1_DRILL))

    # 2. LED 左端・右端接続 SMD パッド (J_LED_L, J_LED_R) と右端渡りスルーホール (J2)
    for idx, (net_l, net_r, y, h) in enumerate(
        zip(["LED_A", "LED_D", "LED_B"], J2_NETS, LED_PAD_YS, LED_CONN_HS), start=1
    ):
        pads.append(Pad("J_LED_L", str(idx), net_l, LED_CONN_L_X, y, LED_CONN_W, h, "smd", "rect", 0.0))
        pads.append(Pad("J_LED_R", str(idx), net_r, LED_CONN_R_X, y, LED_CONN_W, h, "smd", "rect", 0.0))
        shape_j2 = "rect" if idx == 2 else "oval"
        pads.append(Pad("J2", str(idx), net_r, J2_X, y, J2_PAD_W, J2_PAD_HS[idx - 1], "thru_hole", shape_j2, J2_DRILL))
        w = W_LED_DATA if idx == 2 else W_LED_PWR
        add_poly(net_r, w, [(LED_CONN_R_X, y), (J2_X, y)])

    # 3. センサー 7 個 (U1..U7: 表面 SMD パッド、裏面完全フラット)
    for c in range(dims.N):
        cx = cell_x(c)
        sensor_centers.append((c, cx, 0.0))
        px = cx + SENSOR_PAD_DX
        ref = f"U{c + 1}"
        pads.append(Pad(ref, "1", "3V3", px, -SENSOR_PITCH, SENSOR_PAD_W, SENSOR_PAD_H, "smd", "rect", 0.0))
        pads.append(Pad(ref, "2", "GND_S", px, 0.0, SENSOR_PAD_W, SENSOR_PAD_H, "smd", "rect", 0.0))
        pads.append(Pad(ref, "3", f"OUT{c}", px, +SENSOR_PITCH, SENSOR_PAD_W, SENSOR_PAD_H, "smd", "rect", 0.0))

    # 4. ファンアウト折り曲げ位置（J1 右端からの相対オフセットで算出）
    j1_right = J1_X + J1_PAD_W / 2.0             # 4.60
    fan_base = j1_right + 2.4                    # 7.00（受け棒左端 7.5 付近で曲げ開始、大余裕）
    fan_step = MIN_CLEARANCE + 0.9               # 1.50

    # LED 左側配線（J1-10..12 -> J_LED_L 1..3）
    x_bend_gnd = fan_base + 0.7                  # 7.70
    x_bend_3v3 = x_bend_gnd + 1.2                # 8.90
    x_bend_led_a = x_bend_3v3 + 1.6              # 10.50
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
            chamfer = 1.0
            pts.append((px - chamfer, y_lane))
            pts.append((px, y_lane - chamfer))
            pts.append((px, +SENSOR_PITCH))
        add_poly(net, W_SIG, pts)

    return BoardData(pads=pads, tracks=tracks, sensor_centers=sensor_centers, mount_holes=[])


def build_power_board() -> BoardData:
    """電源分岐基板（12V / 5V / 3.3V 各対向 GND スター接地、65.0 x 52.0 mm）を構築する。"""
    pads: list[Pad] = []
    tracks: list[Track] = []
    gnd_ys: list[float] = []
    for _, ref, net, dy, count, bus_w, _, has_cap in PWR_RAILS:
        xs = [round(PWR_PIN_X0 + i * PWR_PITCH, 4) for i in range(count)]
        if has_cap:
            xs.append(PWR_CAP_X)
        for i, x in enumerate(xs, start=1):
            shape = "rect" if i == 1 else "circle"
            pads.append(Pad(ref, str(i), net, x, dy, PWR_PAD_D, PWR_PAD_D, "thru_hole", shape, PWR_DRILL))
        if net == "GND":
            gnd_ys.append(dy)
            # GND は B.Cu（裏面）に横バスを走らせ、左端で 1 本の縦スター母線へ結ぶ
            tracks.append(Track(net, bus_w, xs[0], dy, xs[-1], dy, "B.Cu"))
        else:
            # 各電源レールは F.Cu（表面）に極太バスを走らせる（裏の GND 縦母線と立体交差で絶縁）
            tracks.append(Track(net, bus_w, xs[0], dy, xs[-1], dy, "F.Cu"))
    # 裏面 (B.Cu) の GND 縦スター母線（x = PWR_PIN_X0 で 3 本の GND レールを 1 点接続）
    # ※ 電源レール (12V/5V/3.3V) のピン 1 (x = PWR_PIN_X0) との干渉を避けるため、
    #    縦母線はピン列左横の x = 14.2mm（左端ピン 18.0 のパッド左端 17.1 から 1.4mm 離れ）を通す！
    star_x = 14.20
    for gy in gnd_ys:
        tracks.append(Track("GND", 2.50, star_x, gy, PWR_PIN_X0, gy, "B.Cu"))
    tracks.append(Track("GND", 3.00, star_x, min(gnd_ys), star_x, max(gnd_ys), "B.Cu"))
    holes = [(x, y, PWR_MOUNT_DRILL) for x, y in PWR_MOUNT_HOLES]
    return BoardData(pads=pads, tracks=tracks, sensor_centers=[], mount_holes=holes)


# ---------------------------------------------------------------------------
# 1. KiCad プロジェクト (.kicad_pro)
# ---------------------------------------------------------------------------
def write_kicad_pro(path: str) -> None:
    """JLCPCB 2層 FR-4 ルールを設定済みの KiCad プロジェクトファイルを書き出す。"""
    pro = {
        "board": {
            "design_settings": {
                "defaults": {
                    "board_outline_line_width": EDGE_LINE_W,
                    "copper_line_width": W_SIG,
                    "copper_text_size_h": 1.5,
                    "copper_text_size_v": 1.5,
                    "copper_text_thickness": 0.3,
                    "silk_line_width": SILK_MIN_W,
                    "silk_text_size_h": 1.2,
                    "silk_text_size_v": 1.2,
                    "silk_text_thickness": 0.2,
                },
                "rules": {
                    "min_clearance": MIN_CLEARANCE,
                    "min_copper_edge_clearance": MIN_EDGE_CLEARANCE,
                    "min_hole_clearance": 0.5,
                    "min_hole_to_hole": 0.5,
                    "min_microvia_diameter": 0.3,
                    "min_microvia_drill": 0.15,
                    "min_resolved_spokes": 1,
                    "min_silk_clearance": 0.15,
                    "min_text_height": SILK_MIN_H,
                    "min_text_thickness": 0.15,
                    "min_through_hole_diameter": 0.3,
                    "min_track_width": W_SIG,
                    "min_via_annular_width": 0.15,
                    "min_via_diameter": 0.6,
                    "solder_mask_clearance": 0.05,
                    "solder_mask_min_width": 0.15,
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
                    "microvia_diameter": 0.3,
                    "microvia_drill": 0.15,
                    "name": "Default",
                    "pcb_color": "rgba(0, 0, 0, 0.000)",
                    "schematic_color": "rgba(0, 0, 0, 0.000)",
                    "track_width": W_SIG,
                    "via_diameter": 0.6,
                    "via_drill": 0.3,
                    "wire_width": 6,
                },
                {
                    "clearance": MIN_CLEARANCE,
                    "name": "Power_Hall",
                    "track_width": W_PWR,
                    "via_diameter": 0.8,
                    "via_drill": 0.4,
                },
                {
                    "clearance": MIN_CLEARANCE,
                    "name": "Power_LED",
                    "track_width": W_LED_PWR,
                    "via_diameter": 0.8,
                    "via_drill": 0.4,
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
# 2. KiCad 回路図 (.kicad_sch)
# ---------------------------------------------------------------------------
def write_kicad_sch(path: str) -> None:
    """7 個の DRV5053OAQLPG・左端 12 ピン TH・LED 接続端子の回路図を生成する。"""
    lines: list[str] = [
        f'(kicad_sch (version 20231120) (generator "hasami_make_pcb") (uuid "{det_uuid("sch_root")}")',
        '  (paper "A4")',
        '  (title_block',
        '    (title "Hasami Shogi Sensor Row (7x DRV5053OAQLPG + WS2812B)")',
        '    (date "2026-12-07")',
        '    (rev "2.0")',
        '    (comment 1 "JLCPCB 2-layer FR-4 1.6mm, 292.0 x 33.0 mm (order 10 pcs)")',
        '    (comment 2 "J1/J2 through-hole outside support bars; U1..U7 top SMD (flat bottom)")',
        '  )',
        '  (lib_symbols',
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
        '    (symbol "Hasami:Conn_Edge_12" (in_bom no) (on_board yes)',
        '      (property "Reference" "J" (at 0 17.78 0) (effects (font (size 1.27 1.27))))',
        '      (property "Value" "PinHeader_1x12_RA" (at 0 -17.78 0) (effects (font (size 1.27 1.27))))',
        '      (property "Footprint" "Hasami:Edge_TH_12_P2.54" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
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

    j1_sx, j1_sy = 45.72, 91.44
    lines.extend([
        f'  (symbol (lib_id "Hasami:Conn_Edge_12") (at {j1_sx:.2f} {j1_sy:.2f} 0) (unit 1) (in_bom no) (on_board yes) (dnp no)',
        f'    (uuid "{det_uuid("sch_J1")}")',
        f'    (property "Reference" "J1" (at {j1_sx:.2f} {j1_sy - 19.05:.2f} 0) (effects (font (size 1.27 1.27))))',
        f'    (property "Value" "PinHeader_1x12_RA" (at {j1_sx:.2f} {j1_sy + 19.05:.2f} 0) (effects (font (size 1.27 1.27))))',
        f'    (property "Footprint" "Hasami:Edge_TH_12_P2.54" (at {j1_sx:.2f} {j1_sy:.2f} 0) (effects (font (size 1.27 1.27)) hide))',
        f'    (property "Datasheet" "~" (at {j1_sx:.2f} {j1_sy:.2f} 0) (effects (font (size 1.27 1.27)) hide))',
    ])
    for pin, _ in J1_PINS:
        lines.append(f'    (pin "{pin}" (uuid "{det_uuid(f"sch_J1_p{pin}")}"))')
    lines.append('    (instances (project "sensor_row" (path "/" (reference "J1") (unit 1))))')
    lines.append('  )')
    for pin, net in J1_PINS:
        py = j1_sy - (6.5 - pin) * 2.54
        add_wire(j1_sx + 6.35, py, j1_sx + 16.51, py)
        add_label(net, j1_sx + 16.51, py, 0)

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

    led_blocks = [
        ("J_LED_L", "LED_Strip_Left", "Hasami:LED_Strip_Pads_3", 114.30, 152.40, ["LED_A", "LED_D", "LED_B"]),
        ("J_LED_R", "LED_Strip_Right", "Hasami:LED_Strip_Pads_3", 177.80, 152.40, J2_NETS),
        ("J2", "Right_Bridge_TH_3", "Hasami:LED_Edge_TH_3", 228.60, 152.40, J2_NETS),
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
# 3. KiCad 基板ヘルパー（パッド・シルク生成）
# ---------------------------------------------------------------------------
def _fmt_pad(p: Pad, px: float, py: float, nid: int | None, uid: str) -> str:
    """Pad オブジェクトを KiCad S 式文字列に変換する。"""
    net_part = f' (net {nid} "{p.net}")' if nid is not None else ""
    if p.pad_type == "thru_hole":
        return (
            f'    (pad "{p.num}" thru_hole {p.shape} (at {px} {py}) (size {p.w:.3f} {p.h:.3f}) '
            f'(drill {p.drill:.3f}) (layers "*.Cu" "*.Mask"){net_part} (uuid "{uid}"))'
        )
    return (
        f'    (pad "{p.num}" smd {p.shape} (at {px} {py}) (size {p.w:.3f} {p.h:.3f}) '
        f'(layers "F.Cu" "F.Mask"){net_part} (uuid "{uid}"))'
    )


def _fmt_gr_text(
    text: str,
    kx: float,
    ky: float,
    layer: str,
    uid: str,
    size: float = 1.0,
    thickness: float = 0.17,
    justify: str = "",
) -> str:
    """JLCPCB シルク規格（高さ >= 1.0mm、線幅 >= 0.15mm）を満たす gr_text を生成する。"""
    assert size >= SILK_MIN_H - 1e-6, f"シルク文字高さ {size}mm が JLCPCB 基準 1.0mm 未満"
    assert thickness >= 0.15 - 1e-6, f"シルク線幅 {thickness}mm が JLCPCB 基準 0.15mm 未満"
    j_parts: list[str] = []
    if justify:
        j_parts.append(justify)
    if layer == "B.SilkS":
        j_parts.append("mirror")
    j_str = f' (justify {" ".join(j_parts)})' if j_parts else ""
    return (
        f'  (gr_text "{text}" (at {kx} {ky} 0) (layer "{layer}") (uuid "{uid}") '
        f'(effects (font (size {size:.2f} {size:.2f}) (thickness {thickness:.2f})){j_str}))'
    )


def write_kicad_pcb(path: str, board: BoardData) -> None:
    """JLCPCB 2 層 FR-4（1.6mm、緑レジスト・両面シルク）向けセンサー基板ファイルを書き出す。"""
    lines: list[str] = [
        '(kicad_pcb (version 20240108) (generator "hasami_make_pcb") (generator_version "2.0")',
        '  (general',
        f'    (thickness {PCB_T})',
        '    (legacy_teardrops no)',
        '  )',
        '  (paper "A3")',
        '  (title_block',
        '    (title "Hasami Shogi Sensor Row (292.0 x 33.0 mm)")',
        '    (date "2026-12-07")',
        '    (rev "2.0")',
        '    (comment 1 "JLCPCB 2-layer FR-4 1.6mm, Green mask, White silkscreen")',
        '    (comment 2 "J1/J2 TH outside support bars; U1..U7 top SMD (flat bottom)")',
        '  )',
        '  (layers',
        '    (0 "F.Cu" signal)',
        '    (31 "B.Cu" signal)',
        '    (32 "B.Adhes" user "B.Adhesive")',
        '    (33 "F.Adhes" user "F.Adhesive")',
        '    (34 "B.Paste" user)',
        '    (35 "F.Paste" user)',
        '    (36 "B.SilkS" user "B.Silkscreen")',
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
        '    (pad_to_mask_clearance 0.05)',
        '    (allow_soldermask_bridges_in_footprints no)',
        '    (pcbplotparams',
        '      (layerselection 0x00010fc_ffffffff)',
        '      (plot_on_all_layers_selection 0x0000000_00000000)',
        '      (disableapertmacros no)',
        '      (usegerberextensions yes)',
        '      (usegerberattributes no)',
        '      (usegerberadvancedattributes no)',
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
        '      (outputdirectory "../jlcpcb/")',
        '    )',
        '  )',
    ]

    for nid, name in enumerate(NET_NAMES):
        lines.append(f'  (net {nid} "{name}")')

    # 外形 (Edge.Cuts、線幅 0.15mm 厳守)
    x0, y0 = to_kicad(0.0, +PCB_H / 2.0)
    x1, y1 = to_kicad(PCB_LEN, -PCB_H / 2.0)
    for sx, sy, ex, ey, tag in [
        (x0, y0, x1, y0, "top"),
        (x1, y0, x1, y1, "right"),
        (x1, y1, x0, y1, "bottom"),
        (x0, y1, x0, y0, "left"),
    ]:
        lines.append(
            f'  (gr_line (start {sx} {sy}) (end {ex} {ey}) (stroke (width {EDGE_LINE_W}) (type solid)) '
            f'(layer "Edge.Cuts") (uuid "{det_uuid(f"edge_{tag}")}"))'
        )

    # 参照線（Cmts.User: マスの境目・アクリル縁・LED テープ帯）
    def add_line(lx1: float, dy1: float, lx2: float, dy2: float, tag: str, layer: str, width: float = 0.15, ltype: str = "solid") -> None:
        kx1, ky1 = to_kicad(lx1, dy1)
        kx2, ky2 = to_kicad(lx2, dy2)
        lines.append(
            f'  (gr_line (start {kx1} {ky1}) (end {kx2} {ky2}) (stroke (width {width}) (type {ltype})) '
            f'(layer "{layer}") (uuid "{det_uuid(f"ln_{tag}")}"))'
        )

    for c in range(dims.N + 1):
        bx = (c - 0.5) * dims.SQUARE - dims.PCB_X0
        add_line(bx, -PCB_H / 2.0, bx, +PCB_H / 2.0, f"col_{c}", "Cmts.User", 0.12, "dash")
    for tag, ax in [("acr_l", dims.ACRYLIC_X0 - dims.PCB_X0), ("acr_r", dims.ACRYLIC_X1 - dims.PCB_X0)]:
        add_line(ax, -PCB_H / 2.0, ax, +PCB_H / 2.0, tag, "Dwgs.User", 0.12, "dash")

    # LED テープ帯の Keepout（銅禁止領域）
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
    add_line(TAPE_X0, TAPE_Y1, TAPE_X1, TAPE_Y1, "tape_top_c", "Cmts.User", 0.12, "dash")
    add_line(TAPE_X0, TAPE_Y0, TAPE_X1, TAPE_Y0, "tape_bot_c", "Cmts.User", 0.12, "dash")

    # 表面シルク印刷（LED テープ貼付ガイド・向き注記・J1/J2 ピン名）
    # ※ すべてパッド（F.Mask 開口）から 0.5mm 以上離し、文字高さ >= 1.0mm・線幅 >= 0.17mm を厳守
    add_line(TAPE_X0, TAPE_Y1, TAPE_X1, TAPE_Y1, "silk_tape_t", "F.SilkS", 0.18, "solid")
    add_line(TAPE_X0, TAPE_Y0, TAPE_X1, TAPE_Y0, "silk_tape_b", "F.SilkS", 0.18, "solid")
    kx, ky = to_kicad((TAPE_X0 + TAPE_X1) / 2.0, dims.TAPE_DY)
    lines.append(_fmt_gr_text("WS2812B LED TAPE (14 LEDs / 60LED/m)", kx, ky, "F.SilkS", det_uuid("silk_led_lbl"), 1.6, 0.28))

    # 基板タイトル・センサー向き注記（上部空き帯・下部空き帯）
    kx, ky = to_kicad(150.0, +14.6)
    lines.append(_fmt_gr_text("HASAMI SHOGI SENSOR ROW  |  DRV5053: FLAT FACE UP, LEADS -> RIGHT", kx, ky, "F.SilkS", det_uuid("silk_title"), 1.2, 0.20))

    # J1 ピン名を表裏両面に印字（表面は lx=5.8、裏面は lx=6.2 で F.Mask / B.Mask 開口から完全分離）
    for pin, net in J1_PINS:
        kx_f, ky_f = to_kicad(5.8, J1_Y[pin])
        lines.append(_fmt_gr_text(f"{pin}:{net}", kx_f, ky_f, "F.SilkS", det_uuid(f"silk_j1f_{pin}"), 1.0, 0.17, "left"))
        kx_b, ky_b = to_kicad(6.2, J1_Y[pin])
        lines.append(_fmt_gr_text(f"{pin}:{net}", kx_b, ky_b, "B.SilkS", det_uuid(f"silk_j1b_{pin}"), 1.0, 0.17, "right"))

    # J2 右端ピン名（裏面・表面）
    for idx, lbl in enumerate(["A", "DATA", "B"]):
        y = LED_PAD_YS[idx]
        kx_f, ky_f = to_kicad(286.6, y)
        lines.append(_fmt_gr_text(lbl, kx_f, ky_f, "F.SilkS", det_uuid(f"silk_j2f_{idx}"), 1.0, 0.17, "right"))
        kx_b, ky_b = to_kicad(286.6, y)
        lines.append(_fmt_gr_text(lbl, kx_b, ky_b, "B.SilkS", det_uuid(f"silk_j2b_{idx}"), 1.0, 0.17, "left"))

    # 裏面タイトル（中央・J1 はんだ付け時の上下確認用）
    kx, ky = to_kicad(146.0, 0.0)
    lines.append(_fmt_gr_text("HASAMI SHOGI SENSOR ROW REV2.0 (BOTTOM / MAGNET SIDE - KEEP FLAT)", kx, ky, "B.SilkS", det_uuid("silk_bot_title"), 1.5, 0.25))

    # フットプリント出力ヘルパー
    def emit_footprint(
        lib: str,
        ref: str,
        val: str,
        org_lx: float,
        org_dy: float,
        fp_pads: list[Pad],
        is_th: bool,
        ref_x: float = 0.0,
        ref_y: float = -3.8,
        val_y: float = 4.4,
        body_rect: tuple[float, float, float, float] | None = None,
    ) -> None:
        ox, oy = to_kicad(org_lx, org_dy)
        attr = "through_hole" if is_th else "smd"
        lines.extend([
            f'  (footprint "{lib}" (layer "F.Cu") (at {ox} {oy})',
            f'    (uuid "{det_uuid(f"fp_{ref}")}")',
            f'    (property "Reference" "{ref}" (at {ref_x:.2f} {ref_y:.2f} 0) (layer "F.SilkS") (uuid "{det_uuid(f"fp_{ref}_ref")}") (effects (font (size 1.0 1.0) (thickness 0.17))))',
            f'    (property "Value" "{val}" (at 0 {val_y:.2f} 0) (layer "F.Fab") (uuid "{det_uuid(f"fp_{ref}_val")}") (effects (font (size 1.0 1.0) (thickness 0.17))))',
            f'    (attr {attr})',
        ])
        if body_rect is not None:
            rx0, ry0, rx1, ry1 = body_rect
            # F.SilkS と F.Fab の両方に TO-92 本体枠とピン1 (3V3) 目印を描く（パッドから 0.425mm 離れ）
            for lyr in ("F.SilkS", "F.Fab"):
                lines.append(
                    f'    (fp_rect (start {rx0:.3f} {-ry1:.3f}) (end {rx1:.3f} {-ry0:.3f}) '
                    f'(stroke (width 0.18) (type solid)) (fill none) (layer "{lyr}") '
                    f'(uuid "{det_uuid(f"fp_{ref}_body_{lyr}")}"))'
                )
            lines.append(
                f'    (fp_circle (center {rx0 - 0.8:.3f} {SENSOR_PITCH:.3f}) (end {rx0 - 0.5:.3f} {SENSOR_PITCH:.3f}) '
                f'(stroke (width 0.18) (type solid)) (fill solid) (layer "F.SilkS") '
                f'(uuid "{det_uuid(f"fp_{ref}_pin1_silk")}"))'
            )
        for p in fp_pads:
            px = round(p.lx - org_lx, 4)
            py = round(-(p.dy - org_dy), 4)
            lines.append(_fmt_pad(p, px, py, NET_ID[p.net], det_uuid(f"pad_{ref}_{p.num}")))
        lines.append('  )')

    by_ref: dict[str, list[Pad]] = {}
    for p in board.pads:
        by_ref.setdefault(p.ref, []).append(p)

    emit_footprint("Hasami:Edge_TH_12_P2.54", "J1", "PinHeader_1x12_RA", J1_X, 0.0, by_ref["J1"], True, ref_x=0.0, ref_y=-15.5, val_y=15.6)
    emit_footprint("Hasami:LED_Strip_Pads_3", "J_LED_L", "LED_Strip_Left", LED_CONN_L_X, dims.TAPE_DY, by_ref["J_LED_L"], False, ref_x=0.0, ref_y=-6.4, val_y=5.6)
    emit_footprint("Hasami:LED_Strip_Pads_3", "J_LED_R", "LED_Strip_Right", LED_CONN_R_X, dims.TAPE_DY, by_ref["J_LED_R"], False, ref_x=0.0, ref_y=-6.4, val_y=5.6)
    emit_footprint("Hasami:LED_Edge_TH_3", "J2", "Right_Bridge_TH_3", J2_X, dims.TAPE_DY, by_ref["J2"], True, ref_x=0.0, ref_y=-6.0, val_y=5.6)
    for c, cx, cy in board.sensor_centers:
        ref = f"U{c + 1}"
        emit_footprint(
            "Hasami:DRV5053_LPG_SMD_2.54",
            ref,
            "DRV5053OAQLPG",
            cx,
            cy,
            by_ref[ref],
            False,
            ref_x=-3.2,
            ref_y=0.0,
            val_y=4.4,
            body_rect=(-SENSOR_BODY_X / 2.0, -SENSOR_BODY_Y / 2.0, SENSOR_BODY_X / 2.0, SENSOR_BODY_Y / 2.0),
        )

    # 配線セグメント
    for idx, t in enumerate(board.tracks):
        sx, sy = to_kicad(t.x1, t.y1)
        ex, ey = to_kicad(t.x2, t.y2)
        lines.append(
            f'  (segment (start {sx} {sy}) (end {ex} {ey}) (width {t.width:.3f}) '
            f'(layer "{t.layer}") (net {NET_ID[t.net]}) (uuid "{det_uuid(f"seg_{idx}")}"))'
        )

    lines.append(')')
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def write_kicad_fp_lib(proj_dir: str, board: BoardData) -> None:
    """プロジェクトローカルのフットプリントライブラリ Hasami.pretty と fp-lib-table を書き出す。"""
    lib_dir = os.path.join(proj_dir, "Hasami.pretty")
    if os.path.isdir(lib_dir):
        shutil.rmtree(lib_dir)
    os.makedirs(lib_dir, exist_ok=True)

    by_ref: dict[str, list[Pad]] = {}
    for p in board.pads:
        by_ref.setdefault(p.ref, []).append(p)

    specs = [
        ("Edge_TH_12_P2.54", "J1", J1_X, 0.0, True, 0.0, -15.6, 15.6, None),
        ("LED_Strip_Pads_3", "J_LED_L", LED_CONN_L_X, dims.TAPE_DY, False, 0.0, -5.6, 5.6, None),
        ("LED_Edge_TH_3", "J2", J2_X, dims.TAPE_DY, True, 0.0, -5.6, 5.6, None),
        (
            "DRV5053_LPG_SMD_2.54",
            "U1",
            cell_x(0),
            0.0,
            False,
            -3.2,
            0.0,
            4.4,
            (-SENSOR_BODY_X / 2.0, -SENSOR_BODY_Y / 2.0, SENSOR_BODY_X / 2.0, SENSOR_BODY_Y / 2.0),
        ),
    ]
    for name, ref, org_lx, org_dy, is_th, ref_x, ref_y, val_y, body_rect in specs:
        attr = "through_hole" if is_th else "smd"
        mod_lines = [
            f'(footprint "{name}" (version 20240108) (generator "hasami_make_pcb") (generator_version "2.0")',
            '  (layer "F.Cu")',
            f'  (property "Reference" "REF**" (at {ref_x:.2f} {ref_y:.2f} 0) (layer "F.SilkS") (uuid "{det_uuid(f"mod_{name}_ref")}") (effects (font (size 1.0 1.0) (thickness 0.17))))',
            f'  (property "Value" "{name}" (at 0 {val_y:.2f} 0) (layer "F.Fab") (uuid "{det_uuid(f"mod_{name}_val")}") (effects (font (size 1.0 1.0) (thickness 0.17))))',
            f'  (attr {attr})',
        ]
        if body_rect is not None:
            rx0, ry0, rx1, ry1 = body_rect
            for lyr in ("F.SilkS", "F.Fab"):
                mod_lines.append(
                    f'  (fp_rect (start {rx0:.3f} {-ry1:.3f}) (end {rx1:.3f} {-ry0:.3f}) '
                    f'(stroke (width 0.18) (type solid)) (fill none) (layer "{lyr}") '
                    f'(uuid "{det_uuid(f"mod_{name}_body_{lyr}")}"))'
                )
            mod_lines.append(
                f'  (fp_circle (center {rx0 - 0.8:.3f} {SENSOR_PITCH:.3f}) (end {rx0 - 0.5:.3f} {SENSOR_PITCH:.3f}) '
                f'(stroke (width 0.18) (type solid)) (fill solid) (layer "F.SilkS") '
                f'(uuid "{det_uuid(f"mod_{name}_pin1_silk")}"))'
            )
        for p in by_ref[ref]:
            px = round(p.lx - org_lx, 4)
            py = round(-(p.dy - org_dy), 4)
            mod_lines.append(_fmt_pad(p, px, py, None, det_uuid(f"mod_{name}_p{p.num}")).replace("    ", "  ", 1))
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
        '(kicad_symbol_lib (version 20231120) (generator "hasami_make_pcb") (generator_version "2.0")',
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
        '    (property "Value" "PinHeader_1x12_RA" (at 0 -17.78 0) (effects (font (size 1.27 1.27))))',
        '    (property "Footprint" "Hasami:Edge_TH_12_P2.54" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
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
    """電源分岐基板（65.0 x 50.0 mm、JLCPCB 2層スルーホール）の KiCad プロジェクト一式を書き出す。"""
    os.makedirs(proj_dir, exist_ok=True)
    lib_dir = os.path.join(proj_dir, "HasamiPwr.pretty")
    if os.path.isdir(lib_dir):
        shutil.rmtree(lib_dir)
    os.makedirs(lib_dir, exist_ok=True)

    # 1. .kicad_pro
    pro = {
        "board": {
            "design_settings": {
                "rules": {
                    "min_clearance": MIN_CLEARANCE,
                    "min_copper_edge_clearance": MIN_EDGE_CLEARANCE,
                    "min_hole_clearance": 0.5,
                    "min_hole_to_hole": 0.5,
                    "min_silk_clearance": 0.15,
                    "min_text_height": SILK_MIN_H,
                    "min_text_thickness": 0.15,
                    "min_through_hole_diameter": 0.3,
                    "min_track_width": W_SIG,
                    "solder_mask_clearance": 0.05,
                    "solder_mask_min_width": 0.15,
                },
            },
            "layer_presets": [],
        },
        "boards": [],
        "cvpcb": {"equivalence_files": []},
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "meta": {"filename": "power_dist.kicad_pro", "version": 1},
        "net_settings": {
            "classes": [{"clearance": MIN_CLEARANCE, "name": "Default", "track_width": 2.5}],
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

    # 2. フットプリントライブラリ + fp-lib-table（レール 6 本 + M3 固定穴）
    for name, ref, _, dy, _, _, _, _ in PWR_RAILS:
        ox = PWR_PIN_X0
        mlines = [
            f'(footprint "{name}" (version 20240108) (generator "hasami_make_pcb") (generator_version "2.0")',
            '  (layer "F.Cu")',
            f'  (property "Reference" "REF**" (at 0 -2.40 0) (layer "F.Fab") (uuid "{det_uuid(f"pmod_{name}_ref")}") (effects (font (size 1.0 1.0) (thickness 0.17))))',
            f'  (property "Value" "{name}" (at 0 2.40 0) (layer "F.Fab") (uuid "{det_uuid(f"pmod_{name}_val")}") (effects (font (size 1.0 1.0) (thickness 0.17))))',
            '  (attr through_hole)',
        ]
        for p in by_ref[ref]:
            px = round(p.lx - ox, 4)
            py = round(-(p.dy - dy), 4)
            mlines.append(_fmt_pad(p, px, py, None, det_uuid(f"pmod_{name}_p{p.num}")).replace("    ", "  ", 1))
        mlines.append(')')
        with open(os.path.join(lib_dir, f"{name}.kicad_mod"), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(mlines) + "\n")

    # M3 固定穴フットプリント
    mh_lines = [
        '(footprint "MountingHole_3.2mm_M3" (version 20240108) (generator "hasami_make_pcb") (generator_version "2.0")',
        '  (layer "F.Cu")',
        f'  (property "Reference" "H**" (at 0 -2.6 0) (layer "F.Fab") (uuid "{det_uuid("pmod_mh_ref")}") (effects (font (size 1.0 1.0) (thickness 0.17)) hide))',
        f'  (property "Value" "MountingHole_M3" (at 0 2.6 0) (layer "F.Fab") (uuid "{det_uuid("pmod_mh_val")}") (effects (font (size 1.0 1.0) (thickness 0.17)) hide))',
        '  (attr exclude_from_pos_files exclude_from_bom)',
        f'  (pad "" np_thru_hole circle (at 0 0) (size {PWR_MOUNT_DRILL:.2f} {PWR_MOUNT_DRILL:.2f}) (drill {PWR_MOUNT_DRILL:.2f}) (layers "*.Cu" "*.Mask") (uuid "{det_uuid("pmod_mh_pad")}"))',
        ')',
    ]
    with open(os.path.join(lib_dir, "MountingHole_3.2mm_M3.kicad_mod"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(mh_lines) + "\n")

    with open(os.path.join(proj_dir, "fp-lib-table"), "w", encoding="utf-8", newline="\n") as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "HasamiPwr")(type "KiCad")(uri "${KIPRJMOD}/HasamiPwr.pretty")(options "")(descr "Power dist footprints"))\n)\n')

    # 3. シンボルライブラリ + sym-lib-table + .kicad_sch
    sym_defs: list[str] = []
    for name, ref, _, _, _, _, _, _ in PWR_RAILS:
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
        f.write('(kicad_symbol_lib (version 20231120) (generator "hasami_make_pcb") (generator_version "2.0")\n')
        f.write("\n".join(sym_defs) + "\n)\n")
    with open(os.path.join(proj_dir, "sym-lib-table"), "w", encoding="utf-8", newline="\n") as f:
        f.write('(sym_lib_table\n  (version 7)\n  (lib (name "HasamiPwr")(type "KiCad")(uri "${KIPRJMOD}/HasamiPwr.kicad_sym")(options "")(descr "Power dist symbols"))\n)\n')

    sch = [
        f'(kicad_sch (version 20231120) (generator "hasami_make_pcb") (uuid "{det_uuid("pwr_sch_root")}")',
        '  (paper "A4")',
        '  (title_block',
        '    (title "Hasami Shogi Power Distribution Board (65.0 x 52.0 mm)")',
        '    (date "2026-12-07")',
        '    (rev "2.1")',
        '    (comment 1 "JLCPCB 2-layer FR-4 1.6mm; paired +12V/+5V/+3.3V and GND star bus")',
        '  )',
        '  (lib_symbols',
    ]
    for line in sym_defs:
        if line.startswith('  (symbol "'):
            line = line.replace('  (symbol "', '  (symbol "HasamiPwr:', 1)
        sch.append("  " + line)
    sch.append('  )')
    for idx, (name, ref, net, _, _, _, _, _) in enumerate(PWR_RAILS):
        col = idx // 2
        row = idx % 2
        sx = 45.72 + col * 81.28
        sy = 66.04 + row * 76.20
        n_pins = len(by_ref[ref])
        sch.extend([
            f'  (symbol (lib_id "HasamiPwr:{name}") (at {sx:.2f} {sy:.2f} 0) (unit 1) (in_bom no) (on_board yes) (dnp no)',
            f'    (uuid "{det_uuid(f"psch_{ref}")}")',
            f'    (property "Reference" "{ref}" (at {sx:.2f} {sy - 22.86:.2f} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Value" "{net}_RAIL" (at {sx:.2f} {sy + 22.86:.2f} 0) (effects (font (size 1.27 1.27))))',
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
    pk_ox, pk_oy = 116.0, 79.0

    def p_to_k(lx: float, dy: float) -> tuple[float, float]:
        return (round(pk_ox + lx, 4), round(pk_oy + (PWR_H / 2.0 - dy), 4))

    plines = [
        '(kicad_pcb (version 20240108) (generator "hasami_make_pcb") (generator_version "2.1")',
        f'  (general (thickness {PCB_T}) (legacy_teardrops no))',
        '  (paper "A4")',
        '  (title_block',
        '    (title "Hasami Shogi Power Distribution Board (65.0 x 52.0 mm)")',
        '    (date "2026-12-07")',
        '    (rev "2.1")',
        '    (comment 1 "JLCPCB 2-layer FR-4 1.6mm; paired rails + 1000uF slot + B.Cu star GND")',
        '  )',
        '  (layers (0 "F.Cu" signal) (31 "B.Cu" signal) (36 "B.SilkS" user "B.Silkscreen") (37 "F.SilkS" user "F.Silkscreen") (38 "B.Mask" user) (39 "F.Mask" user) (44 "Edge.Cuts" user) (49 "F.Fab" user))',
        '  (setup (pad_to_mask_clearance 0.05) (allow_soldermask_bridges_in_footprints no))',
    ]
    for nid, nname in enumerate(PWR_NET_NAMES):
        plines.append(f'  (net {nid} "{nname}")')
    x0, y0 = p_to_k(0.0, +PWR_H / 2.0)
    x1, y1 = p_to_k(PWR_LEN, -PWR_H / 2.0)
    for sx, sy, ex, ey, tag in [(x0, y0, x1, y0, "t"), (x1, y0, x1, y1, "r"), (x1, y1, x0, y1, "b"), (x0, y1, x0, y0, "l")]:
        plines.append(f'  (gr_line (start {sx} {sy}) (end {ex} {ey}) (stroke (width {EDGE_LINE_W}) (type solid)) (layer "Edge.Cuts") (uuid "{det_uuid(f"pedge_{tag}")}"))')

    # 表裏シルク（タイトル + 6 レール名 + 用途・1000uF ガイド）
    kx, ky = p_to_k(PWR_LEN / 2.0, +23.2)
    plines.append(_fmt_gr_text("HASAMI POWER DIST", kx, ky, "F.SilkS", det_uuid("psilk_title_f"), 1.5, 0.26))
    plines.append(_fmt_gr_text("HASAMI POWER DIST", kx, ky, "B.SilkS", det_uuid("psilk_title_b"), 1.5, 0.26))

    # 1000uF 電解コンデンサー (φ10mm) 実装円枠と極性マーク (F.SilkS)
    cx_k, cy_k = p_to_k(PWR_CAP_X, -0.04)
    plines.append(
        f'  (gr_circle (center {cx_k} {cy_k}) (end {round(cx_k + 5.3, 4)} {cy_k}) '
        f'(stroke (width 0.20) (type solid)) (fill none) (layer "F.SilkS") (uuid "{det_uuid("psilk_c1_circle")}"))'
    )
    kx_p, ky_p = p_to_k(PWR_CAP_X + 4.8, +4.8)
    plines.append(_fmt_gr_text("+", kx_p, ky_p, "F.SilkS", det_uuid("psilk_c1_plus"), 1.5, 0.26))
    kx_c, ky_c = p_to_k(PWR_CAP_X, +7.2)
    plines.append(_fmt_gr_text("1000uF", kx_c, ky_c, "F.SilkS", det_uuid("psilk_c1_lbl"), 1.1, 0.19))

    # 12V ゾーンの補助表示（DC ジャック 7.62mm 案内）
    kx_d, ky_d = p_to_k(48.0, +14.7)
    plines.append(_fmt_gr_text("7.62mm DC-IN", kx_d, ky_d, "F.SilkS", det_uuid("psilk_dc_lbl"), 1.1, 0.19))
    # 3.3V ゾーンの補助表示（0.1uF 案内）
    kx_u, ky_u = p_to_k(53.5, -14.0)
    plines.append(_fmt_gr_text("5.08mm", kx_u, ky_u, "F.SilkS", det_uuid("psilk_3v_lbl"), 1.1, 0.19))

    for name, ref, net, dy, _, _, silk_lbl, _ in PWR_RAILS:
        # 左端の大きいレール表示（x = 7.2: 基板端・固定穴・スター母線すべてから完全分離）
        kx_l, ky_l = p_to_k(7.2, dy)
        plines.append(_fmt_gr_text(silk_lbl, kx_l, ky_l, "F.SilkS", det_uuid(f"psilk_f_{ref}"), 1.6, 0.28))
        plines.append(_fmt_gr_text(silk_lbl, kx_l, ky_l, "B.SilkS", det_uuid(f"psilk_b_{ref}"), 1.6, 0.28))

        kx, ky = p_to_k(PWR_PIN_X0, dy)
        plines.extend([
            f'  (footprint "HasamiPwr:{name}" (layer "F.Cu") (at {kx} {ky})',
            f'    (uuid "{det_uuid(f"pfp_{ref}")}")',
            f'    (property "Reference" "{ref}" (at 0 -2.40 0) (layer "F.Fab") (uuid "{det_uuid(f"pfp_{ref}_ref")}") (effects (font (size 1.0 1.0) (thickness 0.17))))',
            f'    (property "Value" "{net}_RAIL" (at 0 2.40 0) (layer "F.Fab") (uuid "{det_uuid(f"pfp_{ref}_val")}") (effects (font (size 1.0 1.0) (thickness 0.17))))',
            '    (attr through_hole)',
        ])
        for p in by_ref[ref]:
            px = round(p.lx - PWR_PIN_X0, 4)
            py = round(-(p.dy - dy), 4)
            plines.append(_fmt_pad(p, px, py, PWR_NET_ID[p.net], det_uuid(f"ppad_{ref}_{p.num}")))
        plines.append('  )')

    # 四隅の M3 固定穴
    for i, (hx, hy, hd) in enumerate(pwr.mount_holes, start=1):
        kx, ky = p_to_k(hx, hy)
        plines.extend([
            f'  (footprint "HasamiPwr:MountingHole_3.2mm_M3" (layer "F.Cu") (at {kx} {ky})',
            f'    (uuid "{det_uuid(f"pfp_H{i}")}")',
            f'    (property "Reference" "H{i}" (at 0 -2.60 0) (layer "F.Fab") (uuid "{det_uuid(f"pfp_H{i}_ref")}") (effects (font (size 1.0 1.0) (thickness 0.17)) hide))',
            f'    (property "Value" "MountingHole_M3" (at 0 2.60 0) (layer "F.Fab") (uuid "{det_uuid(f"pfp_H{i}_val")}") (effects (font (size 1.0 1.0) (thickness 0.17)) hide))',
            '    (attr exclude_from_pos_files exclude_from_bom)',
            f'    (pad "" np_thru_hole circle (at 0 0) (size {hd:.2f} {hd:.2f}) (drill {hd:.2f}) (layers "*.Cu" "*.Mask") (uuid "{det_uuid(f"pmh_pad_{i}")}"))',
            '  )',
        ])

    for idx, t in enumerate(pwr.tracks):
        sx, sy = p_to_k(t.x1, t.y1)
        ex, ey = p_to_k(t.x2, t.y2)
        plines.append(
            f'  (segment (start {sx} {sy}) (end {ex} {ey}) (width {t.width:.3f}) (layer "{t.layer}") (net {PWR_NET_ID[t.net]}) (uuid "{det_uuid(f"pseg_{idx}")}"))'
        )
    plines.append(')')
    with open(os.path.join(proj_dir, "power_dist.kicad_pcb"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(plines) + "\n")


# ---------------------------------------------------------------------------
# 4. JLCPCB 用ガーバー + ドリル ZIP 出力（KiCad CLI 公式エクスポータ利用）
# ---------------------------------------------------------------------------
def find_kicad_cli() -> str | None:
    """環境内の kicad-cli 実行ファイルパスを探す。"""
    found = shutil.which("kicad-cli")
    if found:
        return found
    for candidate in (
        r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe",
        r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe",
        r"C:\Program Files\KiCad\8.0\bin\kicad-cli.exe",
    ):
        if os.path.isfile(candidate):
            return candidate
    return None


def export_jlcpcb_zip(kicad_cli: str, pcb_path: str, zip_path: str) -> list[str]:
    """KiCad CLI で JLCPCB 公式ガイド準拠のガーバー + Excellon ドリルを出力し ZIP 化する。

    準拠項目（https://jlcpcb.com/jp/help/article/instructions-for-ordering）:
      - 項目 2/3: ガーバーとドリルのみを同梱（PDF/DXF/TXT/PCB ファイルを一切混ぜない）
      - 項目 5:   --no-x2 で互換性の高い標準 RS-274X を出力
      - 項目 9:   --subtract-soldermask でパッド開口へのシルク重なりを物理除去
      - 項目 12:  外形レイヤーは .gm1 の 1 ファイルのみ（GKO/GM2 等を混在させない）
      - 項目 19:  F.Mask (.gts) と B.Mask (.gbs) を必ず同梱
      - その他 1: Excellon ドリル (.drl) を必ず同梱
    """
    os.makedirs(os.path.dirname(zip_path), exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="jlcpcb_gerber_") as tmp:
        gerber_cmd = [
            kicad_cli, "pcb", "export", "gerbers",
            "--layers", "F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts",
            "--subtract-soldermask",
            "--no-x2",
            "--output", tmp,
            pcb_path,
        ]
        subprocess.run(gerber_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        drill_cmd = [
            kicad_cli, "pcb", "export", "drill",
            "--format", "excellon",
            "--drill-origin", "absolute",
            "--excellon-zeros-format", "decimal",
            "--excellon-units", "mm",
            "--excellon-separate-th",
            "--output", tmp + os.sep,
            pcb_path,
        ]
        subprocess.run(drill_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        # 許可拡張子のみを収集（Edge_Cuts が .gm1 以外なら .gm1 に正規化）
        allowed_ext = {".gtl", ".gbl", ".gts", ".gbs", ".gto", ".gbo", ".gm1", ".drl"}
        files: list[tuple[str, str]] = []
        for fname in sorted(os.listdir(tmp)):
            fpath = os.path.join(tmp, fname)
            if not os.path.isfile(fpath):
                continue
            ext = os.path.splitext(fname)[1].lower()
            arcname = fname
            if "edge_cuts" in fname.lower() and ext != ".gm1":
                arcname = os.path.splitext(fname)[0] + ".gm1"
                ext = ".gm1"
            if ext not in allowed_ext:
                continue
            # 空の NPTH ドリルファイル（穴が 0 個）は除外し、実際に穴がある .drl のみ入れる
            if ext == ".drl":
                with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                    if not any(line.startswith("X") for line in f):
                        continue
            files.append((fpath, arcname))

        # 再現性のため固定タイムスタンプで ZIP を生成
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for fpath, arcname in files:
                zi = zipfile.ZipInfo(arcname, date_time=(2026, 12, 7, 0, 0, 0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                with open(fpath, "rb") as f:
                    zf.writestr(zi, f.read())
        return [arc for _, arc in files]


# ---------------------------------------------------------------------------
# 5. 視覚確認用 SVG（センサー全体図・拡大図・電源分岐基板図）
# ---------------------------------------------------------------------------
def _svg_y(dy: float) -> float:
    return round(PCB_H / 2.0 - dy, 3)


def write_preview_svgs(out_dir: str, board: BoardData, pwr: BoardData) -> None:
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
            f'  <rect x="0" y="0" width="{PCB_LEN}" height="{PCB_H}" fill="#14532d" stroke="#86efac" stroke-width="0.25"/>',
            # 左右受け棒（裏側、点線参考）
            f'  <rect x="{dims.BAR_X[0] - dims.BAR / 2 - dims.PCB_X0:.2f}" y="0" width="{dims.BAR}" height="{PCB_H}" fill="#ffffff" fill-opacity="0.08" stroke="#9ca3af" stroke-width="0.18" stroke-dasharray="1,1"/>',
            f'  <rect x="{dims.BAR_X[1] - dims.BAR / 2 - dims.PCB_X0:.2f}" y="0" width="{dims.BAR}" height="{PCB_H}" fill="#ffffff" fill-opacity="0.08" stroke="#9ca3af" stroke-width="0.18" stroke-dasharray="1,1"/>',
            # アクリル縁
            f'  <line x1="{dims.ACRYLIC_X0 - dims.PCB_X0:.2f}" y1="-3" x2="{dims.ACRYLIC_X0 - dims.PCB_X0:.2f}" y2="{PCB_H + 3}" stroke="#38bdf8" stroke-width="0.2" stroke-dasharray="1.5,1"/>',
            f'  <line x1="{dims.ACRYLIC_X1 - dims.PCB_X0:.2f}" y1="-3" x2="{dims.ACRYLIC_X1 - dims.PCB_X0:.2f}" y2="{PCB_H + 3}" stroke="#38bdf8" stroke-width="0.2" stroke-dasharray="1.5,1"/>',
            # LED テープ帯（銅禁止領域）
            f'  <rect x="{TAPE_X0:.2f}" y="{_svg_y(TAPE_Y1):.2f}" width="{TAPE_X1 - TAPE_X0:.2f}" height="{TAPE_Y1 - TAPE_Y0:.2f}" fill="#fbbf24" fill-opacity="0.14" stroke="#fbbf24" stroke-width="0.2" stroke-dasharray="1.5,1"/>',
            f'  <text x="{(TAPE_X0 + TAPE_X1) / 2:.1f}" y="{_svg_y(dims.TAPE_DY) + 1.0:.2f}" fill="#fde68a" font-size="2.6" text-anchor="middle">LED テープ帯（銅禁止 / Keepout） 14 LED × 16.7mm</text>',
        ]
        for c in range(dims.N + 1):
            bx = (c - 0.5) * dims.SQUARE - dims.PCB_X0
            out.append(
                f'  <line x1="{bx:.2f}" y1="0" x2="{bx:.2f}" y2="{PCB_H}" stroke="#94a3b8" stroke-width="0.2" stroke-dasharray="1,1"/>'
            )
        for t in board.tracks:
            out.append(
                f'  <line x1="{t.x1:.3f}" y1="{_svg_y(t.y1):.3f}" x2="{t.x2:.3f}" y2="{_svg_y(t.y2):.3f}" '
                f'stroke="{color_of(t.net)}" stroke-width="{t.width:.3f}" stroke-linecap="round"/>'
            )
        for p in board.pads:
            rx = p.h / 2.0 if p.shape == "oval" else 0.0
            out.append(
                f'  <rect x="{p.lx - p.w / 2:.3f}" y="{_svg_y(p.dy) - p.h / 2:.3f}" '
                f'width="{p.w:.3f}" height="{p.h:.3f}" rx="{rx:.2f}" fill="{color_of(p.net)}" stroke="#fef08a" stroke-width="0.10"/>'
            )
            if p.drill > 0:
                out.append(
                    f'  <circle cx="{p.lx:.3f}" cy="{_svg_y(p.dy):.3f}" r="{p.drill / 2:.3f}" fill="#0f172a" stroke="#e2e8f0" stroke-width="0.08"/>'
                )
            if label_pads and p.ref == "J1":
                out.append(
                    f'  <text x="-1.2" y="{_svg_y(p.dy) + 0.55:.2f}" '
                    f'fill="#e5e7eb" font-size="1.5" text-anchor="end">{p.num}:{p.net}</text>'
                )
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

    with open(os.path.join(out_dir, "sensor_row.svg"), "w", encoding="utf-8", newline="\n") as f:
        f.write(render_board_svg(-10, -5, PCB_LEN + 20, PCB_H + 10, scale=3.2, label_pads=True))

    with open(os.path.join(out_dir, "sensor_cell_detail.svg"), "w", encoding="utf-8", newline="\n") as f:
        f.write(render_board_svg(-12, -4, 108, PCB_H + 8, scale=8.0, label_pads=True))

    # 電源分岐基板プレビュー SVG（65 x 52 mm）
    pwr_colors = {"12V": "#ef4444", "5V": "#f59e0b", "3V3": "#ec4899", "GND": "#3b82f6"}
    psvg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="520" height="416" viewBox="-4 -4 {PWR_LEN + 8} {PWR_H + 8}" style="background:#111827;font-family:sans-serif">',
        f'  <rect x="0" y="0" width="{PWR_LEN}" height="{PWR_H}" fill="#14532d" stroke="#86efac" stroke-width="0.3"/>',
        f'  <text x="{PWR_LEN / 2}" y="4.2" fill="#f8fafc" font-size="2.5" font-weight="bold" text-anchor="middle">HASAMI POWER DIST (65 × 52 mm / 対向 GND スター接地)</text>',
    ]
    for t in pwr.tracks:
        y1 = round(PWR_H / 2.0 - t.y1, 3)
        y2 = round(PWR_H / 2.0 - t.y2, 3)
        op = "0.70" if t.layer == "B.Cu" else "1.0"
        psvg.append(
            f'  <line x1="{t.x1}" y1="{y1}" x2="{t.x2}" y2="{y2}" stroke="{pwr_colors[t.net]}" stroke-opacity="{op}" stroke-width="{t.width}" stroke-linecap="round"/>'
        )
    # 1000uF 外形円
    psvg.append(f'  <circle cx="{PWR_CAP_X}" cy="{round(PWR_H / 2.0 + 0.04, 2)}" r="5.3" fill="none" stroke="#f8fafc" stroke-width="0.25" stroke-dasharray="1,0.8"/>')
    psvg.append(f'  <text x="{PWR_CAP_X}" y="{round(PWR_H / 2.0 - 6.3, 2)}" fill="#fde68a" font-size="2.0" text-anchor="middle">1000µF (+上)</text>')
    for p in pwr.pads:
        py = round(PWR_H / 2.0 - p.dy, 3)
        if p.shape == "rect":
            psvg.append(f'  <rect x="{p.lx - p.w / 2:.2f}" y="{py - p.h / 2:.2f}" width="{p.w:.2f}" height="{p.h:.2f}" fill="{pwr_colors[p.net]}" stroke="#fef08a" stroke-width="0.12"/>')
        else:
            psvg.append(f'  <circle cx="{p.lx:.2f}" cy="{py:.2f}" r="{p.w / 2:.2f}" fill="{pwr_colors[p.net]}" stroke="#fef08a" stroke-width="0.12"/>')
        psvg.append(f'  <circle cx="{p.lx:.2f}" cy="{py:.2f}" r="{p.drill / 2:.2f}" fill="#0f172a"/>')
    for hx, hy, hd in pwr.mount_holes:
        py = round(PWR_H / 2.0 - hy, 3)
        psvg.append(f'  <circle cx="{hx:.2f}" cy="{py:.2f}" r="{hd / 2:.2f}" fill="#0f172a" stroke="#cbd5e1" stroke-width="0.25"/>')
    for _, _, _, dy, count, _, silk_lbl, _ in PWR_RAILS:
        py = round(PWR_H / 2.0 - dy, 3)
        psvg.append(f'  <text x="7.2" y="{py + 0.85:.2f}" fill="#ffffff" font-size="2.4" font-weight="bold" text-anchor="middle">{silk_lbl}</text>')
    psvg.append("</svg>")
    with open(os.path.join(out_dir, "power_dist.svg"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(psvg) + "\n")


def main() -> None:
    board = build_board()
    pwr = build_power_board()

    proj_dir = os.path.join(HERE, "sensor_row")
    pwr_dir = os.path.join(HERE, "power_dist")
    jlc_dir = os.path.join(HERE, "jlcpcb")
    prev_dir = os.path.join(HERE, "preview")
    os.makedirs(proj_dir, exist_ok=True)
    os.makedirs(pwr_dir, exist_ok=True)
    os.makedirs(jlc_dir, exist_ok=True)
    os.makedirs(prev_dir, exist_ok=True)

    # KiCad プロジェクト一式
    sensor_pcb_path = os.path.join(proj_dir, "sensor_row.kicad_pcb")
    power_pcb_path = os.path.join(pwr_dir, "power_dist.kicad_pcb")
    write_kicad_pro(os.path.join(proj_dir, "sensor_row.kicad_pro"))
    write_kicad_sch(os.path.join(proj_dir, "sensor_row.kicad_sch"))
    write_kicad_pcb(sensor_pcb_path, board)
    write_kicad_fp_lib(proj_dir, board)
    write_kicad_sym_lib(proj_dir)
    write_power_kicad_project(pwr_dir, pwr)

    # 確認用 SVG
    write_preview_svgs(prev_dir, board, pwr)

    # JLCPCB 用ガーバー + ドリル ZIP（KiCad CLI が利用可能なら自動生成）
    kicad_cli = find_kicad_cli()
    zip_info = "skipped (kicad-cli not found)"
    if kicad_cli:
        sr_zip = os.path.join(jlc_dir, "sensor_row_jlcpcb.zip")
        pd_zip = os.path.join(jlc_dir, "power_dist_jlcpcb.zip")
        sr_files = export_jlcpcb_zip(kicad_cli, sensor_pcb_path, sr_zip)
        pd_files = export_jlcpcb_zip(kicad_cli, power_pcb_path, pd_zip)
        zip_info = f"sensor_row({len(sr_files)} files), power_dist({len(pd_files)} files)"

    print(f"生成完了: sensor_row(pads={len(board.pads)}, segs={len(board.tracks)}), power_dist(pads={len(pwr.pads)}, segs={len(pwr.tracks)})")
    print(f"  KiCad:  {proj_dir}, {pwr_dir}")
    print(f"  JLCPCB: {jlc_dir} -> {zip_info}")
    print(f"  SVG:    {prev_dir}")


if __name__ == "__main__":
    main()
