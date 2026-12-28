"""Where things are: this repository on the path, the game (SAN14_GAME, or the Steam folder that tools/library.py finds) and the folder for what is made here."""
import os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
for p in(str(ROOT/'tools'),str(ROOT)):
    if p not in sys.path: sys.path.append(p)
CACHE=Path(os.environ.get('SAN14_LIBRARY_CACHE') or Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'San14GrandLibrary')
if not os.environ.get('SAN14_GAME'):   # before origlib is loaded: it settles on a folder then
    from library import discover_game
    os.environ['SAN14_GAME']=str(discover_game())
