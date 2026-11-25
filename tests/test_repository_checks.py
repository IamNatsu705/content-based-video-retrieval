"""The hygiene checker must not depend on the private dataset."""

import unittest
import subprocess
import sys
from pathlib import Path

from scripts.check_repository import SENSITIVE_TEXT, local_targets


class RepositoryLinkTests(unittest.TestCase):
    def test_sensitive_shapes_are_detected_without_reading_secrets(self):
        samples = {
            'private-key header': '-----BEGIN ' + 'PRIVATE KEY-----',
            'AWS access-key shape': 'AKIA' + 'A' * 16,
            'GitHub token shape': 'ghp_' + 'a' * 30,
            'absolute Windows user path': 'C:' + r'\Users\student\Desktop\file.txt',
            'absolute Unix home path': '/' + 'home/student/project/file.txt',
        }
        for description, sample in samples.items():
            with self.subTest(description=description):
                self.assertIsNotNone(SENSITIVE_TEXT[description].search(sample))

    def test_hybrid_calibration_help_does_not_require_database(self):
        script = Path(__file__).resolve().parents[1] / 'scripts' / 'calibrate_hybrid_search.py'
        result = subprocess.run(
            [sys.executable, str(script), '--help'],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--candidate-limits', result.stdout)

    def test_ignores_web_urls_anchors_and_code_fences(self):
        document = '\n'.join([
            '[web](https://example.com)', '[anchor](#section)',
            '```md', '[sample](not-a-real-file.md)', '```',
            '[local](docs/README.md#heading)',
        ])
        self.assertEqual(list(local_targets(document)), [(6, 'docs/README.md')])

    def test_decodes_paths_and_removes_optional_titles(self):
        self.assertEqual(list(local_targets(
            '[one](a%20b.md "label")\n[two](<docs/c d.md>)'
        )), [(1, 'a b.md'), (2, 'docs/c d.md')])

    def test_tilde_fence_can_contain_backticks(self):
        document = '~~~\n```\n[hidden](missing.md)\n~~~\n[ok](README.md)'
        self.assertEqual(list(local_targets(document)), [(5, 'README.md')])
