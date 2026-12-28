"""The strategy screen's information menu. Three pages (자신세력, 전세력, 기타) share the same eleven buttons: 903420 writes other words on them, and each opens a list of its own.
A list is the one the original titles <word>일람; where several functions make one, the recorded number of tabs decides."""
import collections,copy,re
import lists
K='11_01_00_info_menu_pk_cn'; PAGE=[0x50c,0x598,0x563]; TAB=[2,6,10]; IDS=[0x14,0x18,0x1c,0x20,0x24,0x28,0x2c,0x30,0x34,0x38,0x3c]
WORDS=[[0x1fd,0x207,0x1fe,0x202,0x211,0x41d,0x224,0x69a,0x2e1,0xad,0x7f],[0x1fd,0x207,0x1fe,0x202,0x211,0x41d,0x224,0x246,0x2e1,0xad,0xd0],[0x23d,0x234,0x244,0x22b,0x241,0x21c,0x20a,0x21b,0x8b,0x829,0x821]]   # 903420, by +0x180
TITLE={0x821:'공로랭크',0x829:'방책'}   # the titles the original writes on the lists, where they are not the button's word and 일람; every link the recording has was checked against the titles of the functions it called
STATE={0x69a:'CInfoBelongingsState',0x7f:'CChronologyState',0xd0:'CInfoDestinyState'}
key=lambda c: K if not c else '%s#tab%d'%(K,c+1)
turns=lambda p: p['id'] in TAB and p['chain'] and p['chain'][0]==K
def paged(presses):
    """notes at each press of the recording which page of the menu was open (events.py)"""
    page=0; last=None
    for p in presses:
        p['pg']=None
        if p['s']!=last: page=0; last=p['s']
        if p['to']==K: page=0
        if p['screen']==K: p['pg']=page; page=TAB.index(p['id']) if turns(p) else page
def pages(screens,presses,B):
    officer(screens,B)
    if K not in screens: return
    s=screens[K]; went=collections.defaultdict(collections.Counter)
    for p in presses:
        if p['screen']!=K: continue
        page=p['pg'] or 0; p['screen']=key(page)
        if p['to'] and not turns(p): went[page,p['id']][p['to']]+=1
    for c in range(3):
        v=s if c==0 else copy.deepcopy(s); o=next(r for r in v.roots if r['name']==K)['objs'][0]
        for b in o['buttons']:
            if b['id'] in IDS: b['texts']={**b['texts'],16:B.msg(WORDS[c][IDS.index(b['id'])])}
            if b['id'] in TAB: b.update(state=2 if TAB.index(b['id'])==c else 0,text=B.msg(PAGE[TAB.index(b['id'])]),texts={},colors={})
        if c: v.key=key(c); v.tab=B.msg(PAGE[c]); v.synthetic=True; screens[v.key]=v
    s.info={}   # (page, id) -> screen
    for c in range(3):
        for i,m in zip(IDS,WORDS[c]):
            w=B.msg(m); got=went.get((c,i)); a=got.most_common(1)[0][0] if got else None; st='state_'+STATE.get(m,'')
            if st in screens: s.info[c,i]=st; screens[st].title=w; continue
            n=int(a[5:-4]) if a and a.startswith('list_') and a.endswith('tabs') else None
            if a and not a.startswith('list_'): s.info[c,i]=a; continue   # 자신세력 · 세력: the window about the player's own force, no list
            T=[q for q in screens.values() if q.key.startswith('list_') and getattr(q,'list',None) and re.sub(r' · \d+$','',q.title or '')==TITLE.get(m,w+'일람') and (n is None or lists.shown(q.list['use'][0])==n)]   # made by the original's own function
            if not T: s.info[c,i]=table(screens,B,c,i,w,n,a,TITLE.get(m,w+'일람')) or a; continue
            v=min(T,key=lambda q:q.key); s.info[c,i]=v.key
            if a: v.like=a
def table(screens,B,c,i,w,n,a,title):
    """no function of its own was run: the table whose first column head is the button's word, in the frame of the neighbours' window"""
    T=[q for q in lists.every() if lists.word(q[3][q[1][0][0][0]]['msg'])==w and (n is None or lists.shown(q)==n)]; f=next((q for q in screens.values() if q.title=='외국기술일람'),None)
    if not T or not f: return None
    T.sort(key=lambda q:(lists.word(q[1][0][1])=='기본',-len(q[1])))   # the lists of this menu open on 상태 or 특징; those that begin with 기본 are for choosing
    v=copy.deepcopy(f); v.key='info_%d_%d'%(c,i); v.title=title; v.empty=[]; v.states=[]; v.seen=0; v.synthetic=True
    if a: v.like=a
    for r in v.roots:
        if r['name'].startswith('cmn_header'): r['objs'][0]['texts'].update({k:v.title for k,t in r['objs'][0]['texts'].items() if t})
    lists.rebuild(v,[],0,(T[0],'title'+(' %d alike'%len(T) if len(T)>1 else ''))); screens[v.key]=v; return v.key
OFFICER='11_01_02_00_info_busho0_cn'; PAGES=((0x8E1070,'기본'),(0x8E1EF0,'능력'),(0x8E3000,'열전'))   # the three pages of the window about an officer; the words are those of its tabs (66CD10)
def officer(screens,B):
    """the window about an officer: the frame of the same window in 66CD10 (a prisoner's), with the pages the recorded one has"""
    s=screens.get(OFFICER); at=lambda f: next((q['objects'] for q in B.SC if q['f']=='%X'%f),None); F=at(0x66CD10)
    if not s or not F or not all(at(f) for f,_ in PAGES): return
    page=lambda k: re.match(r'11_01_02_0\d_info_shogu_busy?h?o\d',k['layout'])
    for n,(f,word) in enumerate(PAGES):
        O=B.copy(F,0); gone=set()
        for i,k in enumerate(O):
            if page(k) or k['parent'] in gone: gone.add(i)
        keep=[i for i in range(len(O)) if i not in gone]; to={i:j for j,i in enumerate(keep)}; objs=[O[i] for i in keep]
        for k in objs: k['parent']=to.get(k['parent']); 
        for k in objs:
            if k['layout']=='cmn_btn_clm_pk': k['texts']={x:'무장' if t=='포로' else t for x,t in k['texts'].items()}   # the list there is one of prisoners
        objs[0]['show']=1; base=len(objs)
        for i,k in enumerate(B.copy(at(f),0)):
            k['parent']=0 if i==0 else k['parent']+base
            if i==0: k['node']=None; k['box'][:2]=[0,50]; k.update(show=1,gone=0); k.pop('pile',None)
            objs.append(k)
        v=s if n==0 else copy.deepcopy(s); v.roots=[r for r in v.roots if r['name'].startswith(('cmn_footer','cmn_header'))]; v.roots.insert(0,dict(name='00_03_00_list_re',objs=objs,fn='66CD10',count=1,moved='scene'))
        import extra; extra.chosen(objs,n); v.title='무장상세'
        for r in v.roots:
            if r['name'].startswith('cmn_header'): r['objs'][0]['texts'][2]=v.title
            if r['name'].startswith('cmn_footer'): r['objs']=B.copy(at(0x8DF380),next(i for i,k in enumerate(at(0x8DF380)) if k['layout'].startswith('cmn_footer')))[:1]   # the bottom bar of the window about a city: 뒤로
            r['objs'][0].update(show=1,gone=0); r['objs'][0].pop('pile',None)
        if n: v.key='%s#tab%d'%(OFFICER,n+1); v.tab=word; v.seen=0; v.empty=[]; v.loose={}; v.synthetic=True; screens[v.key]=v
def links(screens):
    for n in range(3):
        for h in getattr(screens.get(OFFICER if not n else '%s#tab%d'%(OFFICER,n+1)),'hits',()):
            if (h['layout'] or '').startswith('cmn_btn_tab') and h['id'] in(0,1,2): h['guess']=[OFFICER if not h['id'] else '%s#tab%d'%(OFFICER,h['id']+1)] if h['id']!=n else []; h.pop('to',None)
    s=screens.get(K)
    if not s or not hasattr(s,'info'): return
    for c in range(3):
        for h in screens[key(c)].hits:
            if h['id'] in TAB: h['guess']=[key(TAB.index(h['id']))] if h['id']!=TAB[c] else []; h.pop('to',None)
            t=s.info.get((c,h['id']))
            if t: n=sum((h.pop('to',None) or {}).values()); h.update(to=collections.Counter({t:n})) if n else h.update(guess=[t])
    about={w:next((k for k in screens if k.startswith(x)),None) for w,x in(('세력','11_01_01_00_'),('무장','11_01_02_00_'),('도시','11_01_03_00_'),('지역','11_01_05_00_'))}
    for k in {k.split('#')[0] for k in s.info.values() if k}:   # a row opens the window about it (recorded for the officers, taken over for the others)
        for q in [q for q in screens if q.split('#tab')[0]==k]:
            t=about.get(re.sub(r'일람.*$','',screens[k].title or ''))
            for h in screens[q].hits:
                if t and h.get('part')=='row' and not h.get('to'): h['guess']=[t]
    for k,v in screens.items():
        a=screens.get(getattr(v,'like',None))
        if a and '#tab' not in k:
            for h in v.hits:
                q=next((q for q in a.hits if (q['id'],q['node'],q['box'])==(h['id'],h['node'],h['box'])),None)
                if q and h.get('part')!='tab':
                    for f in('to','back','seen','fn'):
                        if f in q: h[f]=copy.copy(q[f])
