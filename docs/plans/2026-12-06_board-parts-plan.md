# 盤全体の部品（STL・レーザー・ファーム）実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 盤全体の設計（`docs/plans/2026-12-06_board-design.md`）から、③の実験室で刷る STL、レーザーで彫る・切るデータ、ホームセンターで切ってもらう寸法と台への取り付け位置の表、LED を 1 マス 2 個にするファームの変更を作る。

**Architecture:** 1マス試作（`hardware/rig/make_parts.py`）と同じく、manifold3d で部品を組み立てて STL を書き出す Python のスクリプトを `hardware/board/` に新しく作る。寸法は `dims.py` の 1 か所に集め、部品ごとの関数を `parts.py`、盤の座標への配置を `assembly.py` に置き、`make_board.py` が刷る向きに回して STL とレーザーの SVG を書く。pytest の**共通の関門**（Task 1）が、`make_board.PARTS` に登録したすべての部品について、刷る向きで「水密」「ひとつながり」「台に収まる」「サポートの要る天井がない」を機械的に確かめる。**組み上げの関門**（Task 6）が、動く範囲の 5 か所で、置いたすべての部品のすべての組み合わせがぶつからないことを確かめる。部品を足すたびに、この 2 つが自動で効く。

**Tech Stack:** Python 3.10、manifold3d、trimesh（`contains` に rtree、`split` に scipy）、numpy、pytest。ファームは C++（PlatformIO、Unity のテスト）。

**Spec:** `docs/plans/2026-12-06_board-design.md`

**この計画に含めないもの:** センサーの基板（KiCad の回路・配線・外形）、`HALL_MAP` のチャンネル番号（基板の配線で決まる）、連続通電の上限（ファーム）。どれもロードマップ②の残りとして、別の計画で扱う。

## Global Constraints

- 単位は mm。座標は設計の文書と同じ: マス (r, c) の中心が x = c × 33.3、y = r × 33.3。z は台（底板）の上の面が 0。
- プリンターは AFINIA H+1 の 1 台。台は 255 × 205（`BED`）。
- 材料は ABS、積層 0.3。**どの部品もサポートなしで刷れる向きと形にする**。共通の関門で、刷る向きの部品に「下を向いた水平の面（天井）」が台から 0.3 より上に合計 120 mm² 以上あれば落とす（`OVERHANG_MAX`）。横向きの丸い穴は、96 角形の頂点が真上に来るので天井に数えない。箱の形の天井だけが数えられる。
- 1マス試作の `hardware/rig/` は変えない。駒は `hardware/rig/stl/piece_*.stl` をそのまま刷る。
- 断面: アクリル 2 / 仕切り 2.5 / 基板 1.6 / すき間 1.5 / 電磁石 20。基板の下の面 z = 105、電磁石の上の面 z = 103.5、盤面 z = 111.1。
- XY: Y のシャフトの中心 z = 20、X のシャフトの中心 z = 73、橋の横棒（アルミ 10×10）z = 50〜60、Y のベルトの面 z = 41、X のベルトの面 z = 73。シャフトは 8 × 402。ベルトは GT2 幅 6。モーターもアイドラーも軸が縦なので、**ベルトは幅 6 が縦（z）に立つ**。
- 筒: 外径 15、長さ 24、穴 8.4。
- 電磁石が届く範囲（受けの壁を含む）: x = −15〜214.8、y = −51.3〜248.1。
- 基板の左の端（線を出す所、x = −40〜−27）の上には、上の縁の板（下の面 z = 111）まで 4.4 しかない。線は基板にじかにはんだ付けし、寝かせて高さ 3 以内に収める（ピンヘッダは立てない）。KiCad の計画への申し送り。
- コミットの最後に `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` を付ける。

## 設計の文書からの細かい変更（この計画で決めたこと）

計画を作るときに細部を詰めて、次の 9 点を設計の文書から変えた。Task 10 で設計の文書にも書く。

1. **筒の底の面取りは 1.5**（設計の文書では 0.5）。B5 の試しの筒には、すでに両端に 0.8 の面取りが付いていた（`hardware/rig/make_parts.py` の `bushing_test`）。それでも底の縁がはみ出したので、底だけ 1.5 にする。上は 0.8 のまま。
2. **Y のシャフトの位置は x = −88.1 と 287.9**（盤の中心から ±188。設計の文書では ±約 186）。X のモーターをヘッドの通り道から外すため。
3. **Y のベルトの面は z = 41。Y のモーターは台の手前の端（y = −80.6）、アイドラーは奥の端（y = 289.4）に置き、橋はどちらの上も通らない**。モーターは、軸を上にして厚さ 4 の印刷の板の下に吊るす（軸の先は z = 47.3）。
4. **取った駒の置き場の板は、生の基板（FR-4 1.6）を 43.3 × 280 に切った物**（設計の文書では印刷の板）。長さ 280 は H+1 の台に入らず、2 つに分けると継ぎ目がヘッドの通り道の上に来て支えられないため。幅はアクリルの縁まで受ける 33.3 + 10。生の基板は 9 枚（センサー 7 枚＋置き場 2 枚）買う。
5. **電磁石の高さは、ねじではなくワッシャーで合わせる**。受けの段（z = 81.9）と電磁石のあいだに M4 のワッシャー（厚さ約 0.8）を挟む。0 枚で上の面 101.9、2 枚で 103.5（すき間 1.5）、3 枚で 104.3（すき間 0.7）。4 枚は基板に当たるので挟まない。
6. **橋の台車は長さ 80・幅 22 の骨組み**（設計の文書では長さ約 70）。長さは、横棒を台車の真ん中から +30 ずらして付けるため（7）。Y の長さの内訳は、支え 20 ＋台車 80 ＋動く範囲 269.4 ＝ 369.4 で、402 のうち 32.6 余る。Y のシャフトは、動く範囲の真ん中より 4 前へずらして置く（y = −106.6〜295.4）。手前の余りを Y のスイッチと、その端子の場所にあてるため。骨組みにしたのは刷る時間を減らすため（詰まった箱だと、全部で約 25 時間）。
7. **橋の横棒は、台車の真ん中から y = +30 ずらして付ける**。真ん中だと、左の台車に吊るした X のモーター（y = ±21.15、z = 34.3〜57.3）を、横棒（z = 50〜60）が突き抜けるため。
8. **ベルトの留め方と張り方**: ベルトの端は、折り返して歯と歯をかみ合わせ、縦に開けた細い溝（入口は 1 枚分の 1.6、奥は 2 枚分の 2.8）に下から押し込む。入口が狭いので抜けない。張りは、X も Y もアイドラーの M5 のボルトを長穴の中で外へずらしてから、ナットを締めて決める。ボルトは上から入れ（頭が滑車の上で、滑車はねじ山のない首で回る）、滑車の下に M5 のワッシャーを 1 枚挟む。
9. **スイッチ（SS-10GL13）の向きと働く位置**: 長い辺（19.8）の側にレバーがあり、高さ（10.2）の向きに押す物として置く。動作位置は留め穴から 10.7 なので、レバーは体の面から 3.4 先で働く。X・Y とも、原点で相手（ヘッドの左の面、左の台車の前の面）が体の面から 3.4 の所に来るように置く。端子と線のために、体の端子の側に 6 空ける。X は X のモーターの板の上（モーターの横）に寝かせて M2 のナットで、Y は台の上の高さ 8 の台に寝かせて M2 のタッピンねじで留める。

## ファイルの構成

| ファイル | 役目 |
|---|---|
| `hardware/board/dims.py` | 寸法と座標をすべてここに置く |
| `hardware/board/geom.py` | 箱・円柱・円すい・長穴・ひし形の溝を作る小さな関数 |
| `hardware/board/parts.py` | 部品ごとの関数。どれも組み上げたときの向き（台の座標の z）で `mf.Manifold` を返す |
| `hardware/board/assembly.py` | 部品を盤の座標に置く（動く物・留める物）。台への取り付け位置の表を返す |
| `hardware/board/make_board.py` | `PARTS`（名前 → 作る関数・刷る数・刷る向きの回転）。STL・SVG を書き、体積と時間、台への取り付け位置を表にして出す |
| `hardware/board/test_board.py` | pytest。共通の関門、部品ごとの寸法、組み上げのぶつかり、レーザーの線 |
| `hardware/board/README.md` | 刷る物・数・時間、ホームセンターで切る寸法、台への取り付け位置、買う物 |
| `hardware/board/stl/*.stl`、`hardware/board/laser/*.svg` | 書き出したデータ（コミットする） |
| `lib/hwpure/LedIndex.{h,cpp}`、`lib/hw/Leds.{h,cpp}`、`test/test_hwpure/test_main.cpp` | LED を 1 マス 2 個にする |

## 各タスクの関門（どのタスクも、終わる前に必ず通す）

Run: `python -m pytest hardware/board -v`
Expected: すべて PASS。とくに `test_printable[<部品名>]`（共通の関門）と、Task 6 以降の `test_no_collisions[...]`（組み上げの関門）。落ちたときは、テストの文に出る部品・場所・量を見て、形か `dims.py` の数字を直す。**テストを緩めたり、関門から部品を外したりして通してはいけない**。形で直せないときは、そこで止めて報告する。

この計画のコードは、書いた時点で計画から抜き出して組み合わせ、Task 1〜8 の 38 個のテストがすべて通ること、合計が約 310cm³（約 15.5 時間）になることを確かめてある（2026-12-06）。天井の検査が数えるのは平らな天井だけで、横に寝た円柱の外側の下面のような曲面の張り出しは数えない。そういう形を新しく足すときは、刷る向きの図で目で確かめる。

---

### Task 1: 土台（寸法・形の関数・共通の関門）と、筒

**Files:**
- Create: `hardware/board/dims.py`、`hardware/board/geom.py`、`hardware/board/parts.py`、`hardware/board/make_board.py`、`hardware/board/test_board.py`

**Interfaces:**
- Produces: `dims` の定数（下のコードのとおり）。`geom.box(x0,y0,z0,x1,y1,z1)`、`geom.cyl(cx,cy,z0,z1,d)`、`geom.cone(cx,cy,z0,z1,d0,d1)`、`geom.cyl_x(y,z,x0,x1,d)`、`geom.cyl_y(x,z,y0,y1,d)`、`geom.slot(cx,cy,z0,z1,d,length,along)`、`geom.diamond_x(y,z,x0,x1,half)`、`geom.diamond_y(x,z,y0,y1,half)`。`parts.bushing()`。`make_board.PARTS: dict[str, tuple[callable, int, tuple[float, float, float] | None]]`、`make_board.FLIP`、`make_board.printed(name) -> mf.Manifold`（刷る向きに回し、xyz の最小を 0 に寄せた物）。テストの `mesh(m)`、`contains(m, pts)`、`extent(m)`、`fits_bed(m)`、`overhang_area(t)`。

- [ ] **Step 1: 道具を入れる**

Run: `pip install manifold3d trimesh numpy scipy fonttools pytest rtree`
Expected: `python -c "import manifold3d, trimesh, rtree, scipy"` が何も出さずに終わる。

- [ ] **Step 2: 寸法の定数を書く**

`hardware/board/dims.py`:

```python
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

# Sensor boards (rows) and reserve strips (cut from blank FR-4).
PCB_X0, PCB_X1 = -40.0, 240.0
RESERVE_STRIP_W = SQUARE + ACRYLIC_MARGIN        # 43.3

# XY stage.
SHAFT_D, SHAFT_L = 8.0, 402.0
SHAFT_HOLE = 8.2         # printed hole a shaft is clamped in
SHAFT_FREE = 8.6         # printed hole a shaft may slide in
Z_Y_SHAFT = 20.0
Z_X_SHAFT = 73.0
Z_TUBE0, Z_TUBE1 = 50.0, 60.0    # aluminium square tube 10 x 10 (the bridge's cross bar)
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
X_SWITCH_DX, X_SWITCH_DY = 51.6, -28.4   # X switch body centre from the left rail / bridge centre (clear of the pulley and belt)
Y_MOTOR_Y = -80.6                # Y motor axis, front end of the base
Y_IDLER_Y = 289.4                # Y idler bolt, back end of the base
Y_SWITCH_XY = (-80.0, -84.8)     # body centre; it trips when the left block's front face is SWITCH_REACH from it
Z_Y_SWITCH = 8.0                 # the Y switch lies on a block this tall: the left block's front face (z >= 8) meets it
IDLER_D, IDLER_FLANGE, IDLER_H = 12.2, 18.0, 10.7
M3_CLEAR, M3_TAP, M3_NUT = 3.4, 2.6, 6.4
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
M2_CLEAR = 2.4

# Frame (wood, cut at a home centre).
FRAME_T = 12.0
FRAME_IN_X = (-110.1, 309.9)
FRAME_IN_Y = (-111.6, 308.4)
BASE_CORNER = (FRAME_IN_X[0] - FRAME_T, FRAME_IN_Y[0] - FRAME_T)   # (-122.1, -123.6)
BAR = 15.0
BAR_X = (-32.0, 232.0)

# Partition.
WALL = 1.6
RIM = 4.0
TAPE_W, TAPE_NOTCH = 10.6, 1.0
TAPE_DY = -9.5                   # tape centre from the row centre: clear of the sensor and the row edge
```

- [ ] **Step 3: 形の関数を書く**

`hardware/board/geom.py`:

```python
"""Small solids for manifold3d (mm). Cylinders have 96 sides, so a horizontal hole has a
vertex (not a flat facet) at its top and prints without support."""
import manifold3d as mf

SEG = 96


def box(x0, y0, z0, x1, y1, z1):
    return mf.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def cyl(cx, cy, z0, z1, d):
    return mf.Manifold.cylinder(z1 - z0, d / 2, d / 2, SEG).translate([cx, cy, z0])


def cone(cx, cy, z0, z1, d0, d1):
    return mf.Manifold.cylinder(z1 - z0, d0 / 2, d1 / 2, SEG).translate([cx, cy, z0])


def cyl_x(y, z, x0, x1, d):
    return mf.Manifold.cylinder(x1 - x0, d / 2, d / 2, SEG).rotate([0, 90, 0]).translate([x0, y, z])


def cyl_y(x, z, y0, y1, d):
    return mf.Manifold.cylinder(y1 - y0, d / 2, d / 2, SEG).rotate([-90, 0, 0]).translate([x, y0, z])


def slot(cx, cy, z0, z1, d, length, along):
    """Vertical slot, width d, centre to centre `length`, along "x" or "y"."""
    h = length / 2
    if along == "x":
        return cyl(cx - h, cy, z0, z1, d) + cyl(cx + h, cy, z0, z1, d) + box(cx - h, cy - d / 2, z0, cx + h, cy + d / 2, z1)
    return cyl(cx, cy - h, z0, z1, d) + cyl(cx, cy + h, z0, z1, d) + box(cx - d / 2, cy - h, z0, cx + d / 2, cy + h, z1)


def diamond_x(y, z, x0, x1, half):
    """Channel along x with a square cross-section turned 45 degrees (half-diagonal `half`):
    no flat ceiling, so it prints without support."""
    a = half / 2 ** 0.5
    return box(x0, -a, -a, x1, a, a).rotate([45, 0, 0]).translate([0, y, z])


def diamond_y(x, z, y0, y1, half):
    a = half / 2 ** 0.5
    return box(-a, y0, -a, a, y1, a).rotate([0, 45, 0]).translate([x, 0, z])
```

- [ ] **Step 4: テストを書く（共通の関門と筒。失敗する）**

`hardware/board/test_board.py`:

```python
"""Checks of the full board's parts: python -m pytest hardware/board"""
import os
import sys

import numpy as np
import pytest
import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dims  # noqa: E402
import make_board  # noqa: E402
import parts  # noqa: E402


def mesh(m):
    t = m.to_mesh()
    return trimesh.Trimesh(vertices=t.vert_properties[:, :3], faces=t.tri_verts)


def contains(m, pts):
    """True where the point is inside the part's material."""
    return list(mesh(m).contains(np.array(pts, dtype=float)))


def extent(m):
    b = m.bounding_box()
    return np.array(b[3:]) - np.array(b[:3])


def fits_bed(m):
    ex = extent(m)
    return (ex[0] <= dims.BED[0] and ex[1] <= dims.BED[1]) or (ex[1] <= dims.BED[0] and ex[0] <= dims.BED[1])


def overhang_area(t):
    """Area of flat downward faces (ceilings) above the first layer: these need support."""
    down = t.face_normals[:, 2] < -0.9999
    high = t.triangles_center[:, 2] > 0.3
    return float(t.area_faces[down & high].sum())


@pytest.mark.parametrize("name", list(make_board.PARTS))
def test_printable(name):
    m = make_board.printed(name)
    t = mesh(m)
    assert t.is_watertight, name
    assert len(t.split(only_watertight=False)) == 1, f"{name} falls apart"
    assert fits_bed(m), f"{name} is {extent(m)} for a {dims.BED} bed"
    a = overhang_area(t)
    assert a < dims.OVERHANG_MAX, f"{name} has {a:.0f} mm2 of ceiling to print over air"


def test_bushing_shape():
    b = parts.bushing()
    assert np.allclose(extent(b), [15.0, 15.0, 24.0], atol=0.05)
    assert contains(b, [[0, 0, 12], [6, 0, 12], [4.4, 0, 12]]) == [False, True, True]
    assert contains(b, [[5.0, 0, 0.5], [5.0, 0, 2.0]]) == [False, True]     # bottom chamfer 1.5
    assert contains(b, [[4.6, 0, 23.8], [4.6, 0, 22.0]]) == [False, True]   # top chamfer 0.8
```

- [ ] **Step 5: 失敗を確かめる**

Run: `python -m pytest hardware/board -v`
Expected: FAIL（`No module named 'make_board'` か `'parts'`）

- [ ] **Step 6: 筒と、書き出すスクリプトを書く**

`hardware/board/parts.py`:

```python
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
```

`hardware/board/make_board.py`:

```python
"""Printed parts and laser files of the full board.

    pip install manifold3d trimesh numpy scipy fonttools rtree
    python hardware/board/make_board.py     # writes stl/*.stl and laser/*.svg next to this file
"""
import os
import sys

import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dims  # noqa: E402
import parts  # noqa: E402

FLIP = (180.0, 0.0, 0.0)  # upside down

# name -> (function, how many to print, rotation [deg about x, y, z] into the printing pose).
PARTS = {
    "bushing": (parts.bushing, 10, None),  # 8 used, 2 spare
}

PRINT_RATE_CM3_H = 20.0  # H+1, ABS, 0.3 layers: about 20 cm3 an hour (1st lab day)


def printed(name):
    make, _, rot = PARTS[name]
    m = make()
    if rot:
        m = m.rotate(list(rot))
    b = m.bounding_box()
    return m.translate([-b[0], -b[1], -b[2]])


def to_trimesh(m):
    t = m.to_mesh()
    return trimesh.Trimesh(vertices=t.vert_properties[:, :3], faces=t.tri_verts)


def write_stls(out):
    os.makedirs(out, exist_ok=True)
    total = 0.0
    for name, (_, count, _) in PARTS.items():
        t = to_trimesh(printed(name))
        t.export(os.path.join(out, name + ".stl"))
        ex = t.bounds[1] - t.bounds[0]
        cm3 = t.volume / 1000
        total += cm3 * count
        print(f"{name:22s} {ex[0]:6.1f} x {ex[1]:6.1f} x {ex[2]:5.1f}  {cm3:6.1f} cm3 x {count:2d}")
    print(f"total {total:.0f} cm3, about {total / PRINT_RATE_CM3_H:.1f} h on the H+1")


def main():
    write_stls(os.path.join(HERE, "stl"))


if __name__ == "__main__":
    main()
```

- [ ] **Step 7: 関門を通す**

Run: `python -m pytest hardware/board -v`
Expected: `test_printable[bushing]` と `test_bushing_shape` が PASS

- [ ] **Step 8: 書き出してコミット**

Run: `python hardware/board/make_board.py`
Expected: `bushing 15.0 x 15.0 x 24.0 ... x 10` と合計の行。

```bash
git add hardware/board
git commit -m "board: sizes, solids and the common print checks; the bushing with a 1.5 bottom chamfer"
```

---

### Task 2: Y のシャフトの支え

**Files:** Modify: `hardware/board/parts.py`、`test_board.py`、`make_board.py`

**Interfaces:**
- Produces: `parts.shaft_support(slotted: bool)`。枠: シャフトの軸が y の向きで x = 0、z = Z_Y_SHAFT。y = 0 がシャフトの端の面、支えは y = 0〜SUPPORT_GRIP。刷る向き: そのまま。

- [ ] **Step 1: テストを書く**

```python
@pytest.mark.parametrize("slotted", [False, True])
def test_shaft_support(slotted):
    s = parts.shaft_support(slotted)
    z = dims.Z_Y_SHAFT
    assert contains(s, [[0, 5, z], [0, 5, z - 6]]) == [False, True]   # shaft hole, material under it
    assert contains(s, [[0, 5, z + 8]]) == [False]                    # clamp slit
    assert contains(s, [[14, 5, 1.5]]) == [False]                     # wood screw hole
    assert contains(s, [[16.5, 5, 1.5]]) == [not slotted]             # slot +-3 along x on the right rail
```

- [ ] **Step 2: 失敗を確かめる**

Run: `python -m pytest hardware/board -k shaft_support -v`
Expected: FAIL（`no attribute 'shaft_support'`）

- [ ] **Step 3: 書く**

```python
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
```

`PARTS` に足す:

```python
    "shaft_support_fixed": (lambda: parts.shaft_support(False), 2, None),
    "shaft_support_slotted": (lambda: parts.shaft_support(True), 2, None),
```

- [ ] **Step 4: 関門を通す**

Run: `python -m pytest hardware/board -v`
Expected: すべて PASS

- [ ] **Step 5: 書き出してコミット**

```bash
python hardware/board/make_board.py
git add hardware/board
git commit -m "board: Y shaft supports, fixed and slotted"
```

---

### Task 3: 橋の左右の台車

**Files:** Modify: `hardware/board/parts.py`、`test_board.py`、`make_board.py`

**Interfaces:**
- Produces: `parts.y_block(left: bool)`。枠: x = 0 が Y のシャフトの軸、y = 0 が橋の真ん中、z は台の座標。内側（ヘッドの側）は、左の台車で +x、右で −x。**刷る向きは、内側の面を上にする**（左は y のまわりに −90°、右は +90°）。張り出した板が縦の壁になるので、天井ができない。

形:
- 刷る時間を減らすため、詰まった箱ではなく骨組みにする（詰まった箱だと 1 個 169cm³ で、全部で約 25 時間かかった）。どの部材も x = −11〜11（幅 22）で、外の面を台に付け、内側の面を上にして刷る。
  - 筒の受け: x = −11〜11、y = −40〜40、z = 8〜32。y の向きの φ15.3 を、y = −41〜−15 と 15〜41（端に開いていて、筒を外から押し込む）。軸 x = 0、z = 20。あいだは φ10。
  - 柱: X のシャフトの下に 1 本ずつ（y = ±20 を中心に幅 14、z = 8〜83）。
  - 横棒の受けの台: y = 22〜38、z = 45〜65。内側の面から深さ 10 の 10.4 角の穴（中心 y = TUBE_Y = +30、z = 49.8〜60.2）。
- X のシャフトの穴: 柱の中、x の向き、y = ±20、z = 73。左は φ8.2 で、真上に幅 1.5 の切れ目。締めねじ（M3 × 12）は柱の外の面（y = ±27）から入れる（切れ目までは φ3.4、先の 6 は φ2.6 の下穴）。右は φ8.6 で締めない（シャフトが少し動けて、左右の平行のずれを逃がす）。シャフトの端は、台車の外の面から 2 出る。
- 左だけ X のモーターの板: 厚さ 4 の板（外の面 x = −11 から内側の x = 58 まで、y = −22〜22、z = 57.3〜61.3）。外の面から始めるのは、刷るときに台から立ち上がる壁にして、柱のあいだに橋渡しの天井を作らないため。モーターは板の下に M3 4 本で吊るす（中心 x = 36.5 から ±15.5）。軸の出っ張りの穴 φ23。
- 左だけ X のスイッチ: SS-10GL13 は、長い辺（19.8）の側にレバーがあり、高さ（10.2）の向きに押す。動作位置（OP）は留め穴の中心から 10.7（±0.8）なので、レバーは体のレバー側の面から 3.4 先で働く（`SWITCH_REACH`）。板を y = −40 まで延ばし、モーターの横に寝かせる。長い辺を y の向き、レバーの面を +x（ヘッドの側）に向け、体は x = 46.5〜56.7、y = −38.3〜−18.5（中心 x = 51.6、y = −28.4）、z = 61.3〜67.7。プーリー（|y| ≤ 8）、ベルト（y = ±6.1）、モーターの留めねじの頭（y = ±15.5）をよけ、端子とはんだ付けした線（体の −x 側に 6）もプーリーに届かない。留め穴は、端子の側から 2.9 の所に 2 つ（間隔 9.5）。モーターの外形の外なので、板を突き抜く穴（φ2.4）にして、板の下で M2 のナットで留める。ヘッドの中心が x = −3（盤の座標）に来ると、ヘッドの左の面（x = −28）がレバーを 3.4 押して働く（体の面は x = −31.4）。
- 右だけ X のアイドラーの板: 板（外の面 x = 11 から内側の x = −40 まで、y = −14〜14、z = 63.5〜67.5。柱につながる）に、M5 のボルトを通す長穴（x = −34〜−26）。板の上に M5 のワッシャー（厚さ 1）、その上に滑車（z = 68.5〜79.2、ベルトの真ん中 73）。ボルトは上から入れ（頭が滑車の上なので、滑車はねじ山のない首で回る）、板の下でナットを締める。ボルトを外へずらしてベルトを張る。

- [ ] **Step 1: テストを書く**

```python
@pytest.mark.parametrize("left", [True, False])
def test_y_block(left):
    b = parts.y_block(left)
    s = 1 if left else -1
    ty = dims.TUBE_Y
    assert contains(b, [[0, 25, 20], [0, -25, 20], [0, 25, 20 - 9]]) == [False, False, True]   # Y bushings
    assert contains(b, [[0, 20, 73], [0, -20, 73], [0, 20, 67]]) == [False, False, True]      # X shafts in the pillars
    assert contains(b, [[s * 6, ty, 55], [s * -4, ty, 55]]) == [False, True]                  # cross bar socket, 10 deep
    if left:
        zf = dims.Z_X_SHAFT - dims.PULLEY_TEETH_UP
        assert contains(b, [[36.5, 0, zf + 2], [36.5 + 18, 0, zf + 2]]) == [False, True]   # motor plate
    else:
        zi = dims.Z_X_SHAFT - 4.5 - 1.0
        assert contains(b, [[-30, 0, zi - 2], [-38, 0, zi - 2]]) == [False, True]          # idler slot
        assert contains(b, [[0, 0, zi - 2]]) == [True]                                    # plate from the outer face


def test_y_block_shaft_holes_differ():
    l, r = parts.y_block(True), parts.y_block(False)
    assert contains(l, [[0, 24.2, 72.5]]) == [True]    # 8.2: clamps
    assert contains(r, [[0, 24.2, 72.5]]) == [False]   # 8.6: slides
```

- [ ] **Step 2: 失敗を確かめる**

Run: `python -m pytest hardware/board -k y_block -v`
Expected: FAIL

- [ ] **Step 3: 書く**

```python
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
```

（横棒の受けの穴は、内側の面から 10 内側まで。内側の面の外へ 1 はみ出させて、面がきれいに開くようにしてある。この形で計算すると、左右の台車は 1 個 約 70cm³。）

`PARTS` に足す:

```python
    "y_block_left": (lambda: parts.y_block(True), 1, (0.0, -90.0, 0.0)),
    "y_block_right": (lambda: parts.y_block(False), 1, (0.0, 90.0, 0.0)),
```

注: 回転の向きが逆で内側の面が下になり、`test_printable` の天井の検査で落ちるときは、左右の符号を入れかえる。

- [ ] **Step 4: 関門を通す**

Run: `python -m pytest hardware/board -v`
Expected: すべて PASS

- [ ] **Step 5: 書き出してコミット**

```bash
python hardware/board/make_board.py
git add hardware/board
git commit -m "board: the bridge's end blocks (X motor plate and switch, X idler slot), printed inner face up"
```

---

### Task 4: ヘッド

**Files:** Modify: `hardware/board/parts.py`、`test_board.py`、`make_board.py`

**Interfaces:**
- Produces: `parts.head()`。枠: x = y = 0 が電磁石の軸、z は台の座標。刷る向き: そのまま（下の面 z = 63 が台に付く）。

形:
- 本体: x = −25〜25、y = −30.15〜30.15、z = 63〜83.5。
- X の筒の受け: x の向きの φ15.3 を、y = ±20、z = 73 に、x = −26〜−1 と 1〜26（外の端に開いていて押し込む。真ん中の厚さ 2 の壁で止まる）。壁は φ10 で通す。
- X のベルト（縦に立つ。z = 70〜76）:
  - 留める走り（y = +6.1）: 両端から、下の面に開いた縦の溝。外の面から x = ±21 までは幅 1.6（ベルト 1 枚）、x = ±10〜±21 は幅 2.8（折り返した 2 枚）。z = 62〜77。ベルトの端を歯と歯で折り返して、下から押し込む。
  - 素通りの走り（y = −6.1）: x の向きの、ひし形の溝（半対角 4.95、z = 68〜78）。天井がない。
- 電磁石の受け: 上に円筒の壁（内径 25.6、外径 30.6、z = 83.5〜88）。段は z = 81.9。真ん中に M4 の穴 φ4.5。下の面に M4 のなべの頭のくぼみ（φ9.5、深さ 3。奥は 45° の円すいで、天井を作らない）。電磁石の線の切り欠き（幅 6）を −x 側に。

- [ ] **Step 1: テストを書く**

```python
def test_head():
    h = parts.head()
    assert abs(h.bounding_box()[2] - dims.Z_HEAD_BOTTOM) < 0.01
    ex = extent(h)
    assert ex[0] <= 50.01 and ex[1] <= 2 * dims.HEAD_HALF_Y + 0.01
    assert contains(h, [[-12, 20, 73], [12, -20, 73], [0, 20, 73 + 5.5]]) == [False, False, True]  # pockets, web
    assert contains(h, [[8, 0, 84], [8, 0, 81.0]]) == [False, True]       # magnet seat at 81.9
    assert contains(h, [[0, 0, 70]]) == [False]                           # M4 hole
    r = dims.BELT_RUN
    assert contains(h, [[0, -r, 73], [0, -r, 70.5], [0, -r, 75.5]]) == [False, False, False]  # free run, 6 tall
    assert contains(h, [[23, r, 73], [15, r + 1.6, 73], [23, r + 1.6, 73]]) == [False, False, True]  # entry 1.6, fold 2.8
```

- [ ] **Step 2: 失敗を確かめる**

Run: `python -m pytest hardware/board -k test_head -v`
Expected: FAIL

- [ ] **Step 3: 書く**

```python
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
```

`PARTS` に足す: `"head": (parts.head, 1, None),`

- [ ] **Step 4: 関門を通す**

Run: `python -m pytest hardware/board -v`
Expected: すべて PASS

- [ ] **Step 5: 書き出してコミット**

```bash
python hardware/board/make_board.py
git add hardware/board
git commit -m "board: the head (four bushings, belt-end slots, magnet cup)"
```

---

### Task 5: Y の駆動（モーターの台、アイドラー、ベルトのつかみ具）と Y のスイッチの台

**Files:** Modify: `hardware/board/parts.py`、`test_board.py`、`make_board.py`

**Interfaces:**
- Produces（どれも枠と刷る向きを docstring に書く）:
  - `parts.y_motor_mount()`: 枠 x = y = 0 がモーターの軸。**逆さに刷る**（天板が台に付く）。
  - `parts.idler_pulley()`: 歯なしの滑車。軸 z、z = 0 から。そのまま刷る（上のつばは 45° の円すい）。X・Y で 1 個ずつ、予備 1 個。
  - `parts.y_idler_mount()`: 枠 x = y = 0 がボルトの長穴の中央。そのまま刷る。
  - `parts.y_belt_clamp()`: 枠 x = 0 が盤の x = 99.9、y = 0 が横棒の軸、z は台の座標。**逆さに刷る**。
  - `parts.y_switch_mount()`: 枠 x = y = 0 がスイッチの体の真ん中の下。そのまま刷る。

形の決まり:
- モーターの台: 天板 58 × 58 × 4（z = 25.3〜29.3）。モーターは天板の下に M3 4 本で吊るす（体は z = 2.3〜25.3、軸の先 47.3、プーリーは z = 30.3〜45.8 で歯の中心 41）。角の 4 本の柱（±21.5〜29）がモーターをよけて台に立つ。柱の中を長さ 40 の木ねじが上から通る（耳がないので、逆さにすれば天井ができない）。
- アイドラーの台: 底板 30 × 28 × 4 と柱 14 × 22。M5 のボルトは y の向きの長穴（中央 ±4）。ボルトは上から入れ（頭が滑車の上）、下の溝（幅 8.4、深さ 5）に入れたナットに締める。溝の幅がナットの二面幅 8 に合わせてあるので、ナットは回らずに y の向きだけ動く。柱の上に M5 のワッシャー（厚さ 1）、その上に滑車（真ん中 z = 41）。
- ベルトのつかみ具: 横棒に通す輪と、その下の舌を 1 つの塊にする（x = −10〜14、y = −14〜14、z = 35〜62）。上の面 62 は、ヘッドの下の面 63 より 1 低い。
  - 横棒の穴: x の向きの 10.4 角に、下へ 45° のひし形を足す（逆さに刷ると上向きの屋根になり、天井ができない）。上の面から M3 の止めねじの下穴（φ2.6）。
  - 素通りの走り（x = −6.1）: y の向きのひし形の溝（半対角 4.95、z = 36〜46）。
  - 留める走り（x = +6.1）: ヘッドと同じ折り返しの溝。y の端から |y| = 10 までは幅 1.6、|y| = 1〜10 は幅 2.8。z = 34〜45（下の面に開く）。
- Y のスイッチの台: 高さ 8 の台（x = −15〜15、y = −5.1〜5.1）。スイッチは台の上に寝かせ（体は x = ±9.9、y = ±5.1、z = 8〜14.4）、長い辺を x の向き、レバーの面を +y に向ける。左の台車の前の面は z = 8 から上なので、この高さならレバーに当たる。留め穴は、端子の側（−y）から 2.9 の所に 2 つ（間隔 9.5）。M2 × 10 のタッピンねじで、深さ 6 の止まり穴（φ1.7）に留める。台の座標 `Y_SWITCH_XY` = (−80, −84.8) に置くと、レバーの面は y = −79.7 で、左の台車の前の面（橋の真ん中が y = −36.3 のとき y = −76.3）がレバーを 3.4 押して働く。端子と線（体の −y 側に 6、y = −95.9 まで）は、前の Y のシャフトの支え（y = −96.6 から前）に届かない（そのため Y のシャフトを 4 前へずらした。「細かい変更」の 6）。

- [ ] **Step 1: テストを書く**

```python
def test_y_drive_parts():
    zf = dims.Z_Y_BELT - dims.PULLEY_TEETH_UP          # 25.3
    m = parts.y_motor_mount()
    assert contains(m, [[0, 0, zf + 2], [20, 0, zf + 2]]) == [False, True]
    assert contains(m, [[0, 0, zf - 5], [25.25, 25.25, 10]]) == [False, False]   # room for the motor, screw hole
    p = parts.idler_pulley()
    assert contains(p, [[0, 0, 4.5], [5, 0, 4.5]]) == [False, True]
    i = parts.y_idler_mount()
    assert contains(i, [[0, 0, 2], [0, 3.5, 20], [0, 8, 20]]) == [False, False, True]   # nut pocket, slot +-4
    assert contains(i, [[4.0, 0, 2], [4.6, 0, 2], [0, 0, 4.8]]) == [False, True, False]  # nut slot 8.4 wide, 5 deep
    c = parts.y_belt_clamp()
    assert contains(c, [[0, 0, 55], [0, 0, 47]]) == [False, False]   # tube hole and its diamond roof
    assert contains(c, [[12, 0, 40]]) == [True]                      # the tongue
    assert contains(c, [[-6.1, 0, 41]]) == [False]                   # free run passes
    assert c.bounding_box()[5] <= dims.Z_HEAD_BOTTOM - 1 + 0.01      # the head passes over it
    w = parts.y_switch_mount()
    assert abs(extent(w)[2] - dims.Z_Y_SWITCH) < 0.01
```

- [ ] **Step 2: 失敗を確かめる**

Run: `python -m pytest hardware/board -k y_drive -v`
Expected: FAIL

- [ ] **Step 3: 書く**

```python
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
    """Plain pulley for a belt's far end, on an M5 half-threaded bolt's shank. The upper
    flange is a 45 degree cone so it prints without support. Belt centre 4.5 above z = 0."""
    part = cyl(0, 0, 0, 1.2, IDLER_FLANGE) + cyl(0, 0, 1.2, 7.8, IDLER_D)
    part += cone(0, 0, 7.8 - 0.01, IDLER_H, IDLER_D, IDLER_FLANGE)
    return part - cyl(0, 0, -1, IDLER_H + 1, M5_CLEAR)


def y_idler_mount():
    """Stand for the Y idler's M5 bolt at the back end of the base (y = Y_IDLER_Y); pulley
    centre at Z_Y_BELT. The bolt goes in from the top (its head over the pulley, so the pulley
    turns on the smooth shank) into a nut in a slot underneath, 8.4 wide so the nut cannot
    turn; bolt and nut slide +-4 along y to tension the belt. Frame: x = y = 0 at the slot's
    middle, z as on the base."""
    zb = Z_Y_BELT - 4.5 - 1
    part = box(-15, -14, 0, 15, 14, 4) + box(-7, -11, 0, 7, 11, zb)
    part -= slot(0, 0, -1, zb + 1, M5_CLEAR, 8, "y")
    part -= box(-M5_NUT_AF / 2, -4 - M5_NUT_AF / 2, -1, M5_NUT_AF / 2, 4 + M5_NUT_AF / 2, 5)   # nut slides, cannot turn
    for x in (-11, 11):
        part -= cyl(x, 0, -1, 5, WOOD_SCREW)
    return part


def y_belt_clamp():
    """Collar on the 10 x 10 cross bar at the board's centre line with a tongue that holds
    the two ends of the Y belt's run at x = +6.1 (folded back, pushed up into slots); the
    run at x = -6.1 passes through a diamond channel. Slid onto the tube before the tube goes
    into the blocks; an M3 set screw from the top holds it. Frame: x = 0 at x = 99.9 on the
    board, y = 0 on the tube's axis, z as on the base. Printed upside down."""
    part = box(-12.5, -14, Z_Y_BELT - 6, 14, 14, Z_TUBE1 + 2)       # closes round the free run's channel
    part -= box(-14, -TUBE_HOLE / 2, Z_TUBE0 - 0.2, 15, TUBE_HOLE / 2, Z_TUBE1 + 0.2)
    part -= diamond_x(0, Z_TUBE0 - 0.2, -14, 15, TUBE_HOLE / 2)
    part -= cyl(2, 0, Z_TUBE1 - 1, Z_TUBE1 + 3, M3_TAP)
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
    Z_Y_SWITCH + 6.4. Blind M2 tapping holes (6 deep) 2.9 in from the terminal side (-y). Frame:
    x = y = 0 under the switch body's centre, z as on the base."""
    l, h, t = SWITCH
    part = box(-15, -h / 2, 0, 15, h / 2, Z_Y_SWITCH)
    for dx in (-SWITCH_HOLES / 2, SWITCH_HOLES / 2):
        part -= cyl(dx, -h / 2 + SWITCH_HOLE_UP, 2, Z_Y_SWITCH + 1, M2_TAP)
    for x in (-12.5, 12.5):
        part -= cyl(x, 0, -1, Z_Y_SWITCH + 1, WOOD_SCREW)
    return part
```

`PARTS` に足す:

```python
    "y_motor_mount": (parts.y_motor_mount, 1, FLIP),
    "idler_pulley": (parts.idler_pulley, 3, None),
    "y_idler_mount": (parts.y_idler_mount, 1, None),
    "y_belt_clamp": (parts.y_belt_clamp, 1, FLIP),
    "y_switch_mount": (parts.y_switch_mount, 1, None),
```

- [ ] **Step 4: 関門を通す**

Run: `python -m pytest hardware/board -v`
Expected: すべて PASS

- [ ] **Step 5: 書き出してコミット**

```bash
python hardware/board/make_board.py
git add hardware/board
git commit -m "board: Y motor table, idlers with tension slots, Y belt clamp and Y switch stand"
```

---

### Task 6: 組み上げの関門と、台への取り付け位置の表

**Files:** Create: `hardware/board/assembly.py`。Modify: `test_board.py`、`make_board.py`

**Interfaces:**
- Consumes: Task 2〜5 の部品関数、`dims` の座標。
- Produces: `assembly.moving(x, y) -> dict[str, Manifold]`（橋の真ん中が y、ヘッドの真ん中が x のときの動く物すべて）。`assembly.fixed() -> dict[str, Manifold]`（台・枠に留める物すべてと、その上の基板）。`assembly.base_layout() -> list[tuple[str, float, float, float]]`（台に木ねじで留める部品の名前、盤の座標 x・y、z のまわりの回転 [deg]）。`make_board.print_base_layout()`。

- [ ] **Step 1: テストを書く**

```python
import assembly  # noqa: E402

CORNERS = [(dims.X_HOME, dims.Y_HOME), (6 * dims.SQUARE, dims.Y_HOME),
           (dims.X_HOME, dims.Y_FAR), (6 * dims.SQUARE, dims.Y_FAR), (3 * dims.SQUARE, 3 * dims.SQUARE)]


@pytest.mark.parametrize("x,y", CORNERS)
def test_no_collisions(x, y):
    """Every pair of parts, moving and fixed, at the corners of the travel."""
    ps = {**assembly.moving(x, y), **assembly.fixed()}
    names = sorted(ps)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            v = (ps[a] ^ ps[b]).volume()
            assert v < 1.0, f"{a} hits {b} ({v:.0f} mm3) at x={x}, y={y}"


def test_magnet_top_under_board():
    m = assembly.moving(0, 0)["magnet"]
    assert m.bounding_box()[5] <= dims.Z_PCB_BOTTOM - dims.GAP + 0.01


def test_switches_trip_at_home():
    """SS-10GL13: the hinge lever trips SWITCH_REACH (3.4) beyond the body's lever side."""
    r = dims.SWITCH_REACH
    assert abs(r - 3.4) < 0.01
    # X: the head's left face at X_HOME is SWITCH_REACH from the switch body.
    sw = assembly.moving(dims.X_HOME, 0)["x_switch"]
    assert abs(sw.bounding_box()[3] - (dims.X_HOME - dims.HEAD_LX / 2 - r)) < 0.01
    # Its length runs along y (the lever acts along x, across the switch's height), within
    # the head's width so the head's face meets the lever.
    b = sw.bounding_box()
    assert abs(b[3] - b[0] - dims.SWITCH[1]) < 0.01 and abs(b[4] - b[1] - dims.SWITCH[0]) < 0.01
    assert b[4] > -dims.HEAD_HALF_Y
    # Y: the left block's front face at Y_HOME is SWITCH_REACH from the switch body, at a
    # height the block's face covers (the block starts at z = 8).
    swy = assembly.fixed()["y_switch"]
    assert abs(swy.bounding_box()[4] - (dims.Y_HOME - dims.BLOCK_L / 2 - r)) < 0.01
    assert swy.bounding_box()[2] >= 8.0 - 0.01


@pytest.mark.parametrize("i", range(4))
def test_partition_piece(i):
    p = parts.partition(i)
    assert abs(extent(p)[2] - dims.PARTITION_T) < 0.01
```

- [ ] **Step 2: 失敗を確かめる**

Run: `python -m pytest hardware/board -k "collisions or magnet_top or trip" -v`
Expected: FAIL（`No module named 'assembly'`）

- [ ] **Step 3: 書く**

`hardware/board/assembly.py`:

```python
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
        "cross_bar": box(L_RAIL + BLOCK_W / 2 - 10, y + TUBE_Y - TUBE / 2, Z_TUBE0,
                         R_RAIL - BLOCK_W / 2 + 10, y + TUBE_Y + TUBE / 2, Z_TUBE1),
        "y_belt_clamp": parts.y_belt_clamp().translate([BOARD_CX, y + TUBE_Y, 0]),
        "head": parts.head().translate([x, y, 0]),
        "magnet": cyl(x, y, Z_MAGNET_SEAT + 2 * WASHER_T, Z_MAGNET_SEAT + 2 * WASHER_T + MAGNET_H, MAGNET_D),
    }
    for k, yy in enumerate((-X_SHAFT_DY, X_SHAFT_DY)):
        out[f"x_shaft_{k}"] = cyl_x(y + yy, Z_X_SHAFT, BOARD_CX - SHAFT_L / 2, BOARD_CX + SHAFT_L / 2, SHAFT_D)
    return out


def base_layout():
    """(name, x, y, turn about z in degrees) of the parts screwed to the base."""
    y0, y1 = Y_RAIL_Y0, Y_RAIL_Y0 + SHAFT_L
    return [
        ("shaft_support_fixed (left front)", L_RAIL, y0, 0.0),
        ("shaft_support_fixed (left back)", L_RAIL, y1, 180.0),
        ("shaft_support_slotted (right front)", R_RAIL, y0, 0.0),
        ("shaft_support_slotted (right back)", R_RAIL, y1, 180.0),
        ("y_motor_mount", BOARD_CX, Y_MOTOR_Y, 0.0),
        ("y_idler_mount", BOARD_CX, Y_IDLER_Y, 0.0),
        ("y_switch_mount", Y_SWITCH_XY[0], Y_SWITCH_XY[1], 0.0),
    ]


def fixed():
    """Everything screwed to the base or the frame, and the board above."""
    zfy = Z_Y_BELT - PULLEY_TEETH_UP
    makers = {"shaft_support_fixed": lambda: parts.shaft_support(False),
              "shaft_support_slotted": lambda: parts.shaft_support(True),
              "y_motor_mount": parts.y_motor_mount, "y_idler_mount": parts.y_idler_mount,
              "y_switch_mount": parts.y_switch_mount}
    out = {}
    for name, x, y, turn in base_layout():
        out[name] = makers[name.split(" ")[0]]().rotate([0, 0, turn]).translate([x, y, 0])
    out["y_motor"] = box(BOARD_CX - MOTOR / 2, Y_MOTOR_Y - MOTOR / 2, zfy - MOTOR_H,
                         BOARD_CX + MOTOR / 2, Y_MOTOR_Y + MOTOR / 2, zfy)
    out["y_pulley"] = cyl(BOARD_CX, Y_MOTOR_Y, zfy + MOUNT_T + 1, zfy + MOUNT_T + 1 + PULLEY_LEN, PULLEY_D)
    out["y_idler"] = parts.idler_pulley().translate([BOARD_CX, Y_IDLER_Y, Z_Y_BELT - 4.5])
    sx, sy = Y_SWITCH_XY
    out["y_switch"] = box(sx - SWITCH[0] / 2, sy - SWITCH[1] / 2, Z_Y_SWITCH, sx + SWITCH[0] / 2, sy + SWITCH[1] / 2, Z_Y_SWITCH + SWITCH[2])
    out["y_switch_terminals"] = box(sx - SWITCH[0] / 2, sy - SWITCH[1] / 2 - SWITCH_TERMINALS, Z_Y_SWITCH,
                                    sx + SWITCH[0] / 2, sy - SWITCH[1] / 2, Z_Y_SWITCH + SWITCH[2])
    out["y_idler_washer"] = cyl(BOARD_CX, Y_IDLER_Y, Z_Y_BELT - 5.5, Z_Y_BELT - 4.5, 10.0)
    for k, rail in enumerate((L_RAIL, R_RAIL)):
        out[f"y_shaft_{k}"] = cyl_y(rail, Z_Y_SHAFT, Y_RAIL_Y0, Y_RAIL_Y0 + SHAFT_L, SHAFT_D)
    for k, bx in enumerate(BAR_X):
        out[f"bar_{k}"] = box(bx - BAR / 2, FRAME_IN_Y[0], Z_PCB_BOTTOM - BAR, bx + BAR / 2, FRAME_IN_Y[1], Z_PCB_BOTTOM)
    out["board"] = box(PCB_X0, ACRYLIC_Y0, Z_PCB_BOTTOM, PCB_X1, ACRYLIC_Y1, Z_BOARD_TOP)
    return out
```

`make_board.py` に足し、`main()` の最後で呼ぶ:

```python
def print_base_layout():
    """Where each fixed part goes, measured from the base plate's front left corner."""
    import assembly
    cx, cy = dims.BASE_CORNER
    print("base layout (from the base's front left corner, mm):")
    for name, x, y, turn in assembly.base_layout():
        print(f"  {name:38s} x {x - cx:6.1f}  y {y - cy:6.1f}  turn {turn:5.1f}")
```

- [ ] **Step 4: 関門を通す**

Run: `python -m pytest hardware/board -v`
Expected: すべて PASS。ぶつかったら、テストの文の 2 つの部品のどちらかの形か `dims.py` の位置を直す（ぶつかった体積が出るので、量の見当がつく）。

- [ ] **Step 5: 書き出してコミット**

```bash
python hardware/board/make_board.py
git add hardware/board
git commit -m "board: collision checks of every part over the travel; base layout table"
```

---

### Task 7: 仕切り

**Files:** Modify: `hardware/board/parts.py`、`test_board.py`、`make_board.py`

**Interfaces:**
- Produces: `parts.partition(i: int)`（i = 0〜3）と `parts.partition_test()`。盤の座標の x、y のまま、z = 0〜PARTITION_T（z = 0 が基板の上の面）。**逆さに刷る**（テープのえぐりが上に来る）。4 枚でアクリル（x = −26.6〜226.4、y = −60.1〜259.9）の下を全部おおう。分け方: x = 99.9 と y = 99.9 で、突き合わせ（段は付けない。段を付けると、片方に必ず天井ができるため）。位置は、枠と基板の上で合わせる。

形:
- 外周（幅 4）と、行の境目の壁（幅 1.6、y = (r − 0.5) × 33.3、r = −1〜8）。**行の壁はアクリルの左右の端まで延ばして外周につなぐ**（これでひとつながりになる）。
- 列の境目の壁（幅 1.6、x = (c − 0.5) × 33.3、c = 0〜7）は、盤の 7 行（y = −16.65〜216.45）だけ。両端は行の壁につながる。
- LED テープの溝: 盤の 7 行ごとに y = r × 33.3 − 9.5 を中心に幅 10.6、下から深さ 1.0 を、すべての壁と外周からえぐる（テープは x の向きに走り、列の壁と外周の左右だけを横切る）。

- [ ] **Step 1: テストを書く**

```python
@pytest.mark.parametrize("i", range(4))
def test_partition_piece(i):
    p = parts.partition(i)
    assert abs(extent(p)[2] - dims.PARTITION_T) < 0.01


def test_partition_pieces_do_not_overlap():
    ps = [parts.partition(i) for i in range(4)]
    for a in range(4):
        for b in range(a + 1, 4):
            assert (ps[a] ^ ps[b]).volume() < 0.1, (a, b)


def test_partition_walls_and_tape_notch():
    p = parts.partition(0)
    s, ty = dims.SQUARE, dims.TAPE_DY
    assert contains(p, [[0, 0, 1.2], [s / 2, 0, 1.2]]) == [False, True]          # square empty, column wall
    assert contains(p, [[s / 2, ty, 0.5], [s / 2, ty, 1.8]]) == [False, True]    # tape notch 1.0 deep
    assert contains(p, [[s / 2, -s, 1.2]]) == [False]                            # no column walls in row -1
    assert contains(p, [[-20, -s / 2, 1.2]]) == [True]                           # row wall reaches the rim
```

（ひとつながりかどうかは、`test_printable[partition_*]` が確かめる。）

- [ ] **Step 2: 失敗を確かめる**

Run: `python -m pytest hardware/board -k partition -v`
Expected: FAIL

- [ ] **Step 3: 書く**

```python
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
```

`PARTS` に足す:

```python
    "partition_0": (lambda: parts.partition(0), 1, FLIP),
    "partition_1": (lambda: parts.partition(1), 1, FLIP),
    "partition_2": (lambda: parts.partition(2), 1, FLIP),
    "partition_3": (lambda: parts.partition(3), 1, FLIP),
    "partition_test": (parts.partition_test, 1, FLIP),
```

- [ ] **Step 4: 関門を通す**

Run: `python -m pytest hardware/board -v`
Expected: すべて PASS

- [ ] **Step 5: 書き出してコミット**

```bash
python hardware/board/make_board.py
git add hardware/board
git commit -m "board: the 2.5 partition in four pieces with LED tape notches, and a test corner"
```

---

### Task 8: アクリルの裏に彫る線と、当て具（レーザー）

**Files:** Modify: `hardware/board/make_board.py`、`test_board.py`

**Interfaces:**
- Produces: `make_board.engrave_lines() -> list[tuple[float, float, float, float]]`（アクリルを裏返してレーザーの台に置いたときの、左下を原点にした線分。x は左右反転）。`laser/acrylic_engrave.svg`（彫る線は青 `#0000ff`、合わせの外形は赤 `#ff0000`）、`laser/jig_corner.svg`（当て具、赤で切る）。

- [ ] **Step 1: テストを書く**

```python
def test_engrave_lines():
    lines = make_board.engrave_lines()
    s = dims.SQUARE
    xs = sorted({round(x1, 2) for x1, y1, x2, y2 in lines if abs(x1 - x2) < 1e-6})
    ys = sorted({round(y1, 2) for x1, y1, x2, y2 in lines if abs(y1 - y2) < 1e-6})
    assert len(xs) == 8 and len(ys) == 10
    mx, my = (253 - 7 * s) / 2, (320 - 9 * s) / 2   # 9.95, 10.15: centred on the sheet
    assert abs(xs[0] - mx) < 0.01 and abs(xs[-1] - (253 - mx)) < 0.01
    assert abs(ys[0] - my) < 0.01 and abs(ys[-1] - (320 - my)) < 0.01
    assert all(abs(b - a - s) < 0.01 for a, b in zip(xs, xs[1:]))
```

- [ ] **Step 2: 失敗を確かめる**

Run: `python -m pytest hardware/board -k engrave -v`
Expected: FAIL

- [ ] **Step 3: 書く**

`make_board.py` に足す:

```python
ACR_W, ACR_H = dims.ACRYLIC_W, dims.ACRYLIC_H


def engrave_lines():
    """Square edges on the acrylic's underside, in the sheet's coordinates (origin at its lower
    left corner as it lies face down on the laser bed, so x is mirrored). The 7 x 9 squares
    are centred on the 253 x 320 sheet."""
    s, rows = dims.SQUARE, dims.N + 2
    mx, my = (ACR_W - dims.N * s) / 2, (ACR_H - rows * s) / 2
    lines = []
    for c in range(dims.N + 1):
        x = ACR_W - (mx + c * s)
        lines.append((x, my, x, my + rows * s))
    for r in range(rows + 1):
        y = my + r * s
        lines.append((mx, y, ACR_W - mx, y))
    return lines


def write_laser(out):
    os.makedirs(out, exist_ok=True)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{ACR_W:g}mm" height="{ACR_H:g}mm" viewBox="0 0 {ACR_W:g} {ACR_H:g}">',
           '  <!-- the board acrylic face down: engrave the blue lines (square edges, mirrored); the red outline only lines it up -->',
           f'  <rect x="0" y="0" width="{ACR_W:g}" height="{ACR_H:g}" fill="none" stroke="#ff0000" stroke-width="0.1"/>']
    for x1, y1, x2, y2 in engrave_lines():
        svg.append(f'  <line x1="{x1:.2f}" y1="{ACR_H - y1:.2f}" x2="{x2:.2f}" y2="{ACR_H - y2:.2f}" stroke="#0000ff" stroke-width="0.1"/>')
    svg.append("</svg>")
    with open(os.path.join(out, "acrylic_engrave.svg"), "w") as f:
        f.write("\n".join(svg) + "\n")
    jig = ['<svg xmlns="http://www.w3.org/2000/svg" width="80mm" height="80mm" viewBox="0 0 80 80">',
           '  <!-- cut from scrap (red); tape it to the bed and push the acrylic into its inside corner at (15, 15) -->',
           '  <path d="M0 0 H80 V15 H15 V80 H0 Z" fill="none" stroke="#ff0000" stroke-width="0.1"/>',
           '</svg>']
    with open(os.path.join(out, "jig_corner.svg"), "w") as f:
        f.write("\n".join(jig) + "\n")
```

`main()` に `write_laser(os.path.join(HERE, "laser"))` を足す。

- [ ] **Step 4: 関門を通す**

Run: `python -m pytest hardware/board -v && python hardware/board/make_board.py`
Expected: すべて PASS。`laser/acrylic_engrave.svg` と `jig_corner.svg` ができる。

- [ ] **Step 5: コミット**

```bash
git add hardware/board
git commit -m "board: square lines to engrave on the acrylic's underside, and a corner stop"
```

---

### Task 9: LED を 1 マス 2 個にする（ファーム）

**Files:** Modify: `lib/hwpure/LedIndex.h`、`lib/hwpure/LedIndex.cpp`、`lib/hw/Leds.h`、`lib/hw/Leds.cpp`、`test/test_hwpure/test_main.cpp`

**Interfaces:**
- Produces: `constexpr int LEDS_PER_SQUARE = 2;`（`LedIndex.h`）。`int ledIndex(int r, int c, int n)` はマス (r, c) の 1 個目の LED の番号（2 個目はその次）。行ごとの蛇行。`Leds::MAX_LEDS = MAX_N * MAX_N * LEDS_PER_SQUARE`。

- [ ] **Step 1: テストを書きかえる**

`test/test_hwpure/test_main.cpp` の `test_led_index_serpentine` を置きかえる:

```cpp
static void test_led_index_serpentine() {
  // Two LEDs per square, rows serpentine.
  TEST_ASSERT_EQUAL_INT(0, ledIndex(0, 0, 7));
  TEST_ASSERT_EQUAL_INT(2, ledIndex(0, 1, 7));
  TEST_ASSERT_EQUAL_INT(12, ledIndex(0, 6, 7));
  TEST_ASSERT_EQUAL_INT(14, ledIndex(1, 6, 7));
  TEST_ASSERT_EQUAL_INT(26, ledIndex(1, 0, 7));
  TEST_ASSERT_EQUAL_INT(84, ledIndex(6, 0, 7));
  TEST_ASSERT_EQUAL_INT(96, ledIndex(6, 6, 7));
  bool seen[98] = {};
  for (int r = 0; r < 7; r++)
    for (int c = 0; c < 7; c++)
      for (int k = 0; k < LEDS_PER_SQUARE; k++) seen[ledIndex(r, c, 7) + k] = true;
  for (bool s : seen) TEST_ASSERT_TRUE(s);
}
```

- [ ] **Step 2: 失敗を確かめる**

この PC には PC 用のコンパイラー（gcc）がないので、手元ではテストを動かせない。PR を出したあと、GitHub Actions の `core` の job（`pio test -e native`）で確かめる。動かせる PC なら:

Run: `pio test -e native -f test_hwpure`
Expected: FAIL（`LEDS_PER_SQUARE` が未定義）

- [ ] **Step 3: 書く**

`lib/hwpure/LedIndex.h`:

```cpp
#pragma once

// Two WS2812B LEDs per square (60 LED/m tape, 16.7 mm apart on 33.3 mm squares).
constexpr int LEDS_PER_SQUARE = 2;

// First LED of square (r, c) on an n x n board wired serpentine by rows: even rows run
// left to right, odd rows right to left; a square's two LEDs follow its row's direction,
// so the second one is ledIndex + 1.
int ledIndex(int r, int c, int n);
```

`lib/hwpure/LedIndex.cpp`:

```cpp
#include "LedIndex.h"

int ledIndex(int r, int c, int n) {
  const int k = (r % 2 == 0) ? c : (n - 1 - c);
  return (r * n + k) * LEDS_PER_SQUARE;
}
```

`lib/hw/Leds.h`: 先頭の include に `#include "LedIndex.h"` を足し、`MAX_LEDS` と `begin` の説明を変える:

```cpp
  static constexpr int MAX_LEDS = MAX_N * MAX_N * LEDS_PER_SQUARE;

  // Registers n*n*LEDS_PER_SQUARE LEDs on pins::LED_DATA and caps power at 5 V / 1500 mA.
```

`lib/hw/Leds.cpp` の 3 か所:

```cpp
  FastLED.addLeds<WS2812B, pins::LED_DATA, GRB>(strip, n * n * LEDS_PER_SQUARE);
```

```cpp
      const Rgb& k = colors[r * n + c];
      const int i = ledIndex(r, c, n);
      for (int j = 0; j < LEDS_PER_SQUARE; ++j) strip[i + j] = CRGB(k.r, k.g, k.b);
```

```cpp
  for (int i = 0; i < n_ * n_ * LEDS_PER_SQUARE; ++i) strip[i] = CRGB::Black;
```

- [ ] **Step 4: ビルドが通るのを確かめる**

Run: `node tools/gen-golden.mjs && /c/.platformio/penv/Scripts/pio.exe run -e esp32dev`
Expected: `SUCCESS`

- [ ] **Step 5: コミット**

```bash
git add lib/hwpure/LedIndex.h lib/hwpure/LedIndex.cpp lib/hw/Leds.h lib/hw/Leds.cpp test/test_hwpure/test_main.cpp
git commit -m "hw: two LEDs per square (98 on the 7 x 7 board), rows serpentine"
```

---

### Task 10: README（刷る・切ってもらう・取り付ける・買う）と、設計の文書・ロードマップ

**Files:** Create: `hardware/board/README.md`。Modify: `docs/plans/2026-12-06_board-design.md`、`docs/board/roadmap.md`

- [ ] **Step 1: 表の元を出す**

Run: `python hardware/board/make_board.py`
Expected: 部品ごとの大きさ・体積・数・合計時間と、台への取り付け位置の表（台の手前左の角から）が出る。合計は約 300cm³（H+1 で約 15 時間）の見込み。大きく超えるときは、どの部品が重いかを README に書き、ロードマップの③の実験室の日数を見直す。

- [ ] **Step 2: README を書く**

`hardware/board/README.md` に、次の 5 つを書く（数字は Step 1 の出力と `dims.py` から写す）。

1. **刷る物**: ファイル、部品、数、大きさ、体積、刷る向き（逆さ・横向きの物を明記）。駒は `hardware/rig/stl/piece_base.stl` と `piece_body_fu.stl` を白で 8 組、`piece_base.stl` と `piece_body_to.stl` を黒で 8 組。最初に `partition_test.stl` を刷り、LED テープを敷いてアクリルが浮かないかを確かめてから、仕切りの 4 枚を刷る。
2. **ホームセンターで切ってもらう物**:

| 部品 | 寸法 | 数 |
|---|---|---|
| 台（底板、合板 12） | 444 × 444 | 1 |
| 前と後ろの壁（合板 12） | 444 × 111 | 2 |
| 左と右の壁（合板 12） | 420 × 111 | 2 |
| 基板を受ける棒（角材かアルミの角パイプ 15 × 15） | 長さ 420 | 2 |
| 橋の横棒（アルミの角パイプ 10 × 10、厚さ 1） | 長さ 374（左右の台車の受けに 10 ずつ入る） | 1 |
| 上の縁（合板 4〜5） | 前 444 × 73.6、後ろ 444 × 70.7、左 299.7 × 105.5、右 299.7 × 105.5 | 各 1 |

壁は台の上に立てる。壁の上の面は z = 111。上の縁の内側の縁は、駒を置ける範囲（7 列 × 9 行、x = −16.65〜216.45、y = −49.95〜249.75）の縁に来て、アクリルの縁（約 10）にかぶさる。基板の左の端の上には 4.4 しか空かないので、基板の線は寝かせてはんだ付けする。表の数字は `dims.py` の `FRAME_IN_*`、`BASE_CORNER`、`BOARD_*`、`RESERVE_*` から計算し直して確かめる。

3. **台への取り付け位置**: Step 1 の表（台の手前左の角からの x・y と回し方）。右の Y のシャフトの支え 2 個（長穴）は仮留めし、台車を往復させてなじませてから締める、と書く。基板を受ける棒は、前と後ろの壁の内側に、上の面が z = 105 になる高さで、x = −32 と 232（中心）に留める。横棒は、ベルトのつかみ具を通してから、左右の台車の受けに差す。
4. **生の基板**: FR-4、厚さ 1.6、片面。センサーの基板 7 枚（33.3 × 280）と、取った駒の置き場の板 2 枚（43.3 × 280）。加工機（LPKF、229 × 305 まで）に入る板から取る。
5. **ねじなど**: M3 × 8（モーターの留め 8 本）、M3 × 12（X のシャフトの締め 2 本）、M3 × 16 とナット（Y のシャフトの支え 4 組）、M3 × 6 の止めねじ（ベルトのつかみ具 1 本）、M2 × 12 とナット（X のスイッチ 2 組）、M2 × 10 のタッピンねじ（Y のスイッチ 2 本）、M4 × 12 のなべ（電磁石 1 本）と M4 のワッシャー 4 枚、M5 の半ねじボルトとナット（Y のアイドラーに長さ 45、X に長さ 30。頭の側の首がねじ山なしで、滑車がそこで回る物）と、M5 のワッシャー 2 枚、木ねじ 3.5 × 16（約 20 本）と 3.5 × 40（Y のモーターの台 4 本）。

- [ ] **Step 3: 設計の文書に、この計画で決めた 9 点を書く**

`docs/plans/2026-12-06_board-design.md` の該当する所を直す（この計画の「細かい変更」の 9 点）: 筒の底の面取り 1.5、Y のシャフトの位置（x = −88.1 と 287.9）、Y のベルトの面 41 と Y のモーター・アイドラーを両端に置くこと、取った駒の置き場の板（生の基板 43.3 × 280）、電磁石の高さをワッシャーで合わせること、台車の長さ 80 と Y の長さの内訳、横棒を y = +30 ずらすこと、ベルトの留め方（折り返しの溝）と張り方（アイドラーの長穴）、スイッチの向きと留め方。

- [ ] **Step 4: ロードマップを直す**

`docs/board/roadmap.md` の②の表で、2（STL を作る）を「済み（日付）」、6（ファーム）を「LED 98 個は済み（日付）。連続通電の上限は残り」にする。注文B-3 の「設計のあと」の一覧を、README の 2・4・5（合板、角材、アルミの角パイプ、生の基板 9 枚、ねじ）に合わせて書き直す。

- [ ] **Step 5: コミット**

```bash
git add hardware/board/README.md docs/plans/2026-12-06_board-design.md docs/board/roadmap.md
git commit -m "board: README with what to print, cut, mount and buy; design doc and roadmap follow the parts"
```
