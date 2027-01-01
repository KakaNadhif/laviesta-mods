import json
import re
import zipfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MODS_DIR = BASE_DIR / "mods"
META_FILE = BASE_DIR / "mods-meta.json"
CATALOG_FILE = BASE_DIR / "catalog.json"

DEFAULT_CATEGORIES = [
    {"id": "core", "name": "Wajib (Core & Library)", "color": "#22c55e"},
    {"id": "performance", "name": "Performa (FPS Boost)", "color": "#38bdf8"},
    {"id": "qol", "name": "Quality of Life (QoL)", "color": "#facc15"},
    {"id": "visual", "name": "Visual & Suasana", "color": "#c084fc"},
    {"id": "gameplay", "name": "Gameplay & Konten", "color": "#f97316"},
]


def load_meta() -> dict:
    if META_FILE.exists():
        try:
            return json.loads(META_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "packName": "La Viesta Modpack",
        "serverIp": "play.laviesta.my.id",
        "loader": "Fabric",
        "categories": DEFAULT_CATEGORIES,
        "mods": {},
    }


def read_fabric_mod_info(jar_path: Path) -> dict:
    info = {
        "id": jar_path.stem.lower(),
        "name": jar_path.stem,
        "version": "unknown",
        "description": "Mod Fabric (.jar)",
    }
    try:
        with zipfile.ZipFile(jar_path, "r") as zf:
            if "fabric.mod.json" in zf.namelist():
                raw = zf.read("fabric.mod.json").decode("utf-8", errors="replace")
                data = json.loads(raw)
                info["id"] = str(data.get("id") or info["id"])
                info["name"] = str(data.get("name") or info["name"])
                info["version"] = str(data.get("version") or info["version"])
                info["description"] = str(data.get("description") or info["description"])
    except Exception:
        pass
    return info


def build_catalog() -> dict:
    meta = load_meta()
    mods_meta = meta.get("mods", {})
    MODS_DIR.mkdir(exist_ok=True)

    versions = [
        p.name
        for p in sorted(MODS_DIR.iterdir(), key=lambda x: x.name, reverse=True)
        if p.is_dir() and not p.name.startswith(".")
    ]

    mods_by_version = {}
    for ver in versions:
        ver_dir = MODS_DIR / ver
        items = []
        for jar_path in sorted(ver_dir.glob("*.jar"), key=lambda p: p.name.lower()):
            parsed = read_fabric_mod_info(jar_path)
            filename = jar_path.name
            meta_key = f"{ver}/{filename}"
            override = mods_meta.get(meta_key, mods_meta.get(filename, {}))
            size_kb = round(jar_path.stat().st_size / 1024, 1)

            items.append({
                "filename": filename,
                "path": f"mods/{ver}/{filename}",
                "id": parsed["id"],
                "name": override.get("name") or parsed["name"],
                "version": parsed["version"],
                "description": override.get("description") or parsed["description"],
                "category": override.get("category") or "qol",
                "required": bool(override.get("required", False)),
                "sizeKB": size_kb,
            })
        mods_by_version[ver] = items

    catalog = {
        "packName": meta.get("packName") or "La Viesta Modpack",
        "serverIp": meta.get("serverIp") or "play.laviesta.my.id",
        "loader": meta.get("loader") or "Fabric",
        "categories": meta.get("categories") or DEFAULT_CATEGORIES,
        "versions": versions,
        "modsByVersion": mods_by_version,
    }

    CATALOG_FILE.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")
    total = sum(len(v) for v in mods_by_version.values())
    print(f"Generated catalog.json: {len(versions)} version(s), {total} mod(s)")
    return catalog


if __name__ == "__main__":
    build_catalog()
