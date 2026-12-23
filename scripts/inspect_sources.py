"""Lightweight Phase 0 source verification script for data/raw/."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

RAW_DIR = Path("data/raw")
CHUNK_SIZE = 1024 * 1024


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def count_csv_data_rows(path: Path) -> tuple[list[str], int, list[str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        try:
            header = next(reader)
        except StopIteration:
            return [], 0, []
        sample_rows: list[str] = []
        count = 0
        for row in reader:
            count += 1
            if len(sample_rows) < 2:
                sample_rows.append(str(row))
    return header, count, sample_rows


def main() -> int:
    if not RAW_DIR.exists():
        print("data/raw/ does not exist.")
        return 1

    files = sorted(
        p for p in RAW_DIR.rglob("*") if p.is_file() and p.name not in {".gitkeep", "download_manifest.json"}
    )
    print(f"Found {len(files)} files in {RAW_DIR}:")
    summary = []
    for p in files:
        rel = p.relative_to(RAW_DIR).as_posix()
        size = p.stat().st_size
        digest = sha256_file(p)
        ext = p.suffix.lower()
        info: dict = {
            "file": rel,
            "size_bytes": size,
            "sha256": digest,
            "type": ext or "unknown",
        }
        if ext == ".csv":
            header, row_count, sample = count_csv_data_rows(p)
            info["columns"] = header
            info["column_count"] = len(header)
            info["data_rows"] = row_count
            info["sample_rows"] = sample
            print(f"\n[CSV] {rel} | {size:,} bytes | {row_count:,} data rows | {len(header)} cols")
            print(f"  SHA-256: {digest}")
            print(f"  Columns: {header}")
            for i, s in enumerate(sample, 1):
                print(f"  Sample {i}: {s}")
        elif ext == ".json":
            raw_text = p.read_text(encoding="utf-8")
            parsed = json.loads(raw_text)
            info["json_keys"] = list(parsed.keys()) if isinstance(parsed, dict) else f"list[{len(parsed)}]"
            print(f"\n[JSON] {rel} | {size:,} bytes")
            print(f"  SHA-256: {digest}")
            print(f"  Content:\n{json.dumps(parsed, indent=2)}")
        elif ext in {".md", ".txt"}:
            text = p.read_text(encoding="utf-8", errors="replace")
            info["line_count"] = len(text.splitlines())
            print(f"\n[TEXT] {rel} | {size:,} bytes | {len(text.splitlines())} lines")
            print(f"  SHA-256: {digest}")
        else:
            print(f"\n[OTHER] {rel} | {size:,} bytes | SHA-256: {digest}")
        summary.append(info)

    out_path = RAW_DIR / "source_inventory.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nSaved lightweight inventory to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
