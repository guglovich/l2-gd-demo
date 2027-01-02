# Project: Lineage 2 Godot (`Projects/Lineage 2 Godot/`)

Fork of Lineage 2 (Interlude-era client) on Godot 4.8. One location
(Dark Elf Village = `MAPS/20_18.unr`), one character (Dark Elf female),
no server, no mobs. Native Linux target (no Wine), test machine: this Arch box.

## Ground rules for this project

- **Source of truth for handoff is `Docs/DEVLOG.md`** — read it first,
  update it at the end of every session. Docs are in English.
- **Never run `git push` without an explicit request from the user in the
  current prompt.** Local commits per fix are expected; publishing to GitHub
  is a separate, user-authorized action.
- Original client lives at `/Games/ElmoreX3/` — **read-only**, never modify
  or copy wholesale (9.3 GB). Extract only what is needed.
- `tmp/` inside the project holds decrypted packages and UModel exports —
  everything there is regenerable from tools/.
- System packages (godot, umodel, python3-numpy, python3-pillow, java,
  blender) are already installed from Arch repos/AUR — do not vendor them
  into the project.

## Task discipline (HARD RULES, from the user — 2026-11-02)

- **Work ONLY the task stated in the user's prompt.** Drifting to other
  areas (sky, backdrop, other map regions, refactors) is a priority error,
  even if the drift looks useful. If a related defect is noticed, mention
  it in DEVLOG as a pending item and continue the stated task.
- **NO lighting work** until the user opens the lighting stage: do not
  touch sun/ambient/shadows/fog/sky colors of the normal scene. The
  user's stage 1 is textures, maps, geodata only.
- `L2_BRIGHT=1` is a **diagnostic-only flag** (flat white ambient, no
  shadows) whose only purpose is telling "missing geometry" apart from
  "dark texture" on screenshots. It must not alter the normal
  (non-bright) scene in any way.
- **Every visual change must be verified with a screenshot at the player
  spawn point** (`L2_SCREENSHOT=… godot --path .`), not at other
  locations. No task is "done" without that screenshot check.
- The user checks every iteration against the original client screenshot.
  Do not close a task as done without visual proof it matches.
- **The original-client reference screenshot is `Docs/DE_village.png`**
  (the user re-captures it from the live game as needed). Compare every
  visual claim against it — never against memory of the original.
- **Do NOT verify renders by eyeballing screenshots ("OCR").** The agent's
  visual reading of renders has repeatedly been wrong. Use the numeric
  verifier instead: `L2_FLOOR_PROFILE="gx1,gy1,gx2,gy2,steps" godot --path .`
  prints every surface hit (height, normal, owning mesh) along a line.
  Always cross-check suspicious visual findings with floor profiles.

## GOLDEN BASELINE (2026-11-15) — the approved road look; do not regress it

- **The last user-confirmed state: the commit of DEVLOG-219 (`4fe73b1`), the
  tag `stable-floor-20261226`** (the user: *«фикс подтверждаю»*, 2026-12-26).
  The road look itself was approved on 2026-11-15 (commit `54dadb9`, tag
  `golden-road-20261115`). The baseline renders: `Docs/baseline/*.png` +
  `Docs/baseline/MANIFEST.md` (the exact reproduction commands for the six
  named viewports). **Re-recorded 2026-12-26 on Forward+ / Vulkan at
  `L2_TIME=13.00` with contact shadows on, from the DEVLOG-219 state (the
  plaza plates render their tops again)** — the PNGs are local files
  (`Docs/**/*.png` is git-ignored): a fresh clone has none, re-capture them
  first. History only — **never diff against them**:
  `Docs/baseline/compatibility_20261120/` (the retired Compatibility
  renders) and `Docs/baseline/forward_20261219_devlog173_bug/` (the
  DEVLOG-216 re-record, made from a state that already carried DEVLOG-173's
  inside-out plate faces — a floor fix "failed" that gate in DEVLOG-219).
- **The state:** the road pieces render their AUTHORED textures and UVs
  (no world-uv, no substitutions, no road samplers); Polys3977/3987 hidden
  (hide-redundant); the wheel zoom + the camera collision live; L2_BRIGHT
  works.
- **ANY change to the road/floor visuals is verified by the pixel-diff
  against the baseline renders at the SAME camera and the SAME game hour**
  (`tools/capture.sh` pins `L2_TIME=13.00`; the fresh
  `rm -rf .godot/imported` + the full import before every render — the
  renders without it are VOID). A deviation beyond the noise at a baseline
  viewport = the regression, not "verified".
- **The forbidden moves** (each cost real iterations 2026-11-13–15):
  substituting the authored road textures (dark01/wall05 → floor01 stripped
  the texture variety — rejected); the world-uv override on the road (the
  progressive degradation of the authored mapping across 149275f/ede3c12/
  a51b955); the road-piece height offsets without the user's approval of
  the visual result; the road geometry rebuild (rolled back twice:
  cce5af0, 45a4d10).
- **The texture-variety rule:** the entrance/descent texture variety
  (DE_V_floor cobble + O_dark_01 plates + wall05 plates + capet carpets, as
  the original meshes assign) is the USER-APPROVED look. One-texture
  unification of the road was tried (064b0a8, the mandate v2) and
  rejected — do not repeat without a new explicit order.

## Verification harness (MANDATORY pre-commit protocol for shader /
## material / geometry fixes — established 2026-11-14 after the "fix not
## visible" loop repeated 4 times)

An iteration counts as "verified" ONLY with all five gates green (numbers
in the DEVLOG entry), plus the meta-gate before any rebuild:

- **Gate A — the shader actually compiled.** Godot silently falls back when
  a shader fails to compile (2026-11-06: an undeclared identifier → fallback
  → ALL edits invisible). Capture the FULL render stderr and require 0
  lines matching `shader error|compile` — and 0 hot-pink leftovers after a
  gate-D run. "Verified by render" without this = invalid.
- **Gate B — pixel diff at the USER'S NAMED viewport** (fixed camera, e.g.
  7482,17753 / 7666,17666 / 10636,17048 / spawn): ≥ 1000 changed pixels AND
  the direction matches the expectation. No pixel movement → no commit →
  no "verified".
- **Gate C — trace-box BEFORE writing the fix** (`L2_TRACE_BOX`): which
  mesh / layer (BSP vs static) / texture does each road pixel hit? Fix ONLY
  the layer the trace names. 2026-11-13–14: three iterations were spent
  fixing the BSP layer while the visible road was the static meshes
  (O_DE_Btm_Obj01 sits 10 cm ABOVE the BSP plates).
- **Gate D — assert the branch fires.** Any conditional in a shader (e.g.
  a horizontal-face guard): temporarily set `ALBEDO = vec3(1.0, 0.2, 0.8);`
  on the taken branch, screenshot, verify the coverage matches the expected
  region and nowhere else, THEN remove the debug output.
- **Gate E — lint: world-space effects read NO VERTEX/NORMAL in
  fragment().** In Godot 4 fragment VERTEX/NORMAL are VIEW-space even with
  `world_vertex_coords`. World effects read ONLY `varying vec3 wpos` written
  in vertex(), with the normal via `normalize(cross(dFdx(wpos),
  dFdy(wpos)))`. (2026-11-14: a view-space normal guard made the world-uv
  override almost never fire.)
- **Meta-gate — query the memory BEFORE any "redo X from scratch / clean
  room".** Check craft-anything investigation memory + DEVLOG for "was X
  attempted → rolled back?". The road geometry rebuild was attempted twice
  and rolled back (cce5af0, 45a4d10) — the seam is solved at the UV-sample
  level (world_uv_scale + TEXTURE_SUBSTITUTE), not at the vertex level.

**Rebuild rules (MANDATORY, 2026-11-18):** one session burned ~300k
tokens on rebuild iterations that changed nothing visible. The full
protocol — incremental rebuilds per region (never all 26 meshes for one
fix), the stale-cache rule, reproduce the user's camera first, trace
before fixing, one hypothesis per iteration, the 2–3-render cost budget
— lives in `Docs/REBUILD_RULES.md`. Read it before any fix/rebuild loop.

Reimport trap (both bit us): after regenerating glTFs delete
`assets/maps/20_18/meshes_bsp/*.import` AND after shader edits delete
`assets/shaders/*.import`, then `rm -rf .godot/imported` + a full
`godot --headless --import` — the cache does not reliably refresh.

Diagnostic coordinate units: `L2_STEP_TEST` uses Godot meters, but
`L2_FLOOR_GRID`, `L2_FLOOR_PROFILE`, `L2_TRACE_RAY`, and `L2_TRI_DUMP`
(x/z) take raw L2 game units (for example `14825,16123`, not
`148.25,161.23`). Mixing them silently probes the world origin and produces
plausible but irrelevant terrain hits. `L2_SPAWN` takes the HUD order
`X,Y,Z` where Y is the HORIZONTAL axis and Z the height
(`12983,16818,-4611.9`, NOT `x,z,y`).
- `FBspSurf.idx[4]` is `iBrushPoly`, NOT an index into `Model.Nodes`. The
  legacy `levelbsp.py` used it as a node index and stamped stale CSG floor
  records onto native interiors. The corrected generator drops
  `DE_V_floor01`/`Iron_net` entries when the node authority is `DE_V_floor02`,
  after canonical UV selection so surviving road UVs stay unchanged.

## Regression protocol (MANDATORY rule — DEVLOG-220; the floor cost ≈350k tokens)

The village plates rendered inside-out for a month (DEVLOG-173's sidecar,
2026-11-25). Thirteen DEVLOG entries (199…213, 217, 218) edited the
NEIGHBOUR of the broken surface or its heights — the curb flattened,
removed, rebuilt; a synthetic cap; the road pieces raised; the cap clipped —
before anyone asked WHICH SURFACE renders under the user's point and WHICH
COMMIT made it so. The answer was about ten read-only steps. The rules, in
order:

1. **"It worked before" = a REGRESSION until a commit says otherwise.** The
   first 15 minutes are read-only: the last user-confirmed state
   (`stable-floor-20261226`; the DEVLOG "approved" entries), then
   `git log <confirmed>..HEAD -- <the region's assets, scripts, tools>` and
   `git log -S'<mechanism keyword>'`. A bisect lives in git history, never
   in the render loop.
2. **Name the rendered surface before touching anything.** One sentence:
   "Under the user's point <HUD> the visible surface is <mesh / face /
   level / facing / texture>; it must be <…>; commit <hash> made it so."
   No geometry is added, moved, clipped or raised until that sentence is
   filled — a fix you cannot state this way is the next dead end.
3. **Measure what the user SEES, not a proxy.** `L2_FLOOR_PROFILE`,
   `L2_TRACE_RAY`, `L2_TRACE_BOX`, `L2_FLOOR_GRID` are PHYSICS, and
   collision is winding-agnostic (`backface_collision = true`): they cannot
   see culling, winding, materials or UVs. DEVLOG-218 compared four git
   states with a physics probe, got "identical" and nearly closed the task;
   DEVLOG-214 wrote "no render gaps" over the user's "slits". For a visual
   fault use `L2_TRI_DUMP` (owner, level, facing `gn`), the package
   (`bsp2.parse_polys` normals) and the pixel diff.
4. **Prove the probe can see the defect before believing it** — Gate D for
   instruments. Run it where the defect is known present and known absent,
   or toggle the last mechanism able to hide a surface (`L2_BSP_2SIDED=1`,
   `L2_BRIGHT=1`, the `L2_NO_*` switches — ONE frame each). A probe that
   cannot change its mind is not evidence.
5. **Every found defect gets ONE question: authored (in the package) or
   ours (a commit)?** One package read + one `git log -S` answer it. The
   defect that is the MECHANISM of the user's symptom IS the task — it
   never goes to "found, not changed" (DEVLOG-218 filed the back-facing
   plate tops there, one question from the answer). When a mechanism class
   is discovered (DEVLOG-211: "a runtime top wound `cross = +Y` is
   back-facing"), audit EVERY runtime-emitted geometry for it, not the one
   instance at hand.
6. **The golden baseline is never waived and never re-recorded from an
   unapproved state.** DEVLOG-173 waived it ("the golden PNGs already
   differ by tens of percent, so current-HEAD A/B is the gate") and
   DEVLOG-216 re-recorded it from the broken floor — the defect became the
   reference. When a fix's diff against the baseline GROWS, the first
   question is "does the baseline contain the defect?"
   (`git merge-base --is-ancestor <bug commit> <baseline commit>`).
7. **A change in the expected direction is not the mechanism.** Gate B
   (pixels moved) proves nothing without Gate D (the intended surface or
   branch did it): DEVLOG-173's 83,426 changed pixels were the plate tops
   vanishing — the inverse of its intent.
8. **The user's observation outranks a negative measurement.** Where they
   disagree, the instrument is wrong; find the one that shows what the user
   sees. Never argue the observation away.
9. **Stop rule:** 10 tool calls in a row without a number that would differ
   if the leading hypothesis were false → stop, write down the facts, pick
   the cheapest experiment that can falsify the hypothesis, or report.
   Reuse the probes in `tmp/trace_*/` first; run a new probe script on a
   point with a known answer before it is believed. Numbers to the user, no
   pictures (the user's order), no arguments.

## Runtime geometry face convention (PERMANENT rule — DEVLOG-211)

- **Every imported surface is front-facing with the winding normal
  `cross(B−A, C−A)` pointing AWAY from the viewer** (the road slab
  `O_DE_Btm_Obj01` tops: `cross = −Y`, vertex normals `+Y`). The outward
  normal is `−cross`.
- A runtime top wound with `cross = +Y` is BACK-facing: Godot's two-sided
  handling flips its normal DOWN — no sun and no lantern light, only the
  lower-hemisphere ambient, with or without shadows. This is exactly why the
  synthetic curb cap (DEVLOG-209/210) rendered as a pitch-black band.
- New runtime geometry: tops `cross = −Y` with `vn = +Y`; vertical faces
  `cross` pointing INWARD with `vn` outward (front side toward the open side).
- Never `load()` / `instantiate()` BSP glTF scenes from the build path for
  diagnostics: it reorders the engine's resource creation and flips
  z-fight/shadow speckles across the baseline cameras (~11k stray pixels per
  view). Read the glTF/JSON files with `FileAccess` instead.
- Check winding numerically with `L2_TRI_DUMP` (`gn` vs `vn`), never by eye.
- **Geometry that bypasses the glTF importer must be emitted in Godot order
  (PERMANENT rule — DEVLOG-219).** Godot's glTF importer reverses every
  triangle (glTF counter-clockwise front faces → Godot clockwise). Anything
  read from a glTF FILE and fed straight to `add_surface_from_arrays`
  (sidecars such as `bsp_floor_unification.json`) must swap the 2nd and 3rd
  vertex of each triangle — file order at runtime = inside-out faces. The v1
  unification sidecar did exactly that: from 2026-11-25 (DEVLOG-173) every
  plate top of the village was back-facing from above and the one-sided BSP
  rule (`cull_back`, DEVLOG-153) culled it — the plates rendered as their
  own undersides 6 cm low with the curb cap standing over them ("щели",
  "пол кривой по высоте", the curb "layer"). Audit: the package poly normal
  (`bsp2.parse_polys`) against the dump (`L2_TRI_DUMP`: front-facing from
  above ⇔ `gn.y < 0`).

## Tool peculiarities (discovered the hard way)

- L2 `.unr`/`.usx` here are `Lineage2Ver111` (XOR 0xAC after a 28-byte
  UTF-16LE header), `.utx` are `Ver121` (XOR = sum of lowercase filename
  bytes). `.ukx` animations are plain UE packages.
- The L2 package format (ver 123, licensee 28) deviates from stock UE2:
  compact-index FNames in import/export tables, name table indexed from 0
  ("None" is entry 0), compact SerialSize/SerialOffset, TEXTURE/MATERIAL
  objects have a 4-byte prefix before properties (licensee 16–37).
- UModel (`-game=l2`) does NOT read Ver111/121 files — decrypt into
  `tmp/decrypted/` keeping ORIGINAL file names and the StaticMeshes/
  Textures/MAPS folder layout, then point `-path` there.
- UModel `-out=` must be an ABSOLUTE path (relative resolves to $HOME).
- UModel exports glTF **already in meters** (it divides UE cm by 100).
  Do not rescale again.
- UModel cannot export animations to glTF from CLI — export ActorX `.psa`
  instead (`umodel -export`, no `-gltf` flag).
- Some UModel glTF files contain accessors with count=0; Godot refuses the
  whole file. Strip zero-count primitives after export.
- glTF buffers are referenced as `<object>.bin` (no package prefix) inside
  `assets/meshes/` — copy bins under that exact name.
- Godot re-import does not heal `valid=false` .import stamps: delete
  `*.gltf.import` and `.godot/imported/` before re-importing.
- The headless import on this machine: `godot --headless --import --path .`
  (~1–2 min for 190 glTF + 3400 PNG).
- Screenshots for agent verification: **`tools/capture.sh <name> [VAR=VALUE …]`**
  — Forward+/Vulkan under a hidden gamescope (no window on the desktop, no
  input stolen; a frame ~28 s), the day/night clock frozen at `L2_TIME=13.00 h`
  unless overridden; the frames in `tmp/captures/<name>/shot1.png`, the engine
  log next to them; exit status 1 on any script/shader/parse error, 3 when the
  run was not Forward+. **Pin the hour (`L2_TIME`) for every diff — the start
  hour is RANDOM otherwise.** Never add `--rendering-driver opengl3` (the
  retired Compatibility path: a different picture of the same scene). Never
  `xvfb-run -a … godot …` (the llvmpipe fallback: slower AND different
  pixels). The diagnostic itself is `L2_SCREENSHOT=<abs dir> godot --path .`
  (saves shot1/shot2.png then quits; the input is locked).
  `L2_VIEW_YAW` overrides spawn view yaw;
  `L2_BRIGHT=1` (diagnostic only, isolated in `_build_environment()`)
  forces flat white ambient so black regions are recognisable as missing
  geometry rather than shadowed dark textures.
- **The project is Forward+ (DEVLOG-216, the user's order):** `project.godot`
  pins `renderer/rendering_method="forward_plus"`; `godot --path .` and every
  verification frame render the same picture. `--rendering-driver opengl3`
  (Compatibility) is the RETIRED capture path — its baselines are kept in
  `Docs/baseline/compatibility_20261120/` for history only, never diff a
  Forward+ frame against them. Renderer facts: the 4.8 screen-space contact
  shadows are DIRECTIONAL-light only (the omni lanterns and candles get
  none), and the village is sun-less by DEVLOG-149 ("the village is a cave")
  — they show outside the village, in daylight, only. Details:
  `Docs/godot-4.8.md`, sections 3 and 5.
- **MCP servers registered (need ZCode restart to appear in tool list):**
  Craft Anything **0.6.0** (`~/.local/bin/craft-anything-cli mcp --project
  analysis/l2-godot.cany --deep`) and **l2-modding**
  (`tools/l2-modding-mcp/.venv/bin/python -m l2_mcp.server`; 25 tools:
  .utx texture decode/encode, .unr map parse, package scan; it WRITES
  .usx but does NOT read existing StaticMesh geometry). Craft Anything is
  the project RE toolkit: only Essentials tools are listed until
  `enable_toolset("native")`; evidence memory persists in
  `analysis/l2-godot.cany/` (do not delete); it has NO UE2/L2 package readers —
  `tools/l2strict` stays the asset path. `tools/uelib-test` — Eliot.UELib
  (C#, dotnet 10) loads our ver 123/23 packages but also has no StaticMesh
  geometry class. Client binaries are at LOWERCASE
`/Games/ElmoreX3/system/` (`l2.exe`, `engine.dll`, …) — native RE targets
exist there (engine.dll already mined for `AActor::LocalToWorld`).
Details: `Docs/craft-anything.md`.
- **External-tool subagents (2026-11-26):** project-local
  `.opencode/agents/craft-anything.md` and `.opencode/agents/re-tools.md` run on
  `opencode-go/hy4-flash-free`. `.opencode/opencode.json` registers the
  project-scoped `craft-anything` and `rea` MCP servers with 600 s execution
  timeouts. Use them for bounded Craft Anything / Ghidra / REA / binutils work;
  the parent session keeps source edits, commits and DEVLOG writes.
- **OpenCode tool-catalog trap:** after adding custom agents, `opencode debug
  agents` and `opencode run --agent <name>` see them immediately, but an
  already-running session may keep the old `subagent` catalog and return
  `Unknown agent`. Start a new session to use the named agents through the
  `subagent` tool. Do not use a broad `deny *` before MCP `allow` rules: it can
  hide MCP tools even when the server is connected. The working pattern is
  `allow *`, then narrow `edit`/`subagent`/`question` denies.
- **Jev is not an agent model:** `opencode-go/jev-1.14` is a System One
  `decision` model for structured yes/no/choice/score requests, not a chat/tool
  model. It cannot power a subagent. No Jev pre-router is configured because
  this machine has no `OPENCODE_API_KEY`/Jev credential in the environment.
- `_ue_basis(pitch, yaw, roll)` in `scripts/world.gd` is the UE2
  FRotationMatrix closed form; the naive `Roll*Pitch*Yaw` Euler product is
  NOT equivalent — never replace it. Angles wrap with `& 0xFFFF`.
- The user's DXVK/CACAO setup dumps `/Games/ElmoreX3/system/cacaodump_*.pgm`
  (AO/depth/ssao) from live original-client frames; currently black/flat, so
  not usable as geometry references.

## Godot 4 / GDScript quirks discovered this session

- `:=` cannot reassign an already-declared variable; use plain `=` after the
  first declaration (caused parse errors on `frac := ...` second write).
- `Image.load()` is an instance method: `var img := Image.new()` then
  `img.load(path) == OK`; `Image.load(path)` as a static call fails. The same
  applies to `Image.load_from_path()`.
- GDScript has no global `fract()`; use `value - floor(value)`.
- In a `SceneTree` script, use `root.world_3d.direct_space_state` and
  `root.get_camera_3d()`; `get_world_3d()` / `get_viewport()` are Node methods.
- Godot 4.7 Compatibility's `max_lights_per_object` is configurable in
  `project.godot`; the old "compile-time 8-light cap cannot be raised" comments
  were wrong. `ProjectSettings.get_setting()` needs the full
  `rendering/limits/opengl/...` path; the section-less `limits/opengl/...`
  lookup silently returns the fallback.
- Global light caps apply before the per-object cap: Forward+ uses
  `rendering/limits/cluster_builder/max_clustered_elements`, Compatibility uses
  `rendering/limits/opengl/max_renderable_lights`. The seven-tile village camera
  has 713 visible omnis; leaving the global defaults at 512/256 drops real village
  lights even when every node is visible and the per-object cap is already high.
- **The loaded world changes the village picture (DEVLOG-221):** every
  shadowed omni of EVERY loaded tile takes a slot of the shared positional
  shadow atlas (camera far = 10 km). The 17-tile world fails the village
  baseline gate in 4 of 6 views (10–20k px > 8; the cause is only partly
  found — DEVLOG-221, "NOT done" 1). For any "did the village change"
  question run the 7-tile control
  `L2_TILES=20_18,20_17,21_18,19_18,19_19,18_19,20_19` on the SAME code
  next to the full world.
- A headless `L2_TRACE_RAY` on the 17-tile world exceeds a 200 s timeout
  (rc=124) and prints nothing — never read it as "no hit".
- **An UNSET `sampler2D` uniform samples WHITE (DEVLOG-222).** A shader
  with a fixed number of optional slots must have EVERY slot bound — the
  terrain shader's `mask_6`/`mask_7` stayed unset on the 6-layer 16_21,
  `mw = 1.0` mixed the white default in, and the whole tile rendered as a
  white square (98.6% near-white pixels). `world.gd` binds a solid black
  texture into every unused slot (`_black_texture()`); the terrain shader
  now carries 12 layer slots (the client maps have 6..12 layers).
- `tools/capture.sh` renders ONE frame per boot; for a per-tile survey use
  the multi-view diagnostic `tmp/trace_222/views.gd` (hidden gamescope run,
  the diagnostic camera per view, the near-white fraction + the bottom-half
  mean colour per view) — numbers, no picture reading.
- **The card has 4 GB of video memory — a hard wall (DEVLOG-223).** At 38
  tiles the world asked for 5.56 GB (5.00 GB of it uncompressed textures):
  the driver paged them over PCIe, the main thread sat at 0.394 s per frame
  with idle physics and 3.7k draw calls, and the game ran at 2.5 fps with
  "no load on the PC". Every texture is an UNCOMPRESSED `ImageTexture`
  (RGBA8 via `Image.load`); always go through `_image_texture(path)` /
  `_mask_texture(path)` in `scripts/world.gd` (one GPU copy per FILE; masks
  R8 with the decoded texels — see the `source_color` trap below) —
  never an inline `Image.load` + `ImageTexture.create_from_image`.
  After adding tiles run `tmp/trace_222/run_perf.sh <name> [L2_TILES=…]`
  (`perf.gd`: fps, TIME_PROCESS, draw calls, primitives,
  `RENDER_VIDEO_MEM_USED`); the 38-tile world now fits in 2.35 GB. The next
  doubling needs per-tile streaming or VRAM-compressed textures (a look
  change = the user's approval).
- **`source_color` on a sampler TRANSFORMS the data (DEVLOG-223).** Godot
  reads an RGBA8 `ImageTexture` bound to a `source_color` sampler through
  its sRGB view — per TEXCEL, before the linear filter (128 → 0.216); an
  R8 texture gets no sRGB view (128 → 0.502). Changing a runtime texture's
  FORMAT under a `source_color` declaration changes every value that is
  not 0 or 255: the binary terrain masks hid it, the soft ones (the
  256/512 px masks) moved 4611 px of the far terrain at the 7-tile
  control. `scripts/world.gd` `_srgb_decode_soft` stores the DECODED texels
  in the R8 masks (the binary test runs in C via `PackedByteArray.count`).
  NEVER decode the filtered sample in the shader instead — the edges of
  binary masks are mixed samples and all of them come out wrong (127k px);
  and Godot 4.8's shading language has NO `srgb_to_linear` builtin (a
  terrain shader that fails to compile renders the tile WHITE — Gate A
  catches it by `shader_err`). Never add/remove `source_color` on the mask
  declarations without a capture.
- **"This cut changes no pixel" is a measurement, not a design argument
  (DEVLOG-223).** Capture the 7-tile control before and after; if the diff
  exceeds the noise, attribute it with ONE capture per cut reverted
  (`tmp/trace_222/pxwhere.py a b` says WHERE: the amplitude histogram, the
  isolated-pixel fraction, the dense cells, the per-cell colours). The
  capture path's own noise: 139–143 px > 8 between two boots of identical
  code (isolated speckles), 270–287 px between consecutive frames — read the
  100×100 cell map, not the total.
- `PackedByteArray` (from `Image.get_data()`) has no `get_pixel()`; use
  `Image.get_pixel(x, y)` directly on the `Image`.
- GDScript has no accessible enum path for material blend modes
  (`BaseMaterial3D.AlphaBlendMode...` unresolved), so only
  `alpha_scissor_threshold` is set for transparent textures; blend mode is
  left default (opaque).
- GDScript cannot infer types from `mesh.surface_get_arrays()` — all vars
  need explicit `: float`/`: int` annotations (otherwise "Cannot infer the
  type" parse errors).
- GDScript does not support set-like dictionary `{ "a", "b" }`; use `[]`
  Array with `key in array` membership test.
- GDScript ternary syntax is `value if condition else other`, NOT
  `condition ? a : b`.
- Multi-variable typed declaration `var i0, i1, i2: int` is invalid; declare
  each separately.
- `Vector4` has no `Vector4(Vector3, float)` constructor and no `.xyz`
  swizzle in GDScript 4.7; build it from four scalars and use
  `Vector3(v.x, v.y, v.z)`.
- A `for h in [0.05, 0.125]` loop variable is a Variant: `var x := <expr with h>`
  fails with "Cannot infer the type" — write `for h: float in [0.05, 0.125]`.
- Read-all `FileAccess` is static: `FileAccess.get_file_as_string(path)` /
  `FileAccess.get_file_as_bytes(path)` (there is no static `get_bytes()`; the
  instance API is `open()` + `get_buffer()`).
- The project needs **Godot 4.8** (DEVLOG-215): `scripts/player.gd` uses
  `PhysicsIntersectRayResult3D` / `PhysicsIntersectShapeResult3D`. Queries
  that run every physics frame reuse typed parameter/result objects through
  the `*_into` methods (`intersect_ray_into`, `intersect_shape_into`); the
  Dictionary API stays only for one-shot and diagnostic calls.
- `OS.get_current_rendering_method()` is not exposed to GDScript (parse
  error); the script-side query is `RenderingServer.get_current_rendering_method()`
  (`scripts/world.gd` uses it for the lantern shadow mode).
- The `--headless` viewport reports 100×100 on 4.8 (64×64 on 4.7.2): build
  rays from the camera basis, never from the viewport's visible rect.

## Current strict pipeline (`tools/l2strict`)

- Use `tools/l2strict`, not the legacy `tools/l2_*.py` scripts, for all new
  map work. Legacy scripts and `18_20` assets are kept only for comparison.
- Build one tile:
  `python3 -m tools.l2strict build --source-root /Games/ElmoreX3
  --work-dir tmp/l2/<map> --map <map> --assets-dir assets/maps/<map> …`
- Verify one tile:
  `python3 -m tools.l2strict verify --work-dir tmp/l2/<map>
  --assets-dir assets/maps/<map> --map <map>`.
- **Adding a tile (DEVLOG-221):** `--neighbor <map>` takes ONE value —
  repeat the flag for every neighbour the client ships (eight around a
  tile). A tile built without a neighbour clamps its east/south border
  samples = a real seam (18_19 stood 215 u off 18_20 until both were
  rebuilt together; "the neighbour heightmap is absent" in an old entry is
  a claim — `ls` the `T_<x>_<y>.utx` first). After any tile build run
  `python3 -m tools.l2strict seams` (exit 1 on a seam > 0.5 u or a clamp
  where a built neighbour exists; the 38 built tiles = 61 seams, all 0.00;
  the block-edge clamps of 15_20/15_21 are listed separately). Then: the
  `TILES` entry in `scripts/world.gd`, the gates in `verify.py`, a fresh
  import, and the boot accounting (statics = foliage + placed).
- **The level BSP is part of "the tile is built" (DEVLOG-222).** After
  `build`, run `python3 -m tools.l2strict bsp --source-root /Games/ElmoreX3
  --work-dir tmp/l2/<map> --map <map> --assets-dir assets/maps/<map>`. It
  writes `shader_diffuse.json`, `levelbsp.json`, `bsp.json`, `meshes_bsp/`
  and the BSP textures, and reports `bound_tex_refs` / `unbound_tex_refs`
  in `bsp_summary.json`. Without it the tile has NO brush geometry — the
  floors, walls and roads of every town are brushes ("there is no ground in
  Gludio", 2027-01-02). The boot log must show `levelbsp: surfaces N,
  textured N` and `bsp brushes built N` for every tile with a level Model.
- **Build tolerances (DEVLOG-222, the "quantity first" order):**
  `--skip-bad-actors` records the actors the strict parser rejects under
  `skipped_actors` in map.json instead of failing the tile (21_21: 25
  StaticMeshActors, 22_19: 29 Lights — a `Region<PointRegion>` the parser
  cannot close; the parser fix is a pending item). A neighbour map the
  strict reader cannot open (21_16.unr) is skipped and listed under
  `neighbors_skipped`. A neighbour heightmap in an oddly named package
  (15_21 → T_15_20) is staged on demand (`terrain.STAGE_HOOK`). Materials
  chain through `TexCoordSource` (the Rune shaders of 21_17).
- The strict property parser also extracts legacy `18_20` with zero errors;
  it is not specific to `20_18`.
- `assets/maps/<map>/map.json` is a BUILD ARTIFACT — never hand-edit it
  (hand-lifted bridge Z caused the "two bridges" defect, 2026-11-02).
  Regenerate with `python3 -m tools.l2strict extract <unr> --out …`; audit
  suspicious actors by re-extracting and diffing against the package.
- Terrain heightmap anchoring formula is **verified** for `20_18`: derive
  origin from `TerrainInfo.Location`, `TerrainScale`, `MapX`, and `MapY`,
  not from the filename; border samples come from the real neighbor
  heightmaps (`21_18`, `20_19`, `21_19`).
- Terrain holes (Dark Elf Village cutout): `QuadVisibilityBitmap`
  `surface_present == 0` means "no valid terrain surface here". Hole cells
  hold placeholder raw 2511 (z ≈ −8821.9) and must not be rendered,
  collided, or sampled for ground height. The terrain mesh skips hole quads;
  `has_terrain_surface(game_x, game_y)` in scripts/world.gd guards
  `terrain_height()` and the player's height clamp in scripts/player.gd.
- The hole is filled by village static meshes (`O_DE_MT_Out/In/Btm`,
  `O_De_03`, `O_DE_Btm*` …). Any static mesh whose world AABB covers a hole
  cell gets a trimesh collider (`_covers_terrain_hole` + `_trimesh_cache` in
  scripts/world.gd).
- Player spawn is hole-aware: if the `PlayerStart` cell has no surface, use
  the stored `PlayerStart` Z plus 0.9 m clearance instead of sampling the
  heightfield (all five `20_18` spawn cells are holes).
- Package import names and filenames differ in case on Linux
  (e.g. `Oren_DEV_T` vs `oren_dev_t.utx`). `asset_map.json` records the
  canonical staged package for every actor mesh; do not build asset paths
  directly from import package names.
- L2 `Matrix` and `Plane` structs are nested property lists, not raw
  16-float/4-float binary values.
- `T_ARRAY` declared size includes the compact count bytes; payload size is
  `size - count_bytes`.
- The first element of a repeated property array may be written without the
  array flag; the parser must promote that scalar to a list when the next
  indexed element appears.
- Terrain UVs use `su = 2 * layer.Scale.x / (128 * 128 * UScale)` and the
  matching V formula; masks use tile UV `0..1`.

## The foliage/trees pattern (PERMANENT rule — the user's directive, 2026-11-21)

Every tree/foliage family in EVERY tile — the existing ones and every
new tile — goes through the full pattern. No per-tile exceptions, no
"old type" leftovers. When a new tile brings new tree/foliage families,
CHECK them against all five points before the tile is called done:

1. **MultiMesh batching** — one `MultiMeshInstance3D` per mesh key
   (the DEVLOG-86 path), never per-actor `MeshInstance3D` clones.
2. **Alpha scissor BY CONTENT** — a foliage texture gets
   `TRANSPARENCY_ALPHA_SCISSOR` (0.35) when the texture IMAGE itself
   has a real alpha channel (`Image.detect_alpha()`), NEVER by the
   texture name. The new tiles name their moss/leaf textures without
   "leaf"/"grass" (the 19_19 Darkelf_tree08 moss cards, the tomb
   banners, the guard's flag rendered as OPAQUE cards — the user's
   report). The name check remains ONLY for the non-foliage keys (the
   carpet alpha = a specular/blend mask — never cut).
3. **Trunk cylinder colliders** — from the bark-surface AABB,
   positioned at the BARK CENTER (not the mesh pivot — off-center
   meshes exist), rotated by the instance basis. The canopy cards are
   NEVER solid: a tree key without a trunk entry is pass-through, and
   the boot prints `WARN: tree key without trunk collider` — that WARN
   is a pattern violation, not an acceptable state. No texture name with
   "bark" → the trunk BY CONTENT (`_trunk_by_content`, DEVLOG-221): the
   non-scissor surfaces ≥ 1 m tall whose lowest 1.5 m band is ≤ 2.4 m
   wide. A solid < 1 m tall is flat ground deco (`_foliage_flat`: the
   solid-deco trimesh path, no trunk, no WARN). The tree-key test is
   case-insensitive (`PriMT_BossTree01` was skipped by the old
   case-sensitive check).
4. **Visibility ranges** — the trees 260 m, the grass 70 m.
5. **The per-tile verification** — the boot log must show
   `trunk colliders for N tree meshes` with N = ALL of the tile's tree
   keys; a close-up screenshot of every NEW tree family (the alpha
   check against the client); `L2_TRACE_RAY` through a canopy returns
   no card hits.

## The modern-port rule (the user's directive, 2026-11-12; extended 2026-11-16)

- **NEVER port the original's crutches** (the user's rule, restated
  2026-11-16 after the temple subtract-brush incident): any outdated logic
  of the legacy client — the CSG brush carving, subtractive/additive volume
  emulation, invisible zone-separator boxes (the 0x40a000 family), the
  2000s level-design hacks — is a priority error to reproduce. This covers
  levels, effects, and everything else.
- From the old client we take ONLY: **the geodata and the coordinates.**
  Meshes — if they are clean (bug-free); if building them from scratch is
  cleaner, we CREATE them instead (the temple interior is the example: the
  client authors it as subtract volumes, we emit a clean native mesh from
  the client coordinates — tools/l2strict/temple_native.py).
- The levels are built with modern and optimized Godot 4 means (native
  nodes, materials, shaders, visibility ranges, LODs).
- Textures are NOT ported verbatim as PNG files. They are CREATED with
  modern methods (procedural/3D/volumetric Godot materials, no PNG), using
  the clean-room approach with the condition of a 1:1 visual identity to
  the original client.
- Verification = the mandatory screenshot comparison against the original
  (Docs/DE_village.png and the user's captures) for every new material.
- **NEVER break what already works** (the user's rule, 2026-11-17): the
  village (the road, the tunnel, the spawn flow) was working — any change
  outside the current task region that touches the working areas is a
  regression by definition. The golden-road baseline pixel-diff gates this
  for the road; for everything else, changes must stay inside the task's
  region (e.g. the temple work may not alter the village).

## The weather scope (PERMANENT rule — the user's directive, 2026-11-21)

The overcast sky + the day/night cycle (DEVLOG-120..122) apply ONLY to
the currently built maps (the Dark Elf territories: 20_18, 20_17, 21_18,
19_18, 19_19, 18_19, 20_19 — and, since DEVLOG-221/222, 31 more tiles
registered with the same `"overcast"` key as a PLACEHOLDER: 18_20, 19_20,
20_20, 21_19, 21_20, 17_20, 16_21, 17_21, 18_21, 19_21, 20_21, 21_21,
22_21, 17_22, 18_22, 19_22, 20_22, 21_22, 22_20, 22_19, 22_18, 19_17,
21_17, 17_18, 18_18, 17_19, 16_19, 16_20, 15_20, 15_21, 16_22 (the block
15..22 x 17..22, 38 tiles in `TILES`); their own weather
is NOT made and the cloud atlas is NOT re-baked). The border zones between the DE territory and the
rest of the world will be adjusted MANUALLY per-zone, never as a global
weather for all maps. Every NEW map (a new territory) gets its OWN
individual weather. Do not extend the sky/weather system beyond the
built DE tiles without the user's explicit per-map order.
