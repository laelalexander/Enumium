"""Primitive helpers shared by the rev D chassis model (re-created for rev D.6: box / rounded box / cylinders / rods /
loft through sections, vehicle axes X fwd, Y left, Z up, mm). Validated against the rev D.5 delivered part masses."""
import math
from build123d import Box, Cylinder, Pos, Solid, Vector, Location, Axis, fillet, Plane
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections


def box(x0, x1, y0, y1, z0, z1):
    x0, x1 = min(x0, x1), max(x0, x1)
    y0, y1 = min(y0, y1), max(y0, y1)
    z0, z1 = min(z0, z1), max(z0, z1)
    return Solid.make_box(x1 - x0, y1 - y0, z1 - z0, Plane((x0, y0, z0)))


def rbox(x0, x1, y0, y1, z0, z1, r):
    b = box(x0, x1, y0, y1, z0, z1)
    r = min(r, 0.49 * min(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)))
    if r <= 0.05:
        return b
    try:
        return Solid(fillet(b.edges(), r).wrapped) if not isinstance(b, Solid) else b.fillet(r, b.edges())
    except Exception:
        return b


def cyl_x(y, z, d, x0, x1):
    x0, x1 = min(x0, x1), max(x0, x1)
    return Solid.make_cylinder(d / 2, x1 - x0, Plane((x0, y, z), z_dir=(1, 0, 0)))


def cyl_y(x, z, d, y0, y1):
    y0, y1 = min(y0, y1), max(y0, y1)
    return Solid.make_cylinder(d / 2, y1 - y0, Plane((x, y0, z), z_dir=(0, 1, 0)))


def cyl_z(x, y, d, z0, z1):
    z0, z1 = min(z0, z1), max(z0, z1)
    return Solid.make_cylinder(d / 2, z1 - z0, Plane((x, y, z0), z_dir=(0, 0, 1)))


def rod(a, b, d):
    a, b = Vector(*a), Vector(*b)
    v = b - a
    return Solid.make_cylinder(d / 2, v.length, Plane(a, z_dir=v))


def _thru(wires, solid=True, ruled=False):
    ts = BRepOffsetAPI_ThruSections(solid, ruled, 1e-6)
    for w in wires:
        ts.AddWire(w.wrapped)
    ts.Build()
    return Solid(ts.Shape())
