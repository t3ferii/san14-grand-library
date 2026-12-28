"""rows of choice buttons: a picture of each row with each of its buttons chosen, so that a press in the page can move the mark"""
import copy,hashlib,json
import draw,res
def skin(b): st=b.get('style'); return b.get('skin') or (draw.SKINS[st] if st is not None and 0<=st<len(draw.SKINS) else '')
def groups(s):
    """[[(place in s.hits, button)]]: a row runs from its left piece (_l) to its right piece (_r)"""
    W={}
    for i,h in enumerate(s.hits):
        if h.get('win') is None or h.get('obj') is None or h['src']!='scene' or s.roots[h['win']].get('off'): continue
        b=next((b for b in s.roots[h['win']]['objs'][h['obj']]['buttons'] if (b['id'],b['node'],b['box'][2:])==(h['id'],h['node'],h['box'][2:]) and skin(b).startswith('cmn_btn_radio')),None)
        if b: W.setdefault((h['win'],h['obj'],h['box'][1]),[]).append((i,b))
    out=[]
    for R in W.values():
        g=None
        for i,b in sorted(R,key=lambda q:s.hits[q[0]]['box'][0]):
            if skin(b).endswith('_l'): g=[]
            if g is None: continue
            g.append((i,b))
            if skin(b).endswith('_r'): out.append(g); g=None
    return [g for g in out if len(g)>1]
def area(s,G):
    """the place of every row, with room for the gold rim; two rows that touch part at the middle. Whole pixels of the picture (3 of the game are 2 of it)"""
    A=[]
    for g in G:
        B=[s.hits[i]['box'] for i,_ in g]; A.append([min(b[0] for b in B)-6,min(b[1] for b in B)-6,max(b[0]+b[2] for b in B)+6,max(b[1]+b[3] for b in B)+6])
    C=copy.deepcopy(A)
    for i,a in enumerate(A):
        for b in A:
            if b is not a and a[0]<b[2] and b[0]<a[2] and a[1]<b[1]<a[3]: C[i][3]=min(C[i][3],(a[3]+b[1])//2)
            if b is not a and a[0]<b[2] and b[0]<a[2] and b[1]<a[1]<b[3]: C[i][1]=max(C[i][1],(b[3]+a[1])//2)
    return [[max(0,-(-v//3)*3) if k<2 else v//3*3 for k,v in enumerate(c)] for c in C]
def cut(s,f,h,look):
    """write the pictures of the rows of a screen beside its picture f; h: the mark of what the picture was made from"""
    j=f.with_name(f.stem+'_r.json'); G=groups(s)
    if not G: j.unlink(missing_ok=True); return 0
    h=hashlib.md5((h+(res.ROOT/'tools/ui_explorer/radio.py').read_text(encoding='utf-8')+repr([[i for i,_ in g] for g in G])).encode()).hexdigest()[:12]
    if j.exists() and json.loads(j.read_text(encoding='utf-8'))['h']==h: return 0
    A=area(s,G); was=[[b.get('state') for _,b in g] for g in G]; out=[dict(b=[a[0],a[1],a[2]-a[0],a[3]-a[1]],h=[i for i,_ in g],on=next((n for n,(_,b) in enumerate(g) if b.get('state')==2),-1),f=[]) for a,g in zip(A,G)]
    try:
        for n in range(max(map(len,G))):
            for g,w in zip(G,was):
                for k,((_,b),v) in enumerate(zip(g,w)):
                    if v in(None,0,2): b['state']=2 if k==n else 0
            img=look(s)[0]
            for q,(a,g) in enumerate(zip(A,G)):
                if n<len(g): p=f.with_name('%s_r%d_%d.webp'%(f.stem,q,n)); img.crop([v//3*2 for v in a]).save(p,quality=88,method=3); out[q]['f'].append(p.name)
    finally:
        for g,w in zip(G,was):
            for (_,b),v in zip(g,w): b['state']=v
    for o,w in zip(out,was): o['off']=[k for k,v in enumerate(w) if v not in(None,0,2)]
    j.write_text(json.dumps(dict(h=h,g=out)),encoding='utf-8'); return 1
