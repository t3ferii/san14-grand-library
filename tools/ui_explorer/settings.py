"""Rows of the two scenario setting windows. The game makes them in a loop from words in the code: 5F4470 (normal, 623900 one row, five pages) and 5F60D0 (expert, table +0x8D0,
59E150 rows a page; 658DF0 hands the page's rows to the list 588620). The words' numbers below were read out of the two functions; which choice is lit is the player's setting, here the standard one."""
import collections,copy
import res
NEW,CN='02_03_06_setup_scenario_new_cn','02_03_06_setup_scenario_cn'
L1,L2,SL='02_03_02_setup_offset_04_lock1','02_03_02_setup_offset_04_lock2','02_03_02_setup_offset_10_cn'
NORMAL=[[(0x4c2,0xd,5),(0x4c3,0x19,2),(0x4c4,0x21,3),(0x1b,0x24,2),(0x3fd,0x26,4),(0x4c5,0x15,4),(0x4c6,0x12,3),(0x4c7,0x1d,2),(0x4c8,0x1f,2)],
 [(0x6c9,0x2a,2),(0x6ca,0x2c,2),(0x6cb,0x2e,2),(0x6cc,0x30,3),(0x6cd,0x33,3),(0x6ce,0x36,2),(0x6cf,0x38,2)],
 [(0x6d8,0x3a,2),(0x6d9,0x3c,2),(0x6da,0x3e,2),(0x6db,0x40,3),(0x6dc,0x43,2),(0x6dd,0x45,2),(0x6de,0x47,2)],
 [(0x7ee,0x49,2),(0x7ef,0x4b,2),(0x7f0,0x4d,2),(0x7f1,0x4f,2),(0x7f2,0x51,3),(0x7f3,0x54,2),(0x7f4,0x56,2)],
 [(0x893,0x17a7,3),(0x87e,0x17aa,3),(0x890,0x17ad,2),(0x880,0x17af,2),(0x87b,0x17b2,2),(0x87f,0x17b4,2),(0x892,0x17b6,3),(0x861,0x17a4,2)]]
EXPERT=[[*NORMAL[0][:4],0x3fd,0x4c5,*NORMAL[0][6:]],[0x6c9,0x6ca,(0x6cb,0x2e,2),0x887,0x888,0x6cd,0x6ce,(0x6cf,0x38,2)],[(0x6d8,0x3a,2),0x6d9,(0x6da,0x3e,2),0x6db,0x6dc,0x6dd,0x6de],
 [(0x7ee,0x49,2),0x7ef,(0x7f0,0x4d,2),0x7f1,0x889,0x88a,(0x7f3,0x54,2),(0x7f4,0x56,2)],[0x87c,0x87d,0x87e,0x890,(0x880,0x49,2),0x87b,(0x87f,0x49,2),0x87a,0x88b,(0x861,0x17a4,2)],
 [0x869,0x86a,0x86b,0x86c,0x86e,0x86f,0x871,0x875,0x876,0x877,0x872,0x873,0x874,0x878,0x879,0x88c,0x88d,0x88e,0x88f]]
TABS=[0x6c7,0x6c8,0x6d7,0x7ed,None]
SHOWN={0x6c9:('100',.47),0x6ca:('100',.2),0x887:('4',.02),0x888:('4',.02),0x6cd:('100',.31),0x6ce:('100',.5)}   # number and place of the knob on a photo of the game; the other rows' numbers are not known and stay empty
def slider(B,o,parent,t):
    """cmn_slider_cn in three pieces: the empty bar over the full width, the filled part up to the knob, the knob in its own size"""
    x,y,w,h=(round(v) for v in res.rect(SL,5)); v=SHOWN.get(t); ids={n['id'] for n in res.layout('cmn_slider_cn')['nodes']}; out=[]
    for box,keep in [([x,y,w,h],{0,1,2})]+([([x,y,max(12,round(w*v[1])),h],{0,1,4}),([x+round((w-18)*v[1])-91,y,200,h],{0,5,6,7})] if v else []):
        c=B.plain('cmn_slider_cn'); c.update(box=box,parent=parent,node=None,fit=1,hidden=sorted(ids-keep)); out.append(c)
    return out
def word(i): return res.table('msgdata_exce').get(0,i)
def row(B,spec,x,y):
    """one row: a title and either 2-5 choices side by side or a slider with its number and the button 표준"""
    t,first,n=spec if isinstance(spec,tuple) else (spec,0,0); name=SL if not n else L2 if n==5 else L1; o=B.plain(name); o['box']=[x,y,1128,64]; o['texts']={3:B.msg(t)}; o['buttons']=[]
    o['hidden']=[5,45,28,17] if not n else [16,19,23] if n==5 else [16,19]
    def b(node,text,style,**k): o['buttons'].append(dict(node=node,id=node,text=text,style=style,kind=1,box=[round(v) for v in res.rect(name,node)],show=1,click=None,**k))
    if not n: v=SHOWN.get(t); b(7,v[0] if v else '',3); b(12,B.msg(0xbd),3); return o
    W=[word(first+i) for i in range(n)]; on=W.index('표준') if '표준' in W else 0
    for i,node in enumerate([4,7,10,20,13][:n] if n==5 else [4,7,10,13][:n]): b(node,W[i],21 if i==0 else 23 if i==n-1 else 22,state=2 if i==on else 0)
    return o
def tabs(o,boxes,words,on):
    o['buttons']=[dict(node=None,id=i,text=w,style=9 if i==0 else 10 if i==len(words)-1 else 8,kind=1,box=b,show=1,click=None,part='tab',state=2 if i==on else 0) for i,(b,w) in enumerate(zip(boxes,words))]
ENV=('02_03_02_01_setup_system_new2','02_03_02_02_setup_kankyo_new','02_03_02_04_setup_keyconfig_new'); BGM='02_07_04_BGM'
def others(screens):
    """windows the game makes together and shows one at a time. 605600 makes the three pages of the general settings and puts the second and the third out (vt+0xC8 with 0); the pressed heading brings its page.
    603550 makes the list of tunes for CSelectMusicState and never opens it; 631770, called for a pressed row, goes to that state"""
    for k,s in list(screens.items()):
        have={r['name']:r for r in s.roots}
        if '02_12_00_BGM_edit' in have and BGM in have:
            t=screens.get('state_CSelectMusicState')   # the state is handed that very list (+0x480)
            if t and not any(r['name']==BGM for r in t.roots): t.roots.insert(0,copy.deepcopy(have[BGM]))
            have[BGM]['off']=1
        if not all(n in have for n in ENV): continue
        keys=[k,k+'#tab2',k+'#tab3']; words=['시스템설정1','시스템설정2','키 배치']; s.tab0=words[0]
        for i in range(3):
            R=copy.deepcopy(s.roots) if i else s.roots
            for r in R:
                if r['name'] in ENV: r['off']=int(r['name']!=ENV[i])
                for o in r['objs']:
                    if o['layout']!='02_03_02_setup_offset_00': continue
                    for b,q in zip([b for b in o['buttons'] if b['node'] in(2,3,5)],keys): b.update(part='tab',state=2 if q==keys[i] else 0)
            if i: v=copy.copy(s); v.key=keys[i]; v.roots=R; v.states=[]; v.tab=words[i]; v.loose={}; v.empty=[]; v.errors=[]; v.dropped=[]; v.synthetic=True; screens[v.key]=v
def pages(screens,B):
    others(screens)
    for k,s in list(screens.items()):
        w=next((n for n in(NEW,CN) if k.startswith(n)),None)
        if not w: continue
        P=NORMAL if w==NEW else EXPERT; keep=[r for r in s.roots if not r['name'].startswith('02_03_02_setup_offset')]; parts=[]
        for r in keep:
            if r['name'].startswith('cmn_btn_pulldown'): r['off']=1   # the list of saved sets opens only when its button is pressed
        seen=sorted((q for q in s.loose if (q[3] or '').startswith('cmn_btn_tab')),key=lambda q:q[1][0])
        for q in seen: del s.loose[q]   # the recorded tabs are made below
        said=''
        for r in keep:
            if r['name']!=w: continue
            for q in r['objs']:   # the page the game's code made itself: the rows below take its place, on every page
                if q['layout'].startswith(('02_03_02_setup_offset_04','02_03_02_setup_offset_10','02_03_02_setup_offset_01')):
                    q['pile']=1; said=said or (q['layout']=='02_03_02_setup_offset_01' and q['texts'].get(2) or '')
        for p,rows in enumerate(P): parts+=[(p,rows[i:i+9],i//9,(len(rows)+8)//9) for i in range(0,len(rows),9)]
        first=[next(i for i,q in enumerate(parts) if q[0]==p) for p in range(len(P))]; keys=[k]+['%s#tab%d'%(k,i+1) for i in range(1,len(parts))]
        for i,(p,rows,part,of) in enumerate(parts):
            R=copy.deepcopy(keep); at=next(n for n,r in enumerate(R) if r['name']==w); o=R[at]['objs'][0]
            nodes=[3,4,5,11,6,7,8,9,10] if w==NEW else None   # 14029E8: the row numbers' nodes
            for j,x in enumerate(rows):
                a=res.rect(w,nodes[j])[:2] if nodes else (397,164+62*j); R.insert(at+1+j,dict(name='row',objs=(lambda o:[o]+([] if isinstance(x,tuple) else slider(B,o,0,x)))(row(B,x,round(a[0]),round(a[1]))),fn='5F4470' if nodes else '5F60D0',count=1,moved='layout'))
            if w==NEW: o['hidden']=[*o.get('hidden',()),13]; words=[B.msg(t) if t else '시나리오설정5' for t in TABS]; tabs(o,[[440+214*n,92,220,64] for n in range(5)],words,p); name=words[p]
            else: o['hidden']=[*o.get('hidden',()),*(n['id'] for n in res.layout(w)['nodes'] if n['id']>=17)]; words=[B.msg(0x881+n) for n in range(6)]; tabs(o,[[round(v) for v in res.rect(w,3+n)] for n in range(6)],words,p); name=words[p]
            if of>1: name+=' (%d/%d)'%(part+1,of)
            a=B.plain('02_03_02_setup_offset_01'); a['box']=[330,746,1260,144]; a['texts']={2:res.table('msggame_exce').get(1,0x223) if w==CN else said}; R.insert(at+1,dict(name='help',objs=[a],fn='5F3340',count=1,moved='layout'))   # 8A3590 shows help 0x2933 = 0x2710 + 0x223
            for q,b in enumerate(o['buttons']): b.update(goto=keys[first[q]],rel=next((list(z[1]) for z in seen if z[2]==q),b['box']))
            if i==0: s.roots=R; s.tab0=name; continue
            v=copy.copy(s); v.key=keys[i]; v.roots=R; v.states=[]; v.tab=name; v.loose={}; v.empty=[]; v.errors=[]; v.dropped=[]; v.synthetic=True; screens[v.key]=v
def links(screens):
    for k,s in screens.items():
        for h in s.hits:
            if k=='own_5D93D0' and h['layout']=='02_05_01_00_window_offset_06' and h['id'] in(1,2): h['guess']=[{1:'list_659D90',2:'list_3tabs'}[h['id']]]   # 60BB90
            if k.startswith('02_12_00_BGM_edit+') and h['layout'] in('02_12_00_offset_00','02_12_00_offset_01'): h['guess']=['state_CSelectMusicState']
            if k.startswith(ENV[0]+'+') and h['layout']=='02_03_02_setup_offset_00' and h['id'] in(2,3,5):
                t=k.split('#')[0]+{2:'',3:'#tab2',5:'#tab3'}[h['id']]; h['part']='tab'
                if t!=k and t in screens: h['guess']=[t]
        go={tuple(b['box']):b['goto'] for r in s.roots for o in r['objs'] for b in o['buttons'] if b.get('goto')}
        for h in s.hits:
            t=go.get(tuple(h['box']))
            if t and h.get('part')=='tab' and t!=k: h['guess']=[t]
