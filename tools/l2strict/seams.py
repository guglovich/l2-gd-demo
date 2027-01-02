#!/usr/bin/env python3
"""Terrain seams between every pair of adjacent BUILT tiles.

Each tile's ``terrain/height_world_f32.raw`` is (256+1) x (256+1) float32
game units (cm), row-major, row 0 = the tile's origin y. Tile A's east
column (x = 256) shares its world positions with tile B's west column
(x = 0), A's south row (y = 256) with B's north row (y = 0). A tile built
with ALL its neighbours (``build --neighbor ...`` for every neighbour that
the client ships) makes both sides read the same heightmap, so every seam
measures max |dZ| = 0.00. A non-zero seam is a tile that was built without
that neighbour (its border samples clamped — DEVLOG-221: 18_19's south edge
stood 215 units off 18_20 until both were rebuilt together).

Usage:
    python3 -m tools.l2strict seams [--assets-dir assets/maps] [tile ...]

Exit status 1 when any seam differs by more than 0.5 game units.
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np

EXTENT = 32768.0
TOLERANCE = 0.5


def load_tile(assets_dir: str, name: str) -> tuple[float, float, np.ndarray, int]:
    terrain = json.load(open(os.path.join(assets_dir, name, "terrain", "terrain.json")))
    raw = np.fromfile(os.path.join(assets_dir, name, "terrain", "height_world_f32.raw"), dtype="<f4")
    w = terrain["source_height_size"][0] + 1
    h = terrain["source_height_size"][1] + 1
    return (
        float(terrain["origin_game_xy"][0]),
        float(terrain["origin_game_xy"][1]),
        raw.reshape(h, w),
        int(terrain.get("clamped_border_samples", 0)),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="check the terrain seams of the built tiles")
    parser.add_argument("--assets-dir", default="assets/maps")
    parser.add_argument("tiles", nargs="*", help="default: every directory with terrain/terrain.json")
    args = parser.parse_args(argv)
    names = args.tiles or sorted(
        d for d in os.listdir(args.assets_dir)
        if os.path.isfile(os.path.join(args.assets_dir, d, "terrain", "terrain.json"))
    )
    tiles = {name: load_tile(args.assets_dir, name) for name in names}
    print(f"{len(tiles)} tiles: {' '.join(names)}")
    worst = 0.0
    seams = 0
    for name, (ox, oy, ha, ca) in sorted(tiles.items()):
        east = next((k for k, (x, y, _, _) in tiles.items()
                     if abs(x - (ox + EXTENT)) < 0.01 and abs(y - oy) < 0.01), None)
        south = next((k for k, (x, y, _, _) in tiles.items()
                      if abs(y - (oy + EXTENT)) < 0.01 and abs(x - ox) < 0.01), None)
        for other, kind in ((east, "E"), (south, "S")):
            if other is None:
                continue
            seams += 1
            hb, cb = tiles[other][2], tiles[other][3]
            sa, sb = (ha[:, -1], hb[:, 0]) if kind == "E" else (ha[-1, :], hb[0, :])
            d = np.abs(sa - sb)
            worst = max(worst, float(d.max()))
            print(f"{kind} {name}|{other}: max|dZ|={d.max():.2f} verts>0.5u={int((d > TOLERANCE).sum())}/{d.size} "
                  f"clampedA={ca} clampedB={cb}")
    # DEVLOG-222: a clamp is a DEFECT only where a built neighbour exists on
    # that side; the edge of the built block clamps against the unbuilt
    # world (15_20/15_21: the client ships no 15_19 terrain). A tile with
    # both an east and a south neighbour built may carry no clamp at all.
    edge_clamped = 0
    inner_clamped = 0
    for name, (ox, oy, _, ca) in tiles.items():
        has_east = any(abs(x - (ox + EXTENT)) < 0.01 and abs(y - oy) < 0.01
                       for x, y, _, _ in tiles.values())
        has_south = any(abs(y - (oy + EXTENT)) < 0.01 and abs(x - ox) < 0.01
                        for x, y, _, _ in tiles.values())
        if has_east and has_south:
            inner_clamped += ca
        else:
            edge_clamped += ca
    print(f"{seams} seams, WORST |dZ| = {worst:.2f} game units, "
          f"clamped border samples = {inner_clamped} inner, {edge_clamped} at the edge of the built block")
    return 1 if worst > TOLERANCE or inner_clamped else 0


if __name__ == "__main__":
    raise SystemExit(main())
