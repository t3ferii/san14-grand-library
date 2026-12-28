"""ui_explorer without game data: the command line, the tables that came from the recorded play, and what those tables must not hold."""
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parents[1] / 'tools/ui_explorer'


class UiExplorer(unittest.TestCase):
    def test_help_needs_no_game(self):
        r = subprocess.run([sys.executable, '-X', 'utf8', str(HERE / 'make.py'), '--help'], capture_output=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        for word in ('--scenario', '--save', '--hard', '--jobs'): self.assertIn(word, r.stdout)

    def test_every_file_compiles(self):
        for p in HERE.glob('*.py'): compile(p.read_text(encoding='utf-8'), p.name, 'exec')

    def test_events_read_back(self):
        sys.path.insert(0, str(HERE))
        try: import events
        finally: sys.path.remove(str(HERE))

        class Screen:
            def __init__(self, key): self.key = key
        screens, presses, later = events.load(Screen)
        self.assertIn('hud', screens)
        self.assertTrue(presses and later)
        self.assertTrue(all(p['to'] is None or isinstance(p['to'], str) for p in presses))
        self.assertEqual(set(events.facts()), {'V', 'R', 'E', 'B', 'W', 'U', 'yes'})

    def test_facts_only(self):
        """no address of a run's memory, no name out of the game that was played, no clock time"""
        for name in ('events.json', 'known.json'):
            text = (HERE / name).read_text(encoding='utf-8')
            self.assertEqual(set(re.findall(r'[0-9A-Fa-f]{16}', text)) - {'0' * 16}, set())
            korean = {w for w in re.findall(r'"([^"]*)"', text) if re.search('[\uac00-\ud7a3]', w)}
            self.assertEqual({w for w in korean if not w.startswith('menu_')}, set())   # the headings of the menus only
        for row in json.loads((HERE / 'events.json').read_text(encoding='utf-8'))['presses']: self.assertNotIn('t', row[0])


if __name__ == '__main__':
    unittest.main()
