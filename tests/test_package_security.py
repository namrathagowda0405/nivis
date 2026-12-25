"""Focused security tests for scripts/package_submission.py."""

from __future__ import annotations

import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from scripts import package_submission as pkg


def _iso_box(box_type: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(payload), box_type) + payload


class TestPackageSubmissionSecurity(unittest.TestCase):
    def test_validate_repo_regular_file_blocks_traversal_and_abs_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.realpath(tmp)
            good = os.path.join(root, "src.py")
            with open(good, "w", encoding="utf-8") as f:
                f.write("ok = True\n")

            self.assertEqual(pkg._validate_repo_regular_file("src.py", root), os.path.realpath(good))
            self.assertIsNone(pkg._validate_repo_regular_file("../escape.py", root))
            self.assertIsNone(pkg._validate_repo_regular_file("sub/../../escape.py", root))
            self.assertIsNone(pkg._validate_repo_regular_file(good, root))
            self.assertIsNone(pkg._validate_repo_regular_file("bad\x00name.py", root))
            self.assertIsNone(pkg._validate_repo_regular_file("missing.py", root))

    def test_validate_repo_regular_file_blocks_symlinks_if_supported(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            root = os.path.realpath(tmp)
            secret = os.path.join(outside, "secret.txt")
            with open(secret, "w", encoding="utf-8") as f:
                f.write("TOP_SECRET\n")
            link = os.path.join(root, "leak.txt")
            try:
                os.symlink(secret, link)
            except (OSError, NotImplementedError):
                self.skipTest("OS does not permit creating symlinks in this environment")
            self.assertIsNone(pkg._validate_repo_regular_file("leak.txt", root))

    def test_collect_and_zip_exclude_untracked_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.check_call(["git", "init", "-q"], cwd=tmp)
            for fn, content in (
                ("LICENSE", "MIT\n"),
                ("ATTRIBUTION.md", "Attr\n"),
                ("app.py", "print(1)\n"),
            ):
                with open(os.path.join(tmp, fn), "w", encoding="utf-8") as f:
                    f.write(content)
            subprocess.check_call(["git", "add", "LICENSE", "ATTRIBUTION.md", "app.py"], cwd=tmp)

            # Create an untracked non-ignored file that must NOT enter the archive
            with open(os.path.join(tmp, "untracked_secret.txt"), "w", encoding="utf-8") as f:
                f.write("API_KEY=do-not-bundle\n")

            files = pkg._collect_source_files(root_dir=tmp)
            self.assertEqual(files, ["ATTRIBUTION.md", "LICENSE", "app.py"])

            out_zip = os.path.join(tmp, "out.zip")
            count, written = pkg.build_source_zip(out_zip, root_dir=tmp)
            self.assertEqual(count, 3)
            with zipfile.ZipFile(out_zip) as zf:
                names = zf.namelist()
            self.assertFalse(any("untracked_secret" in n for n in names))
            self.assertEqual(sorted(written), ["ATTRIBUTION.md", "LICENSE", "app.py"])

    def test_is_valid_mp4_rejects_spoofed_ftyp_and_accepts_iso_boxes(self):
        with tempfile.TemporaryDirectory() as tmp:
            spoof = os.path.join(tmp, "spoof.mp4")
            with open(spoof, "wb") as f:
                f.write(b"NOT_AN_MP4_ftyp_FAKE" + b"A" * 2048)
            ok, _ = pkg._is_valid_mp4(spoof)
            self.assertFalse(ok)

            missing_moov = os.path.join(tmp, "nomoov.mp4")
            with open(missing_moov, "wb") as f:
                f.write(_iso_box(b"ftyp", b"isom\x00\x00\x02\x00isommp41"))
                f.write(_iso_box(b"mdat", b"\x00" * 2048))
            ok, _ = pkg._is_valid_mp4(missing_moov)
            self.assertFalse(ok)

            valid = os.path.join(tmp, "valid.mp4")
            with open(valid, "wb") as f:
                f.write(_iso_box(b"ftyp", b"isom\x00\x00\x02\x00isommp41"))
                f.write(_iso_box(b"moov", b"\x00" * 128))
                f.write(_iso_box(b"mdat", b"\x00" * 2048))
            # Only verify structural check when ffprobe isn't installed
            if pkg.shutil.which("ffprobe") is None:
                ok, msg = pkg._is_valid_mp4(valid)
                self.assertTrue(ok, msg)


if __name__ == "__main__":
    unittest.main()
