"""The original's list window (00_03_00_list_re): its tab and column tables read from the EXE, and which table a function that opens a list names.
Tab table: 0x18 bytes a tab (pointer to column numbers ending in -1, name pointer, name message or -1), ends with a null pointer. Column table: 0x60 bytes a
column (+0 number, +0x10 width, +0x18 text function, +0x48 head message). Places and sizes follow the code that builds the window (2C2BA0, 2C1360, 84F5D0)."""
import collections,functools,json,re,struct
import res,current_image as ci
B=0x140000000
LO,SZ=next((s[1],min(s[2],s[0] or s[2])) for s in ci._sections if s[1]<=0x1A2E830<s[1]+s[2]); D=ci.read(LO,SZ)
def _q(a): return struct.unpack_from('<Q',D,a-LO)[0]
def _i(a): return struct.unpack_from('<i',D,a-LO)[0]
def _ids(p):
    p-=B; r=[]
    if not LO<=p<LO+SZ-4 or p&3: return None
    while len(r)<60 and p<LO+SZ-4:
        v=_i(p); p+=4
        if v==-1: return r or None
        if not 0<=v<400: return None
        r.append(v)
def tabs_at(a):
    t=[]
    while LO<=a<LO+SZ-0x18 and _q(a) and len(t)<16:
        i=_ids(_q(a)); m=_i(a+0x10)
        if i is None or not(0<m<0x3000 or m==-1): return None
        t.append((i,m,_q(a+8))); a+=0x18
    return t or None
LATE={(0x1A2E830,22):(90,0x3D2),(0x1A2E830,69):(48,0x250),(0x1A2E830,99):(76,0x250),(0x1A2E830,100):(104,0x4E6),(0x1A39B70,12):(76,0x403),(0x1A39B70,13):(76,0x20B)}   # records the start-up codes 2260 (officers) and 2060 (buildings) write: width, head
def columns_at(a,need):
    """the records of a column table that holds every number in need, or None"""
    C={}
    for n in range(max(need)+1):
        p=a+0x60*n
        if not LO<=p<LO+SZ-0x60: return None
        if n in need:
            w,m=_i(p+0x10),_i(p+0x48)
            if (a,n) in LATE: w,m=LATE[a,n]
            if (w,m)!=(0,0) and not 10<=w<=1504 or not -1<=m<0x3000: return None   # an empty record is filled when the game starts
            C[n]=dict(width=min(w,1464-48-160) if w==1504 else w,msg=m,text=_q(p+0x18)-B if _q(p+0x18) else 0)
    return C
@functools.lru_cache(1)
def refs():
    """function -> data addresses it names (the part of .data that holds the list tables), from the code itself"""
    import world; r=collections.defaultdict(set)
    for a,F in world._code()[1].items():
        if LO<=a<LO+SZ:
            for f in F: r[f].add(a)
    return r
def tables_of(f):
    """[(tab table, its tabs, column table, its columns)] a function names, most tabs first"""
    R=sorted(refs().get(f,())); out=[]
    for a in R:
        t=tabs_at(a)
        if not t or a==0x1A2DF30 or all(m==-1 for _,m,_ in t): continue   # 1A2DF30 is only compared with, in the code every list shares
        need={i for ids,_,_ in t for i in ids}; c=next(((b,x) for b in sorted(R,key=lambda b:abs(b-a)) if b!=a and (x:=columns_at(b,need))),None)
        if c: out.append((a,t,*c))
    return sorted(out,key=lambda q:-len(q[1]))
NAME='00_03_00_list_re'; PARTS=('cmn_btn_tab','cmn_btn_clm','cmn_btn_list','00_03_00_list_colum','cmn_face_type_04')
# how a list is chosen from, as its function writes it into the settings (+18, read from the machine code): 1 one row, 2 several. 2C1C00, 2C2BA0: with 2 the bottom bar has 결정 and 뒤로, else 뒤로 alone; 2F2E70: with 1 the row closes the list (+A0 is 1 from the constructors 2528E0, 478B50, 439DF0, 479270, 595D00)
ONE={'list_'+a for a in '74E310 74C4F0 753370 7537F0 748210 748211 74FDD0 6D51D0 6C4960 6C64C0 65A310 65AFC0 65B540 65AA40 7461F0 7461F1 743DD0 754210 754211 659570 535D90 745D20 7478D0 752240 74F610 74F611 7529C0 74A7B0'.split()}
MANY={'list_'+a for a in '74E9E0 55B510 74C090 74B6B0 74BB20 74C760 7487A0 73B8C0 7279D0 512A30 513C30 74B1E0 74CFF0 746F10 753D80 4A8940 4A7660 50E9E0'.split()}
@functools.lru_cache(1)
def every(): return list({(q[0],q[2]):q for f in sorted(refs()) for q in tables_of(f)}.values())
def word(m): return m if isinstance(m,str) else build_msg(m) if m>0 else ''
def build_msg(m):
    import build; return build.msg(m)
def tab_boxes(t):   # 84F5D0: 28 a letter and 36 more, the next one 6 closer
    x=0; out=[]
    for _,m,_ in t: w=len(word(m))*28+36; out.append([x,0,w,64]); x+=w-6
    return out
def head_boxes(ids,C):
    x=48; out=[]
    for i in ids: out.append([x,0,C[i]['width'],48]); x+=C[i]['width']
    return out
def shown(q):   # tabs the recorded window had: the mod (it was on) adds 연계, 개인 and 내면 to an officer list that has none (src/native_officer_filter.inl extra_tabs)
    names={word(m) for _,m,_ in q[1]}; return len(q[1])+(len({'연계','개인','내면'}-names) if q[2]==0x1A2E830 else 0)
def words(objs): return {x for o in objs for x in [o.get('text'),*o['texts'].values()]+[b.get('text') for b in o['buttons']] if x}
def choose(fns,n,P,W=()):
    """the table of a recorded list: one that a function on its call path names, else the one whose tab and head sizes fit the recorded presses"""
    named=[q for f in fns for q in tables_of(f)]; T=[p for p in P if (p['ctl'] or '').startswith('cmn_btn_tab')]; H=[p for p in P if (p['ctl'] or '').startswith('cmn_btn_clm') and p['id']<60]
    def score(q):
        t,C=q[1],q[3]; b=tab_boxes(t); v=hit=0
        for p in T:
            if p['id']<len(b): ok=list(p['box'])==b[p['id']]; v+=2 if ok else -4; hit+=ok
        heads=[head_boxes(ids,C) for ids,_,_ in t]
        for p in H: ok=any(p['id']<len(h) and list(p['box'])==h[p['id']] for h in heads); v+=1 if ok else -2; hit+=ok
        return v-(3*min(2,abs(n-shown(q))) if n else 0)+(7 if q in named else 0)+2*len(W&{word(m) for _,m,_ in t}),hit
    best=max(every(),key=lambda q:score(q)[0]); same=[q for q in every() if score(q)[0]==score(best)[0]]
    return best,('code' if best in named else 'presses' if score(best)[1] and score(best)[0]>0 else 'count' if n and shown(best)==n else 'guess')+('' if len(same)==1 else ' %d alike'%len(same))
# What a row shows comes from a running game. These are examples for the look of the row, chosen by the column's head and marked as examples on the page.
PEOPLE='유비 관우 장비 조운 제갈량 마초 황충 위연 방통 법정 강유 마량'.split(); CITY='성도 한중 강주 자동 영안 무릉 장사 계양 영릉 양양 강릉 신야'.split()
WORD={'상병':['건강'],'도시':CITY,'거점':CITY,'소재':CITY,'소속':CITY,'목적':CITY,'주의':['왕도','패도','할거','예교','명리'],'성별':['남'],'신분':['군주','도독','태수','일반'],'세력':['유비','조조','손권'],'소속세력':['유비'],'보유세력':['유비'],'군주':['유비'],'국호':['촉','위','오'],'작위':['황제','왕','공','주목'],
 '공로랭크':['거기','표기','위장군'],'관직':['대장군','승상','거기장군'],'지역':['성도동','성도서','면죽'],'주':['익주','형주','양주'],'지방':['파촉','형초'],'종류':['명마','검','서적'],'명품':['적토마','청룡언월도','맹덕신서'],'진형':['어린','추행','안행','학익','방원'],'전법':['돌격','화시','고무'],'군단':['제1군단'],'정책':['농업진흥','상업진흥'],'개성':['인덕','신장','만인지적']}
NUM={'지휘':(5000,12000,500),'병사':(8000,60000,3100),'금':(3000,40000,2700),'군량':(20000,300000,17000),'생년':(155,190,3),'몰년':(200,250,5),'연령':(24,60,4),'충성':(80,100,3),'봉록':(20,120,9),'명령서':(1,9,1)}
@functools.lru_cache(1)
def told():
    """what the game's own column functions say about the scenario (world.py rows)"""
    return {k:v for p in sorted(res.OUT.glob('rows_?.json')) for k,v in json.loads(p.read_text(encoding='utf-8')).items()}
def real(s,a,b,i,r):
    """the words of one cell, '' past the last row, or None when the game was not asked"""
    for k in ['list_'+x.split()[1] for x in s.states if x.startswith('목록 ')]+['tab_%X'%a,'%X'%b]:
        q=told().get(k); c=q and q['cells'].get(str(i))
        if c: return '' if r>=len(c) else c[r]
    return None
def sample(head,r,first):
    """(text, alignment 3 left / 4 centre / 5 right)"""
    if first or head in('무장','태수','도독','보유무장','담당관','작자','모델'):
        q=WORD.get(head) or (PEOPLE if head in('무장','태수','도독','보유무장','담당관','작자','모델') else None); return (q[r%len(q)] if q else '예시%d'%(r+1)),3 if first else 4
    if head in('통솔','무력','지력','정치','매력'): return str(60+(r*17+len(head)*7+ord(head[0]))%40),5
    if head in NUM: a,b,c=NUM[head]; return str(a+(r*c)%(b-a)),5
    h=head.rstrip('0123456789')
    if h in WORD: q=WORD[h]; return q[(r+len(head)*3+ord(head[-1]))%len(q)],4
    return '－',4
def forced(s):
    """the belongings screen makes its two tabs itself (8E8970, names from the offline run) and gives each its own list: 5D1C70 the items, 1A3D620 the tactic books"""
    q=next((told().get('list_'+x.split()[1]) for x in s.states if x.startswith('목록 ')),None)
    if q is None and any(x in('목록 5C9B10','목록 5CCB90','목록 5D1C70') for x in s.states):   # the picture books: one column, the rest of the window is the page of what is chosen
        b=0x1A2DBD0 if '목록 5C9B10' in s.states else 0x1A3FAC0 if '목록 5CCB90' in s.states else 0x1A2D450; return (0x1A2DF30,[([0],'기본',0)],b,columns_at(b,{0})),'code'
    if '목록 8B6B50' in s.states: return (0x8B6B50,[([0,1,2,3],'특징',0)],0x8B6B50,{i:dict(width=w,msg=m) for i,(m,w) in enumerate((('공로랭크',160),('필요공로',132),('주의P 획득',160),('공로효과 선택',188)))}),'code'   # the merit ranks: heads and widths as its own run made them
    if q and q['tabs']:   # a window that a press opens: its settings name both tables
        t=tabs_at(q['tabs']); C=columns_at(q['cols'],{i for ids,_,_ in t for i in ids})
        if C: return (q['tabs'],t,q['cols'],C),'code'
    if 'CInfoBelongingsState' not in s.states or s.wins: return None
    x,y=tabs_at(0x1A2DD50)[0][0],tabs_at(0x1A3D620)[0][0]; C={**columns_at(0x1A2D450,set(x)),**{1000+i:c for i,c in columns_at(0x1A3D080,set(y)).items()}}
    return (0x1A2DD50,[(x,'명품',0),([1000+i for i in y],'전법서',0)],0x1A2D450,C),'code'
def paged(r):
    """the list window used as a frame: its own tabs change whole pages (6043B0), there are no rows"""
    page=[k for k in r['objs'][1:] if k['parent']==0 and k['box'][2]>=900 and k['box'][3]>=400 and not k['layout'].startswith(('cmn_','00_03_'))]
    return page if len(page)>1 and any(k['layout'].startswith('cmn_btn_tab') for k in r['objs']) else []
BOOK={0x1A2DBD0,0x1A3FAC0,0x1A2D450}   # a picture book's list is as wide as its one column and has no box to tick (the run hides head -1 and puts the first head at its place)
def surer(s,F,n,got):
    """a table picked by its number of tabs alone gives way to the one of a window function on the recorded call path, then to one whose first head is what the title names"""
    if got[1].split()[0] not in('count','guess'): return got
    for f in sorted(F):
        q=told().get('list_%X'%f); t=q and tabs_at(q['tabs']); C=t and columns_at(q['cols'],{i for ids,_,_ in t for i in ids})
        if C and n in(0,len(t)): return (q['tabs'],t,q['cols'],C),'code'
    word_=re.sub('(선택|일람|목록)$','',next((o['texts'].get(2) or '' for r in s.roots for o in r['objs'] if o['layout'].startswith('cmn_header_re')),''))
    T=[q for q in every() if word_ and word(q[3][q[1][0][0][0]]['msg'])==word_ and shown(q)==n]
    return (T[0],'title'+('' if len(T)==1 else ' %d alike'%len(T))) if T else got
def bar(o,rows,view=598,row=48):
    """the scroll bar beside `rows` rows: 84F230 for the handle, 85CE40 for its dress. It is there when all of them fit, too: the handle fills it and the arrows are dim (seen in the game)"""
    L=o['box'][3]=597; over=max(0,row*rows-view); room=L-78; grip=min(room,max(38,L*room//(over+L))); R=lambda i:[round(v) for v in res.rect('cmn_scr_put',i)]
    o.update(show=1,flags=7 if over else 3); o.pop('gone',None)
    o['sizes']={str(i):[x,17,w,L-32] if i<3 else [x,y+L-736,w,h] if i<31 else [x,17,w,64 if i in(32,34,37,40,42) else grip+47] for i in(1,2,*range(17,45)) for x,y,w,h in [R(i)]}
def many(s,a,b):
    """how many rows the scenario has for this list, None when the game was not asked"""
    return next((q['all'] for k in ['list_'+x.split()[1] for x in s.states if x.startswith('목록 ')]+['tab_%X'%a,'%X'%b] if (q:=told().get(k)) and q['cells'] and 'all' in q),None)
def rebuild(s,P,tab=0,use=None):
    """put the tabs, column heads and rows of the original's tables on the screen's list window; the recorded and offline fragments of them go"""
    r=next((r for r in s.roots if r['name']==NAME),None)
    if not r or paged(r) or hasattr(s,'of') or s.key.startswith('11_01_0') and '_menu' not in s.key: return   # the list beside a window about one thing (세력상세 and the like) keeps what the original's own run made
    P=[p for p in P if p['chain'][-1:]==[NAME]]; F={f for w in s.wins if w['name']==NAME for f in w['fns']}|({int(r['fn'],16)} if r['fn'] else set()); n=sum(w['count'] for w in s.wins if w['name'].startswith('cmn_btn_tab')) or sum(q['name'].startswith('cmn_btn_tab') for q in s.roots)
    W={x for q in s.roots if q['name'].startswith('cmn_btn_tab') for x in words(q['objs'])} if not s.wins else set()   # an offline scene made all of its own tabs
    own=[k for k in r['objs'] if k['layout'].startswith('cmn_btn_tab')] if not s.wins else []; W|=words(own); n=n or len(own)
    (a,t,b,C),how=use or forced(s) or surer(s,F,n,choose(F,n,P,W)); sure=how.split()[0] not in('count','guess')
    s.roots=[q for q in s.roots if q is r or q['name']!=NAME and not q['name'].startswith(PARTS)]; o=r['objs'][0]; r['objs']=[o]+[k for k in r['objs'][1:] if not k['layout'].startswith(PARTS)] if all(k['parent'] in(None,0) for k in r['objs']) else r['objs']
    count=(sure and many(s,a,b)) or 12
    for k in r['objs'][1:]:
        if k['layout'].startswith(PARTS): k['pile']=1   # a run on the game state makes parts upon parts: they stay in the list for their numbers, the table's are drawn
        if k['layout']=='cmn_scr_put' and k['node'] in(None,32): k['node']=32; k['box'][:2]=[round(v) for v in res.rect(NAME,32)[:2]]; bar(k,count)
    o['buttons']=[k for k in o['buttons'] if not (k.get('skin') or '').startswith(PARTS) and k.get('src')!='preset']; N=lambda i:[round(v) for v in res.rect(NAME,i)[:2]]
    def add(at,box,**k): o['buttons'].append(dict(dict(node=None,id=None,style=None,kind=None,show=1,click=None,src='table',box=[at[0]+box[0],at[1]+box[1],*box[2:]],rel=list(box),text=None),**k))
    T=tab_boxes(t); c=len(t)
    for i,x in enumerate(T): add(N(4),x,id=i,skin='cmn_btn_tab' if c==1 or 0<i<c-1 else 'cmn_btn_tab_l' if i==0 else 'cmn_btn_tab_r',text=word(t[i][1]),state=2 if i==tab else 0,part='tab')
    ids=[i for i,q in zip(t[tab][0],head_boxes(t[tab][0],C)) if q[2] and q[0]+q[2]<=1464]; H=head_boxes(ids,C); narrow=b in BOOK and len(t)==1 and a==0x1A2DF30; H=[(x[0]-48,*x[1:]) for x in H] if narrow else H; narrow or add(N(14),[0,0,48,48],id=-1,skin='cmn_btn_clm',text=word(0x628),part='head'); heads=[word(C[i]['msg']) for i in ids]
    for k,(x,h) in enumerate(zip(H,heads)): add(N(14),x,id=k,skin='cmn_btn_clm_pk',text=h,part='head')
    for j in range(min(12,count)): add(N(17),[0,48*j,H[0][2] if narrow else 1464,48],id=j,skin='cmn_btn_list_set',part='row',cells=[(v,(x[0]+10,10,x[2]-20,28,28,al),3) for k,(x,h) in enumerate(zip(H,heads)) for v,al in [sample(h,j,k==0)] for w in [real(s,a,b,ids[k],j) if sure else None] for v in [(v if len(v)*28<=x[2] else '－') if w is None else w]])
    s.list=dict(use=((a,t,b,C),how),tabs=a,columns=b,names=[word(m) for _,m,_ in t],heads=heads,how=how,recorded=n,tab=tab)
    s.loose={k:v for k,v in s.loose.items() if not(k[0][-1:]==(NAME,) and ((k[3] or '').startswith(PARTS) or k[1][2]==1464 or k[1][3]==48))}
def sortie(screens,presses):
    """the officer list of the sortie screen: 7D6F40 fills its tab table at run time (dialog +0x2F0), so no table in the file has it; the recording gave it the same name as another list with nine tabs"""
    a='list_9tabs'; f=next((k for k in screens if k.startswith('06_01_01_unit_setup+')),None)
    if a not in screens or not f: return
    import copy
    v=copy.deepcopy(screens[a]); v.key='list_sortie'; v.title='출진 무장 고르기'; S={p['s'] for p in presses if p['to']==a and p['screen']==f}; b=0x1A2E830
    T=[(_ids(B+x) if x else None,m,0) for x,m in((0x1A2BC28,0x3CD),(0x1A2BC60,0x22B),(0,0x235),(0x1A2BC98,0x3DD),(0x1A2BCB8,0x3DE),(0x1A2BCD8,0x23D))]; C=columns_at(b,{i for q in T if q[0] for i in q[0]})
    T[2]=([T[0][0][0],3000,3001,3002],0x235,0); C.update({3000+i:dict(width=132,msg=n) for i,n in enumerate(('하후돈','장료','서서'))})
    rebuild(v,[],0,((0x1A2BC28,T,b,C),'code')); v.seen=0; v.empty=[]; screens['list_sortie']=v
    for p in presses:
        if p['s'] in S:
            if p['to']==a and p['screen']==f: p['to']='list_sortie'; v.seen+=1; screens[a].seen-=1
            if p['screen']==a: p['screen']=p['top']='list_sortie'
def choices(screens):
    """lists that share their tables with another one: 8F76B0 (case 9) opens the list of 1A3BEB0 as 837; the editor of an officer's principle and policy (13EB960) opens 659D90 (1A387D0) and 65BAC0 (1A3ECF0), the two lists of the information menu with a button to decide"""
    import copy
    def name(k,m):
        s=screens[k]; s.title=word(m)
        for r in s.roots:
            if r['name']=='cmn_header_re': r['objs'][0]['texts'][2]=word(m)
    if 'list_2tabs' in screens: name('list_2tabs',0x837)
    if 'list_3tabs' in screens and 'list_8B6FB0' in screens:
        name('list_3tabs',0x5C7); v=copy.deepcopy(screens['list_8B6FB0']); v.key='list_659D90'; v.states=['목록 659D90']; screens[v.key]=v; name(v.key,0x584)
        foot=next(r for r in screens['list_3tabs'].roots if r['name']=='cmn_footer_re_cn'); v.roots=[copy.deepcopy(foot) if r['name']=='cmn_footer_re_cn' else r for r in v.roots]
def how_text(s):
    if s.key.startswith('list_sortie'): return '탭과 머리글은 출진 화면의 함수 7D6F40이 만드는 순서입니다. 「연계」 탭의 열 이름은 함께 나가는 무장이라 여기서는 보기입니다.'+(' 그 칸을 뺀 줄의 값은 원작의 열 함수가 시나리오 값으로 만든 글입니다.' if real(s,s.list['tabs'],s.list['columns'],0,0) else ' 줄의 값은 보기입니다.')
    l=s.list; h=l['how'].split()[0]; q=l['how'].split()[1] if ' ' in l['how'] else 0
    return '목록의 탭과 머리글은 원작 표 %X·%X입니다. '%(l['tabs'],l['columns'])+{'code':'이 목록을 여는 함수가 그 표를 씁니다.','presses':'누른 자리의 크기로 골랐습니다.','title':'제목과 첫 머리글, 탭 개수가 맞는 표입니다.','count':'표 추정: 탭 개수로만 골랐습니다. 다른 표일 수 있습니다.','guess':'표 추정: 근거가 없어 첫 표를 넣었습니다.'}[h]+(' 같은 점수의 표가 %s개 있습니다.'%q if q else '')+(' 줄의 값은 원작의 열 함수가 시나리오 값으로 만든 글입니다.' if h not in('count','guess') and any(real(s,l['tabs'],l['columns'],i,0) for ids,_,_ in l['use'][0][1] for i in ids) else ' 줄의 값은 보기입니다.')
def pages(screens,B):
    """a screen for every other tab of a list, opened by its tab"""
    import copy
    for k in [k for k,s in screens.items() if getattr(s,'list',None)]:
        s=screens[k]; s.about=how_text(s); n=len(s.list['names']); keys=[k]+['%s#tab%d'%(k,i+1) for i in range(1,n)]
        for i in range(1,n):
            v=copy.deepcopy(s); v.key=keys[i]; v.tab=s.list['names'][i]; v.seen=0; v.empty=[]; rebuild(v,[],i,s.list['use'])
            new=[h for h in B.rects(v) if h.get('part') in('head','row')]; v.hits=[h for h in v.hits if h.get('part') not in('head','row')]+new
            for h in v.hits: h.pop('seen',None)
            screens[keys[i]]=v
        for i in range(n):
            for h in screens[keys[i]].hits:
                if h.get('part')=='tab' and h['id']!=i: h['guess']=[keys[h['id']]]; h.pop('to',None)
if __name__=='__main__':
    n=0
    for f in sorted(refs()):
        for a,t,b,c in tables_of(f): n+=1; print('%X tabs %X columns %X'%(f,a,b),[res.message(m) if m>0 else '?' for _,m,_ in t],[(res.message(c[i]['msg']) if c[i]['msg']>0 else c[i]['msg'],c[i]['width']) for i in t[0][0]][:9])
    print(n)
