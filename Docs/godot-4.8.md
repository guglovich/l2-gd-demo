# Godot 4.8 — what it changes for the MMORPG port, and what we adopt

*Analysis, 2026-12-19; corrected the same day after the 4.8 migration and D7
(section 7). Written for the project as it is today: six Dark Elf tiles,
**two renderers in use** — the default launch is Forward+ (Vulkan), the
agents' capture harness is Compatibility (`--rendering-driver opengl3`) — and
no server yet. The first version of this document called the project
"Compatibility-only"; that was wrong (section 5).*

Sources: the full changelog (`Docs/godot-4.8_upd.txt`), the official 4.8 release
notes and "Upgrading from 4.7 to 4.8" guide, the PR descriptions, the
`4.8-stable` engine sources (for the renderer-support facts), and a probe run of
this project on 4.8 (section 1).

---

## 0. Decisions at a glance

| # | 4.8 feature | Verdict | Reason |
|---|-------------|---------|--------|
| D1 | **Texture mip-level streaming** (the new "texture LOD") | **Available in the default launch (Forward+); not in the opengl3 capture path.** Not a task before D2–D4 | 4.8 source: `modules/texture_streaming/texture_streaming.cpp:290` — *"Texture streaming is not supported with the Compatibility renderer."* The GLES3 scene shader only carries a compile-time stub for `STREAMING_LOD` |
| D2 | **Mipmaps** for the world textures + **preserve alpha-test coverage** on foliage | **Adopt — needs the user's approval** (changes distant texels, re-baselines the road) | Works on both renderers. Today no texture in the project has a mip chain |
| D3 | **VRAM texture compression** (BC1/BC3/RGTC, or BC7) | **Adopt after D2 — needs the user's approval** | ≈953 MiB RGBA8 → ≈120–240 MiB for the same textures; 4.8 fixes the compressor. A world-size texture set is impossible without it |
| D4 | **Versioned import parameters** | **Adopt (pipeline work, prerequisite of D2/D3)** | `*.import` is git-ignored: every machine re-derives stock defaults (lossless, no mipmaps). D2/D3 cannot be kept without this |
| D5 | **Decals on Compatibility** | **Adopt when gameplay VFX starts** | Ground skill marks etc. without extra geometry; 64 per frame, 8 per surface |
| D6 | **`Trail3D`** | **Adopt when VFX starts** | A mesh ribbon for weapon trails / skill beams; plain geometry, works on Compatibility |
| D7 | **Non-allocating physics queries** (`intersect_ray_into` …) | **Done 2026-12-19** — `scripts/player.gd` (DEVLOG-215); the same pattern for every future per-frame query | No per-frame garbage; a `CharacterBody3D` BVH fix arrives for free |
| D8 | **Networking fixes** (ENet server bandwidth, spawner, WebSocket, TLS) | **Already in the engine** — note for the networking stage | The ENet bug throttled client→server unreliable packets |
| D9 | **Animation**: node observers, retarget helpers, blend fixes | **Adopt at the animation stage** | Footstep/hit events without polling; the 180° quaternion blend fix |
| D10 | **GDScript / core speed-ups** | **Free** | Property access 1.6×, faster containers, ~12 MB RAM saved |
| D11 | Shader `#include`, `no_storage` uniform hints, parser fixes | **Adopt the next time a shader is touched** | Share lighting helpers; stop runtime values leaking into `.tres` |
| D12 | Directional screen-space contact shadows, multi-bounce AO | **Contact shadows ON (DEVLOG-216, the user's order). Multi-bounce AO deferred by the user** ("после первой сборки и уточнения режимов") | `rendering/lights_and_shadows/contact_shadow/enabled=true` — directional light only (the sun), Forward+ only; the omni lanterns and candles get none |
| D13 | Editor: Clear Project Cache, runtime collision-shape toggle, project upgrade tool, ObjectDB profiler | **Use now** | Directly targets our stale-cache trap and leak hunts |
| D14 | Jolt, C#, XR, GDExtension, Android/web, 2D items | **Not applicable** | We use GodotPhysics3D, GDScript only, desktop Linux |

---

## 1. Where the project stands on 4.8

**Engine.** The system engine is `4.8.stable` (Arch `godot 4.8-1`, build
`4.8.stable.arch_linux.6b1d9928d`, released 2026-12-10). Until 2026-12-19
this session ran on 4.7.2 (`ed1daf0bf`). The migration — cache, import
stamps, `config/features` — was done the same day; the project now requires
4.8 (section 7).

**Renderers and physics.** `project.godot` pins no rendering method, so
`godot --path .` runs **Forward+ on Vulkan** — the user's ordinary launch
(README "Run"; DEVLOG-186: "the normal launch uses Vulkan/Forward+"). The
agents' capture harness adds `--rendering-driver opengl3`, i.e.
**Compatibility** on radeonsi / RX 6400 (1600×900, MSAA 2×); the golden
baseline and every pixel gate so far were recorded on that path. Physics is
the default GodotPhysics3D (no `physics_engine` setting). GDScript only; no
GDExtension, no C#.

**Assets.** 875 glTF files: 794 carry authored NORMAL+TANGENT, 81 have no
TANGENT (49 BSP, 27 temple, 5 `Oren_DEV_S`). 2019 PNG files ≈ 249.9 Mpx.
Every texture is imported with the stock 2D defaults — **lossless,
`mipmaps/generate=false`** — i.e. uncompressed RGBA8 with no mip chain,
≈953 MiB if all of them were resident at once.

**Probe (2026-12-19).** A detached worktree at HEAD `d78161a` on 4.8: a fresh
`godot --headless --import` (exit 0, 60 s, **0 script errors, 0 tracked files
changed**), then the reference cameras through the hidden gamescope capture.
Pixel diff against the 4.7.2 captures of the same cameras (1600×900 =
1,440,000 px; "px > 8 / px > 30"):

| Camera | Diff | Script / shader errors |
|--------|------|------------------------|
| upper street (`7482,17753`) | 16 / 0 | 0 / 0 |
| entrance (`7682,17689`) | 1 / 0 | 0 / 0 |
| descent (`8484,17511`) | 2 / 0 | 0 / 0 |
| stairway (`10636,17048`) | 27 / 4 | 0 / 0 |
| spawn (default view) | 162 / 20 | 0 / 0 |
| village day / night (spawn, yaw 32768) | 40807 / 20177 and 39453 / 18908 | 0 / 0 |

Five of the seven cameras are pixel-identical within noise. The village day
and night frames differ on the `O_DE_Btm` curb strips only; the curb is being
reworked in a separate session (the user's note), so that difference is
**not analysed here**.

The import log on 4.8 contains the same pre-existing errors as on 4.7.2:
49× `glTF import: Invalid accessor count 0` (the legacy `assets/meshes/*.gltf`,
see 2.5) and 98× `Condition "err != OK"`.

**New keys 4.8 writes into `*.import`:** textures
`compress/high_quality_mode`, `mipmaps/preserve_alpha_test_coverage`,
`mipmaps/alpha_test_threshold`; glTF `mesh_library/create_categories_from_hierarchy`.

---

## 2. Textures and import (the "перенос" angle)

### 2.1 Texture mip-level streaming — GH-113429

What it is: a new import type **"Texture2D Streamed"** (`StreamedTexture2D`)
plus a `TextureStreaming` singleton. Materials write the mip level they
actually sample into a GPU feedback buffer; textures that are far away, seen
at a grazing angle, or off-screen have their top mip levels unloaded, and are
reloaded when needed. A memory budget lowers resolutions to stay inside a
given VRAM limit; `flush_texture_streaming()` forces everything to its target
level instantly (loading screens, teleports). Settings:
`rendering/textures/streaming/{enabled, memory_budget_enabled,
memory_budget_mb=512, max_ops_per_second=200, min_lod=0, max_lod=3,
inactivity_decay_rate_ms}`; per-texture `min_lod`/`max_lod` overrides.

Limits stated by the author: no sparse / partially-resident textures (whole
textures are swapped through the normal upload path), targeted at 3D.

**Verdict for us: not usable in the opengl3 capture path.** 4.8 refuses the
feature on Compatibility:

- `modules/texture_streaming/texture_streaming.cpp:290–292` —
  `WARN_PRINT("Texture streaming is not supported with the Compatibility renderer.")`
- `scene/resources/streamed_texture.cpp:583–584` —
  `use_streaming = streaming_enabled && rendering_method != "gl_compatibility"`
- `drivers/gles3/shaders/scene.glsl:2341–2343` — `STREAMING_LOD` is
  *"Not used, but needed so shaders that write STREAMING_LOD still compile."*

It also needs what we do not have yet: mipmaps (D2) and, sensibly, VRAM
compression (D3). In the default Forward+ launch the feature exists — it
becomes a real option once D2–D4 are in place (section 5).

### 2.2 What is usable today: mipmaps + alpha-test coverage — GH-104289

`mipmaps/preserve_alpha_test_coverage` (import option, `mipmaps/alpha_test_threshold`)
adjusts the alpha channel of every mip level so an alpha-scissored surface
keeps the same coverage at distance — "prevents fading or popping artifacts
across mipmap levels" (official `Image.generate_mipmaps` doc). That is exactly
our foliage case: if mipmaps are simply switched on, the lower levels average
the card's alpha with its transparent border, and cards cut at
`alpha_scissor = 0.35` thin out and vanish at distance. The option prevents
exactly that.

Proposed parameter set (a proposal — the final set is the user's call after an
A/B on one tile):

| Texture class | Mipmaps | Alpha coverage | Compression |
|---------------|---------|----------------|-------------|
| World albedo / normal maps (opaque) | on | — | BC1 / RGTC (`compress/normal_map=1`) |
| Foliage cards, moss, banners — real alpha used as scissor (**by content**, `Image.detect_alpha()`) | on | **on, threshold 0.35** (= the material's scissor) | BC3 |
| Blended transparency (glass, glow) | on | off | BC3 |
| Data / mask textures, terrain masks, atlases, the sky cloud atlas | **off** | off | **never** |

Consequences to state up front:

- Distant texels change by design (softer, no shimmer). The UE2 original is
  mipmapped, so this should move us *toward* the client — but it is a visible
  change on the approved road, so it needs the user's approval, the
  screenshot comparison against `Docs/DE_village.png`, and a fresh golden
  baseline (`Docs/baseline`).
- +33 % memory while textures stay uncompressed (953 → 1271 MiB) — which is
  why D3 follows immediately.
- Textures loaded in code (`Image.load()` + `ImageTexture.create_from_image()`:
  the sky clouds, the moon, generated masks and `pbr_albedo`) bypass the
  importer; they get mips only via `img.generate_mipmaps()` in the script.
- The Import dock's **3D preset** now defaults `mipmaps/generate` to on
  (`resource_importer_texture.cpp:278`).

### 2.3 VRAM compression

Numbers for the current texture set (249.9 Mpx): RGBA8 ≈ 953 MiB; BC1 ≈
119 MiB; BC7 ≈ 238 MiB; +33 % with mipmaps. 3 textures are NPOT.

Relevant 4.8 work: nearest-neighbour scaling to the next block size before
compression (GH-113185, the NPOT case), Betsy rounding fix (GH-122492) and
source-format optimisation (GH-122703), `CompressBc1Dither` replaced by
`CompressBc1` (GH-123940), "High Quality Mode" (BC7) is shown only for VRAM
compression (GH-120602), `CompressedTexture2D.has_mipmaps()` /
`get_mipmap_count()` were reporting wrong and are fixed (GH-123602) — that
gives a numeric check for D2, in the spirit of the project's verification
rule. ASTC 6×6 and the compression profiles (GH-115003) are for mobile/web.

Caveat: compression changes texels on every surface (block artefacts on soft
gradients, normal-map precision). It does not substitute any texture — the
texture-variety rule is not touched — but it is a visual change, so: the
user's approval, one tile first, never on data/mask textures.

### 2.4 Import parameters must become durable — D4

`*.import` is in `.gitignore`. Every machine (and every fresh clone) silently
falls back to the stock defaults, and the "reimport trap" rule tells us to
delete the stamps after regenerating glTFs. D2/D3 are therefore impossible to
keep unless the parameters are generated. Recommended: `tools/l2strict` emits
the `*.import` files for the textures it stages (it already knows each
texture's role through `asset_map.json` and the material tables), the same way
`map.json` is a build artifact. Alternative: track `*.import` in git and stop
deleting them.

### 2.5 glTF importer

- **Tangents.** mikktspace is gone from the import path (GH-119161
  "Improve tangent space generation", GH-120974; CSG switched too, GH-120829):
  `meshopt_generateTangents` is 6–7× faster, fixes the UV-mirror seams, but the
  generated tangents are *not exactly* MikkTSpace, and vertices with divergent
  tangents are split. Only the 81 glTFs without an authored TANGENT are
  affected, at their next import; the 794 authored meshes are untouched. The
  probe says the baseline cameras do not move (≤162 px on the five non-curb
  cameras). Action: none, unless a seam appears on a BSP/temple normal map —
  then export authored tangents from `tools/l2strict`.
- **Parse errors now fail the import** (GH-125275). The 49 legacy
  `assets/meshes/*.gltf` with zero-count accessors (the known "strip
  zero-count primitives" trap) already failed on 4.7.2 and keep failing on
  4.8 — pre-existing, a cleanup candidate, not a regression.
- Handled image decompression failures (GH-125470), accessor-as-packed-array
  fix (GH-123240), `CUSTOM3` support (GH-120040), blend-shape weight export fix
  (GH-120303), named placeholder materials (GH-123475).
- **"Uninstanced scenes reload on reimport" was reverted** (GH-125467 →
  GH-126075). The stale-cache trap is still with us: keep `rm -rf
  .godot/imported` + delete the stamps + full import. In the editor there is
  now **Project → Tools → Clear Project Cache** (GH-120093).

### 2.6 Runtime texture API

- `Image.generate_mipmaps(renormalize, preserve_alpha_test_coverage,
  alpha_test_threshold)` — the new optional arguments; GDScript-incompatible
  signature change of `Image.compress(mode, source, profile)` (we do not call
  it — audited).
- New error checks for texture type / storage-format mismatches (GH-119342,
  GH-120902): the runtime-built `ImageTexture`s must keep a consistent format.
- `linear_to_srgb` no longer clamps (GH-121054) — only matters for HDR input.

---

## 3. Rendering — Forward+ (default launch) vs Compatibility (opengl3 captures)

| 4.8 item | Forward+ | Compatibility | For us |
|----------|----------|---------------|--------|
| Decals (GH-118070) | yes | **new in 4.8** — `rendering/limits/opengl/max_decals=64`, hard limit 8 per surface | D5 |
| Screen-space contact shadows for directional lights (GH-118045) | yes — `rendering/lights_and_shadows/contact_shadow/enabled` (off by default), per light `shadow_contact_shadows_allow` / `_opacity` / `_blur` | **no** — official note: "only supported in the Forward+ renderer"; `drivers/gles3` carries an empty stub | D12, on the user's order |
| Multi-bounce AO (GH-115426) | yes — `rendering/lights_and_shadows/multi_bounce_occlusion/enabled` (off for this project; on for new projects only) | no (SSAO itself is Forward+ only) | D12, on the user's order |
| Texture mip-level streaming (GH-113429) | yes (needs enabling + the streamed import type) | **no** — refused at runtime | D1 |
| `Trail3D` (GH-117107) | yes | yes — an ordinary ribbon mesh (`LineBase3D` family) | D6 |

Fixes on the Compatibility path that are already inside the probe frames
(nothing to do, listed so the effects are not mistaken for our own
regressions later): subtract blend
(GH-109404), additive alpha (GH-124693), multiply too dark (GH-124838), AO
light affect (GH-121718), fog / clear-colour background (GH-110956, GH-111045),
reflection probe blending (GH-122236, GH-123733, GH-112178), sky shader
`SCREEN_UV` (GH-121676), sky brightness colour space (GH-110911), swapped
binormal/tangent for area and spot lights (GH-125160 — we use neither),
non-uniform-scale lighting and tangents (GH-119784, GH-121012), MultiMesh
buffer init and the public buffer API (GH-120230, GH-117078), particle UBO
(GH-124484), non-float `ARRAY_CUSTOM*` (GH-121530), MSAA FBO with 3D scaling
(GH-124643), `Label3D` character skipping removed (GH-122441), shadow fixes
(GH-124348, GH-120711, GH-121775, GH-121852).

Global shader parameters now travel in a texture (GH-124336; binding moved to
slot 1, GH-124750). We use no `global uniform` and no instance uniforms yet;
the probe confirms the 17-sampler terrain shader still compiles and renders
unchanged.

None of this is a lighting task. The lighting stage stays closed.

---

## 4. Shader language

- `#include` for shaders built in code via `Shader.set_include_path`
  (GH-122936): one lighting helper shared by `l2_surface_pbr` and the terrain
  shaders instead of copy-pasted blocks.
- `no_storage` / `no_editor` uniform hints (GH-122931, GH-124168): uniforms
  written every frame by the day/night cycle and the candles stop leaking
  runtime values into saved materials.
- Parser: unary minus in unbracketed expressions (GH-119604), `PI`/`TAU` in
  `hint_range` (GH-119905), bool conversions are now stricter — `foo(true)`
  into a float parameter is an error (GH-120715, GH-121512); a struct may not
  share a name with a function (GH-121661); `_eval_vector_transform` fix
  (GH-121163); line-continuation fix (GH-112490). Audited: our 7 shaders hit
  none of these; the probe shows 0 shader errors.
- The "missing mesh tangents" warning is suppressed when the shader assigns
  `TANGENT` (GH-119989).

---

## 5. The two renderers — why part of the engine looks "missing"

Godot 4 has three rendering methods:

- **Forward+** (Vulkan / Metal / D3D12 through RenderingDevice) — the desktop
  feature set: clustered lights, SSAO / SSIL / SDFGI / volumetric fog, decals,
  and in 4.8 texture streaming, screen-space contact shadows, multi-bounce AO.
- **Mobile** — the same API, a cheaper subset for phones.
- **Compatibility** (OpenGL 3.3 / GLES 3.0 / WebGL 2) — for old hardware,
  low-end phones and the web. It draws the same scenes, but every effect that
  needs compute shaders or flexible render targets is absent, and some things
  are implemented differently (cube-map shadows instead of dual-paraboloid, a
  uniform-buffer-limited light path).

This project runs **two** of them:

| Command | Renderer | Who uses it |
|---|---|---|
| `godot --path .` | **Forward+ / Vulkan** (`rendering_method` is unset → `forward_plus`, confirmed on the installed 4.8) | the user's ordinary launch (README "Run"; DEVLOG-186) |
| `godot --path . --rendering-driver opengl3` | **Compatibility / radeonsi** | the agents' capture harness (DEVLOG-111), the golden baseline, the `limits/opengl/…` light caps, every pixel gate so far |

So the "limitations" are a property of the **verification path**, not of the
game: contact shadows, the new AO and texture streaming exist in the launch
the user plays. They were invisible in the agents' captures, and the first
version of this document mistook that for a project-wide limit.

What the split costs today:

- The golden baseline certifies an image the user never plays. Every visual
  gate so far (road, curb, textures) was recorded on Compatibility; Forward+
  appears in DEVLOG only as the A/B side of lighting deltas (DEVLOG-186/187).
- The Compatibility light caps (`limits/opengl/max_renderable_lights`,
  `max_lights_per_object`) were tuned for the capture path; Forward+ uses the
  cluster-builder limits instead.
- Forward+-only features cannot be pixel-verified until the harness runs
  there.

**Decision taken 2026-12-19 — the user: *"переводим и путь проверки и путь
запуска на forward+ и потом делаем контактные тени"* (DEVLOG-216):**

1. `project.godot` pins `renderer/rendering_method="forward_plus"`.
2. The verification path is `tools/capture.sh`: Forward+/Vulkan under a
   hidden gamescope, `L2_TIME` pinned, a non-zero exit on any error or on a
   non-Forward+ run. `--rendering-driver opengl3` still forces Compatibility
   (checked: the flagged run equals the morning's opengl3 frame, 11 px) — a
   fallback, never a baseline.
3. The golden baseline is re-recorded on Forward+ (`Docs/baseline`, six
   views, `L2_TIME=13.00`); the retired Compatibility renders are kept in
   `Docs/baseline/compatibility_20261120/`.
4. Contact shadows are ON (the user's order); multi-bounce AO waits for the
   first build and the user's clarification of the modes.

Two facts that decide where contact shadows show: in 4.8 they affect
**directional lights only** (the sun; the omni lanterns and candles get
none), and the village is sun-less by the user's own DEVLOG-149 order ("the
village is a cave") — inside the village they change nothing; they show on
sunlit ground outside it (the default spawn view is such a place).

---

## 6. Per-stage adoption list for the MMORPG

**Now (no visual risk)**

- Migration done, D7 done (section 7).
- GDScript / core speed-ups (GH-122596, GH-123531, GH-123788, GH-123490,
  GH-120942, GH-124672, GH-118813, GH-119080; ~12 MB RAM, GH-122751). The
  world build is Dictionary/property-access heavy, so it gets cheaper for
  free.
- `CharacterBody3D` BVH performance fix (GH-124315) — automatic.
- `intersect_ray_into` and the other `*_into` queries + the
  `PhysicsIntersectRayResult3D` struct (GH-113970) — the step-assist and
  clearance probes in `scripts/player.gd` (7 `intersect_ray` + 1
  `intersect_shape` call sites) allocate a Dictionary per query today.
- Editor: Clear Project Cache (GH-120093), show/hide collision shapes at
  runtime (GH-119816), project upgrade tool (GH-119466), ObjectDB profiler
  snapshot view (GH-123619), symbol renaming (GH-117949).
- Built-in Alt+Enter fullscreen: on by default (`display/window/size/
  enable_toggle_fullscreen_shortcut`). No conflict today (no `[input]` section,
  no Enter bindings in the scripts). Disable the setting if unwanted.

**Stage 1 — textures/maps (needs the user's order): D4 → D2 → D3.**

**Animation stage**

- `AnimationNodeObserverOneShot` / `AnimationNodeObserverTransition`
  (GH-118789): signals for animation events — footsteps, hit frames — without
  polling the playback position.
- `BoneSpaceAdjuster3D` + bone `skin_scale` (GH-120609),
  `RetargetModifier3D.copy_bone_skin_scale` (GH-122729) for the L2 skeleton
  family; the 180° quaternion blend fix (GH-123942); makima interpolation
  (GH-123835).

**Networking stage (MMO core)**

- `ENetMultiplayerPeer.create_server()` used the channel count as the incoming
  bandwidth — 3 channels meant a 5 bytes/s limit, `in_bandwidth` ignored
  (GH-124620; only when `max_channels > 0`). Clients throttled their
  unreliable packets to the server. Fixed at the engine level.
- MultiplayerSpawner stopped replicating after a spawned node was deleted
  (GH-109864); `WebSocketPeer` message state on reuse (GH-125237);
  `EncodedObjectAsID` encoding (GH-124262); mbedTLS 4.1.2; `global_class_list`
  amended instead of replaced when a `.pck` mounts (GH-125306).
- No interest management / zoning / high-level MMO services arrived in 4.8 —
  the server architecture stays ours.

**VFX and gameplay**

- `Trail3D` (GH-117107): colour, gradient, billboard mode, lifetime/length
  limit — weapon trails, skill beams.
- Decals (GH-118070): ground skill marks, blood, selection rings.
- Particles skip shadow rendering when inactive (GH-118449).

**UI / audio**

- Label / RichTextLabel "resize font to fit" (GH-116791) — chat, damage
  numbers; proportional scroll on resize (GH-121999); **limit the locations
  BBCode may load resources from** (GH-122822) — a chat-security item; theme
  sound items (GH-111455); panner click fix (GH-119704); `SpinBox.format`
  (prefix/suffix deprecated — we have no SpinBox yet).

**Export**

- Debug symbols for Linux/Windows exports (GH-114924); per-instance shader
  parameters in headless export fixed (GH-120794).

---

## 7. Migration 4.7.2 → 4.8 — done 2026-12-19 (DEVLOG-215)

**Done and verified**

1. **Full import on 4.8 in the main tree:** `rm -rf .godot/imported &&
   godot --headless --import --path .` — 62 s, exit 0, **0 script errors,
   0 tracked files changed**; 4.8 wrote its new keys into every stamp. The
   log carries only the pre-existing errors (49× zero-count accessors in the
   legacy `assets/meshes/*.gltf`, 4 missing temple textures).
2. **`config/features` "4.7" → "4.8"** in `project.godot`. The changed 4.8
   defaults apply to new projects only; this project keeps its behaviour.
3. **Breaking and behaviour changes — audited, none hit the project:**
   `GDScriptTextDocument`, `Image.compress` / `compress_from_channels`
   signature, `generate_mipmaps` optional parameters,
   `AnimationNodeBlendSpace2D.triangles`, `Skeleton3D.reset_bone_pose`
   parameter, `ScriptEditor` → `EditorDock`, `self.free()`, bare strings as
   comments, inheriting own inner classes, `Node3D._enter_world/_exit_world`:
   0 references in `scripts/`, `scenes/`, the shaders and `addons/godot_ai`.
   One item to watch: `ClassDB.can_instantiate` no longer resolves global
   class names (GH-123379) — 7 call sites in `addons/godot_ai`
   (`utils/class_introspection.gd`, `handlers/resource_handler.gd`,
   `handlers/visual_shader_handler.gd`). `is_ancestor_of(self)` is now
   `false` (GH-122997) — the 16 call sites pass distinct nodes.
4. **Physics unchanged by the engine:** the two movement harnesses
   (`tmp/trace_198/movement_regression_otm.gd`, 6 cases;
   `tmp/trace_194/road_player_sweep.gd`, 26 lanes) on the unmodified code:
   **32/32 final poses identical** to the 4.7.2 record of 2026-12-11, to the
   last digit.
5. **Picture unchanged on the capture path:** five cameras of
   `Docs/baseline/MANIFEST.md`, `L2_TIME=13`, hidden gamescope, 0 script /
   shader errors, 0 hot-pink. Migrated main tree vs the fresh 4.8 import of
   the probe: 15 / 1 / 7 / 4 / 33 px > 8 (upper street, entrance, descent,
   stairway, spawn). Migrated main tree vs the 4.7.2 captures of the same
   cameras: 1 / 2 / 5 / 31 / 164 px > 8.
6. **D7 done:** `scripts/player.gd` — the step assist and the camera
   collision reuse typed query/result objects (`intersect_ray_into`,
   `intersect_shape_into`); 32/32 movement results identical to the
   Dictionary version, 0 script errors.
7. **The default launch (Forward+/Vulkan) runs on 4.8:** `Using Device #0:
   AMD - AMD Radeon RX 6400 (RADV NAVI24)`, 0 script / shader errors, world
   built in 15.9 s (DEVLOG-186 logged 16.8–17.9 s for this launch on 4.7.2;
   the capture path builds in 11.5 s).
8. **Forward+ pinned (DEVLOG-216):** `renderer/rendering_method="forward_plus"`,
   `config/features=("4.8", "Forward Plus")`; pinning changed no pixel (the
   spawn view: 22 px > 8 against the unpinned default launch).
9. **Contact shadows ON (DEVLOG-216)** — `tools/capture.sh`, 0 errors and 0
   hot-pink on every frame. OFF → ON, px > 8 / px > 30: upper street 3/0,
   entrance road 1/0, descent 0/0, stairway plaza 8/1, spawn plaza 27/6 —
   inside the village the sun is off (DEVLOG-149), so only the noise floor
   remains. **The spawn view: 26604 / 14444**, darker pixels only; 13,496 of
   them in the tree line and its shadows, 312 around the character and its
   feet (the changed pixels: mean luma 95.7 → 34.8). Two points on the road
   east of the village (under the mountain shell): 69 and 31 px.

**Not verified / still open**

- **The `godot_ai` editor plugin on 4.8.** `godot --headless --editor` loads
  the project with 0 script errors, but the plugin disables itself in
  headless mode ("MCP | plugin disabled in headless mode") — its
  `EditorPlugin` code path (main screens became docks, GH-113051;
  `ClassDB.can_instantiate`) is only exercised by opening the editor window.
- **The Forward+ picture vs 4.7.2.** No 4.7.2 Forward+ capture of the current
  source state exists, so the engine's visual delta in the user's launch is
  not measured. The two renderers do differ on 4.8 at the same camera and
  hour (`tmp/trace_215/fp_*` vs `m_*`): spawn view mean luma 111.6 vs 107.8
  and 25.7 % of the pixels differ by > 30; upper street 14.4 vs 12.1 and
  0.4 %.
- **The Forward+ baseline is a regression gate, not an approval.** The
  2026-11-20 PNGs predated the day/night clock; `Docs/baseline` now holds
  the Forward+ frames of six views at `L2_TIME=13.00` with contact shadows
  on (`Docs/baseline/MANIFEST.md`; the PNGs are local, `Docs/**/*.png` is
  git-ignored). The user approved the road look on Compatibility; the
  frame-by-frame approval of the Forward+ pictures — including the darker
  tree line from the contact shadows — is the user's call.

**Notes for the next agent**

- Diagnostics quirk: the `--headless` viewport reports 100×100 on 4.8
  (64×64 on 4.7.2) — `L2_TRACE_*` still needs the hidden gamescope capture;
  pixel→surface mappers keep building rays from the camera basis.
- The stale-cache rule in `AGENTS.md` stays as written (the
  reimport-reload fix was reverted, 2.5).
- The exit-time "Buffer/Texture with GL ID … leaked" errors in the opengl3
  logs are inherited: 15,104 lines on 4.8 against 15,106 on 4.7.2 (same
  camera).

---

## 8. Deliberately not adopted

- Nothing is blocked by the renderer in the default launch. Missing on the
  opengl3 capture path only: texture streaming, contact shadows, multi-bounce
  AO (sections 2.1, 3, 5).
- Jolt physics items (Jolt 5.6.0) — we run GodotPhysics3D.
- ASTC / compression profiles — desktop BC formats are enough for the target.
- C#, .NET 10, XR (50 entries), GDExtension tags/shadowing rules, Android /
  iOS / web export items, 2D and TileMap items, GUI focus-strategy default
  (new projects only), NavigationRegion/Link tick removal (no navigation in
  use).

## 9. Sources

- `Docs/godot-4.8_upd.txt` — the full curated changelog (33 sections).
- Godot 4.8 release notes and *Upgrading from Godot 4.7 to 4.8* (docs.godotengine.org).
- PR descriptions: GH-113429, GH-104289, GH-119161, GH-118070, GH-124620 and
  the others cited inline.
- `4.8-stable` sources: `modules/texture_streaming/`, `scene/resources/streamed_texture.cpp`,
  `drivers/gles3/shaders/scene.glsl`, `drivers/gles3/rasterizer_scene_gles3.cpp`,
  `editor/import/resource_importer_texture.cpp`, `doc/classes/{TextureStreaming,StreamedTexture2D,ResourceImporterStreamedTexture,Trail3D,Image}.xml`.
- Probe artifacts (regenerable): `tmp/godot48/` — `probe.sh`, `import.log`,
  the seven captures with logs, the tree listing and the fetched sources.
- Migration artifacts (regenerable): `tmp/trace_215/` — the 4.8 import log,
  the movement harness logs before/after D7, eight captures with logs
  (five baseline cameras on the capture path, two default-launch Forward+
  views), the editor headless log.
