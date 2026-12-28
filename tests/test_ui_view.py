"""ui_view without game data: the command line and the overlap answer."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import unittest

CLI = Path(__file__).resolve().parents[1] / 'tools/ui_view/cli.py'


class UiView(unittest.TestCase):
    def test_help_needs_no_game(self):
        r = subprocess.run([sys.executable, '-X', 'utf8', str(CLI), '--help'], capture_output=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        for word in ('check', 'find', 'layout', 'sprite', 'make', '--button'): self.assertIn(word, r.stdout)

    def test_overlap(self):
        spec = importlib.util.spec_from_file_location('ui_view_cli', CLI); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        self.assertTrue(m.overlap([0, 0, 10, 10], [9, 9, 5, 5]))
        self.assertFalse(m.overlap([0, 0, 10, 10], [10, 0, 5, 5]))   # side by side


if __name__ == '__main__':
    unittest.main()
