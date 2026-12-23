#!/usr/bin/env python3
"""Build and safely extract the GigNado Chrome extension package."""

from __future__ import annotations

import json
import pathlib
import shutil
import stat
import struct
import subprocess
import sys
import zipfile
import zlib

MAX_ARCHIVE_FILES = 500
MAX_ARCHIVE_BYTES = 50 * 1024 * 1024
COPY_CHUNK_SIZE = 65536


def make_png(size: int) -> bytes:
    """Generate a deterministic square RGB PNG icon of ``size`` pixels."""

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    rows = []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            u, v = x / size, y / size
            mark = any(
                abs(v - h) < 0.045 and abs(u - 0.5) < w
                for h, w in ((0.25, 0.34), (0.43, 0.25), (0.61, 0.16), (0.79, 0.07))
            )
            row.extend((34, 211, 238) if mark else (7, 26, 48))
        rows.append(row)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(b"".join(rows)))
        + chunk(b"IEND", b"")
    )


def _validate_zip_member(info: zipfile.ZipInfo, dest_resolved: pathlib.Path) -> pathlib.Path:
    """Validate a ZipInfo entry against path traversal, absolute paths, and symlinks."""
    raw_name = info.filename
    if not raw_name or "\x00" in raw_name or "\\" in raw_name:
        raise ValueError(f"Invalid archive entry name: {raw_name!r}")

    posix_path = pathlib.PurePosixPath(raw_name)
    win_path = pathlib.PureWindowsPath(raw_name)
    if raw_name.startswith("/") or posix_path.is_absolute() or win_path.is_absolute():
        raise ValueError(f"Absolute archive entry path refused: {raw_name!r}")

    parts = posix_path.parts
    if not parts or ".." in parts or any(":" in part for part in parts):
        raise ValueError(f"Unsafe archive entry path refused: {raw_name!r}")

    unix_mode = (info.external_attr >> 16) & 0o170000
    if stat.S_ISLNK(unix_mode):
        raise ValueError(f"Symlink archive entry refused: {raw_name!r}")
    if unix_mode != 0 and not (stat.S_ISREG(unix_mode) or stat.S_ISDIR(unix_mode)):
        raise ValueError(f"Unsupported special archive entry refused: {raw_name!r}")

    target_path = (dest_resolved / posix_path).resolve()
    if not target_path.is_relative_to(dest_resolved):
        raise ValueError(f"Zip Slip traversal blocked: {raw_name!r}")

    # Guard against extracting through any symlink already present in destination.
    current = target_path.parent
    while current != dest_resolved and current.is_relative_to(dest_resolved):
        if current.is_symlink():
            raise ValueError(f"Refusing extraction through symlink directory: {current}")
        current = current.parent

    return target_path


def safe_extract_zip(
    archive_path: pathlib.Path,
    dest_dir: pathlib.Path,
    *,
    max_files: int = MAX_ARCHIVE_FILES,
    max_total_bytes: int = MAX_ARCHIVE_BYTES,
) -> pathlib.Path:
    """Safely extract a ZIP archive into ``dest_dir`` without Zip Slip or symlinks."""
    dest_resolved = dest_dir.resolve()
    dest_resolved.mkdir(parents=True, exist_ok=True)
    total_bytes = 0

    with zipfile.ZipFile(archive_path, "r") as zf:
        infos = zf.infolist()
        if len(infos) > max_files:
            raise ValueError(f"Archive exceeds maximum file count ({max_files})")

        for info in infos:
            target_path = _validate_zip_member(info, dest_resolved)
            if info.is_dir():
                target_path.mkdir(parents=True, exist_ok=True)
                continue

            if target_path == dest_resolved:
                raise ValueError(f"Invalid file archive entry: {info.filename!r}")
            if info.file_size > max_total_bytes:
                raise ValueError(f"Archive entry exceeds size limit: {info.filename!r}")

            target_path.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, target_path.open("wb") as dst:
                while True:
                    chunk = src.read(COPY_CHUNK_SIZE)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > max_total_bytes:
                        raise ValueError("Extracted archive exceeds total size limit")
                    dst.write(chunk)

    return dest_resolved


def run_js_checks(root: pathlib.Path, *, timeout: int = 60) -> None:
    """Run Node unit tests and syntax checks before packaging."""
    node_bin = shutil.which("node")
    if not node_bin:
        raise RuntimeError("node executable not found on PATH")

    test_files = sorted((root / "test").glob("*.test.cjs"))
    if test_files:
        subprocess.run(
            [node_bin, "--test", *map(str, test_files)],
            check=True,
            shell=False,
            timeout=timeout,
        )

    for js_file in sorted((root / "extension").rglob("*.js")):
        subprocess.run(
            [node_bin, "--check", str(js_file)],
            check=True,
            shell=False,
            timeout=timeout,
        )


def build_package(
    root: pathlib.Path,
    *,
    dev: bool = False,
    out_dir: pathlib.Path | None = None,
    run_checks: bool = True,
) -> tuple[pathlib.Path, pathlib.Path]:
    """Create the extension ZIP archive and extract it safely for unpacked smoke testing."""
    if run_checks:
        run_js_checks(root)

    ext = root / "extension"
    manifest = json.loads((ext / "manifest.json").read_text(encoding="utf-8"))
    if dev:
        manifest.setdefault("optional_host_permissions", [])
        if "http://127.0.0.1/*" not in manifest["optional_host_permissions"]:
            manifest["optional_host_permissions"].append("http://127.0.0.1/*")

    out = out_dir or (root / "dist")
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"gignado-{manifest['version']}{'-dev' if dev else ''}.zip"
    tmp = target.with_suffix(".zip.tmp")

    icon_map = {str(n): f"icons/icon{n}.png" for n in (16, 32, 48, 128)}
    manifest["icons"] = icon_map
    manifest["action"]["default_icon"] = icon_map

    dev_only_files = {"subscription.html", "subscription.js", "invitations.html", "invitations.js"}

    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(ext.rglob("*")):
            if not path.is_file() or path.name.startswith(".") or path.name == "manifest.json":
                continue
            if not dev and path.name in dev_only_files:
                continue
            if not dev and path.name == "dashboard.html":
                html = (
                    path.read_text(encoding="utf-8")
                    .replace('<a href="invitations.html">Invitation monitor</a> · ', "")
                    .replace('<a href="subscription.html">Subscription</a> · ', "")
                )
                zf.writestr("dashboard.html", html)
                continue
            zf.write(path, path.relative_to(ext).as_posix())

        for size in (16, 32, 48, 128):
            zf.writestr(f"icons/icon{size}.png", make_png(size))

        zf.writestr("manifest.json", json.dumps(manifest, indent=2))

    tmp.replace(target)

    dest = out / ("unpacked-dev" if dev else "unpacked")
    if dest.exists():
        shutil.rmtree(dest)
    safe_extract_zip(target, dest)
    return target, dest


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    root = pathlib.Path(__file__).resolve().parents[1]
    target, dest = build_package(root, dev="--dev" in args)
    print(target)
    print(dest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
