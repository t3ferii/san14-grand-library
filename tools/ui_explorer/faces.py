"""Portraits: the files draw a stand-in at every face node (dummy_face…, face_0001…). The game puts the person's own picture there (932DD0, kind 10 = face_<number>_ctr; the talk figure takes _a _b _c).
Who stands there is game data, so the drawing uses well-known people: the names written on the same window first, then a fixed cast. The number comes from the scenario's person table."""
import functools,re
import res,draw
from origlib import scenario
CAST='유비 관우 장비 제갈량 조운 마초 황충 위연 방통 법정 강유 마량 조조 하후돈 장료 순욱 손권 주유 여몽 육손 원소 안량 문추 여포'.split()
RULERS='조조 원소 유비 손책 유표 유장 마등 장로 여포 원술 공손찬 유요 엄백호 장수'.split()
FACE=re.compile(r'(win_)?dummy_face(?!_unique|_d)'); PART=re.compile(r'face_\d{4}_w_\d+x\d+_a_\d+_([abc])(_\w+)?$')
@functools.lru_cache(1)
def numbers():
    out={}
    for i in (7,3,5,9,1):   # a name's number is the same in every scenario; later ones only fill the gaps
        s=scenario.load_scenario(i)
        for g in s.generals(): c=g['courtesy']; out.setdefault(g['name'][:-len(c)] if c and g['name'].endswith(c) else g['name'],g['face'])   # the table's name carries the courtesy name at its end
    return out
def picture(name,part='ctr'): n=numbers().get(name); p='face_%04d_%s'%(n,part) if n is not None else None; return p if p and p in res.IDX else None
@functools.lru_cache(None)
def spots(layout):
    L=res.layout(layout); return [(x['id'],'ctr') for x in L['nodes'] if x['size'] in(0x90,0x2e0) and FACE.match(x['name'])]+[(x['id'],m[1]) for x in L['nodes'] if x['size'] in(0x90,0x2e0) and (m:=PART.match(x['name']))] if L else []
def words(o): return [str(t) for t in list((o.get('texts') or {}).values())+[o.get('text')]+[b.get('text') for b in o['buttons']]+[c[0] for b in o['buttons'] for c in b.get('cells',())] if t]
def cast(screens):
    n=0
    for k,s in screens.items():
        O=[o for r in s.roots for o in r['objs']]; said=[]
        for o in O:
            for t in words(o):
                t=draw.plain(t).strip()
                if t in CAST and t not in said: said.append(t)
        order=(RULERS if any(r['name'].startswith('02_03_01_seiryoku') for r in s.roots) else said+[c for c in CAST if c not in said]); i=0; big=list(said)   # the large portrait takes the name before the small ones of the list do
        named={}   # a large portrait with a name plate beside it in the same page: that name
        for r in s.roots:
            for o in r['objs']:
                if o['parent'] is not None and any(p!='ctr' for _,p in spots(o['layout'])):
                    N=[t for q in r['objs'] if q is not o and q['parent']==o['parent'] for t in (re.sub(r'\(.*','',draw.plain(x)).strip() for x in words(q)) if t in numbers()]
                    if len(set(N))==1: named[id(o)]=N[0]
        for o in O:
            for b in o['buttons']:   # the strip of rulers: every round button holds one face
                if b.get('skin')=='02_03_01_seiryoku_sel_offset_00' and not str((b.get('pics') or {}).get(4,'')).startswith('face_'):
                    p=picture(order[i%len(order)]); i+=1
                    if p: b['pics']={4:p}; n+=1
            S=spots(o['layout'])
            if not S: continue
            one=any(p!='ctr' for _,p in S); who=big.pop(0) if one and big and not any(n in(o.get('pics') or {}) for n,_ in S) else order[i%len(order)]
            if one: who=named.get(id(o),who)
            for node,part in S:
                p=picture(who if one else order[i%len(order)],part)
                if p and node not in (o.get('pics') or {}): o['pics']={**(o.get('pics') or {}),node:p}; n+=1
                if not one: i+=1
            i+=one
    return n
