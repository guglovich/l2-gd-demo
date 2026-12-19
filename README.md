# Lineage 2 Godot — Dark Elf Village (`20_18`)

Godot 4.8 fork of Lineage 2 (Interlude-era client data). One location —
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
  `CollisionTriangles` set. The village floor/curb uses the authentic
  `O_DE_Btm` curb and the authored raised `Polys353` slab by default
  (DEVLOG-208); the DEVLOG-203 leveled-floor/curb-patch variant is available
  for A/B via `L2_FLOOR_LEVEL_REBUILD=1` + `L2_OTM_CURB_PATCH=1`.
  `O_DE_Bridge` uses its
  complete render trimesh because the staged subset omits visible curb/railing
  surfaces. Older staged subsets remain explicitly tracked for re-extraction.
  `O_DE_MT_Btm` also uses its complete render trimesh (DEVLOG-205): the staged
  39-triangle subset omitted the visible ground at the east tunnel exit, which
  sank the 0.44 m character to head height.
  A collision-only DEVLOG-204 catch plane at `Y=-44.740` covers the east
  tunnel-exit seam around `X=155.35..157.15 / Z=158.40..159.35`; it sits below
  the authored walkable surfaces and only catches a capsule that misses them.
- **Candle/lantern lighting**: all 35 client-derived candles use real shadowed
  `OmniLight3D` sources that stay active without camera fade. Village lanterns
  use one real light per plafond surface (33 total), illuminating both PBR and
  placeholder layers with real shadows and no camera fade. Forward+ uses
  dual-paraboloid shadows; Compatibility uses cube maps.
  Shader candle/lantern pools and the baked candle cube are diagnostic-only
  (`L2_LANTERN_POOL=1`, `L2_CANDLE_BAKED=1`). Wall/roof/ceiling/trim and
  floor/carpet shader receive guards remain for those diagnostics; production
  light is blocked by real shadow maps. Lattice grates receive real light only
  and never emit a pool. Inside the cave the sun/moon are off and ambient has
  a `0.16` night floor; the exterior day/night cycle is unchanged.
- **Character** uses third-person click-to-move/WASD, physical capsule
  collision and terrain-following. Low obstacles up to `0.75 m` use a smooth
  `3.0 m/s` auto-step through `move_and_slide()`; there is no position
  teleport, step-down warp or hop fallback. A riser lower than the primary
  probe ray (12.5 cm — the 10 cm plaza curb) is caught by a second, lower ray,
  capped at a `0.15 m` rise and limited to the curb mesh `O_DE_Btm`
  (`LOW_RISER_KEYS`). Decorative `O_DE_Pir01/02`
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
godot --path .            # Forward+ (Vulkan), pinned in project.godot — the game
tools/capture.sh <name>   # a hidden verification frame on the same renderer
```

Both the game and every verification frame render on Forward+ (DEVLOG-216).
`--rendering-driver opengl3` (Compatibility) is the retired capture path: a
different picture of the same scene, never used for baselines. Screen-space
contact shadows are on (`lights_and_shadows/contact_shadow/enabled`); the
sun has no effect inside the village (DEVLOG-149, "the village is a cave"),
so they show on the sunlit ground outside it. See `Docs/baseline/MANIFEST.md`
and `Docs/godot-4.8.md`, section 5.

Debug switches (optional env vars):
- `L2_DEBUG_CAM=1` — top-down camera; `L2_DEBUG_CAM=down` — 6 m straight down.
- `L2_BRIGHT=1` — flat white ambient with the sun shadowless; the normal
  scene is unchanged.
- `L2_SPAWN="x,y,z"` — override spawn point, raw L2 units.
- `L2_SCREENSHOT=/abs/dir` — write `shot1.png`/`shot2.png`, then quits.
- `L2_CANDLE_BAKED=1` — diagnostic-only baked candle cube instead of real omnis.
- `L2_CANDLE_BAKED_ENERGY=<float>` — baked candle light energy (default `2.5`).
- `L2_CANDLE_BAKED_REBUILD=1` — ignore the cached cubemap and raycast it again
  after collision changes.
- `L2_BRIDGE_FULL_COLLISION=0` — diagnostic-only restore of the incomplete
  staged `O_DE_Bridge` collision subset.
- `L2_NO_TERRAIN_TUNNEL_CLIP=1` — diagnostic-only restore of the pre-DEVLOG-201
  terrain heightfield at the east tunnel exit.
- `L2_NO_TUNNEL_EXIT_SAFETY=1` — diagnostic-only restore of the original
  collision without the DEVLOG-204 tunnel-exit catch plane.
- `L2_MTB_FULL_COLLISION=0` — diagnostic-only restore of the incomplete staged
  `O_DE_MT_Btm` collision subset.
- `L2_FLOOR_LEVEL_REBUILD=1` — diagnostic-only DEVLOG-203 leveled `Polys353`
  floor (default: the authored raised slab).
- `L2_OTM_CURB_REBUILD=1` — diagnostic-only synthetic floor01 cap + thin face
  over the `O_DE_Btm` curb (default: the authentic curb as imported, collision
  from its full render trimesh — DEVLOG-213).
- `L2_NO_OTM_CURB_CLIP=1` — diagnostic-only authentic curb with the client's
  `CollisionTriangles` subset (no bevel collision: the character sticks).
- `L2_NO_OTM_FLOOR_UV=1` — diagnostic-only: no plaza floor lookup, every cap
  vertex falls back to the DEVLOG-210 road-brush UV projection.
- `L2_OTM_TOPS_DEBUG=1` — diagnostic-only cross-check of the glTF file reader
  against the imported BSP meshes (loads resources early: never combine with
  screenshot captures).
- `L2_TRI_DUMP="x1,z1,x2,z2,ylo,yhi"` — print every render triangle in the box
  (x/z raw L2 units, y in metres; owner mesh, material, winding/vertex normal,
  UV) and quit; runs with `godot --headless`.
- `L2_LANTERN_POOL=1` — diagnostic-only shader lantern pool.
- `L2_LANTERNS_OFF=1` — disable real village lanterns for A/B.
- `L2_LANTERN_ENERGY=<float>` — lantern energy calibration (default `6.0`).
- `L2_NO_LANTERN_SHADOW=1` — lantern shadow-off A/B.
- `L2_LANTERN_FADE=1` — diagnostic-only restoration of the old light fade.
- `L2_LANTERN_SHADOW_MODE=cube|dp` — force a lantern shadow mode for A/B;
  production automatically uses cube maps on Compatibility and dual-paraboloid
  on Forward+.
- `L2_CANDLES_OFF=1` — omit candle positions, flames and real lights for A/B.
- `L2_CANDLE_POOL=1` — diagnostic-only restore of the old leaking candle pool.
- `L2_NO_CANDLE_SHADOW=1` — candle shadow-off A/B.
- `L2_CANDLE_FADE=1` — diagnostic-only candle camera-distance fade.
- `L2_CANDLE_CARRIERS=<1..35>` — diagnostic active candle count (default `35`).
- `L2_CANDLE_IGNORE=<0..35>` — diagnostic frustum-culling override count
  (default `0`, normal engine culling).
- `L2_CANDLE_ENERGY=<float>` — candle energy calibration (default `1.2`).
- `L2_CANDLE_LOCAL=1` — diagnostic-only close front-facing candle fill.
- `L2_NO_CANDLE_LOCAL=1` — disable the diagnostic local candle fill.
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
