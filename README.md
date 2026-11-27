# Lineage 2 Godot — Dark Elf Village (`20_18`)

Godot 4.7 fork of Lineage 2 (Interlude-era client data). One location —
Dark Elf Village, map `MAPS/20_18.unr` — one character (Dark Elf female,
m013 set), no server, no mobs. Runs natively on Linux.

## Status

- **Strict pipeline (`tools/l2strict`) works end to end**: stage → decrypt →
  strict extract → material closure → exact terrain → UModel export →
  sanitized glTF/PNG → per-map Godot assets.
- **World renders**: 795 placeable static meshes with original textures,
  exact actor transforms, a 257×257 data-driven terrain mesh with the real
  heightmap, visibility holes, edge-turn diagonals, and all eight terrain
  color layers.
- **Collision**: static meshes use the client's serialized
  `CollisionTriangles` set; `O_DE_Btm` is restored to 690/690 authentic
  triangles. `O_DE_Bridge` uses its complete render trimesh because the staged
  subset omits visible curb/railing surfaces. The redundant `Polys348` skin
  over the authentic `O_DE_Btm` curb is subtracted from render and collision,
  including its floating vertical lip; the player floor outside the overlap is
  unchanged. Older staged subsets remain explicitly tracked for re-extraction.
- `Candle lighting**: all 35 client-derived candle positions use a baked,
  camera-independent collision-occlusion cubemap. The PBR shader computes the
  warm local light in world space, so frustum culling, shadow-atlas allocation,
  additive light passes and camera-distance fade cannot make it disappear.
  The 462 KB collision-derived cache is loaded at startup; runtime raycast
  generation is only a fallback. Wall/roof/ceiling/trim materials are closed
  candle occluders, and floor/carpet materials reject shader candle/lantern
  emission so exterior ground patches cannot read as house-light spill.
  Furniture and non-architectural decoration keep the local glow.
  Architectural trim (`ceiling`, `deco11`, `deco12`, `deco13`) also blocks
  micro-leaks at cornices and panel joins. The same closed shell materials
  reject the shader lantern pool on decorative `win/deco/metal/fence` surfaces;
  `O_DE_Lamp01/02` keep their approved frame glow. The legacy real-time
  omni/carrier path remains available only with `L2_CANDLE_BAKED=0` for diagnostics.
- **Character** uses third-person click-to-move/WASD, physical capsule
  collision and terrain-following. Low obstacles up to `0.75 m` use a smooth
  `3.0 m/s` auto-step through `move_and_slide()`; there is no position
  teleport, step-down warp or hop fallback. Decorative `O_DE_Pir01/02`
  pylons are explicitly excluded from auto-step.
- **Verified**: `python3 -m tools.l2strict verify ...` passes all gates
  (actor counts, terrain counts/hashes, 129 meshes, 211 textures, staged
  hashes, no unresolved materials).
- **Not done yet**: walk/run/idle animations (PSA exported, converter TODO —
  see `Docs/psa-format.md`), Steam Audio plugin, export presets.

Legacy `18_20` assets and the old `tools/l2_*.py` scripts remain untouched
for comparison/rollback; the current world does not use them.

## Run

```bash
godot --path .          # or: godot --path . --rendering-driver opengl3
```

Debug switches (optional env vars):
- `L2_DEBUG_CAM=1` — top-down camera; `L2_DEBUG_CAM=down` — 6 m straight down.
- `L2_BRIGHT=1` — bright verification lighting (default placeholder
  lighting untouched; final lighting is a separate task).
- `L2_UNSHADED=1` — render raw albedo without lighting (verifies texture
  layout).
- `L2_SPAWN="x,y,z"` — override spawn point, raw L2 units.
- `L2_SCREENSHOT=/abs/dir` — write `shot1.png`/`shot2.png`, then quits.
- `L2_CANDLE_BAKED=0` — diagnostic-only restore of the legacy real-time
  omni/carrier/local-fill path.
- `L2_CANDLE_BAKED_ENERGY=<float>` — baked candle light energy (default `2.5`).
- `L2_CANDLE_BAKED_REBUILD=1` — ignore the cached cubemap and raycast it again
  after collision changes.
- `L2_BRIDGE_FULL_COLLISION=0` — diagnostic-only restore of the incomplete
  staged `O_DE_Bridge` collision subset.
- `L2_NO_CURB_OVERLAP_CLIP=1` — diagnostic-only restore of the redundant
  `Polys348` skin over the authentic `O_DE_Btm` curb.
- `L2_CANDLE_POOL=1` — diagnostic-only restore of the old leaking candle pool.
- `L2_NO_CANDLE_SHADOW=1` — candle shadow-off A/B.
- `L2_CANDLE_FADE=1` — legacy diagnostic camera-distance fade.
- `L2_CANDLE_ALL=1` — legacy diagnostic: activate all 35 shadowed omnis.
- `L2_CANDLE_CARRIERS=<1..35>` — legacy active shadowed candle count.
- `L2_CANDLE_IGNORE=<0..35>` — legacy frustum-culling override count.
- `L2_CANDLE_ENERGY=<float>` — candle energy calibration (default `0.35`).
- `L2_NO_CANDLE_LOCAL=1` — disable the close front-facing candle fill for A/B.
- `L2_CANDLE_LOCAL_RANGE=<float>` — local fill radius (default `0.8 m`).
- `L2_CANDLE_LOCAL_ENERGY=<float>` — local fill energy (default `0.50`).
- `L2_STEP_DEBUG=1` — print physical auto-step probes/targets during
  `L2_STEP_TEST` or scripted movement diagnostics.

Example: `L2_BRIGHT=1 godot --path .`

## Rebuild everything

The pipeline is client-agnostic: `--source-root` is any UE2.5-era
Lineage 2 client directory — the decrypt/extract stage finds the packages
inside it.

```bash
python3 -m tools.l2strict build \
  --source-root /path/to/l2-client \
  --work-dir tmp/l2/20_18 \
  --map 20_18 \
  --neighbor 21_18 --neighbor 20_19 --neighbor 21_19 \
  --assets-dir assets/maps/20_18 \
  --expect StaticMeshActor=799 \
  --expect PlayerStart=5 \
  --expect TerrainInfo=1 \
  --expect TerrainSector=256

python3 -m tools.l2strict verify \
  --work-dir tmp/l2/20_18 \
  --assets-dir assets/maps/20_18 \
  --map 20_18

godot --headless --import --path .
```

See `Docs/strict-pipeline.md` for the full data layout, coordinate rules,
and verification gates.

## Layout

```
assets/maps/20_18/       current per-map assets (JSON, raw terrain, glTF, PNG)
assets/character/        FDarkElf_m013_{u,l,b,g}.gltf
assets/meshes/           legacy 18_20 meshes (unused by the current world)
assets/textures/         legacy 18_20 textures (unused by the current world)
assets/terrain/          legacy 18_20 terrain masks (unused)
scenes/main.tscn         root scene; scripts/world.gd builds everything
scripts/world.gd         map-driven world builder
scripts/player.gd        third-person controller
scripts/terrain.gdshader 8-layer terrain blend
tools/l2strict/          strict pipeline package
tools/l2_*.py            legacy pipeline (kept for comparison)
Docs/                    English documentation; DEVLOG.md is the handoff journal
tmp/l2/20_18/            regenerable strict-pipeline work area
tmp/decrypted/           legacy decrypted packages (regenerable)
```
