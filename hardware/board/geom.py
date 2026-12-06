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
