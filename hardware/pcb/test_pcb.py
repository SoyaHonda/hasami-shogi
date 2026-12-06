"""センサー基板の自動 DRC・電気接続・dims.py 整合・出力ファイル検証テスト。

実行方法:
    python -m pytest hardware/pcb -q
"""
from __future__ import annotations

import json
import math
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD_DIR = os.path.normpath(os.path.join(HERE, "..", "board"))
sys.path.insert(0, HERE)
sys.path.insert(0, BOARD_DIR)

import dims  # noqa: E402
import make_pcb as pcb  # noqa: E402


# ---------------------------------------------------------------------------
# 2D 幾何学ヘルパー（厳密な銅縁間クリアランス計算用）
# ---------------------------------------------------------------------------
def _point_to_seg_dist(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _orient(ax: float, ay: float, bx: float, by: float, cx: float, cy: float) -> float:
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def _on_seg(ax: float, ay: float, bx: float, by: float, px: float, py: float) -> bool:
    return (
        min(ax, bx) - 1e-9 <= px <= max(ax, bx) + 1e-9
        and min(ay, by) - 1e-9 <= py <= max(ay, by) + 1e-9
    )


def _segs_intersect(a1: tuple[float, float], a2: tuple[float, float], b1: tuple[float, float], b2: tuple[float, float]) -> bool:
    o1 = _orient(*a1, *a2, *b1)
    o2 = _orient(*a1, *a2, *b2)
    o3 = _orient(*b1, *b2, *a1)
    o4 = _orient(*b1, *b2, *a2)
    if (o1 > 0) != (o2 > 0) and (o3 > 0) != (o4 > 0):
        return True
    if abs(o1) < 1e-9 and _on_seg(*a1, *a2, *b1):
        return True
    if abs(o2) < 1e-9 and _on_seg(*a1, *a2, *b2):
        return True
    if abs(o3) < 1e-9 and _on_seg(*b1, *b2, *a1):
        return True
    if abs(o4) < 1e-9 and _on_seg(*b1, *b2, *a2):
        return True
    return False


def seg_to_seg_dist(t1: pcb.Track, t2: pcb.Track) -> float:
    """2 本の線分の中心線間距離。"""
    a1, a2 = (t1.x1, t1.y1), (t1.x2, t1.y2)
    b1, b2 = (t2.x1, t2.y1), (t2.x2, t2.y2)
    if _segs_intersect(a1, a2, b1, b2):
        return 0.0
    return min(
        _point_to_seg_dist(*a1, *b1, *b2),
        _point_to_seg_dist(*a2, *b1, *b2),
        _point_to_seg_dist(*b1, *a1, *a2),
        _point_to_seg_dist(*b2, *a1, *a2),
    )


def rect_to_rect_dist(rx0: float, ry0: float, rx1: float, ry1: float, sx0: float, sy0: float, sx1: float, sy1: float) -> float:
    """2 つの軸平行矩形間の最短距離。"""
    dx = max(0.0, max(rx0 - sx1, sx0 - rx1))
    dy = max(0.0, max(ry0 - sy1, sy0 - ry1))
    return math.hypot(dx, dy)


def seg_to_rect_dist(x1: float, y1: float, x2: float, y2: float, rx0: float, ry0: float, rx1: float, ry1: float) -> float:
    """線分と軸平行矩形の最短距離。"""
    # 端点が矩形内なら 0
    for px, py in ((x1, y1), (x2, y2)):
        if rx0 <= px <= rx1 and ry0 <= py <= ry1:
            return 0.0
    edges = [
        ((rx0, ry0), (rx1, ry0)),
        ((rx1, ry0), (rx1, ry1)),
        ((rx1, ry1), (rx0, ry1)),
        ((rx0, ry1), (rx0, ry0)),
    ]
    for e1, e2 in edges:
        if _segs_intersect((x1, y1), (x2, y2), e1, e2):
            return 0.0
    best = float("inf")
    for cx, cy in ((rx0, ry0), (rx1, ry0), (rx1, ry1), (rx0, ry1)):
        best = min(best, _point_to_seg_dist(cx, cy, x1, y1, x2, y2))
    for px, py in ((x1, y1), (x2, y2)):
        dx = max(0.0, max(rx0 - px, px - rx1))
        dy = max(0.0, max(ry0 - py, py - ry1))
        best = min(best, math.hypot(dx, dy))
    return best


def pad_rect(p: pcb.Pad) -> tuple[float, float, float, float]:
    return (p.lx - p.w / 2.0, p.dy - p.h / 2.0, p.lx + p.w / 2.0, p.dy + p.h / 2.0)


@pytest.fixture(scope="module")
def board() -> pcb.BoardData:
    return pcb.build_board()


# ---------------------------------------------------------------------------
# 1. LPKF デザインルール（全銅オブジェクト間のクリアランス・線幅・外形距離）
# ---------------------------------------------------------------------------
def test_lpkf_min_clearance_all_pairs(board: pcb.BoardData):
    """異なるネットの全パッド・全配線間で銅縁間距離 >= 0.60mm を厳密検証。"""
    min_gap = float("inf")
    worst = ""

    # パッド vs パッド
    for i, a in enumerate(board.pads):
        ra = pad_rect(a)
        for b in board.pads[i + 1:]:
            if a.net == b.net:
                continue
            gap = rect_to_rect_dist(*ra, *pad_rect(b))
            if gap < min_gap:
                min_gap = gap
                worst = f"pad {a.ref}.{a.num}({a.net}) - {b.ref}.{b.num}({b.net})"
            assert gap >= pcb.MIN_CLEARANCE - 1e-4, f"{a.ref}.{a.num}({a.net}) vs {b.ref}.{b.num}({b.net}): gap={gap:.3f}mm"

    # パッド vs 配線
    for p in board.pads:
        rp = pad_rect(p)
        for t in board.tracks:
            if p.net == t.net:
                continue
            gap = seg_to_rect_dist(t.x1, t.y1, t.x2, t.y2, *rp) - t.width / 2.0
            if gap < min_gap:
                min_gap = gap
                worst = f"pad {p.ref}.{p.num}({p.net}) - track({t.net})"
            assert gap >= pcb.MIN_CLEARANCE - 1e-4, f"pad {p.ref}.{p.num}({p.net}) vs track({t.net}): gap={gap:.3f}mm"

    # 配線 vs 配線
    for i, t1 in enumerate(board.tracks):
        for t2 in board.tracks[i + 1:]:
            if t1.net == t2.net:
                continue
            gap = seg_to_seg_dist(t1, t2) - (t1.width + t2.width) / 2.0
            if gap < min_gap:
                min_gap = gap
                worst = f"track({t1.net}) - track({t2.net})"
            assert gap >= pcb.MIN_CLEARANCE - 1e-4, (
                f"track({t1.net}) [{t1.x1},{t1.y1}]-[{t1.x2},{t1.y2}] vs "
                f"track({t2.net}) [{t2.x1},{t2.y1}]-[{t2.x2},{t2.y2}]: gap={gap:.3f}mm"
            )

    assert min_gap >= pcb.MIN_CLEARANCE - 1e-4, f"最小間隔不足: {min_gap:.3f}mm ({worst})"


def test_track_widths_and_edge_clearance(board: pcb.BoardData):
    """線幅と基板外形からの銅クリアランス >= 0.50mm を検証。"""
    half_h = pcb.PCB_H / 2.0
    m = pcb.MIN_EDGE_CLEARANCE - 1e-4
    for t in board.tracks:
        assert t.width >= pcb.W_SIG - 1e-6
        if t.net in ("3V3", "GND_S"):
            assert t.width >= pcb.W_PWR - 1e-6
        if t.net in ("LED_A", "LED_B", "LED_RA", "LED_RB"):
            assert t.width >= pcb.W_LED_PWR - 1e-6
        r = t.width / 2.0
        for x, y in ((t.x1, t.y1), (t.x2, t.y2)):
            assert x - r >= m and x + r <= pcb.PCB_LEN - m
            assert y - r >= -half_h + m and y + r <= half_h - m
    for p in board.pads:
        x0, y0, x1, y1 = pad_rect(p)
        assert x0 >= m and x1 <= pcb.PCB_LEN - m
        assert y0 >= -half_h + m and y1 <= half_h - m


def test_led_tape_keepout_has_no_copper(board: pcb.BoardData):
    """LED テープ直下（TAPE_X0..TAPE_X1, TAPE_Y0..TAPE_Y1）に銅パターンが無いことを検証。"""
    kx0, ky0, kx1, ky1 = pcb.TAPE_X0, pcb.TAPE_Y0, pcb.TAPE_X1, pcb.TAPE_Y1
    for p in board.pads:
        d = rect_to_rect_dist(*pad_rect(p), kx0, ky0, kx1, ky1)
        assert d >= pcb.MIN_CLEARANCE - 1e-4, f"pad {p.ref}.{p.num} が LED 帯に近い: {d:.3f}mm"
    for t in board.tracks:
        d = seg_to_rect_dist(t.x1, t.y1, t.x2, t.y2, kx0, ky0, kx1, ky1) - t.width / 2.0
        assert d >= pcb.MIN_CLEARANCE - 1e-4, f"track({t.net}) が LED 帯に近い: {d:.3f}mm"


def test_no_floating_copper_under_sensor_leads():
    """LPKF 0.6mm アイソレーションで 3V3-GND 間とパッド間に浮き銅が残らず、パッドが本体際まであること。"""
    # 3V3 と GND_S の隙間 <= 2 * 0.60mm なら両側のアイソレーション削りで間の銅が完全に消える
    pwr_gap = pcb.SENSOR_PITCH - pcb.W_PWR
    assert pcb.MIN_CLEARANCE <= pwr_gap <= 2.0 * pcb.MIN_CLEARANCE - 1e-4
    # センサーパッド間の隙間も同様
    pad_gap = pcb.SENSOR_PITCH - pcb.SENSOR_PAD_H
    assert pcb.MIN_CLEARANCE <= pad_gap <= 2.0 * pcb.MIN_CLEARANCE - 1e-4
    # パッド左端がセンサー本体端（+1.575mm）から 0.5mm 以内に迫っていること
    body_right = pcb.SENSOR_BODY_X / 2.0
    assert pcb.SENSOR_PAD_X0 - body_right <= 0.50 + 1e-6


# ---------------------------------------------------------------------------
# 2. 電気的接続性（全ネット断線ゼロ・センサー GND と LED GND 分離）
# ---------------------------------------------------------------------------
def test_electrical_connectivity(board: pcb.BoardData):
    """各ネットの全パッドが同ネットの配線で 1 つの連結成分になっていることを検証。"""
    nets = {p.net for p in board.pads}
    expected_nets = {
        "3V3", "GND_S",
        "OUT0", "OUT1", "OUT2", "OUT3", "OUT4", "OUT5", "OUT6",
        "LED_A", "LED_D", "LED_B",
        "LED_RA", "LED_RD", "LED_RB",
    }
    assert nets == expected_nets

    for net in sorted(nets):
        npads = [p for p in board.pads if p.net == net]
        ntracks = [t for t in board.tracks if t.net == net]
        assert len(npads) >= 2, f"ネット {net} のパッド数が不足"

        # グラフ頂点: 0..len(npads)-1 がパッド、len(npads).. が線分
        n = len(npads) + len(ntracks)
        adj: list[list[int]] = [[] for _ in range(n)]
        for i, p in enumerate(npads):
            rp = pad_rect(p)
            for j, t in enumerate(ntracks):
                if seg_to_rect_dist(t.x1, t.y1, t.x2, t.y2, *rp) <= t.width / 2.0 + 1e-4:
                    adj[i].append(len(npads) + j)
                    adj[len(npads) + j].append(i)
        for i, t1 in enumerate(ntracks):
            for j in range(i + 1, len(ntracks)):
                t2 = ntracks[j]
                if seg_to_seg_dist(t1, t2) <= 1e-3:
                    adj[len(npads) + i].append(len(npads) + j)
                    adj[len(npads) + j].append(len(npads) + i)

        seen = {0}
        stack = [0]
        while stack:
            u = stack.pop()
            for v in adj[u]:
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        for i, p in enumerate(npads):
            assert i in seen, f"ネット {net} のパッド {p.ref}.{p.num} が未接続"


# ---------------------------------------------------------------------------
# 3. 盤全体寸法（dims.py）と 200x300 生基板パネルの整合性
# ---------------------------------------------------------------------------
def test_alignment_with_board_dims(board: pcb.BoardData):
    """マス中心・アクリル縁・仕切りリム/列壁との位置関係を検証。"""
    # センサー中心が盤のマス中心に一致
    assert len(board.sensor_centers) == dims.N
    for c, lx, dy in board.sensor_centers:
        assert abs((lx + dims.PCB_X0) - c * dims.SQUARE) < 1e-6
        assert abs(dy) < 1e-6

    acr_l = dims.ACRYLIC_X0 - dims.PCB_X0   # 13.4
    acr_r = dims.ACRYLIC_X1 - dims.PCB_X0   # 266.4
    rim_l_in = acr_l + dims.RIM             # 17.4
    rim_r_in = acr_r - dims.RIM             # 262.4
    wall_l_out = (dims.BOARD_X0 - dims.PCB_X0) - dims.WALL / 2.0  # 22.55
    wall_r_out = (dims.BOARD_X1 - dims.PCB_X0) + dims.WALL / 2.0  # 257.25

    for p in board.pads:
        x0, _, x1, _ = pad_rect(p)
        if p.ref == "J1":
            assert x1 < acr_l - 1.0, "J1 がアクリル縁の下に入っている"
        elif p.ref == "J2":
            assert x0 > acr_r + 1.0, "J2 がアクリル縁の下に入っている"
        elif p.ref == "J_LED_L":
            assert x0 > rim_l_in + 0.5 and x1 < wall_l_out - 0.3, "J_LED_L がリムまたは列壁に掛かる"
        elif p.ref == "J_LED_R":
            assert x0 > wall_r_out + 0.3 and x1 < rim_r_in - 0.5, "J_LED_R が列壁またはリムに掛かる"


def test_panels_fit_stock_and_lpkf():
    """200x300mm 生基板 2 枚が LPKF 加工範囲（229x305mm）に収まり、計 7+2+1 枚取れること。"""
    assert pcb.STOCK_Y <= 229.0 and pcb.STOCK_X <= 305.0
    p1, p2 = pcb.panel_layouts()
    assert len(p1) == 5
    assert sum(1 for k, _, _, _, _ in p2 if k == "sensor") == 2
    assert sum(1 for k, _, _, _, _ in p2 if k == "reserve") == 2
    assert sum(1 for k, _, _, _, _ in p2 if k == "power") == 1

    # 1枚目: 重なりなし・枠内
    assert p1[0] >= 5.0
    assert p1[-1] + pcb.PCB_H <= pcb.STOCK_Y - 5.0
    for a, b in zip(p1, p1[1:]):
        assert b - (a + pcb.PCB_H) >= pcb.PANEL_GAP - 1e-6

    # 2枚目: 重なりなし・枠内
    assert p2[0][2] >= 5.0
    assert p2[-1][2] + p2[-1][3] <= pcb.STOCK_Y - 5.0
    for (_, _, y0, h0, w0), (_, _, y1, _, _) in zip(p2, p2[1:]):
        assert w0 <= pcb.PCB_LEN + 1e-6
        assert y1 - (y0 + h0) >= pcb.PANEL_GAP - 1e-6


def test_power_dist_board_drc_and_files():
    """電源分岐基板（22x180mm）のクリアランス（>=4.0mm）・外形・生成ファイルを検証。"""
    pwr = pcb.build_power_board()
    assert {p.net for p in pwr.pads} == {"12V", "5V", "3V3", "GND"}
    # 異ネット間クリアランス（大きく 4.0mm 以上）
    for i, a in enumerate(pwr.pads):
        for b in pwr.pads[i + 1:]:
            if a.net != b.net:
                assert rect_to_rect_dist(*pad_rect(a), *pad_rect(b)) >= 4.0
    for i, t1 in enumerate(pwr.tracks):
        for t2 in pwr.tracks[i + 1:]:
            if t1.net != t2.net:
                assert seg_to_seg_dist(t1, t2) - (t1.width + t2.width) / 2.0 >= 4.0
    # 外形クリアランス >= 2.0mm
    half_h = pcb.PWR_H / 2.0
    for p in pwr.pads:
        x0, y0, x1, y1 = pad_rect(p)
        assert x0 >= 2.0 and x1 <= pcb.PWR_LEN - 2.0
        assert y0 >= -half_h + 2.0 and y1 <= half_h - 2.0
    # KiCad・ガーバー生成チェック
    for rel in (
        os.path.join("power_dist", "power_dist.kicad_pro"),
        os.path.join("power_dist", "power_dist.kicad_sch"),
        os.path.join("power_dist", "power_dist.kicad_pcb"),
        os.path.join("gerber", "power_dist-F_Cu.gbr"),
        os.path.join("gerber", "power_dist-Edge_Cuts.gbr"),
    ):
        assert os.path.exists(os.path.join(HERE, rel)), f"未生成: {rel}"
    for rel in (
        os.path.join("power_dist", "power_dist.kicad_sch"),
        os.path.join("power_dist", "power_dist.kicad_pcb"),
    ):
        with open(os.path.join(HERE, rel), encoding="utf-8") as f:
            assert _balanced_sexpr(f.read()), f"S 式のカッコ不一致: {rel}"


# ---------------------------------------------------------------------------
# 4. 生成された KiCad ファイル & ガーバーファイルの構文・整合性チェック
# ---------------------------------------------------------------------------
def _balanced_sexpr(text: str) -> bool:
    depth = 0
    in_str = False
    esc = False
    for ch in text:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth < 0:
                    return False
    return depth == 0 and not in_str


def test_generated_kicad_and_gerber_files(board: pcb.BoardData):
    """生成済みの KiCad プロジェクトとガーバーが存在し構文・件数が正しいこと。"""
    pro_path = os.path.join(HERE, "sensor_row", "sensor_row.kicad_pro")
    sch_path = os.path.join(HERE, "sensor_row", "sensor_row.kicad_sch")
    pcb_path = os.path.join(HERE, "sensor_row", "sensor_row.kicad_pcb")

    with open(pro_path, encoding="utf-8") as f:
        pro = json.load(f)
    assert pro["board"]["design_settings"]["rules"]["min_clearance"] == pcb.MIN_CLEARANCE

    for p in (sch_path, pcb_path):
        with open(p, encoding="utf-8") as f:
            txt = f.read()
        assert _balanced_sexpr(txt), f"S 式のカッコ不一致: {p}"

    with open(pcb_path, encoding="utf-8") as f:
        pcb_txt = f.read()
    assert pcb_txt.count("(pad ") == len(board.pads)
    assert pcb_txt.count("(segment ") == len(board.tracks)
    assert "LED_TAPE_KEEPOUT" in pcb_txt

    gerb_dir = os.path.join(HERE, "gerber")
    expected_gerbers = [
        "sensor_row-F_Cu.gbr",
        "sensor_row-Edge_Cuts.gbr",
        "panel1_5rows-F_Cu.gbr",
        "panel1_5rows-Edge_Cuts.gbr",
        "panel2_2rows_2res-F_Cu.gbr",
        "panel2_2rows_2res-Edge_Cuts.gbr",
    ]
    for name in expected_gerbers:
        path = os.path.join(gerb_dir, name)
        assert os.path.exists(path), f"ガーバー未生成: {name}"
        with open(path, encoding="utf-8") as f:
            g = f.read()
        assert "%MOMM*%" in g and "M02*" in g
        if name == "sensor_row-F_Cu.gbr":
            assert len(re.findall(r"D03\*", g)) == len(board.pads)
            assert len(re.findall(r"D01\*", g)) == len(board.tracks)
