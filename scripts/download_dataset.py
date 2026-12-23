"""Reproducible downloader and safe extractor for the official Zippto Night Owl dataset."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

DEFAULT_URL = (
    "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"
)
DEFAULT_ARCHIVE_NAME = "zippto_night_owl_v1.1.zip"
RAW_DIR = Path("data/raw")
MANIFEST_PATH = RAW_DIR / "download_manifest.json"
CHUNK_SIZE = 1024 * 1024  # 1 MiB


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file in streaming chunks."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def is_safe_zip_member(member_name: str, target_dir: Path) -> Path:
    """Validate ZIP member path to prevent directory traversal (Zip Slip)."""
    posix_path = PurePosixPath(member_name.replace("\\", "/"))
    if posix_path.is_absolute() or ".." in posix_path.parts:
        raise ValueError(f"Unsafe ZIP member path detected: {member_name!r}")
    if len(posix_path.parts) > 0 and ":" in posix_path.parts[0]:
        raise ValueError(f"Drive-prefixed ZIP member path detected: {member_name!r}")
    resolved_target = target_dir.resolve()
    destination = (resolved_target / Path(*posix_path.parts)).resolve()
    if destination != resolved_target and resolved_target not in destination.parents:
        raise ValueError(f"ZIP member escapes target directory: {member_name!r}")
    return destination


def download_archive(url: str, dest: Path, force: bool = False) -> bool:
    """Download archive if missing or force=True. Returns True if downloaded."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0 and not force:
        print(f"Archive already exists at {dest} ({dest.stat().st_size:,} bytes). Skipping download.")
        return False

    print(f"Downloading official dataset from:\n  {url}")
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "NightOwl-Intelligence/7.0 (data-downloader)"},
    )
    tmp_path = dest.with_suffix(dest.suffix + ".part")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            status = getattr(resp, "status", 200)
            if status != 200:
                raise RuntimeError(f"Unexpected HTTP status {status} from {url}")
            total_written = 0
            with tmp_path.open("wb") as out:
                while True:
                    chunk = resp.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    out.write(chunk)
                    total_written += len(chunk)
        if total_written == 0:
            raise RuntimeError("Downloaded archive is empty (0 bytes).")
        tmp_path.replace(dest)
        print(f"Downloaded {total_written:,} bytes to {dest}")
        return True
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise RuntimeError(f"Failed to download dataset from {url}: {exc}") from exc


def inspect_and_extract(archive_path: Path, target_dir: Path) -> list[dict]:
    """Validate ZIP contents safely and extract files without modifying them."""
    if not zipfile.is_zipfile(archive_path):
        raise RuntimeError(f"File is not a valid ZIP archive: {archive_path}")

    extracted_files: list[dict] = []
    with zipfile.ZipFile(archive_path, "r") as zf:
        bad_file = zf.testzip()
        if bad_file is not None:
            raise RuntimeError(f"ZIP CRC integrity check failed on member: {bad_file}")

        infos = zf.infolist()
        print(f"Archive contains {len(infos)} entries:")
        for info in infos:
            print(f"  - {info.filename} (uncompressed: {info.file_size:,} bytes, compressed: {info.compress_size:,} bytes)")
            is_safe_zip_member(info.filename, target_dir)

        for info in infos:
            if info.is_dir():
                dir_path = is_safe_zip_member(info.filename, target_dir)
                dir_path.mkdir(parents=True, exist_ok=True)
                continue
            dest_path = is_safe_zip_member(info.filename, target_dir)
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            if not dest_path.exists():
                with zf.open(info, "r") as src, dest_path.open("wb") as dst:
                    while True:
                        chunk = src.read(CHUNK_SIZE)
                        if not chunk:
                            break
                        dst.write(chunk)
            else:
                print(f"  Keeping existing file (not overwriting): {dest_path.relative_to(target_dir.resolve())}")

            rel_path = dest_path.relative_to(target_dir.resolve()).as_posix()
            extracted_files.append(
                {
                    "path": rel_path,
                    "size_bytes": dest_path.stat().st_size,
                    "sha256": sha256_file(dest_path),
                }
            )
    return extracted_files


def main() -> int:
    parser = argparse.ArgumentParser(description="Download and safely extract the official Zippto dataset.")
    parser.add_argument("--url", default=DEFAULT_URL, help="Official dataset ZIP URL.")
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR, help="Destination directory (default: data/raw).")
    parser.add_argument("--force", action="store_true", help="Re-download archive even if it already exists.")
    args = parser.parse_args()

    archive_path = args.raw_dir / DEFAULT_ARCHIVE_NAME
    try:
        download_archive(args.url, archive_path, force=args.force)
        archive_sha256 = sha256_file(archive_path)
        archive_size = archive_path.stat().st_size
        extracted = inspect_and_extract(archive_path, args.raw_dir)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    manifest = {
        "source_url": args.url,
        "archive_name": archive_path.name,
        "archive_size_bytes": archive_size,
        "archive_sha256": archive_sha256,
        "verified_at_utc": datetime.now(timezone.utc).isoformat(),
        "extracted_files": extracted,
    }
    manifest_path = args.raw_dir / "download_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Manifest written to {manifest_path}")
    print(f"Archive SHA-256: {archive_sha256}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
