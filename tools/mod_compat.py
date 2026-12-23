"""모드 선언 파일(*.san14mod.json)을 검사하고 서로 비교한다. 모드를 설치하거나 실행하지 않는다. 표준 라이브러리만 쓴다.

  python tools/mod_compat.py 내모드.san14mod.json                       양식이 맞는지 검사
  python tools/mod_compat.py 내모드.san14mod.json 상대모드.san14mod.json   서로 비교
  --json  기계가 읽는 출력

규격: docs/MOD_MANIFEST.md (schema 2). 옛 schema 1 파일도 읽는다.
종료 값: 파일 하나면 0 양식이 맞음, 2 양식 오류. 둘 이상이면 0 선언된 충돌 없음, 1 충돌, 2 양식 오류, 3 충돌은 없지만 일부만 적은 선언이 있어 판정할 수 없음."""
from __future__ import annotations
import argparse
import json
from pathlib import Path, PurePosixPath
import re
import sys


def number(value):
    return int(value, 16) if isinstance(value, str) else int(value)


KINDS = {'code': '코드', 'call': 'call 명령', 'vtable': 'vtable 칸', 'data': '데이터', 'runtime': '실행 중에 정해지는 자리'}
POLICIES = {'chain': '이어 부름', 'yield': '비켜섬', 'exclusive': '혼자 씀'}
LABELS = {
    'duplicate_id': '같은 id', 'missing_dependency': '필요한 모드 없음', 'declared_conflict': '함께 쓸 수 없다고 선언함',
    'missing_api': '필요한 API 없음', 'dependency_cycle': '의존이 돌고 돎', 'different_game_build': '게임 판이 달라 주소를 비교할 수 없음',
    'file_collision': '같은 파일', 'ui_collision': '같은 화면 id', 'resource_collision': '같은 공유 자원', 'api_collision': '같은 API 이름',
    'file_resource': '한쪽은 파일 전체를, 다른 쪽은 그 일부를 바꿈', 'setting_collision': '같은 설정 키', 'hook_overlap': '같은 자리를 고침', 'hook_16byte_block': '같은 16바이트 블록',
    'hook_chain': '같은 자리, 둘 다 이어 부름: 순서와 결과를 확인할 것', 'hook_yield': '같은 자리: 비켜서는 쪽 기능이 꺼질 수 있음',
    'incomplete': '일부만 적은 선언: 적지 않은 충돌이 더 있을 수 있음', 'runtime_hooks': '주소로 비교하지 못한 훅',
}
# schema 2: key -> required. Any other key is an error (a misspelt "hook" would otherwise read as "no hooks"); own keys start with "x-".
TOP2 = {'schema': True, 'id': True, 'name': True, 'version': True, 'game': True, 'complete': True, 'files': True, 'hooks': True,
        '$schema': False, 'homepage': False, 'depends': False, 'conflicts': False, 'provides': False, 'uses': False, 'settings': False,
        'ui': False, 'resources': False, 'off_behavior': False, 'uninstall': False, 'notes': False}
GAME2 = {'exe': True, 'steam_build': True}
HOOK2 = {'kind': True, 'policy': True, 'feature': True, 'rva': False, 'length': False, 'where': False, 'guard': False, 'note': False}
IMAGE_BASE = 0x140000000


def keys2(what, d, allowed):
    if not isinstance(d, dict): raise ValueError(f'{what}: 객체 {{...}}여야 한다')
    unknown = [k for k in d if k not in allowed and not k.startswith('x-')]
    if unknown: raise ValueError(f'{what}: 모르는 항목 {", ".join(unknown)} (쓸 수 있는 항목: {", ".join(allowed)}. 직접 만든 항목은 x-로 시작)')
    missing = [k for k, need in allowed.items() if need and k not in d]
    if missing: raise ValueError(f'{what}: 빠진 항목 {", ".join(missing)} (없으면 빈 목록 []을 적는다)')


def validate_hook2(n, h):
    what = f'hooks {n}번째'
    keys2(what, h, HOOK2)
    if h['kind'] not in KINDS: raise ValueError(f'{what}: kind는 {", ".join(KINDS)} 중 하나')
    if h['policy'] not in POLICIES: raise ValueError(f'{what}: policy는 {", ".join(POLICIES)} 중 하나')
    if not isinstance(h['feature'], str) or not h['feature'].strip(): raise ValueError(f'{what}: feature(어느 기능의 훅인지)가 비었다')
    if h['kind'] == 'runtime':
        if not isinstance(h.get('where'), str) or not h['where'].strip() or 'rva' in h:
            raise ValueError(f'{what}: runtime은 rva 대신 where(어디인지 글로)를 적는다')
        return
    if 'where' in h: raise ValueError(f'{what}: where는 kind가 runtime일 때만 쓴다')
    if not isinstance(h.get('rva'), str) or not re.fullmatch('0x[0-9A-Fa-f]{1,16}', h['rva']):
        raise ValueError(f'{what}: rva는 "0x1EC890"처럼 따옴표 안의 16진수')
    rva = int(h['rva'], 16)
    if rva >= IMAGE_BASE: raise ValueError(f'{what}: {h["rva"]}는 실행 주소다. 게임 모듈의 시작 주소를 뺀 값을 적는다(기본값이면 0x{rva - IMAGE_BASE:X})')
    if not 0x1000 <= rva <= 0x7FFFFFFF: raise ValueError(f'{what}: rva {h["rva"]}가 범위를 벗어났다')
    if type(h.get('length')) is not int or not 1 <= h['length'] <= 4096: raise ValueError(f'{what}: length는 실제로 바꾸는 바이트 수(1~4096)')
    if h['kind'] == 'vtable' and (rva % 8 or h['length'] % 8): raise ValueError(f'{what}: vtable은 칸의 주소(8의 배수)와 길이 8을 적는다')
    if h['kind'] == 'data' and h['policy'] == 'chain': raise ValueError(f'{what}: data는 이어 부를 함수가 없으므로 chain이 아니다')


def validate2(m):
    keys2('맨 위', m, TOP2)
    for k in ('id', 'name', 'version'):
        if not isinstance(m[k], str) or not m[k].strip(): raise ValueError(f'{k}가 비었다')
    if not re.fullmatch('[a-z0-9][a-z0-9-]*([.][a-z0-9-]+)+', m['id']): raise ValueError('id는 "제작자.모드이름"처럼 영문 소문자·숫자·-·.로 적는다')
    keys2('game', m['game'], GAME2)
    if not isinstance(m['game']['exe'], str) or not m['game']['exe'].lower().endswith('.exe'): raise ValueError('game.exe는 게임 실행 파일 이름')
    if not isinstance(m['game']['steam_build'], str) or not re.fullmatch('[0-9]{6,}', m['game']['steam_build']):
        raise ValueError('game.steam_build는 "25953386"처럼 따옴표 안의 Steam 빌드 번호')
    if type(m['complete']) is not bool: raise ValueError('complete는 true(모두 적음) 또는 false(일부만 적음)')
    if not isinstance(m['hooks'], list): raise ValueError('hooks는 목록 [...]')
    for n, h in enumerate(m['hooks'], 1): validate_hook2(n, h)


def validate(m):
    if not isinstance(m, dict): raise ValueError('파일 전체가 객체 {...}여야 한다')
    if m.get('schema') == 2:
        validate2(m)
        validate_common(m)
        return
    if m.get('schema') != 1 or not re.fullmatch('[a-z0-9][a-z0-9.-]*', m.get('id', '')):
        raise ValueError('schema=1 and a lowercase namespaced id required')
    if not isinstance(m.get('version'), str) or not m['version']:
        raise ValueError('version required')
    if not isinstance(m.get('game'), dict) or m['game'].get('exe') != 'SAN14CE_KO.exe':
        raise ValueError('game.exe must be SAN14CE_KO.exe')
    if not re.fullmatch('[0-9a-f]{64}', m['game'].get('unpacked_sha256', '')):
        raise ValueError('game.unpacked_sha256 required')
    validate_common(m)
    for hook in m.get('hooks', []):
        if not isinstance(hook, dict) or hook.get('kind') not in ('code', 'vtable', 'call'):
            raise ValueError('hook.kind must be code, vtable or call')
        if not 0 < number(hook.get('rva', 0)) <= 0xFFFFFFFF or type(hook.get('length')) is not int or not 1 <= hook['length'] <= 4096:
            raise ValueError('Positive hook RVA and length required')
        if not isinstance(hook.get('guard'), str) or not hook['guard'].strip():
            raise ValueError('Original bytes/value guard evidence required')
        if hook.get('on_mismatch') != 'disable_feature':
            raise ValueError('Hook mismatch must disable_feature')


def validate_common(m):
    for name in ('depends', 'conflicts', 'provides', 'uses', 'hooks', 'files', 'settings', 'ui', 'resources'):
        if not isinstance(m.get(name, []), list):
            raise ValueError(f'{name} must be an array')
    for name in ('depends', 'conflicts', 'provides', 'uses'):
        if not all(isinstance(s, str) and s for s in m.get(name, [])):
            raise ValueError(f'{name} entries must be nonempty strings')
    for f in m.get('files', []):
        if not isinstance(f, str) or not f: raise ValueError('file path must be a nonempty string')
        p = PurePosixPath(f.replace('\\', '/'))
        if p.is_absolute() or '..' in p.parts or ':' in f:
            raise ValueError(f'Unsafe installation path: {f}')
        if p.name.casefold() in ('san14ce_ko.exe',) or p.parts[0].casefold() in ('saves', 'save', 'backup'):
            raise ValueError('Original EXE/save/backup ownership forbidden')
    for s in m.get('settings', []):
        if not isinstance(s, dict) or any(not isinstance(s.get(k), str) or not s[k] for k in ('file', 'section', 'key')):
            raise ValueError('Each setting requires file, section and key')
    for name in ('ui', 'resources'):
        if not all(isinstance(s, str) and s for s in m.get(name, [])):
            raise ValueError(f'{name} entries must be globally namespaced strings')


def build_of(m):
    """The game build a manifest is written for: the Steam build id, for schema 1 looked up from the hash in tools/builds.json."""
    if m['schema'] == 2: return m['game']['steam_build'], m['game']['exe'].casefold()
    builds = json.loads((Path(__file__).parent / 'builds.json').read_text(encoding='utf-8'))['builds']
    sha = m['game']['unpacked_sha256']
    return next((b for b, x in builds.items() if x['unpacked_sha256'] == sha), sha), m['game']['exe'].casefold()


def spans(m):
    """hooks as (start, end, kind, policy, feature); a schema 1 hook says nothing about sharing its place -> exclusive"""
    return sorted((number(h['rva']), number(h['rva']) + h['length'], h['kind'], h.get('policy', 'exclusive'), h.get('feature', ''))
                  for h in m.get('hooks', []) if h['kind'] != 'runtime')


def verdict(same, p, q):
    if p == q == 'chain' and same: return 'warning', 'hook_chain'
    if 'exclusive' in (p, q) or p == q == 'chain': return 'error', 'hook_overlap'
    return 'warning', 'hook_yield'


def compare(manifests):
    issues = []
    ids = [m['id'] for m in manifests]
    def emit(level, a, b, kind, detail):
        issues.append({'level': level, 'mods': [a, b] if b else [a], 'kind': kind, 'detail': detail})
    for mid in sorted(set(ids)):
        if ids.count(mid) > 1: emit('error', mid, None, 'duplicate_id', 'Duplicate mod id')
    known = set(ids)
    graph = {m['id']: m.get('depends', []) for m in manifests}
    for m in manifests:
        for dep in m.get('depends', []):
            if dep not in known: emit('error', m['id'], dep, 'missing_dependency', dep)
        for other in m.get('conflicts', []):
            if other in known: emit('error', m['id'], other, 'declared_conflict', other)
        for api in m.get('uses', []):
            if not any(api in p.get('provides', []) for p in manifests):
                emit('error', m['id'], None, 'missing_api', api)
    done, active = set(), set()
    def visit(mid):
        if mid in active:
            emit('error', mid, None, 'dependency_cycle', mid); return
        if mid in done: return
        active.add(mid)
        for dep in graph.get(mid, []):
            if dep in graph: visit(dep)
        active.remove(mid); done.add(mid)
    for mid in ids: visit(mid)
    for i, a in enumerate(manifests):
        for b in manifests[i+1:]:
            aid, bid = a['id'], b['id']
            same_build = build_of(a) == build_of(b)
            if not same_build: emit('error', aid, bid, 'different_game_build', 'RVA comparison unavailable across builds')
            for field, kind in (('files', 'file_collision'), ('ui', 'ui_collision'), ('resources', 'resource_collision'), ('provides', 'api_collision')):
                overlap = {s.replace('\\', '/').casefold() for s in a.get(field, [])} & {s.replace('\\', '/').casefold() for s in b.get(field, [])}
                for value in sorted(overlap): emit('error', aid, bid, kind, value)
            for x, y in ((a, b), (b, a)):              # one replaces the whole file, the other changes a part of it
                whole = {f.replace('\\', '/').casefold() for f in x.get('files', [])}
                for value in sorted({r.replace('\\', '/').casefold() for r in y.get('resources', [])}):
                    if value.split(':')[0] in whole: emit('error', x['id'], y['id'], 'file_resource', value)
            def settings(m):
                return {(s['file'].replace('\\', '/').casefold(), s['section'].casefold(), s['key'].casefold()) for s in m.get('settings', [])}
            for value in sorted(settings(a) & settings(b)): emit('error', aid, bid, 'setting_collision', '/'.join(value))
            if not same_build: continue
            who = lambda feature, policy: f'{feature or "?"}({POLICIES[policy]})'
            others = spans(b)
            for x, xe, k, p, f in spans(a):
                for y, ye, k2, q, g in others:
                    if x < ye and y < xe:
                        level, kind = verdict((x, xe, k) == (y, ye, k2), p, q)
                        emit(level, aid, bid, kind, f'0x{x:X}..0x{xe:X} {who(f, p)} / 0x{y:X}..0x{ye:X} {who(g, q)}')
                    elif x//16 <= (ye-1)//16 and y//16 <= (xe-1)//16:
                        emit('warning', aid, bid, 'hook_16byte_block', f'0x{x:X} {who(f, p)} / 0x{y:X} {who(g, q)}')
            for h in (h for h in a.get('hooks', []) if h['kind'] == 'runtime'):
                for o in (o for o in b.get('hooks', []) if o['kind'] == 'runtime'):
                    if h['where'].casefold().split() == o['where'].casefold().split():
                        level, kind = verdict(True, h['policy'], o['policy'])
                        emit(level, aid, bid, kind, f'{h["where"]} {who(h["feature"], h["policy"])} / {who(o["feature"], o["policy"])}')
    for m in manifests:
        if m['schema'] == 2 and not m['complete']: emit('unknown', m['id'], None, 'incomplete', m['id'])
        n = sum(h['kind'] == 'runtime' for h in m.get('hooks', []))
        if n and len(manifests) > 1: emit('info', m['id'], None, 'runtime_hooks', f'{n}개. 자리 이름(where)이 같은 것만 찾는다')
    return issues


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('manifests', nargs='+', type=Path); p.add_argument('--json', action='store_true')
    args = p.parse_args()
    try:
        manifests = [json.loads(x.read_text(encoding='utf-8-sig')) for x in args.manifests]
        for path, m in zip(args.manifests, manifests):
            try: validate(m)
            except (ValueError, KeyError, TypeError) as e: raise ValueError(f'{path.name}: {e}') from e
        issues = compare(manifests) if len(manifests) > 1 else []      # one file: only the form, its needs are judged against other mods
    except (ValueError, KeyError, OSError, TypeError) as e:
        print(f'양식 오류: {e}', file=sys.stderr); return 2
    if args.json: print(json.dumps(issues, ensure_ascii=False, indent=2))
    else:
        level = {'error': '충돌', 'warning': '확인 필요', 'unknown': '판정 불가', 'info': '참고'}
        for x in issues: print(f'[{level[x["level"]]}] {" + ".join(x["mods"])}: {LABELS[x["kind"]]}: {x["detail"]}')
        count = lambda name: sum(x['level'] == name for x in issues)
        if len(manifests) == 1:
            m = manifests[0]
            print(f'양식이 맞다: 훅 {len(m.get("hooks", []))}개, 파일 {len(m.get("files", []))}개' + ('' if m.get('complete', True) else ' (일부만 적었다고 표시함)'))
        else: print(f'충돌 {count("error")}개, 확인 필요 {count("warning")}개. 적은 내용만 비교했다. 게임에서 함께 되는지는 따로 확인해야 한다.')
    if any(x['level'] == 'error' for x in issues): return 1
    return 3 if any(x['level'] == 'unknown' for x in issues) else 0


if __name__ == '__main__':
    raise SystemExit(main())
