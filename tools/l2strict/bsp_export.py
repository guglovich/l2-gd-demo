"""Export the level BSP (the engine's CSG geometry) of a built tile.

DEVLOG-222: only 20_18 carried BSP geometry (levelbsp.py / bsp2.py were run
by hand for it); every other tile logged "levelbsp: missing, falling back
to brushes" and rendered NO brush geometry — Gludio's floors, walls and
roads are brush geometry ("there is no ground in Gludio").

    python3 -m tools.l2strict bsp --source-root /Games/ElmoreX3 \
        --work-dir tmp/l2/<map> --map <map> --assets-dir assets/maps/<map>

The work dir must already hold the decrypted map (a finished ``build``).
Writes into ASSETS_DIR:

* ``shader_diffuse.json`` — the "<material package>::<material>" ->
  "<texture package>::<texture>" map both legacy tools read (the diffuse of
  every Shader / ColorModifier / ... material the level surfs name);
* ``levelbsp.json`` + ``meshes_bsp/LevelBSP.gltf/.bin`` (levelbsp.py);
* ``bsp.json`` + ``meshes_bsp/BSP_<Polys>.gltf/.bin`` (bsp2.py);
* the PNG of every texture the BSP faces use (staged and UModel-exported
  on demand; the ones the map's static meshes already staged are reused).
"""

from __future__ import annotations

import json
import os
import shutil
import struct
import subprocess
import sys
from collections import Counter

from .errors import AssetError
from .materials import MATERIAL_CLASSES, resolve_material_texture
from .package import PackageSet, ResolvedRef
from .stage import StageError, Stager

HIDDEN_FLAGS = 0x1 | 0x80 | 0x4000000  # levelbsp.py's renderability filter


def _legacy():
    """levelbsp.py walks the level Model with tools/l2_probe's reader."""
    tools = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for path in (tools, os.path.join(tools, "l2strict")):
        if path not in sys.path:
            sys.path.insert(0, path)
    import levelbsp  # noqa: PLC0415

    return levelbsp


def _png_path(assets_dir: str, package_name: str, obj: str) -> str:
    return os.path.join(assets_dir, "textures", package_name, "Texture", f"{obj}.png")


def export_bsp(*, source_root: str, work_dir: str, map_name: str, assets_dir: str) -> dict:
    decrypted = os.path.join(work_dir, "decrypted")
    staged_root = os.path.abspath(decrypted)
    map_path = os.path.join(decrypted, "MAPS", f"{map_name}.unr")
    if not os.path.isfile(map_path):
        raise AssetError(f"decrypted map not found: {map_path}")
    os.makedirs(assets_dir, exist_ok=True)
    meshes_dir = os.path.join(assets_dir, "meshes_bsp")
    os.makedirs(meshes_dir, exist_ok=True)

    legacy = _legacy()
    from l2_probe import Package as ProbePackage  # noqa: PLC0415

    probe = ProbePackage(map_path)
    model_index = legacy.find_level_model(probe)
    if model_index is None:
        raise AssetError(f"{map_name}: the map has no level Model (nothing to export)")
    try:
        model = legacy.parse_level_model(probe, model_index)
    except (ValueError, IndexError, struct.error) as exc:
        # the empty sea tiles (17_18/18_18/17_19) carry a level Model the
        # legacy reader cannot walk ("bad NumZones") — nothing to export
        summary = {"map": map_name, "level_model_export": model_index,
                   "level_model_error": f"{type(exc).__name__}: {exc}",
                   "renderable_surfs": 0, "levelbsp_surfaces": 0,
                   "brush_textured_faces": 0, "bound_tex_refs": 0, "unbound_tex_refs": 0}
        with open(os.path.join(assets_dir, "bsp_summary.json"), "w", encoding="utf-8") as fp:
            json.dump(summary, fp, indent=1)
        return summary
    renderable = [s for s in model["surfs"] if not (s["flags"] & HIDDEN_FLAGS)]
    raw_refs = sorted({int(s["mat"]) for s in renderable if int(s["mat"]) != 0})

    stager = Stager(source_root, decrypted)
    staged_now: set[str] = set()

    def stage(name: str) -> str | None:
        """Decrypt a package once per run (the Stager re-decrypts on every call)."""
        key = name.strip().casefold()
        if key in staged_now or key in stager.entries:
            return "staged"
        try:
            stager.stage(name, category="Textures")
        except StageError:
            return None
        staged_now.add(key)
        return "staged"

    def pool() -> PackageSet:
        ps = PackageSet()
        ps.add_directory(staged_root, ("MAPS", "StaticMeshes", "Textures"))
        return ps

    # pass 1: which packages do the materials live in
    ps = pool()
    map_pkg = ps.require(map_name)
    identities: dict[int, ResolvedRef] = {}
    for raw in raw_refs:
        resolved = map_pkg.resolve_ref(raw)
        if resolved is None:
            continue
        identities[raw] = resolved
    missing_stage: set[str] = set()
    for resolved in identities.values():
        if resolved.kind != "export" and resolved.package and stage(resolved.package) is None:
            missing_stage.add(resolved.package)
    if missing_stage:
        ps = pool()
        map_pkg = ps.require(map_name)

    # pass 2: the diffuse texture of every non-Texture material
    ps = pool()
    map_pkg = ps.require(map_name)
    shader_diffuse: dict[str, str] = {}
    textures: dict[tuple[str, str], str] = {}  # (package, object) -> where used
    unresolved: list[str] = []
    for raw, resolved in sorted(identities.items()):
        if resolved.class_name == "Texture":
            textures[(resolved.package or "", resolved.object)] = "surf"
            continue
        if resolved.class_name not in MATERIAL_CLASSES:
            unresolved.append(f"{resolved.class_name} {resolved.package}::{resolved.object}")
            continue
        try:
            texture, _chain = resolve_material_texture(ps, map_pkg, {"raw": raw})
        except Exception as exc:  # noqa: BLE001 — a broken material must not stop the tile
            unresolved.append(f"{resolved.package}::{resolved.object}: {exc}")
            continue
        if texture is None:
            unresolved.append(f"{resolved.package}::{resolved.object}: no diffuse texture")
            continue
        value = f"{texture['package']}::{texture['object']}"
        if resolved.package:
            shader_diffuse[f"{resolved.package}::{resolved.object}"] = value
        shader_diffuse[f"::{resolved.object}"] = value
        textures[(texture["package"], texture["object"])] = (
            f"material {resolved.package}::{resolved.object}")

    # pass 3: stage + export every texture the BSP uses
    from .assets import _umodel  # noqa: PLC0415

    ps = pool()
    exported = 0
    reused = 0
    no_png: list[str] = []
    package_of_object: dict[str, str] = {}  # object -> the staged package dir
    umodel_root = os.path.abspath(os.path.join(work_dir, "umodel"))
    log_path = os.path.abspath(os.path.join(work_dir, "umodel.log"))
    for (package, obj) in sorted(textures):
        if ps.get(package) is None and stage(package) is None:
            no_png.append(f"{package}:{obj} (package not found)")
            continue
        if ps.get(package) is None:
            ps = pool()
        pk = ps.get(package)
        if pk is None or pk.path is None:
            no_png.append(f"{package}:{obj} (package not staged)")
            continue
        destination = _png_path(assets_dir, pk.package_name, obj)
        package_of_object[obj] = pk.package_name
        if package and package.casefold() != pk.package_name.casefold():
            # the import names an alias package ("Texture", "Height"):
            # tell the legacy tools which staged package holds the PNG
            shader_diffuse[f"@pkg::{package.lower()}"] = pk.package_name
        if os.path.isfile(destination):
            reused += 1
            continue
        relative = os.path.relpath(pk.path, staged_root)
        try:
            _umodel(staged_root, umodel_root, log_path, relative, obj, "Texture", mesh=False)
        except AssetError as exc:
            no_png.append(f"{package}:{obj} ({exc})")
            continue
        source = os.path.join(umodel_root, pk.package_name, "Texture", f"{obj}.png")
        if not os.path.isfile(source):
            no_png.append(f"{package}:{obj} (umodel wrote no PNG)")
            continue
        os.makedirs(os.path.dirname(destination), exist_ok=True)
        shutil.copyfile(source, destination)
        exported += 1


    # pass 4: the two legacy exporters
    with open(os.path.join(assets_dir, "shader_diffuse.json"), "w", encoding="utf-8") as fp:
        json.dump(shader_diffuse, fp, indent=1)
    stager.save_manifest()

    logs: dict[str, str] = {}
    for tool in ("levelbsp.py", "bsp2.py"):
        command = [sys.executable, os.path.join(os.path.dirname(__file__), tool),
                   map_path, assets_dir, meshes_dir]
        done = subprocess.run(command, capture_output=True, text=True, check=False)
        logs[tool] = (done.stdout or "") + (done.stderr or "")
        if done.returncode != 0:
            logs[tool] += f"\nEXIT {done.returncode}\n"

    # An EMPTY LevelBSP (19_22: no renderable face) is an unimportable glTF
    # ("Couldn't load binary file") — keep only the empty descriptor; the
    # world prints "levelbsp: missing, falling back to brushes" for it.
    level_gltf = os.path.join(meshes_dir, "LevelBSP.gltf")
    if os.path.isfile(level_gltf):
        with open(level_gltf, encoding="utf-8") as fp:
            level_doc = json.load(fp)
        if not level_doc.get("meshes") or not level_doc["meshes"][0].get("primitives"):
            for stale in (level_gltf, level_gltf + ".import",
                          os.path.join(meshes_dir, "LevelBSP.bin")):
                if os.path.isfile(stale):
                    os.unlink(stale)
            with open(os.path.join(assets_dir, "levelbsp.json"), "w", encoding="utf-8") as fp:
                json.dump({"schema": 1, "surfaces": []}, fp)

    # pass 5: the alias fix-up. The legacy tools derive the package from the
    # map's import table, where an outer GROUP name can stand for the file
    # package ("Height.19_21_S1_C" lives in T_19_21.utx, "Texture.g_01" in
    # T_texture.utx). world.gd resolves <assets>/textures/<pkg>/Texture/<obj>.png,
    # so a tex whose package has no such dir is rewritten to the staged
    # package the PNG was exported to. Returns the list of every tex.
    def _has_png(pkg: str, obj: str) -> bool:
        return os.path.isfile(_png_path(assets_dir, pkg, obj)) \
            or os.path.isfile(_png_path(assets_dir, pkg.lower(), obj))

    def _fix(tex):
        if not tex or tex[0] is None:
            return tex
        if not _tex_has_png(tex):
            real = package_of_object.get(str(tex[1]))
            if real and _has_png(real, str(tex[1])):
                tex[0] = real
        return tex

    def _tex_has_png(tex) -> bool:
        return _has_png(str(tex[0]), str(tex[1]))

    level_json = os.path.join(assets_dir, "levelbsp.json")
    surfaces = []
    if os.path.isfile(level_json):
        with open(level_json, encoding="utf-8") as fp:
            level = json.load(fp)
        for entry in level.get("surfaces", []):
            entry["tex"] = _fix(entry.get("tex"))
        with open(level_json, "w", encoding="utf-8") as fp:
            json.dump(level, fp, indent=1)
        surfaces = [s.get("tex") for s in level.get("surfaces", [])]
    bsp_json = os.path.join(assets_dir, "bsp.json")
    brush_faces = []
    if os.path.isfile(bsp_json):
        with open(bsp_json, encoding="utf-8") as fp:
            bsp = json.load(fp)
        for b in bsp.get("brushes", []):
            for f in b.get("faces", []):
                if f.get("tex"):
                    f["tex"] = _fix(f["tex"])
        with open(bsp_json, "w", encoding="utf-8") as fp:
            json.dump(bsp, fp, indent=1)
        brush_faces = [f.get("tex") for b in bsp.get("brushes", []) for f in b.get("faces", [])
                       if f.get("tex") and f.get("prim") is not None]
    bound: Counter = Counter()
    unbound_tex: list[str] = []
    for tex in surfaces + brush_faces:
        if not tex or tex[0] is None:
            unbound_tex.append(str(tex))
            continue
        if _tex_has_png(tex):
            bound[f"{tex[0]}:{tex[1]}"] += 1
        else:
            unbound_tex.append(f"{tex[0]}:{tex[1]}")
    summary = {
        "map": map_name,
        "level_model_export": model_index,
        "surfs": len(model["surfs"]),
        "renderable_surfs": len(renderable),
        "material_classes": dict(Counter(r.class_name for r in identities.values())),
        "shader_diffuse_entries": len(shader_diffuse),
        "textures_used": len(textures),
        "textures_exported": exported,
        "textures_reused": reused,
        "levelbsp_surfaces": len(surfaces),
        "brush_textured_faces": len(brush_faces),
        "bound_tex_refs": sum(bound.values()),
        "unbound_tex_refs": len(unbound_tex),
        "unresolved_materials": unresolved,
        "textures_without_png": no_png,
        "unbound_tex": sorted(set(unbound_tex)),
        "packages_not_staged": sorted(missing_stage),
    }
    with open(os.path.join(assets_dir, "bsp_summary.json"), "w", encoding="utf-8") as fp:
        json.dump(summary, fp, indent=1)
    with open(os.path.join(work_dir, "bsp_tools.log"), "w", encoding="utf-8") as fp:
        for tool, text in logs.items():
            fp.write(f"### {tool}\n{text}\n")
    return summary
