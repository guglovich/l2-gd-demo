"""End-to-end data stages: stage, extract, and resolve one map."""

from __future__ import annotations

import json
import os
from pathlib import Path

from .errors import StageError
from .extract import extract_map
from .materials import mesh_material_refs, resolve_map_materials
from .package import Package, PackageError, PackageSet
from .stage import Stager
from . import terrain as terrain_mod
from .terrain import build_terrain


def _write_json(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fp:
        json.dump(data, fp, indent=2, ensure_ascii=False)
        fp.write("\n")


def _staged_packages(stager: Stager) -> set[str]:
    return set(stager.entries)


def build_map_data(
    *,
    source_root: str,
    work_dir: str,
    map_name: str,
    neighbors: tuple[str, ...] = (),
    expected_counts: dict[str, int] | None = None,
    skip_bad_actors: bool = False,
) -> dict:
    """Stage a map and write strict ``map.json`` and ``materials.json``.

    The working directory layout is::

        <work_dir>/decrypted/{MAPS,StaticMeshes,Textures}/...
        <work_dir>/manifest.json
        <work_dir>/map.json
        <work_dir>/materials.json
    """
    stager = Stager(source_root, os.path.join(work_dir, "decrypted"))
    map_output = stager.stage(map_name, category="MAPS")
    map_data = extract_map(map_output, expected_counts=expected_counts,
                         skip_bad_actors=skip_bad_actors)
    _write_json(os.path.join(work_dir, "map.json"), map_data)

    stager.stage_many(
        map_data["dependencies"]["meshes"].keys(), category="StaticMeshes"
    )
    stager.stage_many(
        map_data["dependencies"]["textures"].keys(), category="Textures"
    )
    # DEVLOG-222: a neighbour the strict reader cannot open (21_16.unr: an
    # implausible name-table entry) must not fail the tile — its border
    # samples clamp and the seams tool reports them. Recorded, never silent.
    neighbors_ok: list[str] = []
    neighbors_skipped: list[dict] = []
    for neighbor in neighbors:
        try:
            staged_map = stager.stage(neighbor, category="MAPS")
            Package.from_file(staged_map)
            stager.stage(f"t_{neighbor}", category="Textures")
        except (StageError, PackageError, ValueError) as exc:
            neighbors_skipped.append({"neighbor": neighbor, "error": str(exc)})
            # the unreadable file must not stay in the work dir: PackageSet
            # loads every staged MAPS/ file
            for stale in (staged_map, os.path.join(work_dir, "decrypted", "Textures",
                                                   f"t_{neighbor}.utx")):
                if stale and os.path.isfile(stale):
                    os.unlink(stale)
            continue
        neighbors_ok.append(neighbor)
    map_data["neighbors_ok"] = neighbors_ok
    map_data["neighbors_skipped"] = neighbors_skipped
    _write_json(os.path.join(work_dir, "map.json"), map_data)

    decrypted = stager.destination_root
    pool = PackageSet()
    pool.add_directory(decrypted, ("StaticMeshes", "Textures"))

    # Material objects named by mesh surfaces must be staged before shader
    # diffuse references can be resolved.
    material_requests: set[str] = set()
    for package_name, objects in map_data["dependencies"]["meshes"].items():
        package = pool.require(package_name)
        refs = mesh_material_refs(package, objects)
        for surfaces in refs.values():
            for surface in surfaces:
                if surface is not None:
                    material_requests.add(surface["package"])
    stager.stage_many(sorted(material_requests), category="Textures")

    materials = None
    for _ in range(6):
        pool = PackageSet()
        pool.add_directory(decrypted, ("StaticMeshes", "Textures"))
        materials = resolve_map_materials(map_data, pool)
        staged = _staged_packages(stager)
        missing = {
            name
            for name in materials["texture_packages"]
            if Path(name).stem.casefold() not in staged
        }
        if not missing:
            break
        stager.stage_many(sorted(missing), category="Textures")
    else:
        raise StageError("material dependency closure did not converge")

    if materials is None or materials["unresolved"]:
        raise StageError(
            "unresolved mesh materials: "
            + ", ".join((materials or {}).get("unresolved", [])[:20])
        )

    _write_json(os.path.join(work_dir, "materials.json"), materials)
    stager.save_manifest()

    return {
        "map": map_data,
        "materials": materials,
        "manifest": stager.manifest_path,
        "work_dir": os.path.abspath(work_dir),
    }


def build_map(
    *,
    source_root: str,
    work_dir: str,
    map_name: str,
    neighbors: tuple[str, ...] = (),
    expected_counts: dict[str, int] | None = None,
    assets_dir: str | None = None,
    skip_bad_actors: bool = False,
) -> dict:
    """Run data, terrain, and optional asset-export stages for one map."""
    data = build_map_data(
        source_root=source_root,
        work_dir=work_dir,
        map_name=map_name,
        neighbors=neighbors,
        expected_counts=expected_counts,
        skip_bad_actors=skip_bad_actors,
    )
    pool = PackageSet()
    pool.add_directory(
        os.path.join(work_dir, "decrypted"), ("MAPS", "StaticMeshes", "Textures")
    )
    # DEVLOG-222: a neighbour's TerrainMap can live in a package named after
    # another tile (15_21's heightmap is T_15_20.utx) — stage it on a miss.
    stager = Stager(source_root, os.path.join(work_dir, "decrypted"))

    def _stage_on_miss(name: str) -> str | None:
        try:
            return stager.stage(name, category="Textures")
        except StageError:
            return None

    terrain_mod.STAGE_HOOK = _stage_on_miss
    terrain = build_terrain(
        work_dir=work_dir,
        map_data=data["map"],
        pool=pool,
        neighbors=tuple(
            (
                name,
                os.path.join(work_dir, "decrypted", "MAPS", f"{name}.unr"),
            )
            for name in data["map"]["neighbors_ok"]
        ),
    )
    terrain_mod.STAGE_HOOK = None

    result = {
        "map": data["map"],
        "materials": data["materials"],
        "terrain": terrain,
        "work_dir": data["work_dir"],
        "manifest": data["manifest"],
    }
    if assets_dir is not None:
        from .assets import export_assets

        assets = export_assets(
            work_dir=work_dir,
            assets_dir=assets_dir,
            map_data=data["map"],
            materials=data["materials"],
            terrain=terrain,
            pool=pool,
        )
        result["assets"] = assets
    return result
