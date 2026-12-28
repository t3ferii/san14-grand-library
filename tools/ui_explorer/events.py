"""What was learned from the recorded play, as facts alone (events.json): which windows stand together on a screen and which code opened them, and what a press on a
button opened or closed. No time, no order, no address of memory, no name or value of the game that was played. build.py reads this file, not the recording.
  events.py make    from the recording (only where it lies) -> events.json"""
import collections,json,re,sys
from pathlib import Path
AT=Path(__file__).resolve().parent/'events.json'
KEEP=('ord','box','id','button','ctl','chain','handler','screen','top','to','back','mod','shift','free','s','pg','mg','later')
def handler(h): return '>'.join(w if w.startswith('r') or not w.strip('0') else '-' for w in h.split('>')) if h else h   # r..: inside the game's code. The rest lay in memory
def pack(P):
    """the same press once, with the places inside the button it landed on; [facts, [x, y, times], ..]"""
    G=collections.OrderedDict()
    for p in P:
        q={k:p[k] for k in KEEP if p.get(k) is not None and p[k] is not False}; q['handler']=handler(p.get('handler')); k=json.dumps(q,sort_keys=True,ensure_ascii=False); G.setdefault(k,(q,collections.Counter()))[1][tuple(p['at'])]+=1
    return [[q,*([*a,n] for a,n in sorted(C.items()))] for _,(q,C) in sorted(G.items())]
def unpack(L):
    out=[]
    for q,*at in L:
        for x,y,n in at:
            for _ in range(n): p=dict.fromkeys(KEEP); p.update(back=False,mod=False,ord=0,at=(x,y)); p.update(q); p['box']=tuple(p['box']); out.append(p)
    return out
def save(screens,presses,later):
    S=[dict(key=s.key,seen=s.seen,states=s.states,filter=getattr(s,'filter',0),wins=[dict(name=w['name'],count=w['count'],fns=sorted('%X'%f for f in w['fns'] if f),kids=dict(w['kids'])) for w in s.wins]) for s in screens.values()]
    rows=lambda L:'[\n'+',\n'.join(json.dumps(x,ensure_ascii=False,separators=(',',':')) for x in L)+']'
    AT.write_text('{"screens":%s,\n"presses":%s,\n"later":%s}\n'%(rows(S),rows(pack(presses)),rows(pack(later))),encoding='utf-8',newline='\n')
def load(Screen):
    J=json.loads(AT.read_text(encoding='utf-8')); out=collections.OrderedDict()
    for q in J['screens']:
        s=out[q['key']]=Screen(q['key']); s.seen=q['seen']; s.states=q['states']; s.filter=q['filter']
        s.wins=[dict(name=w['name'],count=w['count'],fns={int(f,16) for f in w['fns']},kids=collections.Counter(w['kids']),objs=[]) for w in q['wins']]
    return out,unpack(J['presses']),unpack(J['later'])
def save_facts(F):
    """what followed what (page.learn), as counts"""
    L={k:sorted(([a,sorted(([b,n] for b,n in c.items()),key=str)] if isinstance(c,dict) else [a,c] for a,c in F[k].items()),key=str) for k in F}
    J=AT.read_text(encoding='utf-8'); assert J.endswith(']}\n'); AT.write_text(J[:-2]+',\n"flow":'+json.dumps(L,ensure_ascii=False,separators=(',',':')).replace('],[[','],\n[[')+'}\n',encoding='utf-8',newline='\n')
def facts():
    back=lambda v: tuple(map(back,v)) if isinstance(v,list) else v; out={}
    for k,L in json.loads(AT.read_text(encoding='utf-8'))['flow'].items():
        out[k]={a:t for a,t in L} if k=='yes' else collections.Counter({back(a):n for a,n in L}) if k=='U' else collections.defaultdict(collections.Counter,{back(a):collections.Counter({back(b):n for b,n in c}) for a,c in L})
    return out
if __name__=='__main__' and sys.argv[1:]==['make']:
    import build,page,pickle,res; build.main(['save']); __import__('__main__').Screen=build.Screen; save_facts(page.learn(pickle.loads((res.OUT/'model.pkl').read_bytes())[1])); print(AT.stat().st_size,'bytes')
