"""Safely extract a small, reviewed ALPHA-LM corpus bundle.

The bundle is a ZIP with manifest.json at its root and source files referenced
relative to that manifest. Extraction rejects path traversal, symlinks,
duplicate entries, encrypted members and oversized archives.
"""
import argparse
import stat
import zipfile
from pathlib import Path, PurePosixPath

DEFAULT_MAX_UNCOMPRESSED_BYTES = 512 * 1024 * 1024


def extract_bundle(archive_path, destination, max_uncompressed_bytes=DEFAULT_MAX_UNCOMPRESSED_BYTES):
    archive_path = Path(archive_path)
    destination = Path(destination).resolve()
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("destination must be empty")
    destination.mkdir(parents=True, exist_ok=True)

    total_size = 0
    seen = set()
    with zipfile.ZipFile(archive_path) as bundle:
        for info in bundle.infolist():
            name = info.filename
            if "\\\\" in name:
                raise ValueError("archive paths must use POSIX separators")
            member = PurePosixPath(name)
            if member.is_absolute() or not member.parts or any(
                part in ("", ".", "..") for part in member.parts
            ) or ":" in member.parts[0]:
                raise ValueError(f"unsafe archive path: {name}")
            normalized = member.as_posix()
            if normalized in seen:
                raise ValueError(f"duplicate archive entry: {name}")
            seen.add(normalized)

            mode = (info.external_attr >> 16) & 0xFFFF
            if stat.S_ISLNK(mode):
                raise ValueError(f"symbolic links are not allowed: {name}")
            if info.flag_bits & 0x1:
                raise ValueError(f"encrypted archive members are not allowed: {name}")
            if info.is_dir():
                (destination / Path(*member.parts)).mkdir(parents=True, exist_ok=True)
                continue

            total_size += info.file_size
            if total_size > max_uncompressed_bytes:
                raise ValueError(
                    "bundle exceeds the configured uncompressed size limit "
                    f"({max_uncompressed_bytes} bytes)"
                )
            target = (destination / Path(*member.parts)).resolve()
            if not target.is_relative_to(destination):
                raise ValueError(f"archive path escapes destination: {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(info, "r") as source, target.open("xb") as output:
                while True:
                    chunk = source.read(1024 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)

    manifest = destination / "manifest.json"
    if not manifest.is_file():
        raise ValueError("bundle must contain manifest.json at its root")
    return manifest


def main():
    parser = argparse.ArgumentParser(description="Safely extract an ALPHA-LM corpus ZIP")
    parser.add_argument("--archive", required=True)
    parser.add_argument("--destination", required=True)
    parser.add_argument(
        "--max-uncompressed-mib", type=int, default=512,
        help="Maximum total extracted file size; default: 512 MiB",
    )
    args = parser.parse_args()
    if args.max_uncompressed_mib < 1:
        parser.error("--max-uncompressed-mib must be positive")
    manifest = extract_bundle(
        args.archive, args.destination,
        max_uncompressed_bytes=args.max_uncompressed_mib * 1024 * 1024,
    )
    print(f"manifest={manifest}")


if __name__ == "__main__":
    main()
