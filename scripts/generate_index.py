#!/usr/bin/env python3
"""Regenerate data/index.json from mod zip files in the repo root."""

from __future__ import annotations

import argparse
import json
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path

AUTHOR = "FAFF0x"
GITHUB = "FAFF0x/gen1recomp"
REPO_URL = f"https://github.com/{GITHUB}"
RAW_BASE = f"https://raw.githubusercontent.com/{GITHUB}/main"

CATEGORIES = [
    "GAMEPLAY",
    "CONTENT",
    "BALANCE",
    "ART",
    "AUDIO",
    "UI",
    "QOL",
    "TRANSLATION",
    "TOTAL_CONVERSION",
    "LIBRARY",
    "TOOL",
    "OTHER",
]

CATEGORY_MAP = {
    "UI": ["UI", "QOL"],
    "QOL": ["QOL"],
    "ART": ["ART"],
    "GRAPHICS": ["ART"],
    "GAMEPLAY": ["GAMEPLAY"],
    "CONTENT": ["CONTENT"],
    "QUEST": ["CONTENT", "GAMEPLAY"],
    "BALANCE": ["BALANCE"],
    "AUDIO": ["AUDIO"],
    "TOOLS": ["TOOL"],
    "TOOL": ["TOOL"],
    "LIBRARY": ["LIBRARY"],
    "OTHER": ["OTHER"],
}


def version_key(version: str) -> tuple[int, ...]:
    parts = [int(part) for part in re.split(r"[^0-9]+", str(version).lstrip("v")) if part.isdigit()]
    return tuple(parts or [0])


def map_categories(category: str | None) -> list[str]:
    if not category:
        return ["OTHER"]
    return CATEGORY_MAP.get(category.upper(), ["OTHER"])


def read_manifest(zip_path: Path) -> dict | None:
    with zipfile.ZipFile(zip_path) as archive:
        manifest_name = next(
            (name for name in archive.namelist() if name.endswith("manifest.json")),
            None,
        )
        if not manifest_name:
            print(f"warning: no manifest.json in {zip_path.name}")
            return None
        return json.loads(archive.read(manifest_name).decode("utf-8"))


def collect_mods(zip_dir: Path) -> list[tuple[Path, dict]]:
    latest_by_id: dict[str, tuple[Path, dict]] = {}

    for zip_path in sorted(zip_dir.glob("*.zip")):
        manifest = read_manifest(zip_path)
        if not manifest:
            continue

        mod_id = manifest.get("id") or zip_path.stem
        version = manifest.get("version", "0.0.0")
        previous = latest_by_id.get(mod_id)
        if not previous or version_key(version) > version_key(previous[1].get("version", "0.0.0")):
            latest_by_id[mod_id] = (zip_path, manifest)

    return sorted(latest_by_id.values(), key=lambda item: item[1].get("id", item[0].stem).lower())


def build_mod_entry(zip_path: Path, manifest: dict) -> dict:
    mod_id = manifest.get("id") or zip_path.stem
    version = manifest.get("version", "0.0.0")
    folder = f"{AUTHOR}@{mod_id}"
    github = manifest.get("github", GITHUB)
    repo = REPO_URL if github == GITHUB else f"https://github.com/{github}"

    entry = {
        "folder": folder,
        "id": mod_id,
        "title": manifest.get("name", mod_id),
        "author": AUTHOR,
        "version": version,
        "categories": map_categories(manifest.get("category")),
        "repo": repo,
        "summary": manifest.get("description", ""),
        "github": github,
        "api": manifest.get("api", 2),
        "profile": manifest.get("profile", "content"),
        "thumbnail": None,
        "description_url": f"data/mods/{folder}/description.md",
        "latest": {
            "version": version,
            "tag": version if str(version).startswith("v") else f"v{version}",
            "name": version,
            "prerelease": False,
            "published_at": datetime.fromtimestamp(
                zip_path.stat().st_mtime,
                tz=timezone.utc,
            ).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "zip": {
                "name": zip_path.name,
                "url": f"{RAW_BASE}/{zip_path.name}",
                "size": zip_path.stat().st_size,
            },
        },
        "update_check": "ok",
    }

    if manifest.get("game_version"):
        entry["game_version"] = manifest["game_version"]

    permissions = manifest.get("permissions") or []
    if permissions:
        entry["permissions"] = permissions

    if manifest.get("affects_link") is False:
        entry["affects_link"] = False

    dependencies = manifest.get("dependencies") or []
    if dependencies:
        entry["dependencies"] = dependencies

    conflicts = manifest.get("conflicts") or []
    if conflicts:
        entry["conflicts"] = conflicts

    if manifest.get("experimental"):
        entry["experimental"] = manifest["experimental"]

    return entry


def generate_index(zip_dir: Path, output_path: Path) -> dict:
    mods = [build_mod_entry(zip_path, manifest) for zip_path, manifest in collect_mods(zip_dir)]
    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
        "count": len(mods),
        "categories": CATEGORIES,
        "mods": mods,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate data/index.json from mod zip files.")
    parser.add_argument(
        "--zip-dir",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Directory containing mod zip files (default: repo root)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "data" / "index.json",
        help="Output path for index.json (default: data/index.json)",
    )
    args = parser.parse_args()

    index = generate_index(args.zip_dir.resolve(), args.output.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {args.output} with {index['count']} mods")


if __name__ == "__main__":
    main()
