"""センサー基板・電源分岐基板の自動 DRC・電気接続・dims.py 整合・JLCPCB 準拠検証テスト。

実行方法:
    python -m pytest hardware/pcb -q
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import zipfile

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
# 1. デザインルール（全銅オブジェクト間のクリアランス・線幅・外形距離）
# ---------------------------------------------------------------------------
def test_min_clearance_all_pairs(board: pcb.BoardData):
    """異なるネットの全パッド・全配線間で銅縁間距離 >= 0.60mm（JLCPCB マスクブリッジ >= 0.254mm も満足）を検証。"""
    min_gap = float("inf")
    worst = ""

    for i, a in enumerate(board.pads):
        ra = pad_rect(a)
        for b in board.pads[i + 1:]:
            if a.net == b.net:
                continue
            gap = rect_to_rect_dist(*ra, *pad_rect(b))
            if gap < min_gap:
                min_gap = gap
                worst = f"pad {a.ref}.{a.num}({a.net}) - {b.ref}.{b.num}({b.net})"
            assert gap >= pcb.MIN_CLEARANCE - 1e-4, f"{a.ref}.{a.num} vs {b.ref}.{b.num}: gap={gap:.3f}mm"

    for p in board.pads:
        rp = pad_rect(p)
        for t in board.tracks:
            if p.net == t.net:
                continue
            gap = seg_to_rect_dist(t.x1, t.y1, t.x2, t.y2, *rp) - t.width / 2.0
            if gap < min_gap:
                min_gap = gap
                worst = f"pad {p.ref}.{p.num}({p.net}) - track({t.net})"
            assert gap >= pcb.MIN_CLEARANCE - 1e-4, f"pad {p.ref}.{p.num} vs track({t.net}): gap={gap:.3f}mm"

    for i, t1 in enumerate(board.tracks):
        for t2 in board.tracks[i + 1:]:
            if t1.net == t2.net or t1.layer != t2.layer:
                continue
            gap = seg_to_seg_dist(t1, t2) - (t1.width + t2.width) / 2.0
            if gap < min_gap:
                min_gap = gap
                worst = f"track({t1.net}) - track({t2.net})"
            assert gap >= pcb.MIN_CLEARANCE - 1e-4, f"track({t1.net}) vs track({t2.net}): gap={gap:.3f}mm"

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


def test_through_holes_clear_support_bars_and_magnet(board: pcb.BoardData):
    """J1/J2 スルーホールが左右受け棒の外側にあり、マス上（U1..U7）は完全フラット（SMD）であること。"""
    bar_l_out = (dims.BAR_X[0] - dims.BAR / 2.0) - dims.PCB_X0   # 7.5mm
    bar_r_out = (dims.BAR_X[1] + dims.BAR / 2.0) - dims.PCB_X0   # 286.5mm
    for p in board.pads:
        x0, _, x1, _ = pad_rect(p)
        if p.ref == "J1":
            assert p.pad_type == "thru_hole" and p.drill == pcb.J1_DRILL
            assert x1 < bar_l_out - 1.0, f"J1 パッドが左受け棒に干渉: x1={x1:.2f} >= {bar_l_out:.2f}"
        elif p.ref == "J2":
            assert p.pad_type == "thru_hole" and p.drill == pcb.J2_DRILL
            assert x0 > bar_r_out + 1.0, f"J2 パッドが右受け棒に干渉: x0={x0:.2f} <= {bar_r_out:.2f}"
        else:
            # センサー U1..U7・LED テープパッドは表面 SMD（裏面突起 0.0mm で電磁石干渉ゼロ）
            assert p.pad_type == "smd" and p.drill == 0.0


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
# 3. 盤全体寸法（dims.py）と電源分岐基板の整合性
# ---------------------------------------------------------------------------
def test_alignment_with_board_dims(board: pcb.BoardData):
    """マス中心・アクリル縁・仕切りリム/列壁との位置関係を検証。"""
    assert len(board.sensor_centers) == dims.N
    for c, lx, dy in board.sensor_centers:
        assert abs((lx + dims.PCB_X0) - c * dims.SQUARE) < 1e-6
        assert abs(dy) < 1e-6

    acr_l = dims.ACRYLIC_X0 - dims.PCB_X0
    acr_r = dims.ACRYLIC_X1 - dims.PCB_X0
    rim_l_in = acr_l + dims.RIM
    rim_r_in = acr_r - dims.RIM
    wall_l_out = (dims.BOARD_X0 - dims.PCB_X0) - dims.WALL / 2.0
    wall_r_out = (dims.BOARD_X1 - dims.PCB_X0) + dims.WALL / 2.0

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


def test_power_dist_board_drc_and_dims():
    """電源分岐基板（65x52mm）が 50x50 以上・100x100 以内で十分な絶縁間隔を持つことを検証。"""
    assert 50.0 <= pcb.PWR_LEN <= 100.0
    assert 50.0 <= pcb.PWR_H <= 100.0

    pwr = pcb.build_power_board()
    assert {p.net for p in pwr.pads} == {"12V", "5V", "3V3", "GND"}
    assert len(pwr.pads) == 66   # (8+8) + (13+13) + (12+12)
    assert len(pwr.mount_holes) == 4
    assert all(p.pad_type == "thru_hole" and p.drill == pcb.PWR_DRILL for p in pwr.pads)

    # 異ネット間クリアランス >= 3.0mm（対向 5.08mm ペアでも銅縁間 3.28mm、スター母線とも >= 1.2mm）
    for i, a in enumerate(pwr.pads):
        for b in pwr.pads[i + 1:]:
            if a.net != b.net:
                assert rect_to_rect_dist(*pad_rect(a), *pad_rect(b)) >= 3.0
    for i, t1 in enumerate(pwr.tracks):
        for t2 in pwr.tracks[i + 1:]:
            if t1.net != t2.net and t1.layer == t2.layer:
                assert seg_to_seg_dist(t1, t2) - (t1.width + t2.width) / 2.0 >= 3.0

    # 外形クリアランス >= 2.0mm
    half_h = pcb.PWR_H / 2.0
    for p in pwr.pads:
        x0, y0, x1, y1 = pad_rect(p)
        assert x0 >= 2.0 and x1 <= pcb.PWR_LEN - 2.0
        assert y0 >= -half_h + 2.0 and y1 <= half_h - 2.0


# ---------------------------------------------------------------------------
# 4. 生成された KiCad ファイル & JLCPCB「ご注文方法」完全準拠チェック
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


@pytest.mark.parametrize(
    "proj_name,pcb_rel,sch_rel,pro_rel",
    [
        ("sensor_row", "sensor_row/sensor_row.kicad_pcb", "sensor_row/sensor_row.kicad_sch", "sensor_row/sensor_row.kicad_pro"),
        ("power_dist", "power_dist/power_dist.kicad_pcb", "power_dist/power_dist.kicad_sch", "power_dist/power_dist.kicad_pro"),
    ],
)
def test_kicad_files_and_silk_spec(proj_name: str, pcb_rel: str, sch_rel: str, pro_rel: str):
    """KiCad プロジェクトの構文・JLCPCB 項目 9（シルク高さ>=1.0mm, 線幅>=0.15mm）を検証。"""
    with open(os.path.join(HERE, pro_rel), encoding="utf-8") as f:
        pro = json.load(f)
    assert pro["board"]["design_settings"]["rules"]["min_clearance"] == pcb.MIN_CLEARANCE

    for rel in (sch_rel, pcb_rel):
        with open(os.path.join(HERE, rel), encoding="utf-8") as f:
            txt = f.read()
        assert _balanced_sexpr(txt), f"S 式のカッコ不一致: {rel}"

    with open(os.path.join(HERE, pcb_rel), encoding="utf-8") as f:
        pcb_txt = f.read()
    # JLCPCB 項目 9: すべてのシルク文字の高さ >= 1.0mm・線幅 >= 0.15mm
    for m in re.finditer(r'\(layer "[FB]\.SilkS"\).*?\(font \(size ([\d.]+) ([\d.]+)\) \(thickness ([\d.]+)\)\)', pcb_txt):
        w, h, t = float(m.group(1)), float(m.group(2)), float(m.group(3))
        assert w >= 1.0 - 1e-6 and h >= 1.0 - 1e-6, f"{proj_name}: シルク文字高さ不足 {w}x{h}"
        assert t >= 0.15 - 1e-6, f"{proj_name}: シルク線幅不足 {t}"
    # JLCPCB 項目 17: 外形線幅 0.15mm
    edge_lines = re.findall(r'\(gr_line.*?\(stroke \(width ([\d.]+)\).*?\(layer "Edge\.Cuts"\)', pcb_txt)
    assert len(edge_lines) == 4
    assert all(abs(float(w) - 0.15) < 1e-6 for w in edge_lines)


@pytest.mark.parametrize(
    "zip_name,exp_w,exp_h,exp_pth_holes,exp_npth_holes",
    [
        ("sensor_row_jlcpcb.zip", pcb.PCB_LEN, pcb.PCB_H, 15, 0),
        ("power_dist_jlcpcb.zip", pcb.PWR_LEN, pcb.PWR_H, 66, 4),
    ],
)
def test_jlcpcb_zip_ordering_instructions_compliance(
    zip_name: str, exp_w: float, exp_h: float, exp_pth_holes: int, exp_npth_holes: int
):
    """JLCPCB ご注文方法（全必須レイヤー・不要ファイル禁止・外形 0.15mm・マスク非空・穴座標）を検証。"""
    zpath = os.path.join(HERE, "jlcpcb", zip_name)
    assert os.path.exists(zpath), f"JLCPCB ZIP 未生成: {zpath}"

    with zipfile.ZipFile(zpath, "r") as zf:
        names = zf.namelist()
        exts = {os.path.splitext(n)[1].lower() for n in names}
        # 項目 2/3: 許可拡張子（ガーバー + ドリル）のみ、PDF/DXF/TXT/KiCad 等が混ざらないこと
        allowed = {".gtl", ".gbl", ".gts", ".gbs", ".gto", ".gbo", ".gm1", ".drl"}
        assert exts.issubset(allowed), f"不要ファイル混入: {names}"
        # 項目 12: 外形は .gm1 単独（GKO/GM2 等が混在しない）
        gm1_files = [n for n in names if n.lower().endswith(".gm1")]
        assert len(gm1_files) == 1
        # 項目 19: ソルダーマスク表裏 (.gts / .gbs) と銅・シルクが揃い、マスクが開口を持つこと
        for req_ext in (".gtl", ".gbl", ".gts", ".gbs", ".gto", ".gbo", ".gm1", ".drl"):
            assert any(n.lower().endswith(req_ext) for n in names), f"必須レイヤー欠落 ({req_ext}): {names}"
        for mask_ext in (".gts", ".gbs"):
            mfile = next(n for n in names if n.lower().endswith(mask_ext))
            mtxt = zf.read(mfile).decode("utf-8", errors="ignore")
            assert "D03*" in mtxt, f"ソルダーマスクが空です: {mfile}"

        # 項目 17 & 寸法確認: .gm1 の線幅 0.15mm・外形寸法一致
        gm1_txt = zf.read(gm1_files[0]).decode("utf-8", errors="ignore")
        assert "%ADD10C,0.150000*%" in gm1_txt
        xs = [int(m) / 1e6 for m in re.findall(r"X(-?\d+)Y-?\d+D0[12]\*", gm1_txt)]
        ys = [int(m) / 1e6 for m in re.findall(r"X-?\d+Y(-?\d+)D0[12]\*", gm1_txt)]
        assert abs((max(xs) - min(xs)) - exp_w) < 0.01
        assert abs((max(ys) - min(ys)) - exp_h) < 0.01

        # その他 1: ドリルファイル（PTH / NPTH）の穴数が設計と完全一致
        pth_files = [n for n in names if n.lower().endswith("-pth.drl")]
        assert len(pth_files) == 1
        pth_hits = [ln for ln in zf.read(pth_files[0]).decode("utf-8").splitlines() if ln.startswith("X")]
        assert len(pth_hits) == exp_pth_holes

        npth_files = [n for n in names if n.lower().endswith("-npth.drl")]
        if exp_npth_holes > 0:
            assert len(npth_files) == 1
            npth_hits = [ln for ln in zf.read(npth_files[0]).decode("utf-8").splitlines() if ln.startswith("X")]
            assert len(npth_hits) == exp_npth_holes
        else:
            assert len(npth_files) == 0
