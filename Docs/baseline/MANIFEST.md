# GOLDEN BASELINE — Forward+ / Vulkan (re-recorded 2026-12-26, DEVLOG-220)

These renders are the reference. ANY change to the road/floor visuals must
pixel-diff against them at the SAME camera and the SAME game hour. A
deviation beyond the noise = the regression, not "verified".

**The renders are local files**: `.gitignore` has `Docs/**/*.png`, only this
manifest is tracked. A fresh clone has no PNGs — re-capture with the
commands below before any visual work. `Docs/baseline/.gdignore` keeps Godot
from importing them as game textures.

## What the current PNGs are

- **Godot 4.8, Forward+ / Vulkan** — `AMD Radeon RX 6400 (RADV NAVI24)`,
  the project's pinned `renderer/rendering_method="forward_plus"`, 1600×900,
  MSAA 2×. The same picture `godot --path .` shows the user.
- **Hidden capture** — `tools/capture.sh` (gamescope headless: no window on
  the desktop, no input taken from the user), the 720-tick settle anchored at
  the spawn.
- **`L2_TIME=13.00 h`, `L2_TIME_SCALE=0`** — the day/night clock frozen.
  The start hour is RANDOM without `L2_TIME` (DEVLOG-120..122): a diff of
  two frames at different hours is meaningless.
- **Screen-space contact shadows ON** (`lights_and_shadows/contact_shadow/enabled`,
  the user's order in DEVLOG-216).
- **Source state:** the commit of DEVLOG-219 (`4fe73b1`) — the DEVLOG-173
  inside-out plate faces fixed (the plaza plates render their tops at
  −46.0134 again; no holes), the authentic bevelled curb of DEVLOG-213, the
  Godot 4.8 migration and D7 of DEVLOG-215. The frames are the DEVLOG-219
  verification frames (`tmp/trace_219/verify_fix.sh`: fresh import, the
  commands below, 0 script/shader errors), copied unchanged.

The user's visual approval is recorded for the ROAD LOOK (2026-11-15, commit
`54dadb9`, tag `golden-road-20261115`) on the Compatibility renderer. On
2026-12-26 the user confirmed the plate fix (*«фикс подтверждаю»*) and named
this version stable (tag `stable-floor-20261226`). This baseline gates
**regressions** (same camera, same hour, same renderer); it is not a claim
that the user has approved every pixel.

**History:** the previous PNGs (2026-12-19, DEVLOG-216) were recorded from a
state that already carried the DEVLOG-173 defect — the plates as their own
undersides 6 cm low, 45 m² see-through. They sit in
`Docs/baseline/forward_20261219_devlog173_bug/`: history only, **never diff
against them** (a floor fix "failed" that gate in DEVLOG-219 for exactly
this reason). The retired Compatibility renders are in
`Docs/baseline/compatibility_20261120/`. A baseline is never re-recorded
from an unapproved state again (AGENTS.md, the regression protocol).

## How to verify (the exact commands)

```
rm -rf .godot/imported
godot --headless --import --path .          # once per capture session
tools/capture.sh <view> [VAR=VALUE ...]     # ~28 s per frame
```

`tools/capture.sh` prints the error counts and exits non-zero on any
script/shader/parse error or when the run was not Forward+. Then pixel-diff
`tmp/captures/<view>/shot1.png` against the matching PNG here (max-channel
abs delta; the counts "px > 8" and "px > 30").

**Never** render a verification frame with `--rendering-driver opengl3`
(Compatibility): it is a different picture of the same scene (spawn view on
4.8: mean luma 111.6 vs 107.8, 25.7 % of the pixels differ by > 30). Never
`xvfb-run` (llvmpipe: slower and different pixels).

## Noise floor (Forward+, measured 2026-12-19, every view rendered twice)

| view | run 1 vs run 2 |
|---|---|
| spawn view | 28 px > 8, 3 px > 30 |
| upper street | 3 px > 8, 0 px > 30 |

The noise sits on one flickering candle (x 787–805, y 714–774). The gate
stays **≤ 30 px > 8 per view**.

## The six views

| view | arguments to `tools/capture.sh` | file |
|---|---|---|
| the upper street at the entrance | `L2_SPAWN=7482,17753,-4402.4 L2_VIEW_YAW=49152 L2_ZOOM=0.5` | upper_street.png |
| the entrance road | `L2_SPAWN=7682,17689,-4404.5 L2_VIEW_YAW=49152 L2_ZOOM=2.4` | entrance_road.png |
| the descent | `L2_SPAWN=8484,17511,-4600.1 L2_VIEW_YAW=32768 L2_ZOOM=1.5` | descent.png |
| the stairway plaza | `L2_SPAWN=10636,17048,-4610.9 L2_VIEW_YAW=16384 L2_ZOOM=1.2` | stairway_plaza.png |
| the spawn plaza | `L2_SPAWN=10741,16930,-4628.9 L2_VIEW_YAW=16384 L2_ZOOM=1.0` | spawn_plaza.png |
| **the spawn view** (the default PlayerStart and camera — the mandatory frame of every visual change) | *(no arguments)* | spawn_view.png |

## What this state contains (the road look)

- The road pieces render their AUTHORED textures and UVs (DE_V_floor cobble,
  O_dark_01 plates, wall05 plates, capet carpets — as the original meshes
  assign). NO world-uv override, NO texture substitutions, NO road samplers.
- Polys3977/Polys3987 hidden (hide-redundant: covered by the statics).
- The authentic bevelled curb (`O_DE_Btm`, DEVLOG-213), walkable.
- L2_BRIGHT works (the zone ambient no longer overwrites the diagnostic).
- The wheel zoom + the camera collision live.

## The forbidden moves (the burned-token lessons, 2026-11-14)

- DO NOT substitute the authored road textures (the dark01/wall05 ->
  floor01 substitutions stripped the texture variety — the user rejected).
- DO NOT apply the world-uv override to the road (it degraded the authored
  mapping progressively across 149275f/ede3c12/a51b955).
- DO NOT offset the road pieces' heights without the user's explicit
  approval of the visual result (the v3 offsets removed the ledges but the
  accompanying texture trade was rejected).
- DO NOT rebuild the road geometry (the clean-room rebuilds rolled back
  twice: cce5af0, 45a4d10).

## The verification rule (AGENTS.md)

Every verification render runs after a FRESH
`rm -rf .godot/imported` + the full import. The renders without it are
VOID (the stale compiled state rendered dark/light incorrectly — the
2026-11-14 loop).

## The retired Compatibility renders

`compatibility_20261120/` holds the five PNGs re-captured 2026-11-20 on
**radeonsi / OpenGL (Compatibility)** (DEVLOG-111), under the static
lighting that preceded the day/night clock. History only — never diff a
Forward+ frame against them.
