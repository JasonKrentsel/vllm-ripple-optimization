#!/usr/bin/env python3
"""Verify and materialize a frozen Runpod input snapshot. Python stdlib only.

No downloads, package installation, source execution, chmod from tar headers,
symlink creation, or overwrite. Supports the primary source_snapshot schema,
not additive archives. Run in a private directory without concurrent writers.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
import tarfile
import unicodedata

MAX_MANIFEST_BYTES = 16 * 1024 * 1024
DEFAULT_ARCHIVE_LIMIT = 128 * 1024 * 1024
DEFAULT_FILE_LIMIT = 10000
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
RESERVED = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\..*)?\Z", re.I)


class ValidationError(ValueError):
    """Input cannot be proven safe and byte-exact."""


def need(condition, message):
    if not condition:
        raise ValidationError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, f"Duplicate JSON key: {key!r}")
        result[key] = value
    return result


def safe_relative(name):
    need(isinstance(name, str) and name, "Empty/non-string entry path")
    need(not name.startswith("/") and "\\" not in name,
         f"Non-POSIX-relative path: {name!r}")
    try:
        name.encode("utf-8", "strict")
    except UnicodeError as exc:
        raise ValidationError("Invalid Unicode path") from exc
    parts = name.split("/")
    for part in parts:
        need(part not in ("", ".", ".."), f"Noncanonical path: {name!r}")
        need(not any(ord(c) < 32 or ord(c) == 127 or c in '<>:"|?*' for c in part),
             f"Nonportable path: {name!r}")
        need(not part.endswith((" ", ".")), f"Ambiguous path suffix: {name!r}")
        need(not RESERVED.fullmatch(part), f"Reserved device path: {name!r}")
    return parts


def portable_key(name):
    return unicodedata.normalize("NFC", name).casefold()


def size_field(value, label):
    need(type(value) is int and value >= 0, f"Invalid size for {label}")
    return value


def hash_field(value, label):
    need(isinstance(value, str) and SHA256.fullmatch(value),
         f"Invalid lowercase SHA256 for {label}")
    return value


def bounded_read(path, limit):
    with Path(path).open("rb") as stream:
        data = stream.read(limit + 1)
    need(len(data) <= limit, f"Input exceeds size limit: {path}")
    return data


def unsafe_directory_stat(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0)
        & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    )


def check_directory_chain(directory):
    """Reject symlink/junction/reparse ancestors, without following them."""
    for component in reversed((directory, *directory.parents)):
        info = component.lstat()
        need(stat.S_ISDIR(info.st_mode) and not unsafe_directory_stat(info),
             f"Unsafe destination directory ancestor: {component}")


def check_new_destination(destination):
    # abspath normalizes the user's chosen root, never an archive member name.
    dest = Path(os.path.abspath(destination))
    need(not os.path.lexists(dest), f"Destination already exists: {dest}")
    need(dest.parent.is_dir(), "Destination parent must already exist")
    check_directory_chain(dest.parent)
    return dest


def verify(manifest_path, archive_path=None, *, archive_limit=DEFAULT_ARCHIVE_LIMIT,
           file_limit=DEFAULT_FILE_LIMIT):
    need(type(archive_limit) is int and archive_limit > 0, "Invalid archive limit")
    need(type(file_limit) is int and file_limit > 0, "Invalid file limit")
    manifest_path = Path(manifest_path)
    manifest_bytes = bounded_read(manifest_path, MAX_MANIFEST_BYTES)
    try:
        manifest = json.loads(manifest_bytes, object_pairs_hook=unique_object)
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise ValidationError("Invalid manifest JSON") from exc
    need(isinstance(manifest, dict), "Manifest must be a JSON object")
    snapshot = manifest.get("source_snapshot")
    need(isinstance(snapshot, dict), "Missing source_snapshot; historical reconstruction required")
    snapshot_name = snapshot.get("path")
    safe_relative(snapshot_name)
    expected_archive_size = size_field(snapshot.get("bytes"), "archive")
    expected_archive_hash = hash_field(snapshot.get("sha256"), "archive")
    need(expected_archive_size <= archive_limit, "Archive exceeds configured limit")
    records = manifest.get("files")
    need(isinstance(records, list) and 0 < len(records) <= file_limit,
         "Invalid/empty/oversized file list")
    expected, keys, prefixes = {}, {}, {}
    total_bytes = 0
    for record in records:
        need(isinstance(record, dict), "File record must be an object")
        name = record.get("path")
        parts = safe_relative(name)
        for length in range(1, len(parts) + 1):
            prefix = "/".join(parts[:length])
            prefix_key = portable_key(prefix)
            need(prefix_key not in prefixes or prefixes[prefix_key] == prefix,
                 f"Case/Unicode-alias directory path: {name!r}")
            prefixes[prefix_key] = prefix
        key = portable_key(name)
        need(key not in keys, f"Duplicate/case/Unicode-alias manifest path: {name!r}")
        keys[key] = name
        size = size_field(record.get("bytes"), name)
        expected[name] = (size, hash_field(record.get("sha256"), name))
        total_bytes += size
    need(total_bytes <= archive_limit, "Declared unpacked size exceeds configured limit")
    for key, name in keys.items():
        parent = key.rpartition("/")[0]
        while parent:
            need(parent not in keys, f"File/directory prefix conflict: {name!r}")
            parent = parent.rpartition("/")[0]
    archive_path = Path(archive_path) if archive_path else manifest_path.parent.joinpath(*snapshot_name.split("/"))
    raw = bounded_read(archive_path, archive_limit)
    need(len(raw) == expected_archive_size, "Archive byte-count mismatch")
    need(digest(raw) == expected_archive_hash, "Archive SHA256 mismatch")
    need(len(raw) % tarfile.BLOCKSIZE == 0, "Tar length is not block-aligned")
    # Immutable in-memory bytes prevent a source file mutation between hash
    # verification and extraction. No extract()/extractall() is used.
    payloads, seen = [], set()
    try:
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
            for member in archive:
                name = member.name
                safe_relative(name)
                key = portable_key(name)
                need(key not in seen, f"Duplicate archive member: {name!r}")
                seen.add(key)
                need(name in expected, f"Unlisted archive member: {name!r}")
                need(member.type in (tarfile.REGTYPE, tarfile.AREGTYPE)
                     and not member.issparse() and not member.linkname,
                     f"Only ordinary regular files are allowed: {name!r}")
                need(set(member.pax_headers).issubset({"path"}),
                     f"Unsupported PAX metadata: {name!r}")
                size, expected_hash = expected[name]
                need(member.size == size, f"Entry byte-count mismatch: {name!r}")
                stream = archive.extractfile(member)
                need(stream is not None, f"Unreadable archive member: {name!r}")
                with stream:
                    content = stream.read(size + 1)
                need(len(content) == size, f"Truncated member: {name!r}")
                need(digest(content) == expected_hash, f"Entry SHA256 mismatch: {name!r}")
                payloads.append((name, content))
            end = archive.offset
        need(len(raw) - end >= 2 * tarfile.BLOCKSIZE and not any(raw[end:]),
             "Missing end markers or nonzero trailing/concatenated tar data")
    except (tarfile.TarError, EOFError, OverflowError) as exc:
        raise ValidationError(f"Invalid tar archive: {exc}") from exc
    need(len(payloads) == len(expected), "Archive is missing listed members")
    report = {
        "status": "verified", "manifest_sha256": digest(manifest_bytes),
        "archive_sha256": expected_archive_hash, "archive_bytes": len(raw),
        "run_id": manifest.get("run_id"),
        "source_git_commit": manifest.get("source_git_commit"),
        "file_count": len(payloads), "file_bytes": total_bytes,
        "scope": "Primary input snapshot only; additive manifests are not included",
    }
    return payloads, report


def materialize(manifest_path, destination=None, archive_path=None, **limits):
    dest = check_new_destination(destination) if destination is not None else None
    payloads, report = verify(manifest_path, archive_path, **limits)
    if dest is None:
        return report
    # No destination creation occurs until every archive entry has passed.
    check_new_destination(dest)
    dest.mkdir(mode=0o700, parents=False, exist_ok=False)
    try:
        for name, content in payloads:
            parts = safe_relative(name)
            parent = dest
            for component in parts[:-1]:
                parent = parent / component
                try:
                    parent.mkdir(mode=0o700)
                except FileExistsError:
                    pass
                check_directory_chain(parent)
            check_directory_chain(parent)
            target = parent / parts[-1]
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(target, flags, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(content)
            need(target.read_bytes() == content, f"Post-write verification failed: {name!r}")
    except Exception as exc:
        # Never auto-delete a partial root; it is evidence and will be refused
        # on a retry. The operator must choose a fresh destination.
        raise ValidationError(f"Materialization failed; partial root retained at {dest}: {exc}") from exc
    report.update(status="materialized", destination=str(dest), post_write_verified=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--archive", type=Path,
                        help="Default: source_snapshot.path relative to manifest")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--destination", type=Path)
    mode.add_argument("--verify-only", action="store_true")
    parser.add_argument("--max-archive-bytes", type=int, default=DEFAULT_ARCHIVE_LIMIT)
    parser.add_argument("--max-files", type=int, default=DEFAULT_FILE_LIMIT)
    args = parser.parse_args()
    try:
        result = materialize(args.manifest, args.destination, args.archive,
                             archive_limit=args.max_archive_bytes, file_limit=args.max_files)
    except (ValidationError, OSError) as exc:
        print(json.dumps({"status": "refused", "error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
