"""Access-control checks for the optional Radmin sharing mode."""

from __future__ import annotations

import base64
import importlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cbvr.api.visual_demo import dataset_file, is_authorized  # noqa: E402


class VisualDemoTests(unittest.TestCase):
    def test_import_does_not_read_private_evaluation_artifacts(self) -> None:
        from cbvr.api import visual_demo
        with patch.object(Path, 'is_file', side_effect=AssertionError('eager artifact lookup')):
            importlib.reload(visual_demo)

    def test_explicit_startup_reports_missing_evaluation_artifacts(self) -> None:
        from cbvr.api.visual_demo import create_app
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, 'evaluate_weighted_similarity'):
                create_app(report_dir=Path(directory))

    def test_basic_password_is_required_and_checked(self) -> None:
        password = "a-long-temporary-secret"
        self.assertFalse(is_authorized(None, password))
        self.assertFalse(is_authorized("Basic !!!", password))
        for credentials in ("guest:" + password, "viewer:wrong-password"):
            header = "Basic " + base64.b64encode(credentials.encode()).decode()
            self.assertFalse(is_authorized(header, password))
        header = "Basic " + base64.b64encode(("viewer:" + password).encode()).decode()
        self.assertTrue(is_authorized(header, password))

    def test_video_file_must_be_allowlisted_and_within_dataset(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            video = root / "boxing" / "person01_boxing_d1.mp4"
            video.parent.mkdir()
            video.write_bytes(b"video")
            path = "data/raw/boxing/person01_boxing_d1.mp4"
            self.assertTrue(dataset_file(path, {path}, root).samefile(video))
            with self.assertRaises(ValueError):
                dataset_file(path, set(), root)
            with self.assertRaises(ValueError):
                dataset_file("data/raw/../../private.mp4", {"data/raw/../../private.mp4"}, root)


if __name__ == "__main__":
    unittest.main()
