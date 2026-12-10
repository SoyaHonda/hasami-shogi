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
    "shaft_support_fixed": (lambda: parts.shaft_support(False), 2, None),
    "shaft_support_slotted": (lambda: parts.shaft_support(True), 2, None),
    "y_block_left": (lambda: parts.y_block(True), 1, (0.0, -90.0, 0.0)),
    "y_block_right": (lambda: parts.y_block(False), 1, (0.0, 90.0, 0.0)),
    "head": (parts.head, 1, None),
    "y_motor_mount": (parts.y_motor_mount, 1, FLIP),
    "idler_pulley": (parts.idler_pulley, 3, None),
    "idler_sleeve": (parts.idler_sleeve, 3, None),
    "y_idler_mount": (parts.y_idler_mount, 1, None),
    "y_belt_clamp": (parts.y_belt_clamp, 1, FLIP),
    "y_switch_mount": (parts.y_switch_mount, 1, None),
    "partition_0": (lambda: parts.partition(0), 1, FLIP),
    "partition_1": (lambda: parts.partition(1), 1, FLIP),
    "partition_2": (lambda: parts.partition(2), 1, FLIP),
    "partition_3": (lambda: parts.partition(3), 1, FLIP),
    "partition_test": (parts.partition_test, 1, FLIP),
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


def print_base_layout():
    """Where each fixed part goes, measured from the base plate's front left corner."""
    import assembly
    cx, cy = dims.BASE_CORNER
    print("base layout (from the base's front left corner, mm):")
    for name, x, y, turn in assembly.base_layout():
        print(f"  {name:38s} x {x - cx:6.1f}  y {y - cy:6.1f}  turn {turn:5.1f}")


ACR_W, ACR_H = dims.ACRYLIC_W, dims.ACRYLIC_H


def engrave_lines():
    """Square edges on the acrylic's underside, in the sheet's coordinates (origin at its lower
    left corner as it lies face down on the laser bed, so x is mirrored). The 7 x 9 squares
    are centred on the 253 x 320 sheet. The end rows, where taken pieces go, are left as one
    undivided band each, so the 7 x 7 board stands out from them: only the two outer column
    lines run the full height, the inner ones stop at the board."""
    s, rows = dims.SQUARE, dims.N + 2
    mx, my = (ACR_W - dims.N * s) / 2, (ACR_H - rows * s) / 2
    lines = []
    for c in range(dims.N + 1):
        x = ACR_W - (mx + c * s)
        outer = c in (0, dims.N)
        y0, y1 = (my, my + rows * s) if outer else (my + s, my + (rows - 1) * s)
        lines.append((x, y0, x, y1))
    for r in range(rows + 1):
        y = my + r * s
        lines.append((mx, y, ACR_W - mx, y))
    return lines


def _dxf_lines(segments):
    """R12 最小形式の DXF（単位 mm、Y 上向き）を返す。各要素は (layer, color_aci, x1, y1, x2, y2)。"""
    out = ["0", "SECTION", "2", "ENTITIES"]
    for layer, color, x1, y1, x2, y2 in segments:
        out += [
            "0", "LINE",
            "8", layer,
            "62", str(color),
            "10", f"{x1:.2f}", "20", f"{y1:.2f}", "30", "0",
            "11", f"{x2:.2f}", "21", f"{y2:.2f}", "31", "0",
        ]
    out += ["0", "ENDSEC", "0", "EOF"]
    return "\n".join(out) + "\n"


def write_laser(out):
    os.makedirs(out, exist_ok=True)
    # 彫刻用（本番アクリル 253 x 320 mm 用）SVG / DXF
    # 赤（OUTLINE, ACI=1）は位置合わせ用の外形のみ（レーザー出力 OFF）、青（ENGRAVE, ACI=5）を彫刻する。
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{ACR_W:g}mm" height="{ACR_H:g}mm" viewBox="0 0 {ACR_W:g} {ACR_H:g}">',
           '  <!-- the board acrylic face down: engrave the blue lines (square edges, mirrored); the red outline only lines it up -->',
           f'  <rect x="0" y="0" width="{ACR_W:g}" height="{ACR_H:g}" fill="none" stroke="#ff0000" stroke-width="0.1"/>']
    for x1, y1, x2, y2 in engrave_lines():
        svg.append(f'  <line x1="{x1:.2f}" y1="{ACR_H - y1:.2f}" x2="{x2:.2f}" y2="{ACR_H - y2:.2f}" stroke="#0000ff" stroke-width="0.1"/>')
    svg.append("</svg>")
    with open(os.path.join(out, "acrylic_engrave.svg"), "w") as f:
        f.write("\n".join(svg) + "\n")

    outline_pts = [(0.0, 0.0), (ACR_W, 0.0), (ACR_W, ACR_H), (0.0, ACR_H)]
    dxf_segs = [("OUTLINE", 1, p1[0], p1[1], p2[0], p2[1])
                for p1, p2 in zip(outline_pts, outline_pts[1:] + outline_pts[:1])]
    dxf_segs += [("ENGRAVE", 5, x1, y1, x2, y2) for x1, y1, x2, y2 in engrave_lines()]
    with open(os.path.join(out, "acrylic_engrave.dxf"), "w") as f:
        f.write(_dxf_lines(dxf_segs))

    # 端材の試し彫り用 DXF（25 x 25 mm の青の十字 2 本のみ・赤線なし）
    test_segs = [
        ("ENGRAVE", 5, 0.0, 12.5, 25.0, 12.5),
        ("ENGRAVE", 5, 12.5, 0.0, 12.5, 25.0),
    ]
    with open(os.path.join(out, "engrave_test.dxf"), "w") as f:
        f.write(_dxf_lines(test_segs))

    # 当て具用 SVG / DXF（省略可・予備として残す）
    jig = ['<svg xmlns="http://www.w3.org/2000/svg" width="80mm" height="80mm" viewBox="0 0 80 80">',
           '  <!-- cut from scrap (red); tape it to the bed and push the acrylic into its inside corner at (15, 15) -->',
           '  <path d="M0 0 H80 V15 H15 V80 H0 Z" fill="none" stroke="#ff0000" stroke-width="0.1"/>',
           '</svg>']
    with open(os.path.join(out, "jig_corner.svg"), "w") as f:
        f.write("\n".join(jig) + "\n")
    jig_pts = [(0.0, 80.0), (80.0, 80.0), (80.0, 65.0), (15.0, 65.0), (15.0, 0.0), (0.0, 0.0)]
    jig_segs = [("CUT", 1, p1[0], p1[1], p2[0], p2[1])
                for p1, p2 in zip(jig_pts, jig_pts[1:] + jig_pts[:1])]
    with open(os.path.join(out, "jig_corner.dxf"), "w") as f:
        f.write(_dxf_lines(jig_segs))


def main():
    write_stls(os.path.join(HERE, "stl"))
    print_base_layout()
    write_laser(os.path.join(HERE, "laser"))


if __name__ == "__main__":
    main()
