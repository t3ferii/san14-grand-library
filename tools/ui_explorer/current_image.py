"""The unpacked EXE that prepare.ps1 made on this computer, read only. SAN14_UNPACKED_EXE=<path> names another copy of the same build."""
import hashlib,os,struct
from pathlib import Path
EXPECTED='1a4a447d14e68c40ad2a5107c29c7341c10eee8fc297a7b35032900c341dbcaa'   # the addresses in emu.py, scene.py and draw.py are this build's
CACHE=Path(os.environ.get('SAN14_LIBRARY_CACHE') or Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'San14GrandLibrary')
SOURCE=Path(os.environ.get('SAN14_UNPACKED_EXE') or CACHE/'builds'/EXPECTED[:16]/'input/game.exe.unpacked.exe')
if not SOURCE.is_file(): raise SystemExit(f'푼 EXE가 없습니다: {SOURCE}\nprepare.ps1을 먼저 실행하거나 SAN14_UNPACKED_EXE로 경로를 알려 주세요.')
data=SOURCE.read_bytes()
if hashlib.sha256(data).hexdigest()!=EXPECTED: raise SystemExit('이 툴의 주소는 빌드 1a4a447d 기준입니다. 다른 빌드의 EXE로는 make와 색을 쓸 수 없습니다.')
_pe=struct.unpack_from('<I',data,60)[0]; _st=_pe+24+struct.unpack_from('<H',data,_pe+20)[0]
_sections=[struct.unpack_from('<IIII',data,_st+i*40+8) for i in range(struct.unpack_from('<H',data,_pe+6)[0])]
def read(rva,size):
    s=next(s for s in _sections if s[1]<=rva and rva+size<=s[1]+s[2]); p=s[3]+rva-s[1]; return data[p:p+size]
