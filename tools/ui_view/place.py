"""Where the game is: SAN14_GAME, or the Steam folder that library.py finds."""
import os
def game():
    if os.environ.get('SAN14_GAME'): return
    try: from library import discover_game
    except ImportError: return   # no library.py beside us: origlib finds the folder by itself
    os.environ['SAN14_GAME']=str(discover_game())
