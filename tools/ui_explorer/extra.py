"""Screens and presses the recording does not show: the HUD's command groups, city/gate/unit menus (docs/orig/ui_native.md) and states whose entry function was run offline."""
import collections,copy,re
import draw,res,lists
CITY=[(0,0x4,'출진','CStrategyUnitMakeState'),(1,0,'출진취소','CStrategyPreparedArmyState'),(2,0,'내정',None),(5,0,'상인','CStrategyMerchantState'),(6,0,'이동',None),(10,0,'명승투자',None),(11,0,'도시정보',None),(12,0,'지역정보',None)]
CITYSUB={2:[(3,'지역내정','CStrategyDomesticState'),(4,'도시내정','CStrategyCityDomesticState')],6:[(7,'이동','CStrategyMoveState'),(8,'호출','CStrategyCallState'),(9,'수송','CStrategyTransportState')]}
MENUS={'적 도시 메뉴':[('출병','CStrategyUnitTargetState'),('지역회유','CStrategyStrategicState'),('도시정보',None),('지역정보',None),('시정정보','CStrategyGovernmentState')],
 '적 관문 메뉴':[('출병','CStrategyUnitTargetState'),('지역회유','CStrategyStrategicState'),('관문정보',None),('지역정보',None)],
 '아군 관문 메뉴':[('출진','CStrategyUnitMakeState'),('출진취소','CStrategyPreparedArmyState'),('이동',None),('관문정보',None),('지역내정','CStrategyDomesticState'),('지역정보',None)]}   # 70B460: 이동 holds 이동, 호출 and 수송 in a second column
MENU_OF={(0,1):'내 도시 메뉴',(0,0):'적 도시 메뉴',(1,1):'아군 관문 메뉴',(1,0):'적 관문 메뉴'}
DO={t:st for L in MENUS.values() for t,st in L}|{'수송':'CStrategyTransportState'}   # the same word does the same in each of them (771370, 770F90, 770120, 770630)
def bases():
    """what the game writes in the menu of each base (ground.py menus): number -> (name of its menu, rows). The same rows -> the same menu"""
    f=res.OUT/'signs.json'; S=__import__('json').loads(f.read_text(encoding='utf-8')) if f.exists() else []; full={t:[a for a,_ in L] for t,L in MENUS.items()}|{'내 도시 메뉴':[c[2] for c in CITY]}
    return {s['n']:(t if s['rows']==full[t] else t+' · '+'·'.join(s['rows']),s['rows']) for s in S if s.get('rows') for t in[MENU_OF[int(s['n']>51),s['mine']]]}
SKIN='cmn_btn_list_checkbox'
def frame(n):   # the window of a menu of n rows as the game leaves it (check.py: the same as in signs.json): its box, the nodes left out (the rows and the second column the file shows), the size of its ground
    return [740,349,440,12+46*n],sorted({*range(3,10),*range(11,36,2),*range(10,10+2*(n-3),2),*([30] if n==8 else [])}),{2:[0.0,0.0,200.0,12.0+46*n]}
def base(B,n):
    r=root(B,'00_02_00_kyoten_command_cn',740,349); b,h,z=frame(n); r['objs'][0].update(box=b,hidden=h,sizes=z); return r
def hit(B,layout,box,text,**k): return dict(dict(layout=layout,obj=None,node=None,id=None,text=text,box=box,rel=box,click=None,src='table',cond=False,skin=None,label=text),**k)
def new(B,screens,key,title,roots):
    s=B.Screen(key); s.title=title; s.pages=[]; s.loose={}; s.corner={}; s.empty=[]; s.errors=[]; s.dropped=[]; s.roots=roots; s.synthetic=True; screens[key]=s; return s
def root(B,name,x,y):
    o=B.plain(name); o['box'][:2]=[x,y]; return dict(name=name,objs=[o],fn=None,count=1,moved='table')
def add(screens,B):
    for g,(name,first,items) in enumerate(B.MENU):
        n='00_02_00_mein_offset_30_cn'; s=new(B,screens,'menu_'+name,name,[root(B,n,0,0)]); s.group=g+1   # its ground 000_cmn_com_base_sub_6_07..12 is node 3+g: each covers just the rows of its group; 28 is the wipe that opens the menu, at its shut place in the file
        s.roots[0]['objs'][0]['hidden']=[x['id'] for x in res.layout(n)['nodes'] if x['size']!=88 and x['id'] not in(3+g,27)]
        s.more=[hit(B,'00_02_00_mein_offset_30_cn',[round(v) for v in res.rect('00_02_00_mein_offset_30_cn',B.SUBROW[first+i])],B.msg(m),id=B.SUBROW[first+i],state=st,value=v,skin='00_02_00_mein_offset_31') for i,(v,m,st) in enumerate(items)]
    N='00_02_00_kyoten_command_cn'
    for title,items in MENUS.items():
        s=new(B,screens,'menu_'+title,title,[base(B,len(items))])
        s.more=[hit(B,N,[754,355+46*i,172,48],t,state=st,skin=SKIN) for i,(t,st) in enumerate(items)]
    for name,rows in {n:r for n,r in bases().values()}.items():   # the menus with fewer rows: a base of a corps that is not the player's own to lead, a tribe
        if name in MENUS or name=='내 도시 메뉴': continue
        s=new(B,screens,'menu_'+name,name,[base(B,len(rows))]); s.more=[hit(B,N,[754,355+46*i,172,48],t,state=DO[t],skin=SKIN) for i,t in enumerate(rows)]
    s=screens['menu_아군 관문 메뉴']; x=new(B,screens,'menu_관문 이동','관문 · 이동',[]); y=next(h['box'][1] for h in s.more if h['text']=='이동')
    x.more=[hit(B,'00_02_00_kyoten_command_offset_00',[930,y+40*j,240,48],t,id=n,state=st,skin='00_02_00_mein_offset_02',rel=[27,40*j,240,48]) for j,(n,t,st) in enumerate(CITYSUB[6])]; next(h for h in s.more if h['text']=='이동')['to']=collections.Counter({x.key:1})
    # states never entered in the recording: every window their entry function makes
    seen={st for s in screens.values() for st in s.states}; byf=collections.defaultdict(list)
    for si,x in enumerate(B.SC): byf[int(x['f'],16)].append(si)
    for st,e in B.STATES:
        if st in seen or not byf.get(e): continue
        O=B.SC[byf[e][0]]['objects']; tops=[i for i,o in enumerate(O) if o['parent'] is None and not o['layout'].startswith(B.NOISE)]
        tops=[i for i in tops if not O[i]['layout'].startswith(('00_81_','cmn_flag','cmn_tooltip','02_04_00_offset_02')) or 'gone' not in O[i]] or tops   # the marks of the cities on the map are not the page
        shown,tops=tops,[i for i,o in enumerate(O) if o['parent'] is None]; lay=[O[i]['layout'] for i in tops]; at=[n for n in range(len(lay)-1) if lay[n]=='00_03_00_list_re' and lay[n+1]=='cmn_blur']; pop=[]
        if len(at)<2: tops=shown
        else:   # two or more lists, each with a blur of its own: windows that a button of the page opens, one at a time
            for n in at:
                m=n+2
                while m<len(lay) and lay[m] in('cmn_footer_re_cn','cmn_narration','cmn_pad_01opsize','00_03_00_list_colum','cmn_btn_clm','cmn_btn_list_set','cmn_ani_info') and lay[m-1]!='cmn_ani_info' and not(lay[m]=='cmn_footer_re_cn' and lay[m] in lay[n:m]): m+=1
                pop.append(tops[n:m])
            rest=[i for i in tops if not any(i in g for g in pop)]
            if any(O[i]['box'][2]>=600 and not O[i]['layout'].startswith('cmn_') for i in rest): tops=rest
            else: tops,pop=pop[0]+rest,pop[1:]
            feet=[i for i in tops if O[i]['layout']=='cmn_footer_re_cn']; tops=[i for i in tops if not O[i]['layout'].startswith(B.NOISE) and (i not in feet[1:] or O[i].get('show'))]
            for q,g in enumerate(pop): new(B,screens,f'state_{st}+list{q+1}',f'{st} · 고르기 창 {q+1}',[dict(name=O[i]['layout'],objs=B.shut(B.copy(O,i)),fn='%X'%e,count=1,moved='scene') for i in g if not O[i]['layout'].startswith(B.NOISE)])
        s=new(B,screens,'state_'+st,st,[dict(name=O[i]['layout'],objs=B.shut(B.copy(O,i)),fn='%X'%e,count=1,moved='scene') for i in tops[:40]]); s.states=[st]; seen.add(st)
    import world
    about=[f for f in (int(x,16) for x,t in B.titles().items() if t and (t.endswith('일람') or t=='공로랭크')) if f not in world.OPENS and any(o['layout']=='00_03_00_list_re' for i in byf.get(f,())[:1] for o in B.SC[i]['objects']) and f!=0x8E8970]   # the lists of the information menu, 8B6FB0 and its neighbours
    for f in [*world.OPENS,*world.BOOKS,*about]:   # a window to choose from a list: no entry in the table of states, its title is what the game's own run wrote
        si=byf.get(f)
        if not si or 'state_'+LIST.get(f,'?') in screens: continue
        O=B.SC[si[0]]['objects']; t=B.titles().get('%X'%f) or '목록'; tops=[i for i,o in enumerate(O) if o['parent'] is None and not o['layout'].startswith(B.NOISE)]
        if not tops: continue
        n=sum(s.title.startswith(t) for s in screens.values()); s=new(B,screens,'list_%X'%f,t if not n else '%s · %d'%(t,n+1),[dict(name=O[i]['layout'],objs=B.shut(B.copy(O,i)),fn='%X'%f,count=1,moved='scene') for i in tops[:40]]); s.states=['목록 %X'%f]
LIST={0x4FFB50:'CEditPersonalitySelectState'}   # this one has an entry of its own
ITEM={2:'내정',6:'이동'}
CHART='own_67A430#chart'
def chosen(O,n):   # the mark of the open tab goes to number n: tabs made as windows (the first row of them) and tabs that are buttons of the window
    T=[o for o in O if o['layout'].startswith('cmn_btn_tab')]; T=[o for o in T if o['parent']==T[0]['parent']] if T else []
    for i,o in enumerate(T): o['flags']=o.get('flags',0)&~0x80|(0x80 if i==n else 0)
    for i,b in enumerate(b for b in O[0]['buttons'] if b.get('style') in(8,9,10)): b['state']=2 if i==n else 0
def pages(screens,B):
    """a window with tab pages: the recording loads every page at once, the game shows one"""
    for k,s in list(screens.items()):
        r=next((r for r in s.roots if r['name']=='00_03_00_list_re'),None); P=lists.paged(r) if r else []
        if P:
            for o in r['objs']:
                if o['layout'].startswith('cmn_btn_clm'): o['pile']=1
            s.roots=[q for q in s.roots if q is r or not q['name'].startswith(('cmn_btn_','00_03_','11_01_12_edit_seiryoku_offset'))]; s.states=s.states or []
            rows=lambda R,on:any(o['layout']=='11_01_12_edit_seiryoku_offset_00' for o in R['objs']) and [o.update(pile=None if on and (o['texts'].get(16) or o['layout']=='cmn_scr_put') else 1) for o in R['objs'] if o['layout'] in('11_01_12_edit_seiryoku_offset_00','cmn_scr_put')]; rows(r,0)   # one row for every other force, on their own page
            T=[o for o in r['objs'] if o['layout'].startswith('cmn_btn_tab')]
            for n in range(1,min(len(P),len(T))):
                q=copy.deepcopy(r); x=new(B,screens,f'{k}#tab{n+1}',(s.states[0] if s.states else k)+f' · 탭 {n+1}',[w if w is not r else q for w in copy.copy(s.roots)]); x.seen=s.seen
                for i,p in enumerate(lists.paged(q)): p['pile']=None if i==n else 1
                chosen(q['objs'],n)
                rows(q,1)
        for r in list(s.roots):   # the pages stand in one window, the first one open
            P=[i for i,o in enumerate(r['objs']) if re.search(r'_tab\d_',o['layout']) and o['parent']==0]
            if len(P)<2 or not r['objs'][P[0]].get('show',1) or any(r['objs'][i].get('show',1) for i in P[1:]): continue
            T=sum(1 for b in r['objs'][0]['buttons'] if b.get('style') in(8,9,10) and b['show']) or len(P)   # a page whose tab the game never makes cannot be opened (an officer of history has no written life)
            for n in range(1,min(T,len(P))):
                q=copy.deepcopy(r)
                for i in P: q['objs'][i].update(show=int(i==P[n]),pile=None if i==P[n] else 1)
                chosen(q['objs'],n); x=new(B,screens,f'{k}#tab{n+1}',(s.states[0] if s.states else s.key)+f' · 탭 {n+1}',[w if w is not r else q for w in s.roots]); x.states=[]; x.seen=s.seen
        for r in getattr(s,'pages',()):
            one=next(q for q in s.roots if '_tab1_' in q['name']); r['objs'][0]['box'][:2]=one['objs'][0]['box'][:2]; r['moved']='estimate'
            n=r['name'][r['name'].index('_tab')+4]; x=new(B,screens,f'{k}#tab{n}',(s.states[0] if s.states else s.key)+f' · 탭 {n}',[q if q is not one else r for q in s.roots]); x.states=[]; x.seen=s.seen
def city(screens,B):
    """the user's city menu: eight rows and the two rows that open a second column"""
    N,M='00_02_00_kyoten_command_cn','00_02_00_kyoten_command_offset_00'
    for k,s in screens.items():
        if not k.startswith(N) or getattr(s,'synthetic',0) or M not in k: continue
        for r in s.roots:
            if r['name'] in(N,M):
                for o in r['objs']: o['buttons']=[]
        s.roots=[r for r in s.roots if r['name']==N]; s.roots[0]['objs'][0]['box'][:2]=[740,349]; s.more=[]; s.loose={}; y0=355
        for i,(n,_,t,st) in enumerate(CITY):
            y=355+46*i; s.more.append(hit(B,N,[754,y,172,48],t,id=n,state=st,skin=SKIN,rel=[14,6+46*i,172,48]))
        for g,sub in CITYSUB.items():
            x=new(B,screens,'menu_도시 '+ITEM[g],'도시 · '+ITEM[g],[]); y=next(355+46*i for i,c in enumerate(CITY) if c[0]==g)
            x.more=[hit(B,M,[930,y+40*j,240,48],t,id=n,state=st,skin='00_02_00_mein_offset_02',rel=[27,40*j,240,48]) for j,(n,t,st) in enumerate(sub)]
            next(h for h in s.more if h['id']==g)['to']=collections.Counter({x.key:1}); 
        s.title='내 도시 메뉴'; return s
# windows the runs make that belong to no state of the table: function, title, and when the game shows them (None: links.PRESS or DETAIL says which press opens it).
# Who makes each: the callers of its class's constructor, followed up to the state (NATIVE evidence in docs/UI_VIEWER_PROPOSAL.md)
OWN=[(0x7DEC21,'부대의 목표 고르기',None),(0x7322EC,'이간',None),(0x7322ED,'지역회유',None),(0x7322F4,'건물파괴',None),(0x7322F8,'비어',None),(0x5DFA40,'능력 설정',None),(0x5D8240,'생몰 설정',None),(0x5D8C80,'혈연 설정',None),(0x5DF050,'이름 설정',None),(0x5D93D0,'주의·정책 설정',None),(0x5E0190,'인물 설정',None),(0x5D99F0,'모습 변경',None),
 (0x702FE0,'포로반환',None),(0x67A430,'수지보고',None),(0x8090C0,'교역대가 가져온 명품',None),(0x80F120,'사로잡은 군주의 처우','다른 세력의 군주를 사로잡았을 때'),(0x6EFFA0,'동맹기간 고르기',None),
 (0x8099F0,'일기토 시작','일기토가 벌어졌을 때'),(0x80B220,'일기토 한 판','일기토가 벌어졌을 때'),(0x80A8A0,'일기토 결과','일기토가 끝났을 때'),
 (0x80C500,'동맹 결정','사신을 맞았을 때'),(0x80C950,'친선 답신','사신을 맞았을 때'),(0x80CD40,'포로반환 결정','사신을 맞았을 때'),(0x80D440,'포로반환 답신','사신을 맞았을 때'),(0x80E450,'친선 교섭','사신을 맞았을 때'),(0x80E4E0,'포로반환 교섭','사신을 맞았을 때'),(0x80E560,'항복 답신','사신을 맞았을 때'),
 (0x8558A0,'계산기 (음수도 넣음)',None),(0x6EE620,'주의 레벨 상승','주의 레벨이 오를 때'),(0x444D70,'전기제패 시작','전기제패를 시작할 때')]
# windows that lie on the map or over it: function, title, what must happen for the game to show them, place (the two that have no manager of their own stand where the others do)
# 927490 puts the summaries that are shown side by side from (24,284): a notice stands right of the summary of what is pointed at (area 220 wide, city 416)
LYING=[(0x91D810,'도시 요약','지도의 도시를 가리킬 때',None),(0x91DAA0,'관문 요약','지도의 관문을 가리킬 때',None),(0x91D620,'지역 요약','지도의 지역을 가리킬 때',None),(0x9186A0,'부대 요약','지도의 부대를 가리킬 때',(24,284)),(0x9188B0,'수송 부대 요약','지도의 수송 부대를 가리킬 때',(24,284)),
 (0x91DCD0,'부대 개성 요약','지도의 부대를 가리킬 때',None),(0x91D720,'군세 요약','지도의 군세를 가리킬 때',None),(0x91D990,'건물 요약','지도의 건물을 가리킬 때',None),(0x91DD50,'명승 요약','지도의 명승을 가리킬 때',None),(0x91DDE0,'주 요약','지도를 멀리 보고 주를 가리킬 때',None),(0x91D6A0,'포위점령 알림 · 우리가 점령할 때','지도의 지역을 가리킬 때',(244,284)),(0x91D6A1,'포위점령 알림 · 상대가 점령할 때','지도의 지역을 가리킬 때',(244,284)),(0x91D890,'지역이점 알림','지도의 도시를 가리킬 때',(440,284)),(0x91C640,'지형 요약','지도의 빈 칸을 가리킬 때',(960,0)),(0x4E5180,'튜토리얼 해설','튜토리얼을 할 때',None),(0x91DC50,'점유율 막대','지도를 멀리 볼 때',None),(0x91DB20,'지역이점 요약','지도를 멀리 볼 때',None),(0x91D910,'군단 요약','지도의 군단을 가리킬 때',None),(0x91DA10,'세력 요약','지도의 다른 세력을 가리킬 때',None),
 (0x4E9B30,'튜토리얼 안내','튜토리얼을 할 때',None),(0x36AEA0,'부대 연출 · 괴멸','부대가 괴멸했을 때',None),(0x36AEA1,'부대 연출 · 격파','부대가 격파되었을 때',None),(0x36AEA2,'부대 연출 · 전사','부대의 대장이 전사했을 때',None),*((0x36BDE0+i,'고유 전법 연출'+(f' · 함께 {i}명' if i else ''),'고유 전법을 쓸 때',None) for i in range(5))]
POSE={**dict.fromkeys(range(0x36AEA0,0x36AEA3),100),**dict.fromkeys(range(0x36BDE0,0x36BDE5),200)}   # the frame of the motion these are shown at (this tool's choice: everything has come in and nothing has left)
DETAIL=[(0x8DF5B0,'군단상세','군단일람'),(0x8DCDA0,'부대상세','부대일람'),(0x8DDC00,'부대상세 · 능력',None),(0x8E0430,'관문상세','관문일람'),(0x8E0CC0,'명품상세','명품일람'),(0x8E3A90,'명승상세','명승일람')]   # 8F4D20 (slot +238 of every information list) opens the page of the chosen row; a page stands in the same window as the recorded page of an area
FOOT={0x8DF5B0:(0x207,0x41d,0x211,0x224),0x8DCDA0:(0x211,0x3ec),0x8DDC00:(0x211,0x3ec),0x8E0430:(0x211,),0x8E0CC0:(),0x8E3A90:()}   # the buttons at the foot, as the function that opens each window hands them over (8DFA40, 8DDA60, 8E0B80, 8E0EE0, 8E3DC0); 8E0EE0 shows its one (0xAE, the poem) for a poem's item only
def own(screens,B):
    byf={int(x['f'],16):x['objects'] for x in B.SC}
    def tops(f): O=byf[f]; return [dict(name=O[i]['layout'],objs=B.shut(B.copy(O,i)),fn='%X'%f,count=1,moved='scene') for i,o in enumerate(O) if o['parent'] is None and not o['layout'].startswith((*B.NOISE,'cmn_tooltip'))]
    for f,t,why in OWN:
        if not byf.get(f): continue
        R=tops(f)[:40]
        if f==0x7DEC21: R=[r for r in R if r['objs'][0]['show'] and r['name']!='06_01_01_10_goal_offset_07']   # what is shut until a goal is pointed at (the losses to expect), the box of a transport, and the army's own mark on the map
        if f==0x80F120: R=[r for r in R if r['name']!='cmn_footer_re_cn']   # it hides the footer of the list it stands on (+158) and has a row of its own: 처단, 해방
        if f==0x67A430:   # two pages in one window: the table with the first footer and two buttons, and the chart with the second footer and four (its groups +390 and +398, changed by 682D70); the four small lines of income at the corner stay shut
            G=collections.defaultdict(list)
            for r in R: G[r['name']].append(r)
            two=[G['cmn_footer_re_cn'],G['05_00_01_shushi_pk'],G['05_00_01_shushi_offset_00_cn']+G['05_00_01_shushi_offset_01_graph']]; assert all(len(g)==2 for g in two),[len(g) for g in two]
            of=lambda n:[r for r in R if r['name']!='05_00_01_shushi_offset_02' and not any(r is g[1-n] for g in two)]; chart=copy.deepcopy(of(1)); R=of(0)
            for r in chart: r['objs'][0].update(show=1,gone=0)
            new(B,screens,CHART,t+' · 수지추이',chart).states=[]
        s=new(B,screens,'own_%X'%f,t,R); s.states=[]; s.alone=why
    if byf.get(0x72EF91): s=new(B,screens,EDITC,'군단편제',tops(0x72EF91)); s.states=[]   # the window of 군단신설 with the other draft (world.recorps)
    s=screens.get('state_CProposalAdoptState')
    if s and byf.get(0x724701): s.roots=[r for r in s.roots if r['objs'][0]['show'] or not r['name'].startswith(('04_00_02_','cmn_footer_re'))]
    for f,t in((0x724701,'담당관 제안'),(0x724702,'담당관 제안결과')):   # 73AA20: the list and the outcome take the place of the proposals
        if byf.get(f): new(B,screens,'own_%X'%f,t,[r for r in tops(f) if r['objs'][0]['show']]).states=[]
    for f,t,why,at in LYING:
        O=byf.get(f)
        if not O or f==0x91D890 and not any(o['texts'] for o in O): continue   # no city decides about a state in this world
        R=[dict(name=o['layout'],objs=B.shut(B.copy(O,i)),fn='%X'%f,count=1,moved='scene') for i,o in enumerate(O) if o['parent'] is None and o['layout'][:3] in('00_','13_','03_')]
        if f==0x91DB20:   # its motion slides the right side 200 in (node 8, 2120 -> 1920 at frames 15 to 30); the rows of the list are windows of their own
            R=[r for r in R if r['objs'][0]['show'] and r['objs'][0]['box'][2]]
            for r in R:
                if r['name']=='03_81_08_tinori': r['objs'][0]['layout']+='~22'
                for o in r['objs']:
                    if o['box'][0]>=1700 and o['layout'] in('cmn_scr_put','cmn_list_keyguide') or o is r['objs'][0] and r['name']!='03_81_08_tinori': o['box'][0]-=200
        for r in R:
            r['objs'][0].update(show=1,gone=0)
            if at: r['objs'][0]['box'][:2]=at
            if f in range(0x36BDE0,0x36BDE5):   # the dark behind it is a window of its own on node 1: drawn as the node, it follows the motion
                r['objs'][0]['hidden']=[i for i in r['objs'][0]['hidden'] if i!=1]
                for o in r['objs']:
                    if o['layout']=='cmn_prt_chip_dark': o.update(show=0,node=None)
            if f in POSE: r['objs'][0]['layout']+='~%d'%(120 if '_txt_' in r['name'] else POSE[f])
        s=new(B,screens,'own_%X'%f,t,R); s.states=[]; s.alone=why
    frame=screens.get('11_01_05_00_info_area0_cn')
    for f,t,of in DETAIL if frame else ():
        if not byf.get(f): continue
        R=copy.deepcopy(frame.roots); w=R[0]['objs']; at={i for i,o in enumerate(w) if o['layout']=='11_01_05_00_info_area0_cn'}
        for i,o in enumerate(w):
            if o['parent'] in at: at.add(i)
        for r in R:
            if r['name']=='cmn_footer_re_cn':
                b=next(o for o in r['objs'] if o['layout']=='cmn_btn_hanyou_defo'); r['objs']=[o for o in r['objs'] if o is not b]   # the last of them: nothing hangs on it
                for i,m in enumerate(FOOT[f]): q=copy.deepcopy(b); q['id']=i; q['box'][0]+=96*i; q['texts'][16]=B.msg(m); r['objs'].append(q)
            if r['name']=='cmn_header_re': r['objs'][0]['texts'][2]=t.split(' ')[0]
            for o in r['objs'] if '·' in t else ():
                if o['layout']=='cmn_btn_tab': o['texts'][16]=t.split('· ')[1]
        O=byf[f]; Q=B.shut(B.copy(O,next(i for i,o in enumerate(O) if o['parent'] is None and o['layout'].startswith('11_')))); w=[o for i,o in enumerate(w) if i not in at]; n=len(w)   # its page takes the place of the page of the area
        to={j:k for k,j in enumerate(j for j in range(len(R[0]['objs'])) if j not in at)}
        for o in w: o['parent']=to.get(o['parent']) if o['parent'] is not None else None
        for i,o in enumerate(Q): o['parent']=0 if i==0 else o['parent']+n
        Q[0]['box'][:2]=[0,50]; Q[0].update(show=1,pile=None,gone=0); R[0]['objs']=w+Q
        for o in w:
            if o['layout']=='cmn_btn_clm_pk' and o['texts'].get(13)=='지역': o['texts'][13]=t[:2]
        s=new(B,screens,'own_%X'%f,t,R); s.states=[]; s.of=of
UNIT=[('',[(0,'중계'),(1,'진군')]),('내 거점',[(11,'수송')]),('적 거점',[(3,'공격')])]   # 7C8050: the rows depend on what was chosen on the map (7CEBF0); 7E5F10 has the word of each number (msg 395, 261, 26B, 27D)
def unit(screens,B):
    """the menu beside an army after its goal was chosen: a screen for each kind of goal"""
    W,N='00_02_01_butai_command_pk','00_02_01_btn_offset_00'; k=next((k for k in screens if k.startswith(W) and N in k),None)
    if not k: return
    s=screens[k]; w=next(r for r in s.roots if r['name']==W)
    for what,rows in UNIT:
        r=copy.deepcopy(w); r['objs'][0]['box'][3]=16+46*len(rows)
        x=s if not what else new(B,screens,'menu_부대 '+what,'부대 메뉴 · '+what,[r])
        if not what: s.roots=[r]; s.loose={}
        x.more=[hit(B,N,[748,357+46*i,123,48],t,id=n,skin=SKIN,rel=[0,0,123,48]) for i,(n,t) in enumerate(rows)]
    s.mapmore=['menu_부대 '+u for u,_ in UNIT if u]
def turn(screens):
    """what 진행 brings: the strategy screen without its menu of commands, and the notice of the save the game makes first (66C9E0). What comes next is up to the war: page.EVENTS"""
    h=screens['hud']; a=next((r for k,s in screens.items() if k.startswith('02_02_03_auto_save') for r in s.roots if r['name']=='02_02_03_auto_save'),None)
    R=[copy.deepcopy(r) for r in h.roots if r['name']=='00_02_00_mein_pk']+([copy.deepcopy(a)] if a else [])
    for o in R[0]['objs']:
        for i,w in list(o['texts'].items()):
            if w and '명령을 내려' in str(w): o['texts'][i]=''   # what the adviser says while orders are given
    for r in R[1:]: r.pop('off',None); r['objs'][0].update(show=1,gone=0,pile=None)
    s=type(h)('turn'); s.__dict__.update({k:copy.copy(v) for k,v in h.__dict__.items() if k not in('roots','wins','hits')}); s.key='turn'; s.title='턴 진행 중'; s.roots=R; s.wins=[]; s.hits=[]; s.states=[]; s.seen=0; s.synthetic=True; s.empty=[]; s.loose={}; s.more=[]; screens['turn']=s
def first(screens,B):
    """the page before the menu of the title: the game waits there for a press at any place"""
    s=next(s for k,s in screens.items() if k.startswith('map_cover+02_00_title')); R=copy.deepcopy(s.roots); o=next(r for r in R if r['name']=='02_00_title_pk_cn')['objs'][0]
    o['first']=1; o['hidden']=sorted({*o['hidden'],*range(12,36)}); x=new(B,screens,'title_first','시작 화면 (누르기 전)',R); x.states=['CTitleState']
    e=screens.get('state_CEndingState')   # it opens with 'title_out' and 'menu_out' of the title window run to their end (44B530): nodes 6 (the name) and 11 (the menu) are gone, with all that hangs on them
    if e:
        r=next(r for r in e.roots if r['name']=='02_00_title_pk_cn'); r['objs'][0]['hidden']=sorted({*r['objs'][0]['hidden'],*range(6,37)}); r['objs'][0]['buttons']=[]
        for o in r['objs'][1:]:
            if o['id'] in(5,8,9,10,35,36): o['show']=0
PICK={   # commands whose list is made with +0x94 = 1: the original first lets the player press the map (CMapSelectState, 8A0D70), and the list comes with the button at the left. title, the list's function, its title, what it was opened from (screen, buttons), the window that opens after a place is pressed
 'pick_area':(0x5af,0x751000,0x58d,'06_12_04_keiryaku_cn',(4,),None),'pick_hire':(0x39a,0x744370,0x58d,'06_07_06_koyou_cn',(4,),None),'pick_move':(0x3af,0x749950,None,'06_03_06_ido',(3,),None),
 'pick_attack':(0x3af,0x7494D0,0x58d,'06_11_06_kougekiyousei_pk',(9,),None),'pick_city':(0x39a,0x617370,0x77,None,(1,),'11_01_12_edit_city'),'pick_place':(0x5af,0x616E00,0x78,None,(2,),'11_01_12_edit_area')}
NEWC='state_CStrategyNewDistrictSelectCityState'; EDITC='own_72EF91'; EDITM='pick_corps'
def bar(roots,name,**k):
    r=copy.deepcopy(next(r for r in roots if r['name']==name)); r['objs']=[o for o in r['objs'] if o['parent'] is None or name=='cmn_footer_re_cn']; return r
def picks(screens,B):
    """the step on the map before a list of places, and the list it can be changed to"""
    import lists
    if 'own_67A430' in screens:   # 6730A0 opens the list of cities for the account of a corps: with CReportDisplayState as the state 8CFAA0 takes the title 0x5F4 and the tabs 1A37F70. The rows are the first cities of the world, as in the other lists
        v=copy.deepcopy(next(q for q in screens.values() if q.title=='외국기술일람')); v.key='list_8CFAA0'; v.title=B.msg(0x5F4); v.empty=[]; v.states=[]; v.seen=0; v.synthetic=True; screens[v.key]=v
        for r in v.roots:
            if r['name'].startswith('cmn_header'): r['objs'][0]['texts'].update({k:v.title for k,t in r['objs'][0]['texts'].items() if t})
        lists.rebuild(v,[],0,(next(q for q in lists.every() if q[0]==0x1A37F70),'code'))
    for k,o,t,a in(('list_74CFF0','list_74B1E0',0x32e,0x1A33D80),('list_55B510','list_723BC0',0x5aa,0x1A2DE70),('list_7461F0','list_748210',0x58f,0x1A344C0),('list_7461F1','list_748210',0x58f,0x1A34510),('list_74E9E0','list_748210',0x58e,0x1A34560),('list_743DD0','list_748210',0x5af,0x1A2E740),('list_754210','list_748210',0x58d,0x1A34660),('list_754211','list_748210',0x58d,0x1A35300),('list_659570','list_65A310',0x5e2,0x1A34940),
        ('list_512A30','list_513C30',0x5cd,0x1A34790),('list_535D90','list_4FC8A0',0x36e,0x1A3BB00),('list_44D7F0','list_44B190',0x2b0,0x1A37FD0),('list_74C090','list_748210',0x32e,0x1A353F0),('list_74B6B0','list_748210',0x32e,0x1A350C0),('list_74BB20','list_748210',0x32e,0x1A35030),('list_74C760','list_748210',0x32e,0x1A33C70),
        ('list_745D20','list_748210',0x58f,0x1A35150),('list_7478D0','list_748210',0x58f,0x1A351E0),('list_7487A0','list_748210',0x58f,0x1A34DE0),('list_752240','list_4FC8A0',0x58d,0x1A3BE20),('list_74F610','list_4FC8A0',0x58d,0x1A3BBC0),('list_74F611','list_4FC8A0',0x58d,0x1A3BC50),('list_7529C0','list_4FC8A0',0x58d,0x1A3BCE0),
        ('list_74A7B0','list_723BC0',0x58c,0x1A2DD50),('list_73B8C0','list_748210',0x73f,0x1A34E30),('list_7279D0','list_753370',0x273,0x1A33810),('list_7E25C0','list_8B71E0',0x262,0x1A3A160)):   # these did not run to their end here (the days of the way are counted for everyone): the same window with the title and the tables their code names. 7461F0 takes the second table for the end of an alliance (+470 = 6)
        if o not in screens: continue
        v=copy.deepcopy(screens[o]); v.key=k; v.title=B.msg(t); v.empty=[]; v.states=[]; v.seen=0; v.synthetic=True; screens[k]=v
        for r in v.roots:
            if r['name'].startswith('cmn_header'): r['objs'][0]['texts'].update({i:v.title for i,x in r['objs'][0]['texts'].items() if x})
            if k in('list_44D7F0','list_752240','list_535D90') and r['name']=='cmn_footer_re_cn':   # these hand no 0x5D over: no way to the map here
                for x in r['objs']: x['buttons']=[b for b in x['buttons'] if b['id']!=14]
        if k in lists.MANY: v.roots=[copy.deepcopy(next(q for q in screens['list_74B1E0'].roots if q['name']==r['name'])) if r['name']=='cmn_footer_re_cn' else r for r in v.roots]
        lists.rebuild(v,[],0,(next(q for q in lists.every() if q[0]==a),'code'))
    L=screens['list_44B190']
    def ground(k,title,foot,words):
        h=bar(L.roots,'cmn_header_re'); h['objs'][0]['texts'][2]=title
        for b in foot['objs'][0]['buttons']:
            if b['id'] in words: b['text']=words[b['id']]; b['texts']={16:words[b['id']]}
        s=new(B,screens,k,title+' (지도에서 고르기)',[h,foot]); s.states=['CMapSelectState']; s.more=[hit(B,'(map)',[0,0,1920,1080],'지도에서 고르기',src='code')]; return s
    for k,(t,f,lt,_,_,after) in PICK.items():
        ground(k,B.msg(t),bar(L.roots,'cmn_footer_re_cn'),{14:B.msg(0x61)}); v=copy.deepcopy(L); v.key=k+'_list'; v.title=(B.msg(lt) if lt else '이동거점선택'); v.seen=0; v.empty=[]; v.states=['목록 %X'%f]
        for r in v.roots:
            if r['name']=='cmn_header_re': r['objs'][0]['texts'][2]=v.title
        lists.rebuild(v,[],0,(lists.tables_of(f)[0],'code')); screens[v.key]=v
        if after:   # the list belongs to the step before this window: 60BF60, 60BC90 close it and only then show the window
            s=screens[after]; s.roots=[r for r in s.roots if r['name']!=lists.NAME and not r['name'].startswith(lists.PARTS)]; s.list=None; s.states=[x for x in s.states if x!='CMapSelectState']
    e=screens['state_CStrategyEditDistrictSelectDistrictState']; m=copy.deepcopy(e); m.key=EDITM; m.title='군단편제 · 군단 메뉴'; m.states=[]; m.seen=0; m.synthetic=True; screens[EDITM]=m   # 735E00: a corps is pressed on the map (+4A0), then its two rows
    e.roots=[r for r in e.roots if r['name']!='cmn_btn_hanyou_defo']
    for r in m.roots:
        if r['name']=='cmn_btn_hanyou_defo': r['objs'][0].update(show=1,gone=0,pile=None)
    n=screens[NEWC]; F=[r for r in n.roots if r['name']=='cmn_footer_re_cn']; s=ground('pick_new','군단신설',copy.deepcopy(F[0]),{14:B.msg(0x5c)}); s.states=['CStrategyNewDistrictSelectCityState']; s.title='군단신설 · 도시 고르기 (지도)'
    n.roots.remove(F[0]); n.title='군단신설 · 도시 고르기 (목록)'
    for a,b in(('pick_new','pick_edit'),(NEWC,'pick_edit_list')):   # 7402B0 opens the same step for a corps that is there (76D060: result 3 of the window)
        v=copy.deepcopy(screens[a]); v.key=b; v.title=v.title.replace('군단신설','군단편제'); v.states=[]; v.seen=0; v.synthetic=True; screens[b]=v
        for r in v.roots:
            if r['name']=='cmn_header_re': r['objs'][0]['texts'][2]='군단편제'
def words(screens,B):
    """words the recording has not, or has on the wrong row: the menu of a region (726AE0: 0 the domestic order, 1 the sortie, 2 the persuasion, 3 the information; one's own region shows 0 and 3) and the map button of the force window (5CDB20: 0x5AD)"""
    s=screens.get('00_02_00_kyoten_command_cn'); r=s and s.roots[0]; o=r and next((o for o in r['objs'] if o['layout']=='cmn_btn_list_checkbox'),None)
    if o and {b['id'] for b in r['objs'][0]['buttons']}=={0,3}:
        q=copy.deepcopy(o); q['box'][1]+=46; o['texts'][16]=B.msg(0x4B7); q['texts'][16]=B.msg(0x5E); o['click']=q['click']=None; r['objs'].append(q)   # the recording's own two buttons stay the ones to press
    for r in screens['11_01_01_00_info_seiryoku0_cn'].roots:
        for b in r['objs'][0]['buttons']:
            if r['name']=='cmn_footer_re_cn' and b['id']==14 and not b.get('text'): b['text']=B.msg(0x5AD); b['texts']={16:b['text']}
BOX='06_03_01_naisei_offset_00+06_03_01_naisei_city_cn'
def region(screens,B):
    """the domestic order from a city opens the list of its regions alone (70AAB0, pressed twice in the recording); a row puts the box of one region (725350) over it. The recording calls the list by the name of the intelligence window, which is made of the same layout"""
    if BOX not in screens: return
    v=copy.deepcopy(screens[BOX]); v.key='own_70AAB0'; v.title='지역 내정 · 목록'; v.states=[]; v.seen=0; v.synthetic=True; v.loose={}; v.empty=[]; v.roots=[r for r in v.roots if r['name']!='06_03_01_naisei_city_cn']; screens[v.key]=v
def pulls(screens,B):
    """a pull-down list (cmn_btn_pulldown_a the first row, _b, _c the last) stands shut in its window: one more screen for each, with the list open. The function that makes the window makes every row, with its place and word;
    a list belongs to the button of the bottom bar that it stands over (page.pulls), as it was pressed in the recording"""
    for k,s in list(screens.items()):
        if any('naisei_city' in r['name'] for r in s.roots): continue   # the box of one region stands over the list: both presses of the list's button came without it
        F={r['fn'] for r in s.roots}; c=next((c for c in B.SC if c['f'] in F and any(o['layout'].startswith('cmn_btn_pulldown') for o in c['objects'])),None)
        if not c or '+list' in k: continue
        rows=collections.defaultdict(list)
        for o in c['objects']:
            if o['layout'].startswith('cmn_btn_pulldown'): rows[o['box'][0]].append(o)
        for x,O in rows.items():
            v=copy.deepcopy(s); v.key=pulled(k,x); v.title=(s.title or '')+' · 펼친 목록'; v.states=[]; v.seen=0; v.synthetic=True; v.tab=None; v.loose={}; v.roots=[r for r in v.roots if not r['name'].startswith('cmn_btn_pulldown')]
            for o in O:
                o=copy.deepcopy(o); o.update(show=1,gone=0,pile=None,parent=None,texts={int(i):t for i,t in o['texts'].items()},colors={int(i):t for i,t in (o.get('colors') or {}).items()}); v.roots.append(dict(name=o['layout'],objs=[o],fn=c['f'],count=1,moved='scene'))
            screens[v.key]=v
def pulled(k,x): return 'pull_%d_'%x+k.replace('#tab','#t')
def helps(screens,B):
    """the help window: eight tabs of rows, and the page a row opens. 84A0C0 stacks rows of 48 from 0x6C left of the list's place; 84C2A0 changes the tab (0 the hints, 1..7 the items of that sort); 84C120 hides the tabs and the list
    while a page (12_01_01_help_offset_02) is open; 849630 writes it. Table 28 has the hints and 29 the items of fixdataexce, their words are 0x9FCA and 0xA05F + 4 * number in msggame_exce, the picture is win_stl_ss_NNN (kind 0x12, 8AE440)"""
    import origlib,struct,current_image as ci
    from origlib.fixdata import _fix
    q4=lambda *A: [v for a in A for v in struct.unpack('<4i',ci.read(a,16))]   # the marks CE and PK at the left of a row are lists of record numbers in the code: 84B0F0, 84B260 for the items and 84B1E0, 84B370 for the hints
    CE={*q4(0x1469D00,0x1469D30,0x1469D40,0x1469D60,0x1469D90,0x1469DB0),0x7C,0x80,*range(0x81,0x92)}; PK={*q4(0x1469D20,0x1469D70,0x1469D50,0x1469DA0,0x1469D80),*range(0x62,0x6F),0x76,0x77,0x79,0x7C,0x7D,0x7E}; HCE={*q4(0x1469CF0,0x1469D10),0x1E}; HPK={*q4(0x1469CE0),0x1F}
    mark=lambda i,ce,pk: [17] if i in ce else [18] if i in pk else [17,18]   # the node that stays hidden: 17 is PK, 18 is CE, and CE is asked first
    f=_fix(True); m=lambda k:origlib.msg(k,'msggame_exce') or ''; H=[(*struct.unpack('<BIIH',r),i) for i,r in enumerate(f.raw_records(28))]; I=[(r[0],r[1],struct.unpack_from('<H',r,0x18)[0],i,struct.unpack_from('<3H',r,0x12)) for i,r in enumerate(f.raw_records(29))]
    rows={0:[(m(0x9FCA+4*n),0x9FCA+4*n,(p,),mark(i,HCE,HPK)) for a,_,n,p,i in H if a in(1,3)]}   # a hint's number is in its record, not its place in the table
    for k in range(1,9): rows[k]=[(m(0xA05F+4*i),0xA05F+4*i,p,mark(i,CE,PK)) for g,a,_,i,p in sorted((q for q in I if q[0]==k and q[1] in(1,3) and q[3]!=0x60),key=lambda q:q[2])]
    N,P='12_01_01_help_offset_04_cn','12_01_01_help_offset_02'
    def art(n): return next((x for x in ('win_stl_ss_%03d%s'%(n,z) for z in('_cn','_pk','')) if x in res.IDX or 'kr_'+x in res.IDX),None)
    def wrap(t):   # its text box is 728 wide and does not squeeze (849F10)
        out=[]
        for line in t.replace('\r','').split('\n'):
            now=''
            for word in re.findall(r'\S+\s*|\s+',line):
                if now and res.text_width(draw.plain(now+word.rstrip()),28)>728: out.append(now); now=''
                now+=word
            out.append(now)
        return '\n'.join(out)
    for k,s in list(screens.items()):
        if not (k.startswith('12_01_01_help_pk+') or k=='state_CEventEditHelpCommandState'): continue
        edit=k.startswith('state_'); tail=[copy.deepcopy(r) for r in s.roots if r['name'].startswith(('cmn_header','cmn_footer'))]; w=next(r for r in s.roots if r['name']=='12_01_01_help_pk'); page=next(r for r in s.roots if r['name']==P)
        s.roots=[r for r in s.roots if r['name'] not in(N,P)]; s.loose={}; s.empty=[]; s.help={}
        L=[i for i,o in enumerate(w['objs']) if o['layout']=='12_01_01_help_offset_03']; hint,item=(next(i for i in L if w['objs'][i]['node']==n) for n in(4,3)); base=copy.deepcopy(w)
        VIEW,ROW=697,48   # the list is scrolled by the pixel (87B4C0 hands the bar the length that does not fit): the last row ends at its lower edge and the first one is cut
        for t,px in [(t,q) for t in([8] if edit else range(8)) for r in [ROW*len(rows[t])-VIEW] for q in ([0] if r<=0 else [*range(0,r,14*ROW),r])]:
            v,x=(s,w) if t in(0,8) and not px else (None,copy.deepcopy(base)); name=lambda a: (k if t in(0,8) else '%s#tab%d'%(k,t+1)) if not a else '%s#tab%d_%d'%(k,t+1,a); first=px//ROW; rest=ROW*len(rows[t])-VIEW
            if v is None: v=new(B,screens,name(px),s.title,[q if q is not w else x for q in s.roots]); v.seen=s.seen; v.help={}
            O=x['objs']
            for i,on in((hint,t==0),(item,t!=0)): O[i].update(show=int(on),pile=None if on else 1); O[i].pop('gone',None)
            if not edit: chosen(O,t)
            else:   # 84A780: one tab, 이벤트편집, and no marks of the pad
                O[0]['buttons']=[b for b in O[0]['buttons'] if b['node']==8 or b.get('style') not in(8,9,10)]; O[0]['buttons'][0].update(text=B.msg(0x2E7),texts={},state=2)
                for o in O:
                    if o['layout']=='cmn_pad_00nsize' and o['node'] in(24,27): o['show']=0; o['pile']=1
                O[0]['hidden']=[*O[0].get('hidden',()),*range(10,24)]
            at=hint if t==0 else item; v.more=[]
            for i,(word,_,_,shut) in enumerate(rows[t]):
                y=ROW*i-px; up,h=max(0,-y),min(ROW,VIEW-y)
                if up>=ROW or h<=0: continue
                o=B.plain(N); o.update(parent=at,box=[596,61+y,1066,ROW],texts={16:word},colors={16:1},hidden=shut)
                if up: o['cut']=up
                if h<ROW: o['clip']=h
                O.append(o); v.more.append(hit(B,N,[697,182+y+up,1066,h-up],word,id=i,rel=[0,y,1066,h],part='row')); v.help[i]='help_%d_%d'%(t,i)
            bar=next(o for o in O if o['layout']=='cmn_scr_put' and o['parent']==at); room=VIEW-24-54; grip=min(room,max(38,VIEW*room//max(VIEW,ROW*len(rows[t])))); top=17+((room-grip)*px//rest if rest>0 else 0)   # 84F230
            bar['sizes']={n:[z[0],top,z[2],64 if int(n) in(32,34,37,40,42) else grip+47] if 31<=int(n)<=44 else z for n,z in bar['sizes'].items()}
            if rest>0:
                if px: v.tab='탭 %d · %d째 줄부터'%(t+1,first+1)
                v.roll={}
                for n,a,y in((3,max(0,px-14*ROW),184),(17,min(rest,px+14*ROW),856)):
                    if a!=px: v.more.append(hit(B,'cmn_scr_put',[1778,y,24,24],'위로' if n==3 else '아래로',id=n,rel=[-4,y-183,24,24],part='scroll')); v.roll[n]=name(a)
            for i,(word,at_,pics,_) in enumerate(rows[t] if not px else ()):
                T=[m(at_+1+j) for j in range(3)]; T=[z for z in T if z] or ['']
                for j,body in enumerate(T):
                    q=copy.deepcopy(page); o=q['objs'][0]; o.update(show=1,pile=None,texts={1:word,7:wrap(body),10:'%d/%d'%(j+1,len(T))}); o.pop('gone',None); pic=art((pics[j] if j<len(pics) else 0) or pics[0])
                    if pic: o['pics']={4:pic}
                    for b in o['buttons']:
                        if (b['id']==11 and j==0) or (b['id']==13 and j==len(T)-1): b['show']=0
                    under=copy.deepcopy(base); u=under['objs'][0]; u['buttons']=[b for b in w['objs'][0]['buttons'] if b['show']] if edit else []; under['objs']=[u]   # the frame stays, the tabs and the list are hidden
                    z=new(B,screens,'help_%d_%d'%(t,i)+('_%d'%(j+1) if j else ''),'도움말 · '+word+(' · %d쪽'%(j+1) if j else ''),[under,q,*copy.deepcopy(tail)]); z.like=k; z.turn={11:'help_%d_%d'%(t,i)+('_%d'%j if j>1 else ''),13:'help_%d_%d_%d'%(t,i,j+2)} if len(T)>1 else {}
def help_links(screens):
    for s in screens.values():
        for h in s.hits:
            to=getattr(s,'help',{}).get(h['id']) if h['layout']=='12_01_01_help_offset_04_cn' else getattr(s,'turn',{}).get(h['id']) if h['layout']=='12_01_01_help_offset_02' else getattr(s,'roll',{}).get(h['id']) if h['layout']=='cmn_scr_put' else None
            if to in screens: h.pop('to',None); h['guess']=[to]
def grouped(presses):
    """notes at each press of the recording which heading of the strategy screen's menu was open (events.py)"""
    g=None
    for p in presses:
        n=next((x for x in p['chain'] if x),None)
        if n=='00_02_00_mein_offset_20_cn' and 1<=p['id']<=6: g=p['id']-1
        elif n=='00_02_00_mein_offset_30_cn': p['mg']=g
def redirect(screens,presses):
    """menu rows are drawn on screens of their own: send the recorded presses there"""
    names=[m for m in screens if m.startswith('menu_') and getattr(screens[m],'group',0)]; cityk=next((k for k,s in screens.items() if s.title=='내 도시 메뉴'),None)
    for p in presses:
        n=next((x for x in p['chain'] if x),None)
        if n is None and p['ctl'] is None and (p['to'] or '').startswith(('00_02_00_kyoten_command','00_02_01_butai_command')): p['screen']='hud'; p['map']=1; continue   # a city or unit marker on the map
        if n=='00_02_00_mein_offset_20_cn' and 1<=p['id']<=6: p['screen']='hud'
        elif n=='00_02_00_mein_offset_30_cn' and p.get('mg') is not None: p['screen']=names[p['mg']]; p['tgt']=None
        elif n=='00_02_01_btn_offset_00' and 'menu_부대 내 거점' in screens:
            p['tgt']=None; p['free']=1; u=next((u for u,R in UNIT if u and p['id'] in[i for i,_ in R]),None); p['screen']='menu_부대 '+u if u else p['screen']
        elif cityk and n in('00_02_00_kyoten_command_cn','00_02_00_kyoten_command_offset_00') and p['screen']==cityk:
            p['tgt']=None; p['free']=1
            if n.endswith('offset_00'): p['screen']='menu_도시 '+('내정' if p['id'] in(3,4) else '이동')
def targets(screens,B):
    """presses nobody made in the recording: follow the table's state to a screen that state opened"""
    of=collections.OrderedDict()
    for k,s in screens.items():
        for st in s.states: of.setdefault(st,k)
    screens['hud'].mapmore=['menu_'+k for k in MENUS]
    for k,s in screens.items():   # the page buttons of a tabbed window
        if '#tab' in k: screens[k.split('#')[0]].mapmore=getattr(screens[k.split('#')[0]],'mapmore',[])+[k]
    import world,classes   # a list is opened by a press on the page whose class keeps it
    for f,(_,_,cls,_) in world.OPENS.items():
        if cls==0x5056E0 and f not in(0x4FCAB0,0x4FC950,0x4A8940,0x4A7660): continue   # the kin are chosen on the page 5D8C80, by its own buttons
        vt=world.table_of(cls); st=classes.class_name(vt) if vt else ''; to='list_%X'%f if f not in LIST else 'state_'+LIST[f]
        for k,s in screens.items():
            if to in screens and to!=k and st and st in s.states: s.mapmore=getattr(s,'mapmore',None) or []; to in s.mapmore or s.mapmore.append(to)
    groups=[k for k,s in screens.items() if getattr(s,'group',0)]
    for h in screens['hud'].hits:
        if h['layout']=='00_02_00_mein_offset_20_cn' and h['id'] in range(1,7): h['to']=collections.Counter({groups[h['id']-1]:1}); h['text']=screens[groups[h['id']-1]].title
    for s in screens.values():
        for h in s.hits:
            if h.get('state') and not h.get('to'): 
                t=of.get(h['state']); h['guess']=[t] if t else []; h['open']=h['state']
