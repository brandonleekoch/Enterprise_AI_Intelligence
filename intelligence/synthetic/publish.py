"""Trusted offline publisher. Only development inputs leave this process."""

import argparse
import json
from pathlib import Path

from intelligence.tools.host import FILES, Scope

from .storage import VERSION, digest, export, operational, partition


def publish(root: Path, folder: Path) -> None:
    manifest = root / "manifest.json"
    info = json.loads(manifest.read_text())
    if info["version"] != VERSION or folder.resolve().is_relative_to(root.resolve()):
        raise ValueError("use syn-1 and a separate new output")
    for name in FILES:
        key = f"operational/{name}.parquet"
        if digest(root / key) != info["files"][key]["sha256"]:
            raise ValueError("input checksum")
    folder.mkdir(parents=True, mode=0o700)
    files = {}
    with operational(root / "operational") as db:
        partition(db)
        for name in sorted(FILES):
            clause = (
                "where f in (select f from splits where partition_name='development')"
            )
            if name == "policies":
                clause = ""
            elif name in ("customers", "vendors"):
                clause = "where cohort=0"
            db.execute(
                f"create or replace temp view permitted as select * from {name} {clause}"
            )
            files[name] = export(db, "permitted", folder / (name + ".parquet"))[
                "sha256"
            ]
    scope = Scope(
        dataset=VERSION,
        partition="development",
        manifest_sha256=digest(manifest),
        files=files,
    )
    (folder / "scope.json").write_text(scope.model_dump_json())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    publish(args.root, args.folder)
