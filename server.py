import hmac
import io
import json
import os
import re
import zipfile
from email.parser import BytesParser
from email.policy import default as email_policy
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE_DIR = Path(__file__).resolve().parent
PUBLIC_DIR = BASE_DIR / "public"
MODS_DIR = BASE_DIR / "mods"
META_FILE = BASE_DIR / "mods-meta.json"

MODS_DIR.mkdir(exist_ok=True)
ADMIN_PIN = os.environ.get("ADMIN_PIN", "1234")


def load_meta() -> dict:
    if META_FILE.exists():
        try:
            return json.loads(META_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "packName": "Mabar Fabric Pack",
        "mcVersion": "1.21.1",
        "loader": "Fabric",
        "categories": [
            {"id": "core", "name": "Wajib (Core & Library)", "color": "#22c55e"},
            {"id": "performance", "name": "Performa (FPS Boost)", "color": "#38bdf8"},
            {"id": "qol", "name": "Quality of Life (QoL)", "color": "#facc15"},
            {"id": "visual", "name": "Visual & Suasana", "color": "#c084fc"},
            {"id": "gameplay", "name": "Gameplay & Konten", "color": "#f97316"},
        ],
        "mods": {},
    }


def save_meta(meta: dict) -> None:
    META_FILE.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")


def read_fabric_mod_info(jar_path: Path) -> dict:
    """Extract mod metadata from fabric.mod.json inside a .jar file."""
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


def sanitize_version(ver: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9._-]", "", (ver or "").strip())
    return clean or "1.21.11"


def get_available_versions() -> list:
    versions = [
        p.name for p in sorted(MODS_DIR.iterdir(), key=lambda x: x.name, reverse=True)
        if p.is_dir() and not p.name.startswith(".")
    ]
    return versions or ["1.21.11"]


def scan_mods(version: str = "") -> dict:
    meta = load_meta()
    mods_meta = meta.setdefault("mods", {})
    versions = get_available_versions()
    active_version = sanitize_version(version) if version else versions[0]
    if active_version not in versions:
        active_version = versions[0]

    version_dir = MODS_DIR / active_version
    version_dir.mkdir(exist_ok=True)
    mod_list = []

    for jar_path in sorted(version_dir.glob("*.jar"), key=lambda p: p.name.lower()):
        parsed = read_fabric_mod_info(jar_path)
        filename = jar_path.name
        meta_key = f"{active_version}/{filename}"
        override = mods_meta.get(meta_key, mods_meta.get(filename, {}))
        size_kb = round(jar_path.stat().st_size / 1024, 1)

        mod_list.append({
            "filename": filename,
            "id": parsed["id"],
            "name": override.get("name") or parsed["name"],
            "version": parsed["version"],
            "description": override.get("description") or parsed["description"],
            "category": override.get("category") or "qol",
            "required": bool(override.get("required", False)),
            "sizeKB": size_kb,
        })

    return {
        "packName": meta.get("packName", "Mabar Fabric Pack"),
        "mcVersion": active_version,
        "versions": versions,
        "loader": meta.get("loader", "Fabric"),
        "categories": meta.get("categories", []),
        "mods": mod_list,
    }


def sanitize_filename(name: str) -> str:
    base = Path(name).name
    base = re.sub(r"[^a-zA-Z0-9._-]", "_", base)
    if not base.lower().endswith(".jar"):
        base += ".jar"
    return base


class ModpackHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PUBLIC_DIR), **kwargs)

    def send_json(self, payload: dict, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path == "/api/mods":
            qs = parse_qs(parsed.query)
            ver = qs.get("version", [""])[0]
            self.send_json(scan_mods(ver))
            return

        if parsed.path == "/api/download":
            qs = parse_qs(parsed.query)
            ver = qs.get("version", [""])[0]
            requested = qs.get("files", [""])[0]
            selected_files = [f.strip() for f in requested.split(",") if f.strip()]

            catalog = scan_mods(ver)
            active_ver = catalog["mcVersion"]
            valid_map = {m["filename"]: m for m in catalog["mods"]}

            # Always include required mods + requested valid mods
            to_pack = []
            seen = set()
            for m in catalog["mods"]:
                if m["required"] and m["filename"] not in seen:
                    to_pack.append(m)
                    seen.add(m["filename"])
            for fname in selected_files:
                if fname in valid_map and fname not in seen:
                    to_pack.append(valid_map[fname])
                    seen.add(fname)

            if not to_pack:
                self.send_json({"error": "Tidak ada mod yang dipilih."}, HTTPStatus.BAD_REQUEST)
                return

            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
                for m in to_pack:
                    jar_file = MODS_DIR / active_ver / m["filename"]
                    if jar_file.exists():
                        zf.write(jar_file, arcname=f"mods/{m['filename']}")

                readme = (
                    f"{catalog['packName']} ({catalog['loader']} {catalog['mcVersion']})\n"
                    f"========================================\n"
                    f"Cara Pasang:\n"
                    f"1. Pastikan sudah install Fabric Loader {catalog['mcVersion']}.\n"
                    f"2. Ekstrak folder 'mods' dari ZIP ini ke dalam folder '.minecraft' kamu.\n"
                    f"3. Jalankan Minecraft menggunakan profil Fabric!\n\n"
                    f"Daftar Mod ({len(to_pack)}):\n"
                    + "\n".join(f"- {m['name']} ({m['version']}) [{m['filename']}]" for m in to_pack)
                )
                zf.writestr("README.txt", readme)

            zip_bytes = zip_buffer.getvalue()
            pack_slug = re.sub(r"[^a-zA-Z0-9_-]", "-", catalog["packName"].lower()).strip("-") or "modpack"
            out_name = f"{pack_slug}-{catalog['mcVersion']}.zip"

            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", f'attachment; filename="{out_name}"')
            self.send_header("Content-Length", str(len(zip_bytes)))
            self.end_headers()
            self.wfile.write(zip_bytes)
            return

        if parsed.path == "/":
            self.path = "/index.html"
        super().do_GET()

    def check_admin_pin(self) -> bool:
        pin = self.headers.get("X-Admin-Pin", "")
        if not hmac.compare_digest(pin, ADMIN_PIN):
            self.send_json({"error": "PIN Admin salah atau belum diisi."}, HTTPStatus.UNAUTHORIZED)
            return False
        return True

    def do_POST(self):
        parsed = urlparse(self.path)

        if parsed.path == "/api/admin/verify":
            content_len = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(content_len).decode("utf-8") or "{}")
            pin = str(body.get("pin", ""))
            if hmac.compare_digest(pin, ADMIN_PIN):
                self.send_json({"ok": True})
            else:
                self.send_json({"error": "PIN Admin salah."}, HTTPStatus.UNAUTHORIZED)
            return

        if parsed.path == "/api/mods/upload":
            if not self.check_admin_pin():
                return
            content_type = self.headers.get("Content-Type", "")
            content_len = int(self.headers.get("Content-Length", "0"))
            if content_len <= 0 or content_len > 100 * 1024 * 1024:
                self.send_json({"error": "Ukuran file tidak valid (maks 100MB)."}, HTTPStatus.BAD_REQUEST)
                return

            raw_body = self.rfile.read(content_len)
            header_bytes = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8")
            msg = BytesParser(policy=email_policy).parsebytes(header_bytes + raw_body)

            if not msg.is_multipart():
                self.send_json({"error": "Format request harus multipart/form-data."}, HTTPStatus.BAD_REQUEST)
                return

            fields = {}
            uploaded_file = None
            uploaded_name = None

            for part in msg.iter_parts():
                name = part.get_param("name", header="content-disposition")
                filename = part.get_filename()
                if filename:
                    uploaded_name = sanitize_filename(filename)
                    uploaded_file = part.get_payload(decode=True)
                elif name:
                    fields[name] = part.get_content().strip()

            if not uploaded_file or not uploaded_name:
                self.send_json({"error": "File .jar wajib diunggah."}, HTTPStatus.BAD_REQUEST)
                return

            target_ver = sanitize_version(fields.get("version", ""))
            version_dir = MODS_DIR / target_ver
            version_dir.mkdir(exist_ok=True)
            dest_path = version_dir / uploaded_name
            dest_path.write_bytes(uploaded_file)

            meta = load_meta()
            mods_meta = meta.setdefault("mods", {})
            meta_key = f"{target_ver}/{uploaded_name}"
            entry = mods_meta.get(meta_key, {})
            if fields.get("category"):
                entry["category"] = fields["category"]
            if fields.get("description"):
                entry["description"] = fields["description"]
            if fields.get("name"):
                entry["name"] = fields["name"]
            entry["required"] = fields.get("required") == "true"
            mods_meta[meta_key] = entry
            save_meta(meta)

            self.send_json({"ok": True, "filename": uploaded_name, "version": target_ver, "catalog": scan_mods(target_ver)})
            return

        if parsed.path == "/api/mods/delete":
            if not self.check_admin_pin():
                return
            content_len = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(content_len).decode("utf-8"))
            target_ver = sanitize_version(body.get("version", ""))
            filename = Path(body.get("filename", "")).name
            target = MODS_DIR / target_ver / filename
            if target.exists() and target.suffix.lower() == ".jar":
                target.unlink()
                meta = load_meta()
                meta.get("mods", {}).pop(f"{target_ver}/{filename}", None)
                save_meta(meta)
                self.send_json({"ok": True, "catalog": scan_mods(target_ver)})
            else:
                self.send_json({"error": "File tidak ditemukan."}, HTTPStatus.NOT_FOUND)
            return

        self.send_json({"error": "Endpoint tidak ditemukan."}, HTTPStatus.NOT_FOUND)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8124"))
    server = ThreadingHTTPServer(("0.0.0.0", port), ModpackHandler)
    print(f"Fabric Modpack Hub running at http://localhost:{port}")
    server.serve_forever()
