#!/usr/bin/env python3
"""Remove the locally floating Polys348 curb skin reported at 13021/16094.

The clip polygon is the convex hull of the Polys348 fragments attributed by
camera rays to the user's low-angle screenshot, expanded by 1.5 m to remove
the whole unsupported local deck rather than cutting an interior hole. The target geometry is the floor-unified Polys348 mesh,
so the result composes with the existing native-interior floor subtraction.
Both render and trimesh collision consume the same clipped surfaces.

Usage:
    python3 tools/l2strict/clip_bsp_floating_curb.py assets/maps/20_18

Requires numpy and shapely.
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import numpy as np
from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Polygon

TARGET_BRUSH = "Polys348"
TARGET_TEXTURE = "DE_V_floor01"
CLIP_POLYGON = [
    (135.48175264383937, 158.13329105571708),
    (135.2775743368691, 157.2780259456538),
    (135.2, 157.2069775637836),
    (135.2, 157.7),
    (133.7, 157.7),
    (133.7, 157.0),
    (134.9740110775974, 157.0),
    (134.6291395451151, 156.68414084702638),
    (133.90718031532802, 156.54067651025662),
    (128.8963521510999, 157.81946172739572),
    (128.25607598012158, 158.40131747810426),
    (128.04364263168478, 159.23999605910367),
    (128.3297225145593, 160.05649345063028),
    (129.39111457661454, 160.91583320373542),
    (132.37691903398306, 161.0696244136345),
    (133.1885503638157, 160.74953161589823),
    (134.7235520300798, 159.51757620597175),
]
EPS_AREA = 1e-10


def read_accessor(gltf: dict, raw: bytes, index: int) -> np.ndarray:
    acc = gltf["accessors"][index]
    view = gltf["bufferViews"][acc["bufferView"]]
    offset = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    data = raw[offset:offset + view["byteLength"]]
    components = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[acc["type"]]
    fmt = {5126: "f", 5123: "H", 5125: "I", 5121: "B"}[acc["componentType"]]
    item = struct.calcsize("<" + fmt)
    stride = view.get("byteStride", components * item)
    values: list[float] = []
    for i in range(acc["count"]):
        values.extend(struct.unpack_from("<" + fmt * components, data, i * stride))
    return np.asarray(values, dtype=np.float64).reshape(-1, components)


def barycentric(point: np.ndarray, a: np.ndarray, b: np.ndarray,
                c: np.ndarray) -> tuple[float, float]:
    matrix = np.array([[b[0] - a[0], c[0] - a[0]],
                       [b[2] - a[2], c[2] - a[2]]], dtype=np.float64)
    u, v = np.linalg.solve(matrix, point - a[[0, 2]])
    if u < -1e-6 or v < -1e-6 or u + v > 1.0 + 1e-6:
        raise ValueError(f"clip vertex outside source triangle: {point}, uv=({u},{v})")
    return float(u), float(v)


def rounded(values: np.ndarray) -> list[float]:
    return [round(float(value), 7) for value in values]


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    map_dir = Path(sys.argv[1])
    bsp = json.loads((map_dir / "bsp.json").read_text())
    brush = next((item for item in bsp.get("brushes", [])
                  if item.get("polys") == TARGET_BRUSH), None)
    if brush is None:
        raise SystemExit(f"missing brush {TARGET_BRUSH}")
    floor = json.loads((map_dir / "bsp_floor_unification.json").read_text())
    replacements = floor.get("brushes", {}).get(TARGET_BRUSH, {})
    location = np.asarray(brush.get("location", [0, 0, 0]), dtype=np.float64) * 0.01
    position = np.array([location[0], location[2], location[1]])
    path = map_dir / "meshes_bsp" / f"BSP_{TARGET_BRUSH}.gltf"
    gltf = json.loads(path.read_text())
    raw = path.with_suffix(".bin").read_bytes()
    prims = {
        int(face["prim"]) for face in brush.get("faces", [])
        if face.get("prim") is not None and face.get("tex") is not None
        and face["tex"][1] == TARGET_TEXTURE
    }
    source: list[tuple[int, np.ndarray, np.ndarray]] = []
    for surface, prim in enumerate(gltf["meshes"][0]["primitives"]):
        if surface not in prims or str(surface) in replacements:
            continue
        vertices = read_accessor(gltf, raw, prim["attributes"]["POSITION"])
        uvs = read_accessor(gltf, raw, prim["attributes"]["TEXCOORD_0"])
        indices = read_accessor(gltf, raw, prim["indices"]).reshape(-1, 3).astype(int)
        for tri in indices:
            source.append((surface, vertices[tri], uvs[tri]))
    for surface_key, replacement in replacements.items():
        surface = int(surface_key)
        vertices = np.asarray(replacement["vertices"], dtype=np.float64).reshape(-1, 3)
        uvs = np.asarray(replacement["texcoords"], dtype=np.float64).reshape(-1, 2)
        for i in range(0, len(vertices), 3):
            source.append((surface, vertices[i:i + 3], uvs[i:i + 3]))

    clip = Polygon(CLIP_POLYGON)
    buffers: dict[int, dict] = {}
    changed: set[int] = set()
    total_in = len(source)
    total_out = 0
    removed_area = 0.0
    dropped_vertical = 0
    for surface, local, tri_uvs in source:
        if surface not in buffers:
            buffers[surface] = {"vertices": [], "texcoords": []}
        buffer = buffers[surface]
        world = local + position
        area2d = abs(float((world[1, 0] - world[0, 0]) * (world[2, 2] - world[0, 2])
                           - (world[1, 2] - world[0, 2]) * (world[2, 0] - world[0, 0])))
        if area2d <= 1e-8:
            if clip.intersects(LineString([(v[0], v[2]) for v in world])):
                dropped_vertical += 1
                changed.add(surface)
            else:
                buffer["vertices"].extend(local)
                buffer["texcoords"].extend(tri_uvs)
            continue
        tri = Polygon([(v[0], v[2]) for v in world])
        remainder = tri.difference(clip)
        removed = tri.area - remainder.area
        if removed <= EPS_AREA:
            buffer["vertices"].extend(local)
            buffer["texcoords"].extend(tri_uvs)
            continue
        removed_area += removed
        changed.add(surface)
        polygons = [remainder] if remainder.geom_type == "Polygon" else list(remainder.geoms)
        for polygon in polygons:
            if polygon.is_empty or polygon.geom_type != "Polygon":
                continue
            for clipped in constrained_delaunay_triangles(polygon).geoms:
                coords = np.asarray(clipped.exterior.coords[:3], dtype=np.float64)
                if Polygon(coords).area <= EPS_AREA:
                    continue
                points, texcoords = [], []
                for point in coords:
                    u, v = barycentric(point, world[0], world[1], world[2])
                    points.append(local[0] + u * (local[1] - local[0])
                                  + v * (local[2] - local[0]))
                    texcoords.append(tri_uvs[0] + u * (tri_uvs[1] - tri_uvs[0])
                                     + v * (tri_uvs[2] - tri_uvs[0]))
                p0, p1, p2 = points
                original_sign = np.sign(np.cross(local[1] - local[0], local[2] - local[0])[1])
                clipped_sign = np.sign(np.cross(p1 - p0, p2 - p0)[1])
                if clipped_sign != original_sign:
                    p1, p2 = p2, p1
                    texcoords[1], texcoords[2] = texcoords[2], texcoords[1]
                buffer["vertices"].extend([p0, p1, p2])
                buffer["texcoords"].extend(texcoords)

    output_brushes = {}
    for surface in sorted(changed):
        buffer = buffers[surface]
        output_brushes[str(surface)] = {
            "vertices": [coord for point in buffer["vertices"] for coord in rounded(point)],
            "texcoords": [coord for point in buffer["texcoords"] for coord in rounded(point)],
        }
        total_out += len(buffer["vertices"]) // 3
    output = {
        "build": "local-floating-curb-subtraction-v1",
        "source": {"brush": TARGET_BRUSH, "texture": TARGET_TEXTURE,
                   "report_game": [13021, 16094, -4612],
                   "clip_polygon_m": CLIP_POLYGON},
        "stats": {"target_triangles": total_in, "replacement_triangles": total_out,
                  "changed_surfaces": len(changed),
                  "removed_area_m2": round(removed_area, 9),
                  "dropped_vertical_triangles": dropped_vertical},
        "brushes": {TARGET_BRUSH: output_brushes},
    }
    destination = map_dir / "bsp_floating_curb_clip.json"
    destination.write_text(json.dumps(output, separators=(",", ":")) + "\n")
    print(f"floating curb clip: {total_in} -> {total_out} triangles, "
          f"{removed_area:.6f} m2 removed, {dropped_vertical} vertical dropped -> {destination}")


if __name__ == "__main__":
    main()
