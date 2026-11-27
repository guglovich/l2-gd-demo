#!/usr/bin/env python3
"""Remove the redundant Polys348 skin over the authentic O_DE_Btm curb.

The 6 cm Polys348 top/bottom deck and its vertical lip sit directly over the
old O_DE_Btm curb at the reported 13497/16039 viewpoint. This tool subtracts
the old curb's up-facing footprint from the floor-unified Polys348 mesh.
Vertical Polys348 faces within 1 m of that curb are removed as the floating
lip; horizontal floor outside the exact overlap is preserved. The old curb
and player floor remain; render and trimesh collision share the result.

Usage:
    python3 tools/l2strict/clip_bsp_curb_overlap.py assets/maps/20_18

Requires numpy and shapely.
"""
from __future__ import annotations

import json
import math
import struct
import sys
from pathlib import Path

import numpy as np
from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

TARGET_BRUSH = "Polys348"
TARGET_TEXTURE = "DE_V_floor01"
CURB_PACKAGE = "Oren_DEV_S"
CURB_MESH = "O_DE_Btm"
CURB_EDGE_BUFFER = 0.0
VERTICAL_EDGE_BUFFER = 1.0
EPS_HEIGHT = 0.08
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


def actor_transform(actor: dict) -> tuple[np.ndarray, np.ndarray]:
    location = np.asarray(actor.get("location", [0, 0, 0]), dtype=np.float64) * 0.01
    yaw = float(actor.get("rotation", [0, 0, 0])[1]) / 65536.0 * math.tau
    c, s = math.cos(yaw), math.sin(yaw)
    basis = np.array([[c, 0.0, -s], [0.0, 1.0, 0.0], [s, 0.0, c]])
    return basis, np.array([location[0], location[2], location[1]])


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

    top_heights = []
    for _, local, _ in source:
        world = local + position
        normal = np.cross(world[1] - world[0], world[2] - world[0])
        area2d = abs(float((world[1, 0] - world[0, 0]) * (world[2, 2] - world[0, 2])
                           - (world[1, 2] - world[0, 2]) * (world[2, 0] - world[0, 0])))
        if normal[1] > 0.0 and area2d > 1e-6 and np.ptp(world[:, 1]) < 0.01:
            top_heights.append(float(world[:, 1].mean()))
    if not top_heights:
        raise SystemExit("no horizontal Polys348 top triangles")
    target_y = float(np.median(top_heights))

    actors = json.loads((map_dir / "map.json").read_text()).get("actors", [])
    curb_path = map_dir / "meshes" / CURB_PACKAGE / "StaticMesh" / f"{CURB_MESH}.gltf"
    curb_gltf = json.loads(curb_path.read_text())
    curb_raw = curb_path.with_suffix(".bin").read_bytes()
    cover_polygons = []
    curb_triangles = 0
    for actor in actors:
        mesh = actor.get("mesh") or {}
        if mesh.get("package") != CURB_PACKAGE or mesh.get("object") != CURB_MESH:
            continue
        basis, cover_position = actor_transform(actor)
        for prim in curb_gltf["meshes"][0]["primitives"]:
            vertices = read_accessor(curb_gltf, curb_raw, prim["attributes"]["POSITION"])
            indices = read_accessor(curb_gltf, curb_raw, prim["indices"]).reshape(-1, 3).astype(int)
            for tri in indices:
                world = vertices[tri] @ basis.T + cover_position
                normal = np.cross(world[1] - world[0], world[2] - world[0])
                area2d = abs(float((world[1, 0] - world[0, 0]) * (world[2, 2] - world[0, 2])
                                   - (world[1, 2] - world[0, 2]) * (world[2, 0] - world[0, 0])))
                height = float(world[:, 1].mean())
                if normal[1] <= 0.0 or area2d <= 1e-6 or np.ptp(world[:, 1]) > 0.03:
                    continue
                if abs(height - target_y) > EPS_HEIGHT:
                    continue
                cover_polygons.append(Polygon([(v[0], v[2]) for v in world]))
                curb_triangles += 1
    if not cover_polygons:
        raise SystemExit("no O_DE_Btm curb cover triangles")
    clip = unary_union(cover_polygons).buffer(CURB_EDGE_BUFFER)
    vertical_clip = clip.buffer(VERTICAL_EDGE_BUFFER)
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
            if vertical_clip.intersects(LineString([(v[0], v[2]) for v in world])):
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
        "build": "authentic-curb-overlap-subtraction-v1",
        "source": {"brush": TARGET_BRUSH, "texture": TARGET_TEXTURE,
                   "curb_package": CURB_PACKAGE, "curb_mesh": CURB_MESH,
                   "target_y": round(target_y, 7), "height_epsilon": EPS_HEIGHT,
                   "edge_buffer_m": CURB_EDGE_BUFFER,
                   "vertical_edge_buffer_m": VERTICAL_EDGE_BUFFER,
                   "clip_bounds_m": [round(float(v), 7) for v in clip.bounds]},
        "stats": {"curb_triangles": curb_triangles,
                  "target_triangles": total_in, "replacement_triangles": total_out,
                  "changed_surfaces": len(changed),
                  "removed_area_m2": round(removed_area, 9),
                  "dropped_vertical_triangles": dropped_vertical},
        "brushes": {TARGET_BRUSH: output_brushes},
    }
    destination = map_dir / "bsp_curb_overlap_clip.json"
    destination.write_text(json.dumps(output, separators=(",", ":")) + "\n")
    print(f"curb overlap clip: {curb_triangles} curb triangles, "
          f"{total_in} -> {total_out} target triangles, "
          f"{removed_area:.6f} m2 removed, {dropped_vertical} vertical dropped -> {destination}")


if __name__ == "__main__":
    main()
