"""ScreenLayout 노드 추가 묶음 작성·적용·복원 (삼국지14 Steam 판).

원작 레이아웃(LCSK)에 버튼 노드 하나를 복제해 넣은 새 묶음(bank) 파일을 만들고,
색인 ScreenLayout.rdb의 그 KTID 항목만 새 묶음을 가리키게 바꾼다. 원작 bank 파일은 고치지 않는다.

  python -X utf8 tools/screenlayout_patch.py build   --layout 00_03_00_list_re --copy 5 --x 300 --name Preset_my_btn --bank 40 --out my_patch
  python -X utf8 tools/screenlayout_patch.py apply   --patch my_patch [--game <게임 폴더>]
  python -X utf8 tools/screenlayout_patch.py restore --patch my_patch [--game <게임 폴더>]
  python -X utf8 tools/screenlayout_patch.py status  --patch my_patch [--game <게임 폴더>]

규칙과 주의: docs/orig/ui_button_guide.md 5절.
- build는 읽기만 한다. 같은 --out에 다시 build하면 기록을 덧붙인다(같은 레이아웃이면 앞 결과 위에 노드를 더한다).
- apply는 색인 항목이 build 때 기록한 원래 항목과 같을 때만 바꾼다. 다르면(다른 모드가 이미 바꿈) 그 항목은 건너뛴다.
  처음 apply 때 색인 전체를 <patch>/backup/에 복사하고, 바꾼 항목의 직전 값을 <patch>/state.json에 남긴다.
- restore는 아직 이 묶음을 가리키는 항목만 직전 값으로 되돌리고, 더 쓰는 항목이 없으면 묶음 파일을 지운다.
- 1차 판이 받는 경우: LCSK8400이 아니고, 머리 +0x14 노드 수가 실제와 같고, 복제할 노드가 0x58 크기이며 자식이 없을 때.
"""
import argparse
import base64
import hashlib
import json
import os
import shutil
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from origlib import rdb  # noqa: E402

SAN14_AI_MOD_BANKS = range(24, 32)   # san14-ai-mod가 쓰는 묶음 번호(화면 확인 범위)
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


def game_dir(arg):
    if arg:
        return Path(arg) / '0002'
    return rdb.DIR0002


def bank_path(d0002: Path, bank: int) -> Path:
    return d0002 / ('ScreenLayout.rdb.bin' + (str(bank) if bank else ''))


# ---------------- 색인 ----------------
def read_index(data: bytes):
    if data[:8] != b'_DRK0000':
        raise ValueError('ScreenLayout.rdb 형식이 아님')
    head = struct.unpack_from('<I', data, 8)[0]
    entries, p = [], head
    while p < len(data):
        if data[p:p + 8] != b'IDRK0000':
            raise ValueError(f'색인 항목 경계 오류 {p:#x}')
        size = struct.unpack_from('<I', data, p + 8)[0]
        entries.append(data[p:p + size])
        p += (size + 3) & ~3
    if struct.unpack_from('<I', data, 16)[0] != len(entries):
        raise ValueError('색인 항목 수 불일치')
    return data[:head], entries


def write_index(header: bytes, entries) -> bytes:
    out = bytearray(header)
    struct.pack_into('<I', out, 16, len(entries))
    for e in entries:
        out += e + b'\0' * ((4 - len(e) % 4) % 4)
    return bytes(out)


def entry_ktid(e: bytes) -> int:
    return struct.unpack_from('<I', e, 0x24)[0]


def entry_locator(e: bytes):
    ln = struct.unpack_from('<Q', e, 16)[0]
    if not ln or ln > len(e) - 0x30:
        return None
    m = rdb._LOC.match(e[len(e) - ln:].rstrip(b'\0').decode('ascii'))
    if not m:
        return None
    return int(m[1], 16), int(m[2], 16), int(m[3], 16) if m[3] else 0


def new_entry(original: bytes, offset: int, size: int, bank: int, dsz: int) -> bytes:
    ln = struct.unpack_from('<Q', original, 16)[0]
    loc = f'{offset:x}@{size:x}#{bank:x}'.encode('ascii') + b'\0'
    out = bytearray(original[:len(original) - ln] + loc)
    struct.pack_into('<I', out, 8, len(out))
    struct.pack_into('<Q', out, 16, len(loc))
    struct.pack_into('<Q', out, 24, dsz)
    return bytes(out)


def idrk_entry(original_raw: bytes, body: bytes) -> bytes:
    """원작 항목 머리를 그대로 두고 본문만 16KB zlib 조각 + 0 조각으로 다시 싼다(CRC 갱신)."""
    csz_old = struct.unpack_from('<Q', original_raw, 0x10)[0]
    head = bytearray(original_raw[:len(original_raw) - csz_old])
    comp = bytearray()
    for i in range(0, len(body), 16384):
        z = zlib.compress(body[i:i + 16384], 6)
        comp += struct.pack('<I', len(z)) + z
    comp += struct.pack('<I', 0)
    struct.pack_into('<QQQ', head, 0x08, len(head) + len(comp), len(comp), len(body))
    struct.pack_into('<I', head, 0x30, zlib.crc32(bytes(comp)) & 0xffffffff)
    out = bytes(head) + bytes(comp)
    if rdb.decompress_entry(out) != body:
        raise RuntimeError('재압축 검사 실패')
    return out


# ---------------- LCSK 노드 추가 ----------------
def add_node(d: bytes, copy_id: int, name: str, x=None, y=None) -> tuple[bytes, int]:
    """노드 copy_id(0x58, 자식 없음)를 복제해 맨 끝 번호로 넣는다. (새 본문, 새 번호)."""
    head, nodes = rdb.parse_lcsk_nodes(d)
    count = head['count']
    if d[:8] == b'LCSK8400':
        raise ValueError('LCSK8400(옛 형식)은 지원하지 않음')
    if struct.unpack_from('<H', d, 0x14)[0] != count:
        raise ValueError('머리 +0x14 노드 수가 실제와 달라 지원하지 않음')
    if not head['tree_ok']:
        raise ValueError('부모 표가 맞지 않아 지원하지 않음')
    src = nodes[copy_id]
    if src['size'] != 0x58 or src['children'] != 0 or src['parent'] is None:
        raise ValueError('복제할 노드는 0x58 크기, 자식 없음, 부모 있음이어야 함')
    if any(n['name'] == name for n in nodes):
        raise ValueError(f'이미 있는 이름: {name}')
    if struct.unpack_from('<H', d, 0x18)[0] != sum(1 for n in nodes if n['size'] == 0x58):
        raise ValueError('머리 +0x18(0x58 노드 수)가 실제와 달라 지원하지 않음')
    # 섹션 1(노드) 위치
    p = 0x4c
    while True:
        kind, size = struct.unpack_from('<II', d, p)
        if kind == 1:
            break
        p += size
    k1, k1size = p, size
    nsize, xsize = struct.unpack_from('<II', d, k1 + 8)
    hsize = struct.unpack_from('<I', d, k1 + 0x14)[0]
    start, end = k1 + hsize, k1 + hsize + nsize
    recs, q = [], start
    for n in nodes:
        recs.append(bytearray(d[q:q + n['size']]))
        q += n['size']
    assert q == end
    parent = src['parent']
    struct.pack_into('<H', recs[parent], 0x36, struct.unpack_from('<H', recs[parent], 0x36)[0] + 1)
    new = bytearray(recs[copy_id])
    struct.pack_into('<HH', new, 0, count, count)
    if x is not None:
        struct.pack_into('<f', new, 8, float(x))
    if y is not None:
        struct.pack_into('<f', new, 0xc, float(y))
    # 노드 뒤 표들: kind 1 이름 표에만 이름을 덧붙인다
    tabs, q = [], end
    while q < k1 + k1size:
        kk, c, sz = struct.unpack_from('<III', d, q)
        raw = d[q:q + sz]
        if kk == 1:
            if c != count:
                raise ValueError('이름 표 개수 불일치')
            offs = list(struct.unpack_from(f'<{c}I', raw, 12))
            body = bytearray(raw[12 + 4 * c:])
            nb = name.encode('cp932')
            offs.append(len(body))
            body += struct.pack('<I', len(nb)) + nb
            raw = struct.pack('<III', kk, len(offs), 12 + 4 * len(offs) + len(body)) + struct.pack(f'<{len(offs)}I', *offs) + body
        tabs.append(raw)
        q += sz
    nrec = b''.join(bytes(r) for r in recs) + bytes(new)
    xtab = b''.join(tabs)
    k1head = bytearray(d[k1:start])
    struct.pack_into('<III', k1head, 4, hsize + len(nrec) + len(xtab), len(nrec), len(xtab))
    struct.pack_into('<H', k1head, 0x12, count + 1)
    struct.pack_into('<I', k1head, 0x18, hsize + len(nrec))
    out = bytearray(d[:k1]) + k1head + nrec + xtab + d[k1 + k1size:]
    struct.pack_into('<I', out, 8, len(out))
    struct.pack_into('<H', out, 0x14, count + 1)          # u16: +0x16은 그대로 둔다
    struct.pack_into('<H', out, 0x18, struct.unpack_from('<H', d, 0x18)[0] + 1)
    out = bytes(out)
    h2, n2 = rdb.parse_lcsk_nodes(out)
    if h2['count'] != count + 1 or not h2['tree_ok'] or n2[-1]['name'] != name or \
            [(a['name'], a['size']) for a in n2[:count]] != [(a['name'], a['size']) for a in nodes]:
        raise RuntimeError('추가 결과 검사 실패')
    return out, count


# ---------------- 명령 ----------------
def load_patch(out: Path):
    j = out / 'patch.json'
    return json.loads(j.read_text(encoding='utf-8')) if j.exists() else None


def save_patch(out: Path, patch, bank_bytes: bytes):
    out.mkdir(parents=True, exist_ok=True)
    (out / 'bank.bin').write_bytes(bank_bytes)
    patch['bank_sha256'] = sha(bank_bytes)
    patch['bank_size'] = len(bank_bytes)
    (out / 'patch.json').write_text(json.dumps(patch, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


def cmd_build(a):
    d0002 = game_dir(a.game)
    out = Path(a.out)
    if a.bank in SAN14_AI_MOD_BANKS and not a.allow_bank:
        raise SystemExit(f'묶음 {a.bank}은 san14-ai-mod가 쓰는 번호(24~31)다. 다른 번호를 고르거나 --allow-bank')
    if a.bank <= 23:
        raise SystemExit('묶음 0~23은 원작 번호다. 24 이상을 고른다')
    if a.bank > 0xFFE:
        raise SystemExit('묶음 번호는 4094(0xFFE)까지다. 원작이 12비트로 저장하고 4095는 「번호 없음」이다')
    patch = load_patch(out)
    bank = bytearray((out / 'bank.bin').read_bytes()) if patch else bytearray()
    if patch and patch['bank'] != a.bank:
        raise SystemExit('같은 --out의 기존 묶음 번호와 다르다')
    patch = patch or {'format': 1, 'bank': a.bank, 'records': [], 'nodes': []}
    with rdb.open('ScreenLayout', d0002) as arc:
        ktid = int(a.layout, 16) if a.layout.lower().startswith('0x') else rdb.read_layout_registry(d0002)[rdb.layout_name_hash(a.layout)].layout
        if len(arc.by_ktid.get(ktid, [])) != 1:
            raise SystemExit(f'KTID {ktid:08X} 항목이 하나가 아니다')
        raw = bytes(arc.raw(ktid))
        rec = next((r for r in patch['records'] if r['ktid'] == ktid), None)
        if rec:   # 같은 레이아웃: 앞 결과 위에 덧붙인다
            body = rdb.decompress_entry(bytes(bank[rec['offset']:rec['offset'] + rec['size']]))
        else:
            body = rdb.decompress_entry(raw)
            hdr, entries = read_index((d0002 / 'ScreenLayout.rdb').read_bytes())
            original = next(e for e in entries if entry_ktid(e) == ktid)
            loc = entry_locator(original)
            if loc and loc[2] >= 24:
                raise SystemExit(f'KTID {ktid:08X}는 이미 모드 묶음 {loc[2]}을 가리킨다(다른 모드 소유). 원작 항목에서만 만든다')
    new_body, node_id = add_node(body, a.copy, a.name, a.x, a.y)
    entry = idrk_entry(raw, new_body)
    off = len(bank)
    bank += entry
    if rec:
        rec.update(offset=off, size=len(entry), dsz=len(new_body))
    else:
        patch['records'].append(dict(ktid=ktid, offset=off, size=len(entry), dsz=len(new_body),
                                     original_entry=base64.b64encode(original).decode()))
    patch['nodes'].append(dict(ktid=f'{ktid:08X}', node=node_id, copy_of=a.copy, name=a.name, x=a.x, y=a.y))
    save_patch(out, patch, bytes(bank))
    print(f'노드 추가: {ktid:08X} 노드 {node_id}(0x{node_id:X}) = {a.copy}번 복제, 이름 {a.name}. 묶음 {a.bank}, 기록 {len(patch["records"])}개 → {out}')


def cmd_apply(a):
    d0002, out = game_dir(a.game), Path(a.patch)
    patch = load_patch(out)
    bank_bytes = (out / 'bank.bin').read_bytes()
    if sha(bank_bytes) != patch['bank_sha256']:
        raise SystemExit('bank.bin 해시가 patch.json과 다르다')
    idx_path = d0002 / 'ScreenLayout.rdb'
    hdr, entries = read_index(idx_path.read_bytes())
    target = bank_path(d0002, patch['bank'])
    used = {entry_locator(e)[2] for e in entries if entry_locator(e)}
    if target.exists() and sha(target.read_bytes()) != patch['bank_sha256']:
        raise SystemExit(f'{target.name}이 이미 있고 내용이 다르다(다른 모드 사용 중). 다른 묶음 번호로 다시 build')
    if not target.exists() and patch['bank'] in used:
        raise SystemExit(f'색인이 이미 묶음 {patch["bank"]}을 가리킨다. 다른 번호로 다시 build')
    backup = out / 'backup' / 'ScreenLayout.rdb'
    if not backup.exists():
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(idx_path, backup)
    state_path = out / 'state.json'
    state = json.loads(state_path.read_text(encoding='utf-8')) if state_path.exists() else {'previous': {}}
    applied, skipped = [], []
    for r in patch['records']:
        pos = [i for i, e in enumerate(entries) if entry_ktid(e) == r['ktid']]
        if len(pos) != 1:
            skipped.append(r['ktid'])
            continue
        cur = entries[pos[0]]
        mine = entry_locator(cur) == (r['offset'], r['size'], patch['bank'])
        if not mine and base64.b64encode(cur).decode() != r['original_entry']:
            skipped.append(r['ktid'])
            continue
        if not mine:
            state['previous'][str(r['ktid'])] = base64.b64encode(cur).decode()
        entries[pos[0]] = new_entry(base64.b64decode(r['original_entry']), r['offset'], r['size'], patch['bank'], r['dsz'])
        applied.append(r['ktid'])
    if not applied:
        raise SystemExit('적용한 항목이 없다: ' + ', '.join(f'{k:08X}' for k in skipped))
    if not target.exists():
        shutil.copyfile(out / 'bank.bin', target)
    tmp = idx_path.with_name(idx_path.name + '.tmp')
    tmp.write_bytes(write_index(hdr, entries))
    os.replace(tmp, idx_path)
    state_path.write_text(json.dumps(state, indent=1) + '\n', encoding='utf-8')
    print('적용:', ', '.join(f'{k:08X}' for k in applied), '| 건너뜀(다른 모드가 바꾼 항목):', ', '.join(f'{k:08X}' for k in skipped) or '없음')


def cmd_restore(a):
    d0002, out = game_dir(a.game), Path(a.patch)
    patch = load_patch(out)
    state = json.loads((out / 'state.json').read_text(encoding='utf-8')) if (out / 'state.json').exists() else {'previous': {}}
    idx_path = d0002 / 'ScreenLayout.rdb'
    hdr, entries = read_index(idx_path.read_bytes())
    restored = []
    for r in patch['records']:
        for i, e in enumerate(entries):
            if entry_ktid(e) == r['ktid'] and entry_locator(e) == (r['offset'], r['size'], patch['bank']):
                prev = state['previous'].get(str(r['ktid']), r['original_entry'])
                entries[i] = base64.b64decode(prev)
                restored.append(r['ktid'])
    if restored:
        tmp = idx_path.with_name(idx_path.name + '.tmp')
        tmp.write_bytes(write_index(hdr, entries))
        os.replace(tmp, idx_path)
    target = bank_path(d0002, patch['bank'])
    still = any(entry_locator(e) and entry_locator(e)[2] == patch['bank'] for e in entries)
    if target.exists() and not still and sha(target.read_bytes()) == patch['bank_sha256']:
        target.unlink()
    print('복원:', ', '.join(f'{k:08X}' for k in restored) or '없음', '| 묶음 파일', '남김(아직 사용 중)' if still else '지움')


def cmd_status(a):
    d0002, out = game_dir(a.game), Path(a.patch)
    patch = load_patch(out)
    hdr, entries = read_index((d0002 / 'ScreenLayout.rdb').read_bytes())
    for r in patch['records']:
        cur = [e for e in entries if entry_ktid(e) == r['ktid']]
        loc = entry_locator(cur[0]) if len(cur) == 1 else None
        if loc == (r['offset'], r['size'], patch['bank']):
            s = '적용됨'
        elif cur and base64.b64encode(cur[0]).decode() == r['original_entry']:
            s = '원래 상태(적용 가능)'
        else:
            s = f'다른 값(묶음 {loc[2] if loc else "?"}) — 다른 모드가 바꿈'
        print(f'{r["ktid"]:08X}\t{s}')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build')
    b.add_argument('--layout', required=True, help='논리 이름(예 cmn_footer_re_cn) 또는 0xKTID')
    b.add_argument('--copy', required=True, type=lambda s: int(s, 0), help='복제할 노드 번호(옆 버튼)')
    b.add_argument('--name', required=True, help='새 노드 이름(레이아웃 안에서 겹치지 않게)')
    b.add_argument('--x', type=float)
    b.add_argument('--y', type=float)
    b.add_argument('--bank', required=True, type=int, help='새 묶음 번호(10진). 0~23 원작, 24~31 san14-ai-mod')
    b.add_argument('--allow-bank', action='store_true', help='24~31을 굳이 쓸 때')
    b.add_argument('--out', required=True)
    for name in ('apply', 'restore', 'status'):
        s = sub.add_parser(name)
        s.add_argument('--patch', required=True)
    for s in sub.choices.values():
        s.add_argument('--game', help='게임 폴더(기본: SAN14_GAME 또는 자동 탐색)')
    a = p.parse_args(argv)
    {'build': cmd_build, 'apply': cmd_apply, 'restore': cmd_restore, 'status': cmd_status}[a.cmd](a)
    return 0


if __name__ == '__main__':
    sys.exit(main())
