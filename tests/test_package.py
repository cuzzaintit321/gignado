"""Unit and security regression tests for scripts/package.py."""

from __future__ import annotations

import json
import pathlib
import stat
import zipfile

import package as pkg
import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


def _make_malicious_zip(
    archive_path: pathlib.Path, member_name: str, *, mode: int | None = None
) -> None:
    with zipfile.ZipFile(archive_path, "w") as zf:
        info = zipfile.ZipInfo(member_name)
        if mode is not None:
            info.external_attr = mode << 16
        zf.writestr(info, b"payload")


@pytest.mark.parametrize(
    "bad_name",
    [
        "../evil.txt",
        "subdir/../../evil.txt",
        "/etc/passwd",
        "C:\\Windows\\evil.txt",
        "dir\\nested.txt",
        "C:drive-relative.txt",
    ],
)
def test_safe_extract_zip_blocks_zip_slip_and_bad_paths(
    tmp_path: pathlib.Path, bad_name: str
) -> None:
    archive = tmp_path / "malicious.zip"
    dest = tmp_path / "out"
    _make_malicious_zip(archive, bad_name)

    with pytest.raises(ValueError):
        pkg.safe_extract_zip(archive, dest)

    assert not (tmp_path / "evil.txt").exists()


def test_validate_zip_member_blocks_null_byte_in_filename(tmp_path: pathlib.Path) -> None:
    info = zipfile.ZipInfo("bad_name.txt")
    info.filename = "bad\x00name.txt"
    with pytest.raises(ValueError, match="Invalid archive entry"):
        pkg._validate_zip_member(info, tmp_path.resolve())


def test_safe_extract_zip_blocks_symlink_entries(tmp_path: pathlib.Path) -> None:
    archive = tmp_path / "symlink.zip"
    dest = tmp_path / "out"
    _make_malicious_zip(archive, "escape_link", mode=stat.S_IFLNK | 0o777)

    with pytest.raises(ValueError, match="Symlink"):
        pkg.safe_extract_zip(archive, dest)


def test_safe_extract_zip_blocks_oversized_archive(tmp_path: pathlib.Path) -> None:
    archive = tmp_path / "big.zip"
    dest = tmp_path / "out"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("big.txt", b"A" * 2048)

    with pytest.raises(ValueError, match="size limit"):
        pkg.safe_extract_zip(archive, dest, max_total_bytes=1024)


def test_safe_extract_zip_extracts_valid_archive(tmp_path: pathlib.Path) -> None:
    archive = tmp_path / "valid.zip"
    dest = tmp_path / "out"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("icons/icon16.png", pkg.make_png(16))
        zf.writestr("manifest.json", '{"manifest_version": 3}')

    extracted = pkg.safe_extract_zip(archive, dest)
    assert (extracted / "icons" / "icon16.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    manifest = json.loads((extracted / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["manifest_version"] == 3


def test_build_package_release_vs_dev(tmp_path: pathlib.Path) -> None:
    release_zip, release_dir = pkg.build_package(
        REPO_ROOT, dev=False, out_dir=tmp_path / "dist-release", run_checks=False
    )
    dev_zip, dev_dir = pkg.build_package(
        REPO_ROOT, dev=True, out_dir=tmp_path / "dist-dev", run_checks=False
    )

    with zipfile.ZipFile(release_zip) as zf:
        names = zf.namelist()
        assert names.count("manifest.json") == 1
        assert "subscription.html" not in names
        assert "invitations.html" not in names
        for size in (16, 32, 48, 128):
            assert f"icons/icon{size}.png" in names
        dashboard_html = zf.read("dashboard.html").decode("utf-8")
        assert "invitations.html" not in dashboard_html
        assert "subscription.html" not in dashboard_html
        manifest = json.loads(zf.read("manifest.json"))
        assert "http://127.0.0.1/*" not in manifest["optional_host_permissions"]

    assert (release_dir / "manifest.json").is_file()
    assert not (release_dir / "subscription.html").exists()

    with zipfile.ZipFile(dev_zip) as zf:
        names = zf.namelist()
        assert names.count("manifest.json") == 1
        assert "subscription.html" in names
        assert "invitations.html" in names
        manifest = json.loads(zf.read("manifest.json"))
        assert "http://127.0.0.1/*" in manifest["optional_host_permissions"]

    assert (dev_dir / "invitations.html").is_file()
