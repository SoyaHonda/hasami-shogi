# 盤全体の部品（STL・レーザー・ファーム）実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 盤全体の設計（`docs/plans/2026-12-06_board-design.md`）から、③の実験室で刷る STL、レーザーで彫る・切るデータ、ホームセンターで切ってもらう寸法表、LED を 1 マス 2 個にするファームの変更を作る。

**Architecture:** 1マス試作（`hardware/rig/make_parts.py`）と同じく、manifold3d で部品を組み立てて STL を書き出す Python のスクリプトを `hardware/board/` に新しく作る。寸法は `dims.py` の 1 か所に集め、部品ごとの関数を `parts.py` に置き、`make_board.py` が STL とレーザーの SVG を書く。pytest で、部品ごとの大事な寸法（穴が空いているか、肉があるか、台に収まるか）と、組み上げたときにぶつからないかを確かめる。

**Tech Stack:** Python 3.10、manifold3d、trimesh（`contains` に rtree）、numpy、pytest。ファームは C++（PlatformIO、Unity のテスト）。

**Spec:** `docs/plans/2026-12-06_board-design.md`

## Global Constraints

- 単位は mm。座標は設計の文書と同じ: マス (r, c) の中心が x = c × 33.3、y = r × 33.3。z は台（底板）の上の面が 0。
- プリンターは AFINIA H+1 の 1 台。台は 255 × 205。どの STL も、刷る向きでこの中に収める（`BED = (255.0, 205.0)`）。
- 材料は ABS、積層 0.3、サポートなしで刷れる形にする（1マス試作と同じ）。
- 1マス試作の `hardware/rig/` は変えない（試作の記録として残す）。駒は `hardware/rig/stl/piece_*.stl` をそのまま刷る。
- 断面: アクリル 2 / 仕切り 2.5 / 基板 1.6 / すき間 1.5 / 電磁石 20。基板の下の面 z = 105、電磁石の上の面 z = 103.5、盤面 z = 111.1。
- XY: Y のシャフトの中心 z = 20、X のシャフトの中心 z = 73、橋の横棒（アルミ 10×10）z = 50〜60、Y のベルトの面 z = 41。シャフトは 8 × 402。
- 筒: 外径 15、長さ 24、穴 8.4。
- 電磁石が届く範囲（受けの壁を含む）: x = −15〜214.8、y = −51.3〜248.1。この範囲の z = 63 より上には、ヘッド以外の物を置かない。
- コミットの最後に `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` を付ける。

## 設計の文書からの細かい変更（この計画で決めたこと）

計画を作るときに細部を詰めて、次の 5 点を設計の文書から変えた。Task 10 で設計の文書にも書く。

1. **筒の底の面取りは 1.5**（設計の文書では 0.5）。B5 の試しの筒には、すでに両端に 0.8 の面取りが付いていた（`hardware/rig/make_parts.py` の `bushing_test`）。それでも底の縁がはみ出したので、底だけ 1.5 にする。上は 0.8 のまま。
2. **Y のシャフトの位置は x = −88.1 と 287.9**（盤の中心から ±188。設計の文書では ±約 186）。X のモーターをヘッドの通り道から外すため。
3. **Y のベルトの面は z = 41、Y のモーターは台の手前の端（橋が来ない所）に置く**（設計の文書では、ベルトの面は約 37 で、橋がモーターの上を通り越す形）。モーターを、軸を上にして印刷の台の下に吊るすと、軸の先が z = 51.3 になり、横棒の下の面 50 より上に出る。そこで、モーターは y = −82.6（Y のシャフトの手前の端から 20）に置く。橋が手前の端に来ても横棒は y = −41.3 までしか来ないので、モーターの上は通らない。
4. **取った駒の置き場の板は、生の基板（FR-4 1.6）を 43.3 × 280 に切った物**（設計の文書では印刷の板）。長さ 280 は H+1 の台に入らず、2 つに分けると継ぎ目がヘッドの通り道の上に来て支えられないため。アクリルの縁（盤の外へ 10）まで受けるので、幅は 33.3 + 10 = 43.3。生の基板は 9 枚（センサー 7 枚＋置き場 2 枚）買う。
5. **電磁石の高さは、ねじではなくワッシャーで合わせる**。電磁石は受けの段に載せ、下から M4 のねじで留める。段と電磁石のあいだに M4 のワッシャー（厚さ約 0.8）を挟んで高さを上げる。何も挟まないとき電磁石の上の面は z = 101.9、ワッシャー 2 枚で 103.5（すき間 1.5）、3 枚で 104.3（すき間 0.7）。4 枚は基板に当たるので挟まない。

## ファイルの構成

| ファイル | 役目 |
|---|---|
| `hardware/board/dims.py` | 寸法と座標（設計の文書の数字）をすべてここに置く |
| `hardware/board/geom.py` | 箱・円柱・円すい・長穴を作る小さな関数 |
| `hardware/board/parts.py` | 部品ごとの関数（どれも `mf.Manifold` を返す） |
| `hardware/board/assembly.py` | 部品を盤の座標に置く関数（ぶつかりの確かめに使う） |
| `hardware/board/make_board.py` | STL とレーザーの SVG を書く。刷る数と体積を表にして出す |
| `hardware/board/test_board.py` | pytest。部品ごとの寸法と、組み上げたときのぶつかり |
| `hardware/board/README.md` | 刷る物・数・時間、ホームセンターで切る寸法、買う物 |
| `hardware/board/stl/*.stl`、`hardware/board/laser/*.svg` | 書き出したデータ（コミットする） |
| `lib/hwpure/LedIndex.{h,cpp}`、`lib/hw/Leds.{h,cpp}`、`test/test_hwpure/test_main.cpp` | LED を 1 マス 2 個にする |

---

### Task 1: 土台（寸法・形の関数・テストの仕組み）と、筒

**Files:**
- Create: `hardware/board/dims.py`
- Create: `hardware/board/geom.py`
- Create: `hardware/board/parts.py`
- Create: `hardware/board/make_board.py`
- Create: `hardware/board/test_board.py`

**Interfaces:**
- Produces: `dims` の定数（下のコードのとおり）。`geom.box(x0,y0,z0,x1,y1,z1)`、`geom.cyl(cx,cy,z0,z1,d)`、`geom.cyl_x(y,z,x0,x1,d)`、`geom.cyl_y(x,z,y0,y1,d)`、`geom.cone(cx,cy,z0,z1,d0,d1)`、`geom.slot(cx,cy,z0,z1,d,length,along="x")`。`parts.bushing() -> mf.Manifold`。`make_board.PARTS: dict[str, tuple[callable, int]]`（名前 → (作る関数, 刷る数)）。テストの `contains(m, pts) -> list[bool]`、`fits_bed(m) -> bool`。

- [ ] **Step 1: 道具を入れる**

Run: `pip install manifold3d trimesh numpy fonttools pytest rtree`
Expected: エラーなく入る。`python -c "import manifold3d, trimesh, rtree"` が何も出さずに終わる。

- [ ] **Step 2: 寸法の定数を書く**

`hardware/board/dims.py`:

```python
"""Sizes of the full board, from docs/plans/2026-12-06_board-design.md (mm).

Board coordinates: square (r, c) has its centre at x = c * SQUARE, y = r * SQUARE
(r = -1 is the machine's reserve row, r = 7 the human's). z = 0 is the top of the
base plate.
"""

SQUARE = 33.3
N = 7
BED = (255.0, 205.0)  # AFINIA H+1 build plate

# Board outline.
BOARD_X0, BOARD_X1 = -SQUARE / 2, (N - 0.5) * SQUARE        # -16.65, 216.45
RESERVE_Y0, RESERVE_Y1 = -1.5 * SQUARE, (N + 0.5) * SQUARE  # -49.95, 249.75
ACRYLIC_MARGIN = 10.0
ACRYLIC_W, ACRYLIC_H = 253.0, 320.0              # as cut on the 1st lab day (rounded)
BOARD_CY = (RESERVE_Y0 + RESERVE_Y1) / 2         # 99.9
ACRYLIC_X0, ACRYLIC_X1 = 3 * SQUARE - ACRYLIC_W / 2, 3 * SQUARE + ACRYLIC_W / 2  # -26.6, 226.4
ACRYLIC_Y0, ACRYLIC_Y1 = BOARD_CY - ACRYLIC_H / 2, BOARD_CY + ACRYLIC_H / 2      # -60.1, 259.9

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
Z_MAGNET_TOP = Z_PCB_BOTTOM - GAP                # 103.5 with two washers
WASHER_T = 0.8                                   # M4 washer
Z_MAGNET_SEAT = Z_MAGNET_TOP - MAGNET_H - 2 * WASHER_T  # 81.9: ledge the magnet sits on

# Sensor boards (rows) and reserve strips.
PCB_X0, PCB_X1 = -40.0, 240.0                    # 280 long
RESERVE_STRIP_W = SQUARE + ACRYLIC_MARGIN        # 43.3

# XY stage.
SHAFT_D, SHAFT_L = 8.0, 402.0
SHAFT_HOLE = 8.2         # printed hole a shaft is clamped in (ABS shrinks)
SHAFT_FREE = 8.6         # printed hole a shaft slides in
Z_Y_SHAFT = 20.0
Z_X_SHAFT = 73.0
Z_TUBE0, Z_TUBE1 = 50.0, 60.0    # aluminium square tube 10 x 10 (the bridge's cross bar)
TUBE = 10.0
TUBE_HOLE = 10.4
Z_Y_BELT = 41.0
BOARD_CX = 3 * SQUARE            # 99.9: board centre in x
Y_RAIL_X = (BOARD_CX - 188.0, BOARD_CX + 188.0)   # -88.1, 287.9
X_SHAFT_DY = 20.0                # X shafts at y = +-20 from the bridge centre
BLOCK_W, BLOCK_L = 30.0, 70.0    # bridge end blocks: x width, y length
Y_HOME = -SQUARE - 3.0           # bridge centre when the Y switch trips (row -1, 3 mm back-off)
Y_FAR = N * SQUARE               # 233.1: bridge centre at row 7
Y_RAIL_Y0 = (Y_HOME + Y_FAR) / 2 - SHAFT_L / 2    # -102.6: front end of the Y shafts
SUPPORT_GRIP = 10.0              # a shaft support holds this much of the shaft

# Bushings (B5: bore 8.4 worked after the bottom edge was filed).
BUSHING_OD, BUSHING_L, BUSHING_BORE = 15.0, 24.0, 8.4
BUSHING_POCKET = 15.3
BUSHING_CHAMFER_BOTTOM, BUSHING_CHAMFER_TOP = 1.5, 0.8

# Head.
HEAD_LX = 50.0                   # along x: two bushings per X shaft
HEAD_HALF_Y = X_SHAFT_DY + BUSHING_POCKET / 2 + 2.5   # 30.15
Z_HEAD_BOTTOM = Z_X_SHAFT - 10.0  # 63.0
X_HOME = -3.0                    # head centre when the X switch trips (column 0, 3 mm back-off)

# Motors and hardware.
MOTOR = 42.3
MOTOR_H = 23.0
MOTOR_HOLES = 31.0
MOTOR_BOSS = 22.0
MOTOR_SHAFT_L = 22.0
PULLEY_TEETH_UP = 11.7   # pulley teeth centre above the motor face (pulley 1 mm off the face)
M3_CLEAR, M3_NUT = 3.4, 6.4      # nut across corners with room
M4_CLEAR = 4.5
M5_CLEAR = 5.4
WOOD_SCREW = 3.6
SWITCH = (19.8, 6.4, 10.2)       # Omron SS-10GL13 body: length, thickness, height
SWITCH_HOLES = 9.5               # its two 2.35 holes, pitch

# Frame (wood, cut at a home centre).
FRAME_T = 12.0
FRAME_IN_X = (-110.1, 309.9)
FRAME_IN_Y = (-111.6, 308.4)
BAR = 15.0                       # wooden or aluminium bars under the board ends
BAR_X = (-32.0, 232.0)           # bar centres

# Partition.
WALL = 1.6
TAPE_W, TAPE_NOTCH = 10.6, 1.0   # LED tape 10 wide; pads under the walls are under 1 thick
TAPE_DY = -9.5                   # tape centre from the row centre: clear of the sensor (+-1.6) and the row edge (-15.85)
```

- [ ] **Step 3: 形の関数を書く**

`hardware/board/geom.py`:

```python
"""Small solids for manifold3d (mm)."""
import manifold3d as mf

SEG = 96


def box(x0, y0, z0, x1, y1, z1):
    return mf.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def cyl(cx, cy, z0, z1, d):
    """Vertical cylinder."""
    return mf.Manifold.cylinder(z1 - z0, d / 2, d / 2, SEG).translate([cx, cy, z0])


def cone(cx, cy, z0, z1, d0, d1):
    """Vertical truncated cone, diameter d0 at z0 and d1 at z1."""
    return mf.Manifold.cylinder(z1 - z0, d0 / 2, d1 / 2, SEG).translate([cx, cy, z0])


def cyl_x(y, z, x0, x1, d):
    """Cylinder along x."""
    return mf.Manifold.cylinder(x1 - x0, d / 2, d / 2, SEG).rotate([0, 90, 0]).translate([x0, y, z])


def cyl_y(x, z, y0, y1, d):
    """Cylinder along y."""
    return mf.Manifold.cylinder(y1 - y0, d / 2, d / 2, SEG).rotate([-90, 0, 0]).translate([x, y0, z])


def slot(cx, cy, z0, z1, d, length, along="x"):
    """Vertical slot (round ends) of width d, centre to centre `length`."""
    h = length / 2
    if along == "x":
        return cyl(cx - h, cy, z0, z1, d) + cyl(cx + h, cy, z0, z1, d) + box(cx - h, cy - d / 2, z0, cx + h, cy + d / 2, z1)
    return cyl(cx, cy - h, z0, z1, d) + cyl(cx, cy + h, z0, z1, d) + box(cx - d / 2, cy - h, z0, cx + d / 2, cy + h, z1)
```

- [ ] **Step 4: 筒のテストを書く（失敗する）**

`hardware/board/test_board.py`:

```python
"""Checks of the full board's printed parts: python -m pytest hardware/board"""
import os
import sys

import numpy as np
import pytest
import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dims  # noqa: E402
import parts  # noqa: E402


def mesh(m):
    t = m.to_mesh()
    return trimesh.Trimesh(vertices=t.vert_properties[:, :3], faces=t.tri_verts)


def contains(m, pts):
    """True where the point is inside the part's material."""
    return list(mesh(m).contains(np.array(pts, dtype=float)))


def extent(m):
    lo, hi = np.array(m.bounding_box()[:3]), np.array(m.bounding_box()[3:])
    return hi - lo


def fits_bed(m):
    """The part, as it is printed (any turn about z by 0 or 90 degrees), fits the bed."""
    ex = extent(m)
    return (ex[0] <= dims.BED[0] and ex[1] <= dims.BED[1]) or (ex[1] <= dims.BED[0] and ex[0] <= dims.BED[1])


def test_bushing_shape():
    b = parts.bushing()
    assert mesh(b).is_watertight
    assert np.allclose(extent(b), [15.0, 15.0, 24.0], atol=0.05)
    # Bore 8.4 open along the axis; wall between r = 4.2 and 7.5.
    assert contains(b, [[0, 0, 12], [6, 0, 12], [4.4, 0, 12]]) == [False, True, True]
    # Bottom chamfer 1.5: at z = 0.5 the hole reaches r = 4.2 + 1.0, at z = 2 only 4.2.
    assert contains(b, [[5.0, 0, 0.5], [5.0, 0, 2.0]]) == [False, True]
    # Top chamfer 0.8: at z = 23.8 the hole reaches r = 4.2 + 0.6.
    assert contains(b, [[4.6, 0, 23.8], [4.6, 0, 22.0]]) == [False, True]
```

- [ ] **Step 5: テストが失敗するのを確かめる**

Run: `python -m pytest hardware/board -v`
Expected: FAIL（`ModuleNotFoundError: No module named 'parts'`）

- [ ] **Step 6: 筒を書く**

`hardware/board/parts.py`:

```python
"""Printed parts of the full board (docs/plans/2026-12-06_board-design.md).

Every function returns a manifold3d Manifold in its own frame, as described in its
docstring; make_board.py turns each one to its printing pose. Sizes come from dims.py.
"""
from dims import *  # noqa: F401,F403
from geom import box, cone, cyl, cyl_x, cyl_y, slot  # noqa: F401


def bushing():
    """Sliding sleeve, LM8UU size, bore 8.4 (B5). Axis along z from z = 0 (the side on the
    bed: chamfered 1.5 so the first layers' squeeze-out stays out of the bore) to z = 24
    (chamfered 0.8)."""
    b, cb, ct = BUSHING_BORE, BUSHING_CHAMFER_BOTTOM, BUSHING_CHAMFER_TOP
    part = cyl(0, 0, 0, BUSHING_L, BUSHING_OD) - cyl(0, 0, -1, BUSHING_L + 1, b)
    part -= cone(0, 0, -0.01, cb, b + 2 * cb + 0.02, b)
    part -= cone(0, 0, BUSHING_L - ct, BUSHING_L + 0.01, b, b + 2 * ct + 0.02)
    return part
```

- [ ] **Step 7: テストが通るのを確かめる**

Run: `python -m pytest hardware/board -v`
Expected: `test_bushing_shape PASSED`

- [ ] **Step 8: 書き出すスクリプトを書く**

`hardware/board/make_board.py`:

```python
"""Printed parts and laser files of the full board.

    pip install manifold3d trimesh numpy fonttools rtree
    python hardware/board/make_board.py     # writes hardware/board/stl/*.stl, laser/*.svg
"""
import os
import sys

import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import parts  # noqa: E402

# name -> (function, how many to print). Each part is printed as its function returns it
# (already in its printing pose, from z = 0 up).
PARTS = {
    "bushing": (parts.bushing, 10),  # 8 used, 2 spare
}

PRINT_RATE_CM3_H = 20.0  # H+1, ABS, 0.3 layers: about 20 cm3 an hour (1st lab day)


def to_trimesh(m):
    t = m.to_mesh()
    return trimesh.Trimesh(vertices=t.vert_properties[:, :3], faces=t.tri_verts)


def write_stls(out):
    os.makedirs(out, exist_ok=True)
    total = 0.0
    for name, (make, count) in PARTS.items():
        m = make()
        lo = m.bounding_box()[2]
        m = m.translate([0, 0, -lo])
        t = to_trimesh(m)
        assert t.is_watertight, name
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

- [ ] **Step 9: 書き出せるか確かめる**

Run: `python hardware/board/make_board.py`
Expected: `bushing  15.0 x 15.0 x 24.0 ... x 10` と合計の行が出て、`hardware/board/stl/bushing.stl` ができる。

- [ ] **Step 10: コミット**

```bash
git add hardware/board/dims.py hardware/board/geom.py hardware/board/parts.py hardware/board/make_board.py hardware/board/test_board.py hardware/board/stl/bushing.stl
git commit -m "board: sizes, solids and tests for the full board's parts; the bushing with a 1.5 bottom chamfer"
```

---

### Task 2: Y のシャフトの支え（留める側・なじませる側）

**Files:**
- Modify: `hardware/board/parts.py`（関数を足す）
- Modify: `hardware/board/test_board.py`（テストを足す）
- Modify: `hardware/board/make_board.py`（`PARTS` に足す）

**Interfaces:**
- Consumes: `geom.box, cyl, cyl_y, slot`、`dims.Z_Y_SHAFT, SHAFT_HOLE, SUPPORT_GRIP, WOOD_SCREW, M3_CLEAR, M3_NUT`
- Produces: `parts.shaft_support(slotted: bool) -> mf.Manifold`。枠: シャフトの軸が y の向き、軸は x = 0、z = Z_Y_SHAFT。支えは y = 0〜SUPPORT_GRIP（y = 0 がシャフトの端の面）。底は z = 0。

- [ ] **Step 1: テストを書く**

`test_board.py` に足す:

```python
@pytest.mark.parametrize("slotted", [False, True])
def test_shaft_support(slotted):
    s = parts.shaft_support(slotted)
    assert mesh(s).is_watertight and fits_bed(s)
    z = dims.Z_Y_SHAFT
    # The shaft hole (8.2) runs along y at x = 0, z = 20; material under it.
    assert contains(s, [[0, 5, z], [0, 5, z - 6]]) == [False, True]
    # Clamp slit above the hole, 1.5 wide.
    assert contains(s, [[0, 5, z + 8]]) == [False]
    # Wood screw holes at x = +-14: round when fixed, slots +-3 along x when slotted.
    assert contains(s, [[14, 5, 1.5]]) == [False]
    assert contains(s, [[16.5, 5, 1.5]]) == [not slotted]
```

- [ ] **Step 2: 失敗を確かめる**

Run: `python -m pytest hardware/board -k shaft_support -v`
Expected: FAIL（`AttributeError: module 'parts' has no attribute 'shaft_support'`）

- [ ] **Step 3: 書く**

`parts.py` に足す:

```python
def shaft_support(slotted):
    """Holds one end of a Y shaft (SUPPORT_GRIP of it) at z = Z_Y_SHAFT. Shaft along y at
    x = 0; the shaft's end face is at y = 0. A slit over the hole and an M3 screw across it
    clamp the shaft. Two wood screws into the base at x = +-14; on the right rail they are
    slots +-3 along x, so the support can follow the bridge before it is tightened."""
    z, g = Z_Y_SHAFT, SUPPORT_GRIP
    part = box(-20, 0, 0, 20, g, 4) + box(-9, 0, 0, 9, g, z + 11)
    part -= cyl_y(0, z, -1, g + 1, SHAFT_HOLE)
    part -= box(-0.75, -1, z, 0.75, g + 1, z + 12)                     # slit
    part -= cyl_x(g / 2, z + 7, -10, 10, M3_CLEAR)                    # clamp screw
    part -= cyl_x(g / 2, z + 7, 6, 10, M3_NUT)                        # nut side (round recess)
    for x in (-14, 14):
        part -= slot(x, g / 2, -1, 5, WOOD_SCREW, 6, "x") if slotted else cyl(x, g / 2, -1, 5, WOOD_SCREW)
    return part
```

`make_board.py` の `PARTS` に足す:

```python
    "shaft_support_fixed": (lambda: parts.shaft_support(False), 2),
    "shaft_support_slotted": (lambda: parts.shaft_support(True), 2),
```

- [ ] **Step 4: 通るのを確かめる**

Run: `python -m pytest hardware/board -v`
Expected: すべて PASS

- [ ] **Step 5: 書き出してコミット**

Run: `python hardware/board/make_board.py`

```bash
git add hardware/board
git commit -m "board: Y shaft supports, fixed and slotted"
```

---

### Task 3: 橋の左右の台車

**Files:**
- Modify: `hardware/board/parts.py`、`hardware/board/test_board.py`、`hardware/board/make_board.py`

**Interfaces:**
- Consumes: `bushing` の寸法、`dims.BLOCK_W, BLOCK_L, X_SHAFT_DY, Z_X_SHAFT, Z_Y_SHAFT, Z_TUBE0, Z_TUBE1, TUBE_HOLE, MOTOR*, PULLEY_TEETH_UP, SWITCH*`
- Produces: `parts.y_block(left: bool) -> mf.Manifold`。枠: x = 0 が Y のシャフトの軸（台車の真ん中）、y = 0 が台車の真ん中（＝橋の真ん中）、z は台の座標のまま（z = 0 が台の上の面）。盤の内側（ヘッドのある側）が、左の台車では +x、右の台車では −x。刷る向き: そのまま（z の下から）。

形:
- 本体: x = −15〜15、y = −35〜35、z = 8〜83。
- Y の筒の受け: y の向きの穴 φ15.3 を 2 つ（y = −35〜−10 と 10〜35。両端に開いていて、筒を外から押し込む）、軸 x = 0、z = 20。あいだは φ10 で通す（シャフト 8 が当たらない）。
- X のシャフトの穴: x の向き、y = ±20、z = 73。左は φ8.2 で、上に幅 1.5 の切れ目と、y の向きの M3 で締める。右は φ8.6 で締めない（シャフトが少し動けて、左右の平行のずれを逃がす）。
- 横棒の受け: 内側の面に 10.4 角、深さ 10 の穴（y = 0、z = 49.8〜60.2）。
- 左だけ X のモーターの台: 内側へ張り出した板（左の台車の枠で x = 15〜58、y = −22〜22、z = 61.3〜65.3）。モーターは板の下から M3 4 本で吊るす（穴は板の中心から ±15.5）。モーターの中心は x = 36.5（盤の座標で −51.6）。軸の出っ張りの穴 φ23。
- 左だけ X のスイッチの腕: 本体の上から内側へ、x = 15〜66、y = −5〜5、z = 84.5〜88.5。先に SS-10GL13 を寝かせて付ける穴（M2、間隔 9.5）。レバーの先は、ヘッドの中心が x = −3（盤の座標）のとき、電磁石の左の面に触れる位置（盤の座標で x = −3 − 12.5 − 2.5 = −18）。
- 右だけ X のアイドラーの台: 内側へ張り出した板（右の台車の枠で x = −15〜−40、y = −12〜12、z = 61〜65）に、M5 の半ねじボルトを立てる穴 φ5.4（x = −30、y = 0）。

- [ ] **Step 1: テストを書く**

```python
@pytest.mark.parametrize("left", [True, False])
def test_y_block(left):
    b = parts.y_block(left)
    assert mesh(b).is_watertight and fits_bed(b)
    s = 1 if left else -1  # +x is inward on the left block
    # Y bushing pockets around the Y shaft (axis y, x = 0, z = 20).
    assert contains(b, [[0, 22, 20], [0, -22, 20], [0, 22, 20 - 9]]) == [False, False, True]
    # X shaft holes at y = +-20, z = 73, through the block along x.
    assert contains(b, [[0, 20, 73], [0, -20, 73], [0, 0, 73]]) == [False, False, True]
    # Cross bar socket on the inner face.
    assert contains(b, [[s * 12, 0, 55], [s * 2, 0, 55]]) == [False, True]
    if left:
        # Motor plate inward, with the boss hole at its centre (x = 36.5).
        assert contains(b, [[36.5, 0, 63], [36.5 + 18, 0, 63]]) == [False, True]


def test_y_block_shaft_holes_differ():
    # Left clamps the X shafts (8.2 with a slit), right lets them slide (8.6).
    l, r = parts.y_block(True), parts.y_block(False)
    assert contains(l, [[0, 20 + 4.2, 73 - 0.5]]) == [True]
    assert contains(r, [[0, 20 + 4.2, 73 - 0.5]]) == [False]
```

- [ ] **Step 2: 失敗を確かめる**

Run: `python -m pytest hardware/board -k y_block -v`
Expected: FAIL（`no attribute 'y_block'`）

- [ ] **Step 3: 書く**

```python
def y_block(left):
    """One end of the bridge: rides a Y shaft on two bushings and holds the X shafts and the
    cross bar. Frame: x = 0 on the Y shaft, y = 0 at the bridge centre, z as on the base.
    Inward (towards the head) is +x for the left block, -x for the right one."""
    s = 1 if left else -1
    hw, hl = BLOCK_W / 2, BLOCK_L / 2
    part = box(-hw, -hl, 8, hw, hl, Z_X_SHAFT + 10)
    # Y bushings and the Y shaft's clearance.
    for y0, y1 in ((-hl - 1, -10), (10, hl + 1)):     # open at the ends: bushings pressed in
        part -= cyl_y(0, Z_Y_SHAFT, y0, y1, BUSHING_POCKET)
    part -= cyl_y(0, Z_Y_SHAFT, -hl - 1, hl + 1, 10.0)
    # X shafts.
    for y in (-X_SHAFT_DY, X_SHAFT_DY):
        if left:
            part -= cyl_x(y, Z_X_SHAFT, -hw - 1, hw + 1, SHAFT_HOLE)
            part -= box(-hw - 1, y - 0.75, Z_X_SHAFT, hw + 1, y + 0.75, Z_X_SHAFT + 11)  # slit
            part -= cyl_y(0, Z_X_SHAFT + 6, y - 8, y + 8, M3_CLEAR)                       # clamp
        else:
            part -= cyl_x(y, Z_X_SHAFT, -hw - 1, hw + 1, SHAFT_FREE)
    # Cross bar socket, 10 deep from the inner face.
    xi = s * hw
    part -= box(min(xi, xi - s * 10), -TUBE_HOLE / 2, Z_TUBE0 - 0.2, max(xi, xi - s * 10), TUBE_HOLE / 2, Z_TUBE1 + 0.2)
    if left:
        # X motor hung under a plate, shaft up; teeth centre at Z_X_SHAFT.
        zf = Z_X_SHAFT - PULLEY_TEETH_UP           # 61.3: motor face
        mx = 36.5
        part += box(hw - 1, -22, zf, mx + 21.5, 22, zf + 4)
        part -= cyl(mx, 0, zf - 1, zf + 5, MOTOR_BOSS + 1)
        for dx in (-MOTOR_HOLES / 2, MOTOR_HOLES / 2):
            for dy in (-MOTOR_HOLES / 2, MOTOR_HOLES / 2):
                part -= cyl(mx + dx, dy, zf - 1, zf + 5, M3_CLEAR)
        # X switch arm over everything but the magnet; the lever meets the magnet's side
        # when the head centre is at X_HOME.
        part += box(hw - 1, -5, 84.5, 66, 5, 88.5) + box(-hw, -5, Z_X_SHAFT + 10 - 0.01, hw, 5, 88.5)
        for dx in (0, SWITCH_HOLES):
            part -= cyl(44 + dx, 0, 84, 89, 2.2)
    else:
        # X idler: an M5 half-threaded bolt standing in a plate inward.
        part += box(-40, -12, 61, -hw + 1, 12, 65)
        part -= cyl(-30, 0, 60, 66, M5_CLEAR)
    return part
```

`PARTS` に足す:

```python
    "y_block_left": (lambda: parts.y_block(True), 1),
    "y_block_right": (lambda: parts.y_block(False), 1),
```

- [ ] **Step 4: 通るのを確かめる**

Run: `python -m pytest hardware/board -v`
Expected: すべて PASS。台に入らない（`fits_bed` が False）ときは、腕や板の長さを縮めずに、テストの失敗をそのまま報告する（形の決め直しが要る）。

- [ ] **Step 5: 書き出してコミット**

Run: `python hardware/board/make_board.py`

```bash
git add hardware/board
git commit -m "board: the bridge's end blocks, with the X motor, X switch and X idler"
```

---

### Task 4: ヘッド

**Files:**
- Modify: `hardware/board/parts.py`、`hardware/board/test_board.py`、`hardware/board/make_board.py`

**Interfaces:**
- Consumes: `dims.HEAD_LX, HEAD_HALF_Y, Z_HEAD_BOTTOM, Z_X_SHAFT, Z_MAGNET_SEAT, MAGNET_D, M4_CLEAR, X_SHAFT_DY`
- Produces: `parts.head() -> mf.Manifold`。枠: x = 0、y = 0 がヘッドの真ん中（電磁石の軸）、z は台の座標のまま。

形:
- 本体: x = −25〜25、y = −30.15〜30.15、z = 63〜83.5。
- X の筒の受け: x の向きの穴 φ15.3 を、y = ±20、z = 73 に、x = −26〜−1 と 1〜26 の 2 つずつ（外の端に開いていて、筒を外から押し込む。真ん中の厚さ 2 の壁で止まる）。真ん中の壁は φ10 で通す。
- ベルト: 片方の走り（y = +6）は、ヘッドの真ん中の上下の溝（幅 7、深さ 2.5 の歯の溝）で挟み、M3 2 本で締める。もう片方の走り（y = −6）は、幅 8、高さ 8 の通り道で素通りさせる（z = 69〜77）。
- 電磁石の受け: 上に円筒の壁（内径 25.6、外径 30.6、z = 81.9〜88）。段は z = 81.9（`Z_MAGNET_SEAT`）。真ん中に M4 の穴 φ4.5 を下まで、下の面に M4 のなべの頭のくぼみ φ9.5 深さ 3。電磁石の線を出す切り欠き（幅 6）を壁の −x 側に。

- [ ] **Step 1: テストを書く**

```python
def test_head():
    h = parts.head()
    assert mesh(h).is_watertight and fits_bed(h)
    ex = extent(h)
    assert ex[0] <= 50.01 and ex[1] <= 2 * dims.HEAD_HALF_Y + 0.01
    lo = h.bounding_box()[2]
    assert abs(lo - dims.Z_HEAD_BOTTOM) < 0.01
    # Bushing pockets on both X shafts, open outward, with a 2 thick web at x = 0.
    assert contains(h, [[-12, 20, 73], [12, -20, 73], [0, 20, 73 + 5.5]]) == [False, False, True]
    # Magnet seat: empty above 81.9 inside the cup, material just below.
    assert contains(h, [[8, 0, 84], [8, 0, 81.0]]) == [False, True]
    # M4 hole through the centre.
    assert contains(h, [[0, 0, 70]]) == [False]
    # The return run of the X belt passes through freely at y = -6.
    assert contains(h, [[0, -6, 73]]) == [False]
```

- [ ] **Step 2: 失敗を確かめる**

Run: `python -m pytest hardware/board -k head -v`
Expected: FAIL（`no attribute 'head'`）

- [ ] **Step 3: 書く**

```python
def head():
    """Carriage on the X shafts carrying the electromagnet. Frame: x = y = 0 on the magnet's
    axis, z as on the base. Four bushings (two per X shaft). The X belt's upper run (y = +6)
    is clamped in toothed grooves at the centre; the other run (y = -6) passes through. The
    magnet rests on a ledge at Z_MAGNET_SEAT (washers under it raise it) and is held by an M4
    screw from below into its back."""
    hx, hy = HEAD_LX / 2, HEAD_HALF_Y
    top = Z_MAGNET_SEAT + 1.6                     # 83.5: top of the body under the cup
    part = box(-hx, -hy, Z_HEAD_BOTTOM, hx, hy, top)
    for y in (-X_SHAFT_DY, X_SHAFT_DY):
        part -= cyl_x(y, Z_X_SHAFT, -hx - 1, -1, BUSHING_POCKET)   # open outward
        part -= cyl_x(y, Z_X_SHAFT, 1, hx + 1, BUSHING_POCKET)
        part -= cyl_x(y, Z_X_SHAFT, -hx - 1, hx + 1, 10.0)
    # X belt: clamp the y = +6 run, let the y = -6 run through.
    part -= box(-hx - 1, -6 - 4, Z_X_SHAFT - 4, hx + 1, -6 + 4, Z_X_SHAFT + 4)
    part -= box(-hx - 1, 6 - 3.5, Z_X_SHAFT - 1, hx + 1, 6 + 3.5, Z_X_SHAFT + 1)
    for x in (-12, 12):
        part -= cyl(x, 6, Z_HEAD_BOTTOM - 1, top + 1, M3_CLEAR)
    # Magnet cup.
    part += cyl(0, 0, top - 0.01, Z_MAGNET_SEAT + 6.1, MAGNET_D + 5.6)
    part -= cyl(0, 0, Z_MAGNET_SEAT, Z_MAGNET_SEAT + 7, MAGNET_D + 0.6)
    part -= box(-MAGNET_D / 2 - 4, -3, Z_MAGNET_SEAT, -MAGNET_D / 2 + 1, 3, Z_MAGNET_SEAT + 7)  # leads
    part -= cyl(0, 0, Z_HEAD_BOTTOM - 1, Z_MAGNET_SEAT + 1, M4_CLEAR)
    part -= cyl(0, 0, Z_HEAD_BOTTOM - 1, Z_HEAD_BOTTOM + 3, 9.5)
    return part
```

注: ヘッドの中心の M4 の穴は、y = 0 で X のベルトの通り道（y = −6 ± 4）と重ならない。重なってテストが落ちるときは、ベルトの通り道を y = −8 にずらし、X のモーターとアイドラーの位置（Task 3）も同じだけずらす。

`PARTS` に足す: `"head": (parts.head, 1),`

- [ ] **Step 4: 通るのを確かめる**

Run: `python -m pytest hardware/board -v`
Expected: すべて PASS

- [ ] **Step 5: 書き出してコミット**

```bash
python hardware/board/make_board.py
git add hardware/board
git commit -m "board: the head, with four bushings, the X belt clamp and the magnet cup"
```

---

### Task 5: Y の駆動（モーターの台、アイドラー、ベルトのつかみ具）と Y のスイッチ

**Files:**
- Modify: `hardware/board/parts.py`、`hardware/board/test_board.py`、`hardware/board/make_board.py`

**Interfaces:**
- Consumes: `dims.Z_Y_BELT, MOTOR*, PULLEY_TEETH_UP, M5_CLEAR, WOOD_SCREW, Z_TUBE0, Z_TUBE1, TUBE, SWITCH*`
- Produces:
  - `parts.y_motor_mount() -> mf.Manifold`: 台に木ねじで留める机の形。天板の下の面が z = Z_Y_BELT − PULLEY_TEETH_UP − 4 − 1（モーターの面）。枠: x = y = 0 がモーターの軸。
  - `parts.idler_pulley() -> mf.Manifold`: つば付きの滑車（歯なし）。外径 12.2（ベルトの面）、つば 18、幅 9、穴 5.4。枠: 軸が z、z = 0 から。X と Y で 1 個ずつ、予備 1 個。
  - `parts.y_idler_mount() -> mf.Manifold`: M5 のボルトを立てる台。ボルトの軸 x = y = 0、滑車の真ん中が z = Z_Y_BELT。
  - `parts.y_belt_clamp() -> mf.Manifold`: 横棒（10×10）にはめる輪と、下へ伸びてベルトを挟む舌。枠: x = 0 が橋の真ん中（盤の x = 99.9）、y = 0 が横棒の軸、z は台の座標。
  - `parts.y_switch_mount() -> mf.Manifold`: 台に木ねじで留め、SS-10GL13 をレバーを上にして立てる。

形の決まり:
- モーターの台: 天板 56 × 56 × 4、角に 4 本の脚（モーターの体 ±21.15 をよけて、±21.5〜28）、脚の外に木ねじの耳。天板の真ん中に φ23、M3 の穴 4 つ（±15.5）。モーターの面 z = 41 − 11.7 = 29.3 → 天板は z = 29.3〜33.3。モーターの体は z = 6.3〜29.3 で台から浮く。軸の先は 51.3 で横棒の下の面 50 より上なので、モーターは橋が来ない手前の端（y = −82.6）に置く（この計画の「細かい変更」の 3）。
- アイドラーの台: 奥の端（y = 284.4）。滑車の真ん中が z = 41。
- ベルトのつかみ具: 横棒の真ん中（x = 99.9）。上の面は z = 62（ヘッドの下の面 63 より 1 低い）。

- [ ] **Step 1: テストを書く**

```python
def test_y_drive_parts():
    m = parts.y_motor_mount()
    assert mesh(m).is_watertight and fits_bed(m)
    zf = dims.Z_Y_BELT - dims.PULLEY_TEETH_UP          # 29.3
    assert contains(m, [[0, 0, zf + 2], [20, 0, zf + 2]]) == [False, True]
    p = parts.idler_pulley()
    assert mesh(p).is_watertight
    assert contains(p, [[0, 0, 4.5], [5, 0, 4.5]]) == [False, True]
    i = parts.y_idler_mount()
    assert mesh(i).is_watertight and fits_bed(i)
    assert contains(i, [[0, 0, 2]]) == [False]
    c = parts.y_belt_clamp()
    assert mesh(c).is_watertight and fits_bed(c)
    assert contains(c, [[0, 0, 55]]) == [False]                    # the tube goes through
    assert contains(c, [[0, 0, 45]]) == [True]                     # tongue down to the belt
    assert c.bounding_box()[5] <= dims.Z_HEAD_BOTTOM - 1 + 0.01     # the head passes over it
    w = parts.y_switch_mount()
    assert mesh(w).is_watertight and fits_bed(w)
```

- [ ] **Step 2: 失敗を確かめる**

Run: `python -m pytest hardware/board -k y_drive -v`
Expected: FAIL

- [ ] **Step 3: 書く**

```python
def y_motor_mount():
    """Table the Y motor hangs under, shaft up, at the front end of the base (outside the
    bridge's travel). Frame: x = y = 0 on the motor shaft, z as on the base."""
    zf = Z_Y_BELT - PULLEY_TEETH_UP
    part = box(-28, -28, zf, 28, 28, zf + 4)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * 24.75, sy * 24.75                       # legs 21.5..28 clear the motor
            part += box(cx - 3.25, cy - 3.25, 0, cx + 3.25, cy + 3.25, zf + 0.01)
            part += box(cx - 3.25 + sx * 6.5, cy - 3.25, 0, cx + 3.25 + sx * 6.5, cy + 3.25, 4)
            part -= cyl(cx + sx * 7.5, cy, -1, 5, WOOD_SCREW)
    part -= cyl(0, 0, zf - 1, zf + 5, MOTOR_BOSS + 1)
    for dx in (-MOTOR_HOLES / 2, MOTOR_HOLES / 2):
        for dy in (-MOTOR_HOLES / 2, MOTOR_HOLES / 2):
            part -= cyl(dx, dy, zf - 1, zf + 5, M3_CLEAR)
    return part


def idler_pulley():
    """Plain flanged pulley for the belt's far end, on an M5 half-threaded bolt's shank."""
    part = cyl(0, 0, 0, 1.2, 18) + cyl(0, 0, 1.2, 7.8, 12.2) + cyl(0, 0, 7.8, 9.0, 18)
    return part - cyl(0, 0, -1, 10, M5_CLEAR)


def y_idler_mount():
    """Stand for the Y idler's M5 bolt at the back end of the base, pulley centre at
    Z_Y_BELT. Frame: x = y = 0 on the bolt, z as on the base."""
    zb = Z_Y_BELT - 4.5 - 1                       # top of the stand under the pulley
    part = box(-15, -12, 0, 15, 12, 4) + box(-7, -7, 0, 7, 7, zb)
    part -= cyl(0, 0, -1, zb + 1, M5_CLEAR)
    part -= cyl(0, 0, -1, 4, 9.0)                # bolt head from below
    for x in (-11, 11):
        part -= cyl(x, 0, -1, 5, WOOD_SCREW)
    return part


def y_belt_clamp():
    """Collar on the 10 x 10 cross bar at the board's centre line with a tongue down to the
    Y belt, which it clamps (toothed side in) with two M3 screws. Frame: x = 0 at the board
    centre, y = 0 on the tube's axis, z as on the base."""
    part = box(-10, -8, Z_TUBE0 - 3, 10, 8, Z_TUBE1 + 2)       # top 62: the head (63) passes over
    part -= box(-11, -TUBE_HOLE / 2, Z_TUBE0 - 0.2, 11, TUBE_HOLE / 2, Z_TUBE1 + 0.2)
    part += box(-10, -4, Z_Y_BELT - 6, 10, 4, Z_TUBE0 - 2.99)
    part -= box(-11, -3.5, Z_Y_BELT - 1, 11, 3.5, Z_Y_BELT + 1)   # belt slot, 7 x 2
    for x in (-6, 6):
        part -= cyl_y(x, Z_Y_BELT, -5, 5, M3_CLEAR)
    return part


def y_switch_mount():
    """Stand for the Y home switch on the base at the front, the lever up, pressed by the
    left block's underside at the front end of its travel."""
    l, t, h = SWITCH
    part = box(-15, -8, 0, 15, 8, 3) + box(-l / 2, -1.5, 0, l / 2, 1.5, 12)
    for dx in (-SWITCH_HOLES / 2, SWITCH_HOLES / 2):
        part -= cyl_y(dx, 8, -3, 3, 2.2)
    for x in (-11, 11):
        part -= cyl(x, 5, -1, 4, WOOD_SCREW)
    return part
```

`PARTS` に足す:

```python
    "y_motor_mount": (parts.y_motor_mount, 1),
    "idler_pulley": (parts.idler_pulley, 3),
    "y_idler_mount": (parts.y_idler_mount, 1),
    "y_belt_clamp": (parts.y_belt_clamp, 1),
    "y_switch_mount": (parts.y_switch_mount, 1),
```

- [ ] **Step 4: 通るのを確かめる**

Run: `python -m pytest hardware/board -v`
Expected: すべて PASS

- [ ] **Step 5: 書き出してコミット**

```bash
python hardware/board/make_board.py
git add hardware/board
git commit -m "board: Y motor table, idlers, Y belt clamp and Y switch stand"
```

---

### Task 6: 組み上げたときのぶつかりを確かめる

**Files:**
- Create: `hardware/board/assembly.py`
- Modify: `hardware/board/test_board.py`

**Interfaces:**
- Consumes: Task 2〜5 の部品関数、`dims` の座標
- Produces: `assembly.place(name, x, y) -> mf.Manifold`（部品を盤の座標に置く。`y` は橋の真ん中、`x` はヘッドの真ん中）。`assembly.moving(x, y) -> dict[str, mf.Manifold]`（橋とヘッド）、`assembly.fixed() -> dict[str, mf.Manifold]`（台に留める部品、基板の受けの棒、Y のモーターの体と軸）。

- [ ] **Step 1: テストを書く**

```python
import assembly  # noqa: E402

CORNERS = [(dims.X_HOME, dims.Y_HOME), (6 * dims.SQUARE, dims.Y_HOME),
           (dims.X_HOME, dims.Y_FAR), (6 * dims.SQUARE, dims.Y_FAR), (3 * dims.SQUARE, 3 * dims.SQUARE)]


@pytest.mark.parametrize("x,y", CORNERS)
def test_nothing_collides(x, y):
    mov, fix = assembly.moving(x, y), assembly.fixed()
    for a, ma in mov.items():
        for b, mb in fix.items():
            assert (ma ^ mb).volume() < 1.0, f"{a} hits {b} at x={x}, y={y}"


@pytest.mark.parametrize("x,y", CORNERS)
def test_head_clears_bridge(x, y):
    mov = assembly.moving(x, y)
    head = mov.pop("head")
    for b, mb in mov.items():
        if b.startswith("bushing"):
            continue
        assert (head ^ mb).volume() < 1.0, f"head hits {b} at x={x}, y={y}"


def test_magnet_top_under_board():
    h = assembly.moving(0, 0)["magnet"]
    assert h.bounding_box()[5] <= dims.Z_PCB_BOTTOM - dims.GAP + 0.01
```

- [ ] **Step 2: 失敗を確かめる**

Run: `python -m pytest hardware/board -k "collides or clears or magnet_top" -v`
Expected: FAIL（`No module named 'assembly'`）

- [ ] **Step 3: 書く**

`hardware/board/assembly.py`:

```python
"""Parts placed in board coordinates, to check that nothing collides over the travel."""
from dims import *  # noqa: F401,F403
from geom import box, cyl, cyl_x, cyl_y
import parts

L_RAIL, R_RAIL = Y_RAIL_X


def moving(x, y):
    """The bridge with its centre at y and the head with its centre at (x, y)."""
    out = {
        "y_block_left": parts.y_block(True).translate([L_RAIL, y, 0]),
        "y_block_right": parts.y_block(False).translate([R_RAIL, y, 0]),
        "x_motor": box(L_RAIL + 36.5 - MOTOR / 2, y - MOTOR / 2, Z_X_SHAFT - PULLEY_TEETH_UP - MOTOR_H,
                       L_RAIL + 36.5 + MOTOR / 2, y + MOTOR / 2, Z_X_SHAFT - PULLEY_TEETH_UP),
        "x_pulley": cyl(L_RAIL + 36.5, y, Z_X_SHAFT - PULLEY_TEETH_UP + 1, Z_X_SHAFT - PULLEY_TEETH_UP + 16.5, 16.0),
        "cross_bar": box(L_RAIL + BLOCK_W / 2 - 10, y - TUBE / 2, Z_TUBE0,
                         R_RAIL - BLOCK_W / 2 + 10, y + TUBE / 2, Z_TUBE1),
        "y_belt_clamp": parts.y_belt_clamp().translate([BOARD_CX, y, 0]),
        "head": parts.head().translate([x, y, 0]),
        "magnet": cyl(x, y, Z_MAGNET_SEAT + 2 * WASHER_T, Z_MAGNET_SEAT + 2 * WASHER_T + MAGNET_H, MAGNET_D),
    }
    for k, yy in enumerate((-X_SHAFT_DY, X_SHAFT_DY)):
        out[f"x_shaft_{k}"] = cyl_x(y + yy, Z_X_SHAFT, BOARD_CX - SHAFT_L / 2, BOARD_CX + SHAFT_L / 2, SHAFT_D)
    return out


def fixed():
    """Everything screwed to the base or the frame."""
    y0, y1 = Y_RAIL_Y0, Y_RAIL_Y0 + SHAFT_L
    my = y0 + 20                                   # Y motor at the front end
    zf = Z_Y_BELT - PULLEY_TEETH_UP
    out = {
        "y_motor": box(BOARD_CX - MOTOR / 2, my - MOTOR / 2, zf - MOTOR_H, BOARD_CX + MOTOR / 2, my + MOTOR / 2, zf),
        "y_motor_shaft": cyl(BOARD_CX, my, zf, zf + MOTOR_SHAFT_L, 5.0),
        "y_motor_mount": parts.y_motor_mount().translate([BOARD_CX, my, 0]),
        "y_idler_mount": parts.y_idler_mount().translate([BOARD_CX, y1 - 15, 0]),
    }
    for name, rail in (("l", L_RAIL), ("r", R_RAIL)):
        slotted = name == "r"
        out[f"support_{name}_front"] = parts.shaft_support(slotted).translate([rail, y0, 0])
        out[f"support_{name}_back"] = parts.shaft_support(slotted).rotate([0, 0, 180]).translate([rail, y1, 0])
    for k, bx in enumerate(BAR_X):
        out[f"bar_{k}"] = box(bx - BAR / 2, FRAME_IN_Y[0], Z_PCB_BOTTOM - BAR, bx + BAR / 2, FRAME_IN_Y[1], Z_PCB_BOTTOM)
    out["pcb_zone"] = box(PCB_X0, ACRYLIC_Y0, Z_PCB_BOTTOM, PCB_X1, ACRYLIC_Y1, Z_BOARD_TOP)
    return out
```

注: Y のシャフト（台の座標で固定）は、筒と台車の穴を通るので、ぶつかりの確かめから外してある。X のシャフトも同じ理由で `head_clears_bridge` から外している（`x_shaft_*` は橋の一部として扱う）。テストが「x_shaft がヘッドにぶつかる」で落ちるときは、ヘッドの φ10 の通り穴が足りないので、`test_head_clears_bridge` で `x_shaft` も除外する。

- [ ] **Step 4: 通るのを確かめる**

Run: `python -m pytest hardware/board -v`
Expected: すべて PASS。落ちたら、どの部品とどの部品が、どこでぶつかるかがテストの文に出るので、その部品の寸法（`dims.py` か関数の数字）を直して、もう一度通す。直した数字は、コミットのメッセージに書く。

- [ ] **Step 5: コミット**

```bash
git add hardware/board/assembly.py hardware/board/test_board.py hardware/board/parts.py hardware/board/dims.py hardware/board/stl
git commit -m "board: collision checks of the bridge and head over the whole travel"
```

---

### Task 7: 仕切り

**Files:**
- Modify: `hardware/board/parts.py`、`hardware/board/test_board.py`、`hardware/board/make_board.py`

**Interfaces:**
- Consumes: `dims.SQUARE, N, ACRYLIC_*, RESERVE_*, PARTITION_T, WALL, TAPE_W, TAPE_NOTCH, TAPE_DY`
- Produces: `parts.partition(i: int) -> mf.Manifold`（i = 0〜3）。盤の座標の x、y のまま、z = 0〜PARTITION_T（刷る向き。壁の下のえぐりが上に来るよう、刷るときに裏返す: make_board で `rotate([180,0,0])`）。4 枚を並べると、アクリルの外形（x = −26.65〜226.45、y = −59.95〜259.75）の下を全部おおう。分け方: x は 99.9 で 2 つ、y は 99.9 で 2 つ。

形:
- 外周の壁（幅 4）と、マスの境目の壁（幅 1.6）。境目は x = (c − 0.5) × 33.3（c = 0〜7）、y = (r − 0.5) × 33.3（r = −1〜8）。
- 取った駒の置き場の行（r = −1、7）には、x の向きの境目の壁を付けない（LED がないので区切らなくてよい。アクリルを受ける外周と、行の境目の壁だけ）。
- LED テープの溝: 盤の 7 行（r = 0〜6）ごとに、y = r × 33.3 + TAPE_DY を中心に幅 10.6 で、x の向きの壁（列の境目の壁）を下から深さ 1.0 えぐる。外周の壁も、テープが盤の外へ出る左右の所を同じくえぐる。
- 分けた所は、となりの片と半分ずつ重なる段（幅 4、半分の厚さ）にして、ずれないようにする。

- [ ] **Step 1: テストを書く**

```python
@pytest.mark.parametrize("i", range(4))
def test_partition_piece(i):
    p = parts.partition(i)
    assert mesh(p).is_watertight and fits_bed(p)
    assert abs(extent(p)[2] - dims.PARTITION_T) < 0.01


def test_partition_pieces_do_not_overlap():
    ps = [parts.partition(i) for i in range(4)]
    for a in range(4):
        for b in range(a + 1, 4):
            assert (ps[a] ^ ps[b]).volume() < 0.1, (a, b)


def test_partition_walls_and_tape_notch():
    p = parts.partition(0)   # x < 99.9, y < 99.9: holds square (0, 0)
    s = dims.SQUARE
    # Inside a square: empty. On the wall between columns 0 and 1: material.
    assert contains(p, [[0, 0, 1.2], [s / 2, 0, 1.2]]) == [False, True]
    # Over the tape (y = TAPE_DY) the column wall is cut from below 1.0 deep.
    ty = dims.TAPE_DY
    assert contains(p, [[s / 2, ty, 0.5], [s / 2, ty, 1.8]]) == [False, True]
    # Reserve row r = -1: no column walls.
    assert contains(p, [[s / 2, -s, 1.2]]) == [False]
```

- [ ] **Step 2: 失敗を確かめる**

Run: `python -m pytest hardware/board -k partition -v`
Expected: FAIL

- [ ] **Step 3: 書く**

```python
def partition(i):
    """One of four pieces of the 2.5 partition between the sensor boards and the acrylic:
    walls on the square edges (the reserve rows only along their long edges), a 4 wide rim
    under the acrylic's edge, and 1.0 deep notches under the column walls where the LED tape
    runs. Board coordinates, z = 0 on the boards. Pieces: i = 0 (x < 99.9, y < 99.9),
    1 (x >= 99.9, y < 99.9), 2 (x < 99.9, y >= 99.9), 3 (x >= 99.9, y >= 99.9); the cuts have
    half-lap steps 4 wide."""
    t, s, w = PARTITION_T, SQUARE, WALL
    rim = box(ACRYLIC_X0, ACRYLIC_Y0, 0, ACRYLIC_X1, ACRYLIC_Y1, t) - box(
        ACRYLIC_X0 + 4, ACRYLIC_Y0 + 4, -1, ACRYLIC_X1 - 4, ACRYLIC_Y1 - 4, t + 1)
    walls = rim
    for r in range(-1, N + 2):                       # row edges (along x)
        y = (r - 0.5) * s
        walls += box(BOARD_X0, y - w / 2, 0, BOARD_X1, y + w / 2, t)
    for c in range(N + 1):                           # column edges, board rows only
        x = (c - 0.5) * s
        walls += box(x - w / 2, RESERVE_Y0 + s, 0, x + w / 2, RESERVE_Y1 - s, t)
    for r in range(N):                               # LED tape notches from below
        y = r * s + TAPE_DY
        walls -= box(ACRYLIC_X0 - 1, y - TAPE_W / 2, -1, ACRYLIC_X1 + 1, y + TAPE_W / 2, TAPE_NOTCH)
    cx, cy = BOARD_CX, BOARD_CY
    x0, x1 = (ACRYLIC_X0 - 1, cx) if i in (0, 2) else (cx, ACRYLIC_X1 + 1)
    y0, y1 = (ACRYLIC_Y0 - 1, cy) if i in (0, 1) else (cy, ACRYLIC_Y1 + 1)
    piece = walls ^ box(x0, y0, -1, x1, y1, t + 1)
    # Half-lap tabs along the cuts so neighbouring pieces lock together.
    if i in (0, 2):
        piece += walls ^ box(cx, y0, t / 2, cx + 4, y1, t + 1)
    else:
        piece -= box(cx - 1, y0, t / 2, cx + 4, y1, t + 1)
    if i == 0:
        piece += walls ^ box(x0, cy, t / 2, x1, cy + 4, t + 1)
    elif i == 1:  # the corner square (cx..cx+4, cy..cy+4) is piece 2's tab, not this one's
        piece += walls ^ box(cx + 4, cy, t / 2, x1, cy + 4, t + 1)
    else:
        piece -= box(x0, cy - 1, t / 2, x1, cy + 4, t + 1)
    return piece
```

注: 片 0 の段（`cx`〜`cx + 4` の上半分）と片 1 の削り（同じ所の上半分）が組になる。テストの `fits_bed` が通らないときは、外周の幅（4）を 3 に縮める。

`make_board.py` の `PARTS` に、裏返しの印を付けて足す（壁の下のえぐりを上に向けて刷る）:

```python
    "partition_0": (lambda: parts.partition(0).rotate([180, 0, 0]), 1),
    "partition_1": (lambda: parts.partition(1).rotate([180, 0, 0]), 1),
    "partition_2": (lambda: parts.partition(2).rotate([180, 0, 0]), 1),
    "partition_3": (lambda: parts.partition(3).rotate([180, 0, 0]), 1),
```

`write_stls` は、書き出す前に xy の最小を 0 に寄せる行を足す（盤の座標のままだと、台の外にはみ出した位置で書き出されるため）:

```python
        b = m.bounding_box()
        m = m.translate([-b[0], -b[1], -b[2]])
```

（この行は、`lo = ...` と `m = m.translate([0, 0, -lo])` の 2 行と置きかえる。）

- [ ] **Step 4: 通るのを確かめる**

Run: `python -m pytest hardware/board -v`
Expected: すべて PASS

- [ ] **Step 5: 仕切りの試し刷りの片を足す**

設計の文書の「まだ確かめること」のとおり、③で LED の高さに足りるかを先に確かめるための、小さな角の片を足す。

```python
def partition_test():
    """Corner of the partition (two squares with a tape notch) to print first on the lab
    day: lay the LED tape and the acrylic on it and check the acrylic does not rock."""
    return partition(0) ^ box(BOARD_X0 - 1, -SQUARE / 2 - 1, -1, BOARD_X0 + 2 * SQUARE + 1, SQUARE / 2 + 1, PARTITION_T + 1)
```

`PARTS` に `"partition_test": (lambda: parts.partition_test().rotate([180, 0, 0]), 1),` を足す。

- [ ] **Step 6: 書き出してコミット**

```bash
python hardware/board/make_board.py
git add hardware/board
git commit -m "board: the 2.5 partition in four pieces with LED tape notches, and a test corner"
```

---

### Task 8: アクリルの裏に彫る線と、当て具（レーザー）

**Files:**
- Modify: `hardware/board/make_board.py`（`write_laser` を足す）
- Modify: `hardware/board/test_board.py`

**Interfaces:**
- Consumes: `dims.SQUARE, N, ACRYLIC_*, BOARD_X0, RESERVE_Y0`
- Produces: `make_board.engrave_lines() -> list[tuple[float, float, float, float]]`（アクリルの左下を原点にした線分 (x1, y1, x2, y2)。裏から彫るので x を左右反転してある）。`hardware/board/laser/acrylic_engrave.svg`（彫る線は青 `#0000ff`、外形の合わせ線は赤 `#ff0000`）と `laser/jig_corner.svg`（当て具。赤で切る）。

- [ ] **Step 1: テストを書く**

```python
import make_board  # noqa: E402


def test_engrave_lines():
    lines = make_board.engrave_lines()
    s = dims.SQUARE
    xs = sorted({round(x1, 2) for x1, y1, x2, y2 in lines if abs(x1 - x2) < 1e-6})
    ys = sorted({round(y1, 2) for x1, y1, x2, y2 in lines if abs(y1 - y2) < 1e-6})
    # 8 column edges and 10 row edges (7 board rows + 2 reserve rows), centred on 253 x 320.
    assert len(xs) == 8 and len(ys) == 10
    mx, my = (253 - 7 * s) / 2, (320 - 9 * s) / 2   # 9.95, 10.15
    assert abs(xs[0] - mx) < 0.01 and abs(xs[-1] - (253 - mx)) < 0.01
    assert abs(ys[0] - my) < 0.01 and abs(ys[-1] - (320 - my)) < 0.01
    assert all(abs(b - a - s) < 0.01 for a, b in zip(xs, xs[1:]))
```

- [ ] **Step 2: 失敗を確かめる**

Run: `python -m pytest hardware/board -k engrave -v`
Expected: FAIL（`no attribute 'engrave_lines'`）

- [ ] **Step 3: 書く**

`make_board.py` に足す:

```python
import dims  # noqa: E402

ACR_W, ACR_H = dims.ACRYLIC_W, dims.ACRYLIC_H  # 253 x 320


def engrave_lines():
    """Square edges on the acrylic's underside, in the sheet's own coordinates (origin at its
    lower left corner as it lies face down on the laser bed, so x is mirrored)."""
    s, rows = dims.SQUARE, dims.N + 2
    # The squares are centred on the sheet (253 x 320 as cut, about 10 from each edge).
    mx, my = (ACR_W - dims.N * s) / 2, (ACR_H - rows * s) / 2
    lines = []
    for c in range(dims.N + 1):
        x = ACR_W - (mx + c * s)                        # mirrored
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
    # L-shaped corner stop cut from scrap: the acrylic's corner goes into it at (0, 0).
    jig = ['<svg xmlns="http://www.w3.org/2000/svg" width="80mm" height="80mm" viewBox="0 0 80 80">',
           '  <!-- cut from scrap (red); tape it to the bed, push the acrylic into its inside corner -->',
           '  <path d="M0 0 H80 V15 H15 V80 H0 Z" fill="none" stroke="#ff0000" stroke-width="0.1"/>',
           '</svg>']
    with open(os.path.join(out, "jig_corner.svg"), "w") as f:
        f.write("\n".join(jig) + "\n")
```

`main()` に `write_laser(os.path.join(HERE, "laser"))` を足す。

- [ ] **Step 4: 通るのを確かめる**

Run: `python -m pytest hardware/board -v && python hardware/board/make_board.py`
Expected: すべて PASS。`hardware/board/laser/acrylic_engrave.svg` と `jig_corner.svg` ができる。

- [ ] **Step 5: コミット**

```bash
git add hardware/board
git commit -m "board: square lines to engrave on the acrylic's underside, and a corner stop"
```

---

### Task 9: LED を 1 マス 2 個にする（ファーム）

**Files:**
- Modify: `lib/hwpure/LedIndex.h`、`lib/hwpure/LedIndex.cpp`
- Modify: `lib/hw/Leds.h`、`lib/hw/Leds.cpp`
- Test: `test/test_hwpure/test_main.cpp`（`test_led_index_serpentine` を書きかえ）

**Interfaces:**
- Produces: `constexpr int LEDS_PER_SQUARE = 2;`（`LedIndex.h`）。`int ledIndex(int r, int c, int n)` は、マス (r, c) の 1 個目の LED の番号を返す（2 個目はその次）。行ごとの蛇行: 偶数の行は c が増える向き、奇数の行は減る向き。マスの中の 2 個も、その行の向きに並ぶ。`Leds::MAX_LEDS = MAX_N * MAX_N * LEDS_PER_SQUARE`。

- [ ] **Step 1: テストを書きかえる（失敗する）**

`test/test_hwpure/test_main.cpp` の `test_led_index_serpentine` を次に置きかえる:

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
  // Every LED used exactly once (each square owns ledIndex and ledIndex + 1).
  bool seen[98] = {};
  for (int r = 0; r < 7; r++)
    for (int c = 0; c < 7; c++)
      for (int k = 0; k < LEDS_PER_SQUARE; k++) seen[ledIndex(r, c, 7) + k] = true;
  for (bool s : seen) TEST_ASSERT_TRUE(s);
}
```

- [ ] **Step 2: 失敗を確かめる**

この PC には PC 用のコンパイラー（gcc）がないので、手元ではテストを動かせない。PR を出したあと、GitHub Actions の `core` の job（`pio test -e native`）で確かめる。手元で動かせる PC なら:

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

`lib/hw/Leds.h` の `MAX_LEDS` の行と、`begin` の説明を変える:

```cpp
  static constexpr int MAX_LEDS = MAX_N * MAX_N * LEDS_PER_SQUARE;

  // Registers n*n*LEDS_PER_SQUARE LEDs on pins::LED_DATA and caps power at 5 V / 1500 mA.
```

（`#include "LedIndex.h"` を `Leds.h` の先頭の include に足す。）

`lib/hw/Leds.cpp` の 3 か所を変える:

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

Run: `pio run -e rig`（手元で動く。`Leds` を使う本番のファームは `pio run -e esp32dev` だが、`node tools/gen-golden.mjs` を先に動かす必要がある）
Run: `node tools/gen-golden.mjs && pio run -e esp32dev`
Expected: どちらも `SUCCESS`

- [ ] **Step 5: コミット**

```bash
git add lib/hwpure/LedIndex.h lib/hwpure/LedIndex.cpp lib/hw/Leds.h lib/hw/Leds.cpp test/test_hwpure/test_main.cpp
git commit -m "hw: two LEDs per square (98 on the 7 x 7 board), rows serpentine"
```

---

### Task 10: README（刷る物・切ってもらう物・買う物）と、設計の文書・ロードマップ

**Files:**
- Create: `hardware/board/README.md`
- Modify: `docs/plans/2026-12-06_board-design.md`（この計画の「細かい変更」の 5 点）
- Modify: `docs/board/roadmap.md`（②の進み具合と、注文B-3 の一覧）

- [ ] **Step 1: 刷る時間を出す**

Run: `python hardware/board/make_board.py`
Expected: 部品ごとの大きさ・体積・数と、合計の時間（1 時間に約 20cm³ で割った値）が出る。この表を README に写す。

- [ ] **Step 2: README を書く**

`hardware/board/README.md` に、次の 4 つの表を書く（数字は Step 1 の出力と `dims.py` から写す）。

1. 刷る物: ファイル、部品、数、大きさ、体積、色（駒以外は何色でもよい。駒は `hardware/rig/stl/piece_base.stl`・`piece_body_fu.stl` を白で 8 組、`piece_base.stl`・`piece_body_to.stl` を黒で 8 組）。最初に `partition_test.stl` を刷って、LED テープを敷いてアクリルが浮かないかを確かめる、と書く。
2. ホームセンターで切ってもらう物（厚さ 12 の合板と、角材・アルミ）:

| 部品 | 寸法 | 数 |
|---|---|---|
| 台（底板） | 444 × 444 × 12 | 1 |
| 前と後ろの壁 | 444 × 111 × 12 | 2 |
| 左と右の壁 | 420 × 111 × 12 | 2 |
| 基板を受ける棒（角材かアルミの角パイプ） | 15 × 15 × 420 | 2 |
| 橋の横棒（アルミの角パイプ 10 × 10、厚さ 1） | 長さ 366（左右の台車の受けに 10 ずつ入る） | 1 |
| 上の縁（アクリルの縁を押さえる。厚さ 4〜5 の合板） | 前 444 × 73.6、後ろ 444 × 70.7、左 299.7 × 105.5、右 299.7 × 105.5 | 各 1 |

壁は台の上に立てる。壁の上の面は z = 111（盤面 111.1 とほぼ同じ）。上の縁の 4 枚は、内側の縁が駒を置ける範囲（取った駒の置き場を含む 7 列 × 9 行、x = −16.65〜216.45、y = −49.95〜249.75）の縁に来て、アクリルの縁（約 10）にかぶさる大きさにしてある。寸法は、`dims.py` の `FRAME_IN_*`、`ACRYLIC_*` から計算し直して、表の数字が合っているかを確かめる（合わなければ表を直す）。

3. 生の基板: FR-4、厚さ 1.6、片面。センサーの基板 7 枚（33.3 × 280）と、取った駒の置き場の板 2 枚（43.3 × 280）。加工機（LPKF、229 × 305 まで）に入る大きさの板から取る。
4. ねじなど: M3 × 16（モーターの留め 8 本、締め具 6 本、ベルトの締め 4 本）、M3 のナット、M2 × 12 とナット（スイッチ 4 本）、M4 × 12 のなべ（電磁石 1 本）と M4 のワッシャー 4 枚、M5 の半ねじボルトとナット（Y のアイドラーに長さ 50 を 1 本、X のアイドラーに長さ 30 を 1 本。滑車が回る所がねじ山のない首になる物）、木ねじ 3.5 × 16（約 24 本）。

- [ ] **Step 3: 設計の文書に、この計画で決めた 5 点を書く**

`docs/plans/2026-12-06_board-design.md` の該当する所を直す: 筒の底の面取り 1.5（3 の「筒」）、Y のシャフトの位置 x = −88.1 と 287.9（3 の「しくみ」）、Y のベルトの面 41 と、Y のモーターを橋の来ない手前の端に置くこと（3 の「高さの内訳」）、取った駒の置き場の板を生の基板 43.3 × 280 にしたこと（1 と 2）、電磁石の高さをワッシャーで合わせること（1 の表）。

- [ ] **Step 4: ロードマップを直す**

`docs/board/roadmap.md` の②の表で、2（STL を作る）を「済み（日付）」にし、注文B-3 の「設計のあと」の一覧を、README の 3・4 の表（生の基板、ねじ、合板、角材、アルミの角パイプ）に合わせて書き直す。

- [ ] **Step 5: コミット**

```bash
git add hardware/board/README.md docs/plans/2026-12-06_board-design.md docs/board/roadmap.md
git commit -m "board: README with what to print, cut and buy; design doc and roadmap follow the parts"
```
