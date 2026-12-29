"""model.pkl -> data.js (for cli.py) + index.html, one file with the pictures inside: press the original's windows in a browser, no server, no game."""
import base64,collections,copy,json,pickle,re,sys
sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent)); import build,lists,res
sys.modules['__main__'].Screen=build.Screen
# our own descriptions, for windows that carry no title of their own
NAME={'cmn_dlg_msg_yesno':'확인 창 (예·아니오)','06_01_01_unit_setup_offset_00':'출병 목표','03_81_08_tinori':'지역이점 (03_81_08_tinori)','02_02_load_pk':'불러오기','CEventEditCommandState':'이벤트 편집','CPersonSelectState':'무장 고르기','CForceShuffleState':'세력 섞기','CSetUpScenarioState':'시나리오 설정','CConfirmSetUpState':'설정 확인','CSelectGovernmentSlotState':'시정 무장 고르기','CCollectionEventPlaybackState':'대화 창','CMapInfoState':'지도 보기','CStrategyAreaDomesticState':'지역 내정','CStrategyAreaHexState':'지역 메뉴','00_90_00_calculator':'숫자 넣기 (계산기)','00_02_01_butai_command_pk':'부대 메뉴','06_01_01_10_goal_offset_07':'지도의 목표 표시','cmn_dlg_msg':'알림 창','06_11_02_20_gold':'금 넣기','CStrategyUserCityHexState':'도시 정보 작은 창','cmn_dlg_msg_jikkobusyo':'실행 무장 알림','CConfigDlgState':'시스템 메뉴','CInfoMenuState':'정보 메뉴','CHelpCommandState':'도움말 메뉴'}
def title(s,screens,opened):
    if getattr(s,'mod',False) and s.title: return s.title
    if s.key=='hud': return '전략 화면'
    if getattr(s,'tab',None): return title(screens[s.key.split('#tab')[0]],screens,opened)+' · '+s.tab
    if s.key.startswith('state_') and (s.title or 'C').startswith((re.split(r'[+#]',s.key[6:])[0],'C')):
        import links; w=links.NAME.get(re.split(r'[+#]',s.key[6:])[0])
        if w: return w+(' · 목록 '+s.key.split('+list')[1][0] if '+list' in s.key else '')+(' · 탭 '+s.key[-1] if '#tab' in s.key else '')
    if s.key.startswith('list_') and not s.title: return '목록 · 탭 %s개'%s.key[5:-4]
    k=s.states[0] if s.states else s.wins[0]['name'] if s.wins else ''
    if k in NAME and not s.title: return NAME[k]
    if '#tab' in s.key: return title(screens[s.key.split('#')[0]],screens,opened)+' · 탭 '+s.key[-1]
    if s.title: return s.title
    lab={'hud':'전략 화면','map_cover+02_00_title_pk_cn+02_00_title_offset_02':'시작 화면'}.get(s.key)
    head=next((t for r in s.roots if r['name'].startswith('cmn_header') for t in r['objs'][0]['texts'].values() if t),'') if not s.key.endswith('#new') else '시나리오 선택'
    return lab or head or opened.get(s.key) or (s.states[0] if s.states else s.wins[0]['name'] if s.wins else s.key)
ROUND={'kettei':'결정','modoru':'뒤로','chushi':'중지','kakunin':'확인','jikkou':'실행','kyohi':'거부','shoudaku':'승낙','next':'다음','konin':'혼인','gikyoudai':'의형제'}
def round_name(s,h):   # a round button carries a picture of its word
    if h['layout']!='cmn_footer_re_cn' or h['box'][2]!=h['box'][3]: return ''   # the plain buttons of that bar have numbers that are nodes of the round ones
    p=next((str(v) for r in s.roots for o in r['objs'] if o['layout']==h['layout'] for b in o['buttons'] if b['node'] in(h['node'],h['id']) for v in b.get('pics',{}).values()),'')
    return next((w for k,w in ROUND.items() if p.endswith('_'+k)),'')
def painted(T,h):   # a button without a word of its own: the words the original painted inside it
    x,y,w,hh=h['box']; q=[t['text'].strip() for t in T if x<=t['box'][0]+t['box'][2]/2<=x+w and y<=t['box'][1]+t['box'][3]/2<=y+hh] if w*hh<200000 else []
    q=[t for t in q if t not in('','－')]; return ' '.join(q) if 1<=len(q)<=3 else ''
def data():
    screens,presses=pickle.loads((res.OUT/'model.pkl').read_bytes()); opened={}; D=[]; at={k:i for i,k in enumerate(screens)}
    for i,s in enumerate(screens.values()):
        j=res.OUT/'img'/f'{i:03d}.json'; TX=json.loads(j.read_text(encoding='utf-8'))['text'] if j.exists() else []
        for h in s.hits: h['word']=(h.get('text') or painted(TX,h) or '').strip()
    import links
    for l in links.join(screens): print('no place for the link',*l)
    for s in screens.values():
        for h in s.hits:
            for t in h.get('to') or h.get('guess') or (): 
                if h.get('text') or h.get('open') and h['word']: opened.setdefault(t,h.get('text') or h['word'])
    f=res.OUT/'mod.pkl'; M=pickle.loads(f.read_bytes()) if f.exists() else {}; at.update({k:len(screens)+i for i,k in enumerate(M)}); base={v.base:k for k,v in M.items() if getattr(v,'base',None)}   # mod.py's screens follow the original's
    for i,(k,s) in enumerate([*screens.items(),*M.items()]):
        H=[]; at_hit={}; ours=getattr(s,'mod',False); j=res.OUT/'img'/f'{i:03d}.json'; TX=json.loads(j.read_text(encoding='utf-8'))['text'] if j.exists() and not ours else []
        for n0,h in enumerate(s.hits):
            if h.get('full') and not h.get('to'): continue
            at_hit[n0]=len(H)
            H.append(dict(b=h['box'],t=(h.get('text') or painted(TX,h) or '').replace('\ue07c','✔') or round_name(s,h) or ('진행' if k=='hud' and h['id']==26 else ''),l=h['layout'],n=h['node'],i=h['id'],s=h['src'],k=h.get('seen',0),to=[at[t] for t,_ in h['to'].most_common()] if h.get('to') else [],g=[at[t] for t in h.get('guess',())],x=h.get('back',0) or int(round_name(s,h)=='뒤로' and not h.get('to')),o=h.get('open') or '',f=('handler %s / functor %s'%(h['click'][1],h['click'][0]) if h.get('click') else (h.get('fn') or '').split('>')[0]),c=int(bool(h.get('cond'))),**({'z':h.get('note') or '','sk':[h.get('style'),h.get('kind')]} if h['src']=='mod' else {})))
        j=res.OUT/'img'/f'{i:03d}_r.json'; rows=json.loads(j.read_text(encoding='utf-8'))['g'] if j.exists() and not ours else []
        for q,g in enumerate(rows):   # radio.py: rows of choice buttons
            for o,n0 in enumerate(g['h']):
                if n0 in at_hit and o not in g['off']: H[at_hit[n0]]['ch']=[q,o]
        # places on the map that opened something without a control
        E={}
        for p in s.empty:
            if p['to']: E[p['to']]=E.get(p['to'],0)+1
        for a in getattr(s,'mapmore',()): E.setdefault(a,0)
        j=res.OUT/'img'/f'{i:03d}.json'; tx=dict(text=s.over) if ours else json.loads(j.read_text(encoding='utf-8')) if j.exists() else dict(text=[],errors=[])
        D.append(dict(key=k,**({'rows':[dict(b=g['b'],on=g['on'],f=['img/'+f for f in g['f']]) for g in rows]} if rows else {}),**({'as':s.like} if getattr(s,'like',None) else {}),**({'al':s.alone} if getattr(s,'alone',None) else {}),**({'sm':s.same} if getattr(s,'same',None) else {}),t=(lambda t,w: t if not ours or not w or t.endswith(w) else t+' · '+w)(title(s,screens,opened) if not ours or s.title else title(screens[s.base],screens,opened),getattr(s,'tab',None)),seen=s.seen,st=s.states,win=[dict(n=r['name'],f=r['fn'],p=r['moved'],b=r['objs'][0]['box']) for r in s.roots],got=s.got,need=s.need,h=H,map=[[at[a],n] for a,n in E.items()],img=s.img if ours else f'img/{i:03d}.webp',**({'mod':1,'base':at.get(getattr(s,'base',None)),'z':getattr(s,'note','')} if ours else {**({'m':at[base[k]]} if k in base else {}),**({'z':s.about} if getattr(s,'about','') else {})}),over=[q for q in tx['text'] if q['over']][:30]))
    import notes,events; D=flow(D,presses if presses[0].get('t') is not None else events.facts(),notes.picks); land(D); chance(D); tidy(D); import kinds; kinds.put(D); return D
DROP={'menu_'+n for n in('임면','인재','계략','외교','군정','결재','도시 이동')}   # pull-downs: gone as soon as one of their windows opens (26 of 26 recorded returns went to the strategy screen)
ASK='cmn_dlg_msg_yesno'
def bare(k): return k.removeprefix('mod_').split('#tab')[0]
def same(a,b): return a.split('#tab')[0]==b.split('#tab')[0] or a.startswith('02_02_load_pk') and b.startswith('02_02_load_pk')   # another page of the same window
def learn(presses):
    """counts of what followed what, from presses in the order they were made (events.json keeps the counts, not the order)"""
    yes={}
    for a,b,c in zip(presses,presses[1:],[*presses[2:],None]):
        if b['screen']==ASK and b['id']==5 and a['s']==b['s'] and a['screen']!=ASK:
            t=b['to'] or (c['screen'] if c and c['s']==b['s'] and c['screen'] and c['screen'].startswith('map_cover') else None); t=None if t=='06_01_01_10_goal_offset_07' else t   # the mark of a goal on the map (18AC10): an army showed it, not this button
            yes.setdefault(a['screen'],t); yes.setdefault('%s|%s'%(a['screen'],a['id']),t)   # which button asked: 시작메뉴 and 데모 플레이 of one menu go to different places
    V=collections.defaultdict(collections.Counter); R=collections.defaultdict(collections.Counter); st=[]; last=None; inner=0; E=collections.defaultdict(collections.Counter); B=collections.defaultdict(collections.Counter); W=collections.defaultdict(collections.Counter); U=collections.Counter(); pre=None   # where the press after each press fell: on the same window, on an older one, or on which new one
    for a,b in zip(presses,presses[1:]):
        if a['s']!=last: st=[]; last=a['s']
        k=a['screen']; st=st[:st.index(k)+1] if k in st else st+[k]; w=b['screen']
        if a['s']!=b['s'] or not k or not w: continue
        r='stay' if same(w,k) else 'close' if w in st or w=='hud' else w; q=a.get('hit')
        if r=='close' and w in st[:-1]:   # does the window that opened it come back
            for n in range(st.index(w)+1,len(st)): B[st[n-1]][st[n],st[n-1]==w]+=1
            if a['button']=='L' and q and w!='hud': U[k,q['id'],q['node'],tuple(q['box'])]+=1
        if a['button']=='R':
            R[k][r,inner]+=1; inner=0
            if pre and pre['screen']==k and pre['button']=='L' and pre['box'][2]: E[k][tuple(pre['box'][2:]),r=='stay']+=1
        else: inner=0 if a['to'] not in(None,k) else inner+1 if r=='stay' else 0
        if len(st)>1 and k.startswith('list_') and a['button']=='L' and a['box'][2]==1464 and r in('stay','close'): W[k][st[-2],r=='close']+=1
        pre=a
        if a['button']=='R': pass
        elif q: V[k,q['id'],q['node'],tuple(q['box'])][r]+=1
    return dict(V=V,R=R,E=E,B=B,W=W,U=U,yes=yes)
def flow(D,facts,more=lambda D:None):
    """what a press closes: x this window, p this one before the next opens, y (yes of a confirmation) the window that asked too, q the original asks first when something was changed, r a rule and no recording"""
    if isinstance(facts,list): facts=learn(facts)
    V,R,E,B,W,U=(facts[k] for k in 'VREBWU'); at={d['key']:i for i,d in enumerate(D)}; yes={k:at.get(t,-1) for k,t in facts['yes'].items()}
    rows=collections.Counter()   # is one press on a row the choice (over 0) or a mark
    for (k,i,n,b),v in V.items():
        if k.startswith('list_') and n is None and b[2]>1000: rows[k]+=v['close']-v['stay']
    for d in D:
        k=bare(d.get('as') or d['key']); stay=lambda f: sum(v for (r,i),v in R[k].items() if r=='stay' and f(i)); shut=lambda f: sum(v for (r,i),v in R[k].items() if r!='stay' and f(i))
        if stay(lambda i:not i)>shut(lambda i:not i): d['nr']=1   # a right press never closes it
        elif stay(lambda i:i)>shut(lambda i:i): d['nr']=2   # the first right press takes back what was pressed inside
        for h in d['h']:
            if h['s']=='mod': continue
            v=V[k,h['i'],h['n'],tuple(h['b'])]; z=tuple(h['b'][2:])
            if d.get('nr')==2 and E[k][z,False] and not E[k][z,True]: h['e']=1   # a tab: nothing inside is open after it
            if not h['to'] and not h['g'] and not h['x'] and h['t']!='뒤로' and z[0]<1400:
                N=[w for w in v if w not in('stay','close','hud',ASK) and w in at and not w.startswith(('menu_부대','00_02_01_butai'))]
                if N and len(v)==1 and v[N[0]]: h.update(to=[at[N[0]]],a=1)   # the next press fell on a window that was made earlier and is shown again
                elif U[k,h['i'],h['n'],tuple(h['b'])]>v['stay']: h['x']=1   # the next press fell on the window below
            if h['x'] and k.startswith('list_') and h['n'] is None and h['b'][2]>1000 and rows[k]<=0: h['x']=0   # a row of a list is chosen, the window stays
            if not h['x'] and k.startswith('list_') and h['n'] is None and h['b'][2]>1000: h['w']=[at[o] for o in sorted({o for o,_ in W[k] if o}) if o in at and W[k][o,True]>W[k][o,False]]   # opened from one of these, one press on a row is the choice
            if h['x'] and h['t']!='뒤로' and v['stay']>v['close']: h['x']=0
            if d['key'].split('#')[0] in lists.ONE and h['n'] is None and h['b'][2]>1000 and h['b'][3]==48: h.update(to=[],g=[],x=1)
            h['to'].sort(key=lambda i:-v['close' if D[i]['key']=='hud' else D[i]['key']])   # stable: the window that was then used comes first
            if h['t']=='결정' and h['to'] and v['close'] and not v[D[h['to'][0]]['key']] and D[h['to'][0]]['key'].startswith('list_'): h.update(to=[],x=1)   # drawn again under the closing list, not opened
            if (k,h['t']) in NEED: h['nd']=NEED[k,h['t']]
            N=h['to'] or h['g'][:1]; T=[D[i]['key'] for i in N]
            if N and k.startswith('list_') and B[k][T[0],False]>B[k][T[0],True]: h['p']=1   # the list does not come back when the window it opened closes
            if '09_01_02_event_talk' in k and h['i']==3 and 'event_talk' in str(h.get('l')): d['map']+=[[i,v[D[i]['key']]] for i in h['to'] if i not in [q for q,_ in d['map']]]; h.update(to=[],g=[],x=1,talk=1)   # one line of a talk; the next lines come from the game's situation
            elif k==ASK: h.update(to=[],g=[],x=1,**({'y':yes} if h['i']==5 else {}))
            elif h['t']=='뒤로' and T==[ASK]: h.update(to=[],g=[],x=1,q=1)   # 738DF0, 735A80: asks when a count of changes is not 0, else closes at once
            elif k.startswith('map_cover+') and N and T[0].startswith('03_81_08_tinori'): h['to']=[]   # the opening goes on by itself
            elif N and (k in DROP or h['t']=='결정' and ('09_01_02_event_talk' in T[0] and '09_01_02_event_talk' not in k or (k,T[0])==('06_09_05_kanshoku','cmn_dlg_msg'))): h['p']=1
            elif h['t'] in('결정','중지') and not N and not h['x']: h.update(x=1,r=1)
    read(D); more(D); K={d['key']:d for d in D}
    for d in D:   # the bar at the bottom does the same on every page of a window
        if '#tab' in d['key'] and not d.get('mod') and bare(d['key']) in K:
            for h in d['h']:
                q=next((q for q in K[bare(d['key'])]['h'] if h['l']==q['l']=='cmn_footer_re_cn' and (q['i'],q['b'])==(h['i'],h['b'])),None)
                if q and h['t']!='뒤로' and not h['to'] and (q['to'] or q['g']): h.update({k:q[k] for k in('to','g','x','p','nt') if k in q})
    for i,d in enumerate(D):   # the press that ends the first page of the title is no button of its menu
        d['h']=[h for h in d['h'] if h['b'][1]+h['b'][3]>0 and h['b'][1]<1080]   # rows a list has scrolled away
        if d['key'].startswith('02_03_00_scenario_sel_re'):   # every row of this list has the same handler, so one row not in the recording does what the recorded ones do
            for f in {h['f'][-7:] for h in d['h'] if h['b'][2]==660}:
                R=[h for h in d['h'] if h['b'][2]==660 and h['f'].endswith(f)]; W={(tuple(h['to'][:1]),h['x']) for h in R if h['k'] and (h['to'] or h['x'])}
                if len(W)==1:
                    t,x=W.pop(); [h.update(g=list(t),x=x,nt='같은 목록의 다른 줄을 누른 기록이 있고, 원작 함수가 같습니다.') for h in R if not h['k']]
        if d['key'].startswith('02_02_load_pk'):   # the same for the places of a save
            R=[h for h in d['h'] if h['b'][2:]==[832,116]]; ask=[at[ASK]] if any(h['to'] and D[h['to'][0]]['key']==ASK for q in D if q['key'].startswith('02_02_load_pk') for h in q['h']) else None
            if ask: [h.update(g=list(ask),x=0,nt='저장이 있는 자리에서는 원작이 예, 아니오를 묻습니다. 여기 그림의 자리는 비어 있습니다.') for h in R if not h['to']]
        if '시작 화면' in d.get('t',''): d['h']=[h for h in d['h'] if h['b']!=[0,0,1920,1080] or h['t']]
        if '시작 화면' in d.get('t',''):
            for h in d['h']:
                if h['t']=='환경설정' and not h['to'] and not h['g']: h.update(g=[n for n,q in enumerate(D) if q['key'].startswith('02_03_02_01_setup_system')][:1],nt='원작 함수 4A5E40이 환경설정 창(CEnvironmentState)을 엽니다.')
    pick(D); region(D); pulls(D)
    i=at.get('title_first')
    if i is not None: D[i]['h']=[dict(t='아무 곳이나 누르기',l='02_00_title_pk_cn',s='code',i=-1,n=None,b=[0,0,1920,1080],to=[next(n for n,d in enumerate(D) if d['key'].startswith('map_cover+02_00_title'))],g=[],x=0,k=0,f='50DEC0',o='CTitleState')]; D[i]['z']='원작은 이 화면에서 아무 곳이나 누르거나 키를 누르면 메뉴를 엽니다. 60초 동안 누르지 않으면 처음 영상으로 돌아갑니다.'
    return D
ABOUT_ARMY='own_8DCDA0'
PLACES={'CStrategyUserCityHexState':'내 도시 메뉴','CStrategyEnemyCityHexState':'적 도시 메뉴','CStrategyUserGateHexState':'아군 관문 메뉴','CStrategyEnemyGateHexState':'적 관문 메뉴','CStrategyEnemyArmyUnitHexState':'적 부대 메뉴'}
def menus(D): return {st:next(i for i,d in enumerate(D) if not d.get('mod') and d['t']==t) for st,t in PLACES.items()}|{'CStrategyUnitTargetState':next((i for i,d in enumerate(D) if d['key']=='own_7DEC21'),None) or next(i for i,d in enumerate(D) if not d.get('mod') and 'CStrategyUnitTargetState' in d['st'] and d['key'].startswith('06_01_01'))}   # no menu of that name: stop here, not a castle that does nothing
TURN='명령 차례가 끝나고 턴이 진행됩니다. 원작은 먼저 자동 저장을 하고, 부대를 움직이고 싸우게 한 다음, 일어난 일의 창을 띄웁니다. 오른쪽 목록에서 그 창을 골라 볼 수 있습니다.'
# what came up between 진행 and the next turn to give orders, in the game watched on 2026-12-29 (13 turns). A turn has none of them or several, in any order
EVENTS=(('own_36AEA0',8),('own_36AEA1',1),('own_36AEA2',0),('state_CEncirclingOccupationMovieState',1),('own_8099F0',3),('09_01_02_event_talk',3))
DUEL=('own_8099F0','own_80B220','own_80A8A0')
def chance(D):
    """links the recording gives that are what happened to come next, not what the button does"""
    sub=next((i for i,d in enumerate(D) if d['key']=='menu_도시 내정'),None); at={d['key']:i for i,d in enumerate(D) if not d.get('mod')}; turn=at.get('turn')
    if turn is not None:
        t=D[turn]; t['h']=[]; t['z']='「진행」을 누른 뒤의 화면입니다. 명령 메뉴는 닫혀 있고 자동 저장 알림이 보입니다. 아래 창은 전황에 따라 뜨거나 뜨지 않습니다. 순서는 정해져 있지 않습니다. 나머지 그림은 명령 차례의 것입니다.'; t['gr']='img/ground.webp' if (res.OUT/'img/ground.webp').exists() else None
        if not t['gr']: del t['gr']
        t['map']=[[at[k],n] for k,n in EVENTS if k in at]+[[at['hud'],13]]; t['mw']={at[k]:'게임 기록의 턴 13번에서 %d번 떴습니다.'%n if n else '게임 기록의 턴 13번에서는 뜨지 않았습니다. 원작 함수 36AEA0이 이 창도 만듭니다.' for k,n in EVENTS if k in at}|{at['hud']:'일어난 일이 끝나면 명령 메뉴가 다시 나옵니다. 게임 기록의 턴 13번 모두 그랬습니다.'}
        for a,b in zip(DUEL,DUEL[1:]): D[at[a]]['map']=[[at[b],3]]; D[at[a]]['mw']={at[b]:'게임 기록의 일기토 3번에서 이 순서로 열렸습니다.'}
    army=at.get('own_7DEC21')
    if army is not None:   # 7DFE2C: what stands at the foot when an army of one's own was pressed, and what each does (7EE690)
        W={18:('부대정보',ABOUT_ARMY,'고른 부대의 정보 창을 엽니다(7C52D0).'),17:('퇴각','hud','부대마다 물러날 곳을 원작이 정하고, 묻지 않고 명령을 내립니다(7C5670). 전략 화면으로 돌아갑니다.'),14:('건설','list_7E25C0','지을 것의 목록을 엽니다(7E25C0). 고르면 지을 자리를 지도에서 고릅니다(7ED030).')}
        for h in D[army]['h']:
            if h['b'][1]>900 and h['i'] in W: w,to,nt=W[h['i']]; h.update(t=w,to=[],g=[at[to]] if to in at else [],x=0,nt=nt)
        menu=next((i for k,i in at.items() if k.startswith('00_02_01_butai_command')),None)
        D[army]['mp']=1; D[army]['h'].insert(0,dict(t='지도에서 고르기',l='(map)',s='code',i=None,n=None,b=[0,0,1920,1080],to=[],g=[menu] if menu is not None else [],x=0,k=0,f='7EE690',o='CStrategyUnitTargetState',nt='목표로 누른 곳 옆에 부대 메뉴가 열립니다. 줄은 누른 곳에 따라 다릅니다(7C8050).'))
    for d in D:
        for h in d['h']:
            if (h.get('l') or '').startswith('cmn_slider'): h['t']=h['t'] or {3:'병사 막대',5:'금 막대',7:'군량 막대'}.get(h['i'],'막대') if d['key'].endswith('06_03_08_yusou') else h['t'] or '막대'; h['nt']='막대를 누르거나 끌면 옆의 숫자가 바뀝니다. 새 창은 열리지 않습니다. 여기서는 숫자가 바뀌지 않습니다.'
    for i,d in enumerate(D):
        k=d['key'].replace('mod_','')
        for h in d['h']:
            if k in('hud','state_CGameState') and h['i']==26: h.update(to=[] if turn is None else [turn],g=[],x=0,nt=TURN)
            if k=='hud' and h['to']==[i]: h['to']=[]   # the button of the box of messages: the strategy screen stays
            if sub is None or h['i']!=2 or h['s']=='preset': continue
            if k=='city' and d.get('mod'): h.update(i=3,to=[],g=[*(q:=next(q for q in D[sub]['h'] if q['i']==3))['to'],*q['g']][:1],x=0,nt='우리 모드가 「내정」 줄을 「지역내정」으로 바꾸어 창을 바로 엽니다.')   # native_domestic_shortcut.inl
            elif d['t']=='내 도시 메뉴' and not d.get('mod'): h.update(to=[],g=[sub],x=0)   # this row only opens the second column (768310)
        if k.startswith('02_02_03_auto_save+') and k.endswith('event_talk'): d['al']='턴이 진행되는 동안 자동 저장이나 일이 있을 때'
        if k=='hud': d['h']=[h for h in d['h'] if not(h['s']=='record' and h['l']=='00_02_00_mein_pk' and h['b'][2:]==[126,32])]   # the name of an area on the map, where it stood in the recording
def tidy(D):
    """places that can be pressed where the game has no button: 1 a place the layout file keeps for a button and the code did not use, 2 a part with no word, no result and no picture (a row of a pull-down that is shut), 3 the same place twice"""
    import numpy as np; from PIL import Image
    n=[0,0,0]; go=lambda h: h['to'] or h['g'] or h['x']
    for d in D:
        keep=[]; im=None; H=d['h']
        for h in H:
            x,y,w,b=h['b']; live=go(h) or h['k'] or h.get('nt') or h.get('cs') or 'ch' in h
            if not live and h['s']=='preset' and (not h['t'] or any(q is not h and q['s']!='preset' and q['b'][1]<y+b/2<q['b'][1]+q['b'][3] and q['b'][0]<x+w/2<q['b'][0]+q['b'][2] and q['b'][3]<2*b for q in H)): n[0]+=1; continue
            if not live and any(q is not h and go(q) and max(abs(m-o) for m,o in zip(q['b'],h['b']))<=2 for q in H): n[2]+=1; continue
            if not live and not h['t'] and h['s'] in('scene','record'):
                if im is None: f=res.OUT/d['img']; im=np.asarray(Image.open(f).convert('RGBA')).astype(float) if f.exists() else 0
                if not isinstance(im,int):
                    z=im.shape[1]/1920; q=im[max(0,int(y*z)+2):int((y+b)*z)-2,max(0,int(x*z)+2):int((x+w)*z)-2]
                    if not q.size or q[...,3].max()<30 or q[...,:3].std(axis=(0,1)).max()<3: n[1]+=1; continue
            keep.append(h)
        d['h']=keep
    print('places taken away: not used by the code %d, no picture %d, twice %d'%tuple(n))
def land(D):
    """ground.py: the land under the strategy screen, and a press on each castle and gate in sight -> the menu of its state (459D30)"""
    f=res.OUT/'ground.json'
    if not f.exists() or not (res.OUT/'img/ground.webp').exists(): return
    G=json.loads(f.read_text(encoding='utf-8')); own=next((d for d in D if d['key']=='hud'),None); seen=dict(own['map']) if own else {}
    menu=menus(D); import extra; own_={n:next(i for i,d in enumerate(D) if d['t']==t and not d.get('mod')) for n,(t,_) in extra.bases().items()}   # each base has the menu the game makes for it (ground.py menus)
    far=sorted(set(own_.values())-set(menu.values()))
    for d in D:
        if d['key'] not in('hud','mod_hud','state_CGameState'): continue
        d['gr']='img/ground.webp'; d['mn']={q:dict(o=q,to=[t] if seen.get(t) else [],g=[] if seen.get(t) else [t]) for q,t in [*menu.items(),*((str(n),t) for n,t in own_.items())]}   # what a press on a castle opens, for those that come into sight when the land is dragged
        for q in G:
            t=own_.get(q['n'],menu[q['state']])
            h=dict(b=q['b'],t=q['name'],l='(castle)',n=None,i=None,s='scene',k=0,to=[],g=[],x=0,f='459D30',o=q['state'],cs=1,nt='누른 곳: '+q['name']+''+('. 메뉴의 글과 값은 이 그림을 만든 부대 기준입니다.' if 'Unit' in q['state'] else '. 메뉴의 줄은 이 거점 것이고, 그 뒤 창의 값은 이 그림을 만든 거점 기준입니다.'))
            h['to' if seen.get(t) else 'g']=[t]; d['h'].append(h)
def pick(D):
    """places are pressed on the map, or in the list the button at the left brings (extra.PICK)"""
    import extra
    at={d['key']:i for i,d in enumerate(D) if not d.get('mod')}; G='06_09_02_gundan_create_new_cn'; E='state_CStrategyEditDistrictSelectDistrictState'; edit=next((k for k in at if k.startswith('11_01_11_info_menu_option_new+')),None); OF={G:'pick_new',extra.EDITC:'pick_edit'}   # the window about a corps and its step of cities
    if 'pick_area' not in at: return
    T={k:(a or edit,b,c) for k,(_,_,_,a,b,c) in extra.PICK.items()}
    def put(h,to,nt=None,x=0):
        for q in('a','r','q','w','p','nt'): h.pop(q,None)
        G=[at[to]] if to else []; h.update(to=G if h['k'] else [],g=[] if h['k'] else G,x=x,**({'nt':nt} if nt else {})); return h
    def swap(h,to,nt=None): put(h,to,nt)['p']=1
    LIST='왼쪽 아래 단추로 지도와 목록을 오갑니다.'
    for k,(a,b,c) in T.items():
        for d in D:
            if d.get('mod') or bare(d['key']) not in(k,k+'_list',a,c): continue
            for h in d['h']:
                if bare(d['key'])==a and h['i'] in b and (h['b'][2]>=190 or a==edit) and h['b'][1]<900: put(h,k,'원작은 먼저 지도에서 누르게 합니다(설정 +0x94, CMapSelectState). '+LIST)
                elif d['key']==k and h['l']=='(map)': swap(h,c,'지도에서 도시나 지역을 누르면 그곳의 편집 창이 열립니다.') if c else put(h,None,'지도에서 고른 곳이 정해지고, 앞의 창으로 돌아갑니다. 탐색기는 고른 곳을 구분하지 않으므로 어디를 눌러도 됩니다.',1)
                elif d['key']==k and h['i']==14: swap(h,k+'_list',LIST)
                elif bare(d['key'])==k+'_list' and h['i']==14 and h['b'][1]>900: swap(h,k,LIST)
                elif bare(d['key'])==k+'_list' and h['b'][2]>1000 and h['b'][3]<=48: swap(h,c) if c else put(h,None,None,1)
                elif bare(d['key'])==c and h['t'] in('결정','뒤로'): swap(h,k,'원작은 %s 다음 도시나 지역을 지도에서 고르게 합니다. 거기서 닫으면 편집 메뉴로 돌아갑니다(60BF60, 60BC90).'%('바꾼 것을 적용하고' if h['t']=='결정' else '(바꾼 것이 있으면 물은 뒤)'))
    for d in D:
        if d.get('mod'): continue
        k=bare(d['key'])
        T=[h for h in d['h'] if (h.get('l') or '').startswith('cmn_btn_tab') and h['i'] is not None]   # the tabs a window made itself, and the recorded places under them
        for h in T if not any(h['to'] or h['g'] for h in T) else ():
            to=k if h['i']==0 else '%s#tab%d'%(k,h['i']+1)
            for q in d['h']:
                if q['b']==h['b'] and to in at and to!=d['key'] and k+'#tab2' in at: q['g']=[at[to]]
        for h in d['h']:
            if k=='menu_임면' and h['i']==45 or k in OF and h['i']==4 and h['b'][2]==260: put(h,OF.get(k,'pick_new'),'원작은 먼저 지도에서 성을 눌러 고르게 합니다(737570). '+LIST)
            elif k in OF.values() and h['l']=='(map)': put(h,None,'지도에서 누른 성이 골라지거나 풀립니다. 여러 성을 고른 뒤 「결정」을 누릅니다.')
            elif k in OF.values() and h['i']==14: swap(h,extra.NEWC if k=='pick_new' else k+'_list',LIST)
            elif k=='pick_edit' and h['t']=='결정': put(h,None,'고른 성으로 바꾸고 군단편제 창으로 돌아갑니다(76BFE0).',1)
            elif k=='pick_new' and h['t']=='결정': swap(h,G,'고른 성으로 만들 군단의 창이 열립니다.')
            elif k in(extra.NEWC,'pick_edit_list') and h['b'][1]>900 and (h['i']==14 or h['t'] in('결정','뒤로')): swap(h,'pick_new' if k==extra.NEWC else 'pick_edit','목록에서 고른 것을 지도에 옮깁니다(737570).' if h['t']=='결정' else LIST)
            elif k==extra.EDITM and h['t']=='군단편제': swap(h,extra.EDITC,'고른 군단의 창이 열립니다(76C170).')
            elif k==extra.EDITM and h['t']=='군단해산': put(h,ASK,'원작은 먼저 물어봅니다. 「예」를 누르면 군단을 해산합니다(73EC00).')
            elif k==extra.EDITM and h['t']=='뒤로': swap(h,E,'메뉴를 닫고 다시 군단을 고릅니다(735E00).')
            elif k==extra.EDITC and h['t'] in('뒤로','다음'): swap(h,E,'원작은 %s군단을 고르는 지도로 돌아갑니다(76D000).'%('' if h['t']=='뒤로' else '바꾼 것을 적용하고 '))
            elif k==extra.EDITC and h['t']=='결정': h['nt']='원작은 바꾼 것을 적용하고 전략 화면으로 돌아갑니다(76D029, 73ED40).'
        if k==E and not any(h['l']=='(map)' for h in d['h']): d['h'].insert(0,swap_map(at[extra.EDITM]))
        if k.startswith('pick_') and not k.endswith('_list') or k in(E,extra.EDITM,'cmn_header_re+cmn_footer_re_cn','state_CStrategyGihouState') or k.startswith('state_CStrategyCampaign') and '고르기' in d['t']: d['mp']=1   # only the map lies under it: the window that asked is put away
def region(D):
    """city -> the list of regions -> the box of one region over it (extra.region). From the menu of a region too: the game makes the box at once but shows it when a row is pressed (677 and 1844 pressed the list where the open box has its buttons)"""
    import extra
    at={d['key']:i for i,d in enumerate(D)}; a,b=at.get('own_70AAB0'),at.get(extra.BOX)
    if a is None or b is None: return
    if D[b].get('nr')==2: del D[b]['nr']   # the first right press shut the box and left the list, which the recording calls by the same name
    foot={h['i']:h for h in D[b]['h'] if h.get('l')=='cmn_footer_re_cn' and h['b'][3]==128}
    for d in D:
        for h in d['h']:
            if b in h['to']+h['g']: h.update(to=[a],g=[])
    foot=copy.deepcopy(foot); [h.update(to=[],g=[],x=1,nt='지역 창만 닫히고 목록으로 돌아갑니다(기록 1845).') or h.pop('p',None) for h in D[b]['h'] if h.get('l')=='cmn_footer_re_cn' and h['i']==4]
    o=at.get('06_03_01_naisei_city_cn')   # the list of officers over the box: the button with the officer's name opens it (1620), a right press shuts it (1621)
    if o is not None:
        for h in D[b]['h']:
            if h.get('l')=='cmn_dlg_officer_new': h.update(to=[],g=[o],x=0,nt='지역을 맡을 무장의 목록이 지역 창 위에 열립니다.')
        for h in D[o]['h']:
            if h['t'] in('결정','뒤로') and h.get('l')=='cmn_footer_re_cn': h.update(to=[],g=[],x=1); h.pop('p',None)
    for h in D[a]['h']:
        if h.get('l')=='cmn_footer_re_cn' and h['i'] in foot and h['b'][3]==128: h.update({k:copy.deepcopy(v) for k,v in foot[h['i']].items() if k in('to','g','x','p')})
        elif h['b'][2]>1000 and h['b'][3]==48: h.update(to=[b],g=[],x=0,nt='고른 지역의 창이 목록 위에 열립니다(725350).')
def pulls(D):
    """the button under a pull-down list opens it, a row shuts it (extra.pulls)"""
    import extra
    at={d['key']:i for i,d in enumerate(D) if not d.get('mod')}
    for k,i in at.items():
        for q in [q for q in at if q.startswith('pull_') and q==extra.pulled(k,int(q.split('_')[1]))]:
            x=int(q.split('_')[1]); d=D[at[q]]; d['of']=k; d['t']=D[i]['t']+' · 펼친 목록'; b=next((h for h in D[i]['h'] if (h.get('l') or '')=='cmn_footer_re_cn' and h['b'][2]==160 and h['b'][0]<=x<h['b'][0]+160),None)
            d['h']=[dict(h,to=[],g=[],x=1,nt='목록의 줄을 고르면 목록이 닫힙니다. 고른 줄대로 창의 값이 바뀌지만, 탐색기의 그림은 바뀌지 않습니다.') for h in d['h'] if (h.get('l') or '').startswith('cmn_btn_pulldown')]
            for h in d['h']: h['t']=(h['t'].split() or [''])[-1]   # not the words of the list behind the row
            if b:
                d['t']=D[i]['t']+' · '+b['t']; b.update(to=[],g=[at[q]],x=0); b.pop('p',None)
def swap_map(to): return dict(t='지도에서 고르기',l='(map)',s='code',i=None,n=None,b=[0,0,1920,1080],to=[],g=[to],x=0,k=0,f='735E00',o='',p=1,nt='지도에서 누른 군단의 메뉴가 열립니다(군단편제, 군단해산).')
ANY={'cmn_dlg_msg':'865520','cmn_dlg_msg_jikkobusyo':'865610','own_4E5180':'511A10'}   # the windows that wait for a press at any place (3F60B0) and the function that asks
def read(D):
    """what the original's code says of the windows and buttons the recording has no answer for (nt: the words to show)"""
    at={d['key']:i for i,d in enumerate(D)}
    for d in D:
        k=d['key'].split('#tab')[0]
        if d.get('mod'): continue
        if k in ANY:
            for h in d['h']: d['map']+=[[i,h.get('k',0)] for i in h['to'] if i not in [q for q,_ in d['map']]]; h.update(to=[],g=[],x=1,talk=1)
            d['h'].insert(0,dict(t='아무 곳',s='code',i=-1,n=None,b=[0,0,1920,1080],to=[],g=[],x=1,k=0,f=ANY[k],o='',talk=1))
        if k in REPLY: d['nr']=3
        for h in d['h']:
            if k==ASK and h['i'] in(5,13): h['t']=h['t'] or ('예' if h['i']==5 else '아니오')   # their words are pictures
            if k=='list_5C9B10' and h['i']==0x7ffffffd: h['t']=h['t'] or '감상'   # so is this one
            if k=='state_CStrategyLearnState' and h['t']=='결정' and not h['to']: h.update(x=0,g=[at[ASK]]); h.pop('r',0)   # 75D130: step 5 asks (words 598B, 598C) before the tactic is learnt
            if h['s']=='mod' or h['to'] or h['g'] or h['x']: continue
            if h['t']=='다음' and k=='06_09_02_gundan_create_new_cn' and 'cmn_header_re+cmn_footer_re_cn' in at: h.update(g=[at['cmn_header_re+cmn_footer_re_cn']],p=1)   # 754750 ends this window, the step after it asks for the target (737C00)
            elif h['t']=='다음' and 1: h['nt']='원작은 명령을 내린 뒤 창을 닫지 않고 비워서 다음 명령을 받습니다(736D50, 735F60, 739420, 739540, 739990, 739FC0, 73A080).' if k!='state_CStrategyLearnState' else '원작은 먼저 예·아니오를 묻습니다. 예이면 전법을 익히고, 창을 닫지 않고 비워서 다음 무장을 고르게 합니다(737050, 75D130).'
            elif h['t'] in('승낙','거부') and '00_40_05' in ' '.join(w['n'] for w in d['win']): h.update(x=1,nt='원작은 답을 정하고 이 창을 닫습니다. 그다음 상대와의 대사가 나옵니다(814040).')
            elif (k,h['t']) in OPEN and OPEN[k,h['t']][0] in at: h.update(g=[at[OPEN[k,h['t']][0]]],nt=OPEN[k,h['t']][1])
            elif (k,h['t']) in SAYS: h['nt']=SAYS[k,h['t']]
            elif k in SHUT and h['t'] in SHUT[k][0]: h.update(x=1,nt='원작 코드에서 이 단추는 창을 닫습니다(%s).'%SHUT[k][1])
OPEN={('list_5C9B10','감상'):('state_CPoemEventState','고른 시문의 이벤트를 엽니다(634210).'),
      ('state_CEventEditChangeEventListState','실행'):('state_CEventEditChangeState','이벤트 제어에서 온 목록이면 고른 이벤트를 편집합니다. 같은 창이 복사, 묶기, 켜고 끄기, 미리 보기에도 쓰입니다(60D630).')}
SAYS={('state_CCollectionEventSelectListState','실행'):'원작은 고른 이벤트를 틀고, 끝나면 이 목록으로 돌아옵니다(60AE80).'}
REPLY={'own_80C500','own_80C950','own_80CD40','own_80D440','own_80E560'}   # 813940 looks at the right press only while the map is shown
SHUT={'09_01_01_event_list_pk_cn+09_01_01_event_list_offset_00_cn+09_01_01_event_list_offset_02':(('실행',),'83C9F0: 고른 이벤트를 튼 뒤 닫습니다'),'state_CEventResultState':(('확인',),'83E280'),'state_CProposalAdoptState':(('확인',),'734170'),'state_CReportDisplayState':(('확인',),'67DF60'),'own_67A430':(('확인',),'67E0A0'),'state_CStrategyMediationState':(('혼인','의형제'),'7372D0')}
NEED={('menu_인재','논공'):'명령서나 금이 부족하거나 승격할 무장이 없으면 원작은 이 단추를 막습니다(70FA90).'}   # what the original checks before a row of a menu can be pressed
def at_(D,i): return next(n for n,d in enumerate(D) if d['key']==D[i]['key'].split('#tab')[0])
CITY='00_02_00_kyoten_command'; GOAL='06_01_01_10_goal_offset_07'
def done(D,st):
    """an order was given: the menu of the city it came from is gone too. Cancelled, the game shows that menu again (2026-12-27, 출진 and 호출). The menu of an army goes the same way (진군 and 중계, 3 of 3)"""
    while len(st)>1 and D[st[-1]]['key'].startswith((CITY,'menu_도시','menu_관문','menu_적','menu_아군','menu_내','state_CStrategyEnemyArmy','00_02_01_butai_command','menu_부대',GOAL)): st=st[:-1]
    return st
ASKED=[None]   # the button pressed last before a question
def step(D,st,h):
    """the windows that are open after a press (page's press() does the same)"""
    st=list(st)
    def go(t):
        if D[t]['key'] in('hud',) or D[t]['key'].startswith('map_cover+'): return [t]
        return (st[:-1] if st and same(D[st[-1]]['key'],D[t]['key']) else st)+[t]
    if 'y' in h and len(st)>1:
        k=bare(D[st[-2]]['key']); t=h['y'].get('%s|%s'%(k,ASKED[0]),h['y'].get(k,-1)); st=done(D,st[:-2] or st[:1]); return go(t) if t>=0 else st
    N=h['to'] or h['g']; ASKED[0]=h['i']
    if N:
        if h.get('p') and len(st)>1: st.pop()
        if h.get('p') and h['t']=='결정': st=done(D,st)
        return go(N[0])
    return st[:-1] if (h['x'] or len(st)>1 and at_(D,st[-2]) in h.get('w',())) and len(st)>1 else st
HTML='''<!doctype html><html lang="ko"><meta charset="utf-8"><title>원작 UI 탐색기</title><style>
:root{--ink:#e9e4d6;--dim:#a39c89;--line:#3b3a33;--bg:#1b1c19;--gold:#d9b45b;--new:#7fb7d8}*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 "Malgun Gothic",sans-serif;display:grid;grid-template-columns:minmax(0,1fr) 340px;height:100vh}
main{padding:12px;display:flex;flex-direction:column;gap:8px;min-width:0}header{display:flex;gap:8px;align-items:center;flex-wrap:wrap}h1{font-size:16px;margin:0 8px 0 0}
#stage{position:relative;width:min(100%,calc((100vh - 130px)*16/9));aspect-ratio:16/9;background:#34463c;overflow:hidden}
#land{position:absolute;inset:0;overflow:hidden}#land canvas{width:100%;height:100%;display:block}#land i{position:absolute;pointer-events:none}
#stage{touch-action:none}#stage img{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
.h{position:absolute;background:none;border:1px solid transparent;padding:0;cursor:pointer;border-radius:3px}.h:hover,.h:focus-visible{background:#d9b45b44;border-color:var(--gold);outline:0}
.show .h{border-color:#d9b45b88}.show .h.m{border:2px solid #7fc4ee}.show .h.g{border:1px dashed var(--new)}.show .h.q{border-color:#8886}
button.b,input,select{font:inherit;color:var(--ink);background:#2a2b26;border:1px solid var(--line);border-radius:4px;padding:4px 10px}button.b:hover{border-color:var(--gold)}
aside{border-left:1px solid var(--line);padding:12px;overflow:auto;display:flex;flex-direction:column;gap:10px}aside h2{font-size:13px;margin:0;color:var(--gold)}
ul{list-style:none;margin:0;padding:0}li button{width:100%;text-align:left;background:none;border:0;color:inherit;font:inherit;padding:3px 4px;cursor:pointer;border-radius:3px}li button:hover{background:#2f302a}
.d{color:var(--dim);font-size:12px;overflow-wrap:anywhere}#say{min-height:42px}.new{color:var(--new)}</style>
<main><header><h1>원작 UI 탐색기</h1><button class="b" id="home">시작 화면</button><button class="b" id="hud">전략 화면</button><button class="b" id="close">닫기 (Esc)</button><label><input type="checkbox" id="mods"> 우리 모드</label><label><input type="checkbox" id="boxes"> 누를 수 있는 곳 보기</label><span id="path" class="d"></span></header>
<div id="stage"></div><div id="say">그림에서 단추를 누르세요. 게임에서 열리던 화면이 열립니다.</div></main>
<aside><div><h2 id="name"></h2><div id="info" class="d"></div></div><div id="mapbox"><h2 id="maph">지도, 탭, 목록을 거쳐 열기</h2><ul id="map"></ul></div><div><h2>이 화면의 단추</h2><ul id="btns"></ul></div><div><h2>모든 화면</h2><input id="find" placeholder="화면 이름 찾기" style="width:100%"><ul id="all"></ul></div></aside>
<script>/*DATA*/</script><script>
const $=i=>document.getElementById(i),S=D;let st=[];const T=S.findIndex(s=>s.key==='title_first'),H=S.findIndex(s=>s.key==='hud');
const el=(t,p={},x)=>{const e=Object.assign(document.createElement(t),p);if(x)e.textContent=x;return e};
if(!S.some(s=>s.mod))$('mods').parentElement.hidden=true;   // nothing of a mod in here
const on=()=>$('mods').checked,R=i=>on()&&S[i].m!=null?S[i].m:i;   // the same screen with the mod's parts
const big=s=>s.win.some(w=>w.b[2]>=1900&&w.b[3]>=1000)&&s.key!=='hud';
const label=h=>h.t||(h.s==='mod'&&h.z?h.z.split('.')[0]:h.to.length===1?'→ '+S[h.to[0]].t:'이름 없음')+' · '+h.l+(h.n!=null?' #'+h.n:h.i!=null?' id '+h.i:'');
function say(t,n){$('say').replaceChildren(el('div',{},t),el('div',{className:'d'+(n&&n.startsWith('!')?' new':'')},(n||'').replace(/^!/,'')))}
const tab=i=>S[i].key.split('#tab')[0],same=(a,b)=>tab(a)===tab(b)||[a,b].every(i=>S[i].key.startsWith('02_02_load_pk'));let inner=0,asked=null,brings=null;const lines={};   // lines: list -> the words over its bottom buttons, from the button that opened it
function go(i,why){i=R(i);if(S[i].key==='hud'||S[i].key.startsWith('map_cover+'))st=[];inner=0;if(st.length&&same(st.at(-1),i))st.pop();else lines[tab(i)]=brings;brings=null;st.push(i);draw();if(why)say('「'+S[i].t+'」 창을 열었습니다.',why);else say('지금 화면: '+S[i].t)}
function back(){inner=0;if(st.length>1){st.pop();draw();say(S[st.at(-1)].t+' 화면으로 돌아왔습니다.')}}
const done=a=>{while(a.length>1&&/^(00_02_00_kyoten_command|menu_도시|menu_관문|menu_적|menu_아군|menu_내|state_CStrategyEnemyArmy|00_02_01_butai_command|menu_부대|06_01_01_10_goal_offset_07)/.test(S[a.at(-1)].key))a=a.slice(0,-1);return a};
function press(h){brings=h.li?h:null;
 if(h.s==='mod'){const n='우리 모드 단추. '+(h.z||'');if(h.to.length){if(S[st.at(-1)].key.startsWith('mod_')&&S[h.to[0]].key.replace(/[0-9]+$/,'')===S[st.at(-1)].key.replace(/[0-9]+$/,''))st.pop();return go(h.to[0],n)}if(h.x)return back();return say('「'+(h.t||'이름 없음')+'」 단추는 새 화면을 열지 않습니다.',n)}
const f=(h.nd?h.nd+' ':'')+(h.f?'원작 함수: '+h.f+'. ':'')+(h.o?'원작 상태: '+h.o+'. ':'');
 if(h.y&&st.length>1){const k=S[st.at(-2)].key.replace(/^mod_/,'').split('#tab')[0],t=h.y[k+'|'+asked]??h.y[k]??-1;st=done(st.slice(0,-2));if(t>=0)return go(t);if(!st.length)st=[R(H)];draw();return say(S[st.at(-1)].t+' 화면으로 돌아왔습니다.','확인 창과 물어본 창이 함께 닫혔습니다.')}
 if(h.ch){const i=st.at(-1);(sel[i]??={})[h.ch[0]]=h.ch[1];if(!h.to.length&&!h.g.length&&!h.x){inner=h.e?0:1;draw();return say('「'+(h.t||'이름 없음')+'」 단추를 골랐습니다.','고른 표시만 옮깁니다. 창의 다른 값은 원작에서 달라질 수 있습니다. '+(h.nt||f))}}
 asked=h.i;if((h.to.length||h.g.length)&&h.p&&st.length>1){st.pop();if(h.t==='결정')st=done(st)}
 if(h.to.length)return go(h.to[0],(h.nt?h.nt+' ':'')+f+(h.k?'게임 기록에서 '+h.k+'번 눌렀습니다.':'')+(h.to.length>1?' 다른 때에는 '+h.to.slice(1).map(i=>S[i].t).join(', ')+' 화면도 열렸습니다.':''));
 if(h.g.length)return go(h.g[0],'!기록과 대조 안 됨. 원작 코드에서 찾은 연결입니다. '+(h.nt||f));
 if(h.x||(h.w||[]).some(i=>st.length>1&&tab(i)===tab(st.at(-2)))){back();if(h.q||h.r||h.talk||h.nt)say('지금 화면: '+S[st.at(-1)].t,h.nt?h.nt:h.talk?'대사가 더 있으면 원작은 다음 대사를 보여 줍니다. 여기에는 한 대사만 있습니다.':h.q?'원작은 바꾼 것이 있으면 닫기 전에 확인 창을 엽니다.':'!기록과 대조 안 됨. 다른 창의 같은 단추처럼 닫았습니다.');return}
 if(h.op){inner=0;return say('「'+label(h)+'」 단추는 다른 창을 엽니다. 여기에서는 그 창으로 이어지지 않습니다.','!기록과 대조 안 됨. '+h.nt)}
 inner=h.e?0:1;if(h.nt)return say('「'+label(h)+'」 단추는 새 화면을 열지 않습니다.',h.nt);if(h.k)return say('「'+label(h)+'」 단추는 새 화면을 열지 않았습니다.',f+'게임 기록에서 '+h.k+'번 눌렀습니다.');
 say('「'+label(h)+'」 단추가 여는 화면을 아직 모릅니다.','!게임 기록에 이 단추를 누른 적이 없습니다. '+f)}
// The land under the strategy screen, drawn here as ground.py draws it (ground, spot): it is dragged, and the wheel takes it one step nearer or farther, toward what the mouse points at, in half a second (17670, 16A90, 13A90)
const L={ok:0,box:el('div',{id:'land'}),press:el('div'),x:0,z:0,show(){}};
(async()=>{if(typeof M==='undefined')return;const c=el('canvas',{width:1920,height:1080}),g=c.getContext('webgl2',{preserveDrawingBuffer:true});if(!g)return;
 const load=u=>new Promise((y,n)=>{const i=new Image;i.onload=()=>y(i);i.onerror=n;i.src=u});let hi,la,sg;try{[hi,la,sg]=await Promise.all([load(M.high_png),load(M.land_webp),load(M.signs_webp)])}catch{return}
 const cv=el('canvas',{width:M.size[0],height:M.size[1]}),k=cv.getContext('2d',{willReadFrequently:true});k.drawImage(hi,0,0);const q=k.getImageData(0,0,cv.width,cv.height).data,HH=new Float32Array(cv.width*cv.height);for(let i=0;i<HH.length;i++)HH[i]=M.low+(q[4*i]*256+q[4*i+1])/65535*(M.high-M.low);
 const high=(x,z)=>HH[Math.min(M.size[1]-1,Math.max(0,Math.trunc(z/100)))*M.size[0]+Math.min(M.size[0]-1,Math.max(0,Math.trunc(x/100)))];
 const sh=(t,s)=>{const o=g.createShader(t);g.shaderSource(o,s);g.compileShader(o);if(!g.getShaderParameter(o,g.COMPILE_STATUS))console.error(g.getShaderInfoLog(o));return o},p=g.createProgram();
 g.attachShader(p,sh(g.VERTEX_SHADER,`#version 300 es\nvoid main(){vec2 v=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);gl_Position=vec4(v,0,1);}`));
 g.attachShader(p,sh(g.FRAGMENT_SHADER,`#version 300 es
precision highp float;uniform highp sampler2D H;uniform sampler2D T;uniform vec2 C;uniform float D,F,W;out vec4 o;
float h(vec2 v){return texelFetch(H,clamp(ivec2(v/100.),ivec2(0),textureSize(H,0)-1),0).r;}
void main(){vec2 r=vec2(gl_FragCoord.x-960.,540.-gl_FragCoord.y)/F;float z=0.;for(int i=0;i<6;i++)z=h(C+r*(D-z));vec2 v=C+r*(D-max(z,W));
float e=h(v+vec2(100,0))-h(v-vec2(100,0))+h(v+vec2(0,100))-h(v-vec2(0,100)),d=clamp((W-h(v))/W,0.,1.);vec3 t=texture(T,v/50./vec2(textureSize(T,0))).rgb*clamp(1.-e/900.,.45,1.9)*1.35;
o=vec4(d>0.?vec3(34,62,92)/255.*(1.-.45*d):t,1);}`));g.linkProgram(p);g.useProgram(p);const U=n=>g.getUniformLocation(p,n),tex=(n,f)=>{g.activeTexture(g.TEXTURE0+n);g.bindTexture(g.TEXTURE_2D,g.createTexture());f();for(const a of[g.TEXTURE_WRAP_S,g.TEXTURE_WRAP_T])g.texParameteri(g.TEXTURE_2D,a,g.CLAMP_TO_EDGE)};
 tex(0,()=>{g.texImage2D(g.TEXTURE_2D,0,g.R32F,M.size[0],M.size[1],0,g.RED,g.FLOAT,HH);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.NEAREST);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MAG_FILTER,g.NEAREST)});
 tex(1,()=>{g.texImage2D(g.TEXTURE_2D,0,g.RGBA,g.RGBA,g.UNSIGNED_BYTE,la);g.generateMipmap(g.TEXTURE_2D);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.LINEAR_MIPMAP_LINEAR)});
 g.uniform1i(U('H'),0);g.uniform1i(U('T'),1);const F=960/Math.tan(M.angle/2);g.uniform1f(U('F'),F);g.uniform1f(U('W'),M.water);g.viewport(0,0,1920,1080);
 const N=M.signs.map(s=>{const i=el('i'),b=el('button',{className:'h'});i.style.backgroundImage='url('+M.signs_webp+')';L.box.append(i);L.press.append(b);
  b.onclick=()=>{const m=L.menu&&(L.menu[s.n]||L.menu[s.state]);if(m)press({b:[0,0,0,0],t:s.name,l:'(castle)',n:null,i:null,s:'scene',k:0,x:0,f:'459D30',cs:1,nt:'누른 곳: '+s.name+''+(s.state.includes('Unit')?'. 메뉴의 글과 값은 이 그림을 만든 부대 기준입니다.':'. 메뉴의 줄은 이 거점 것이고, 그 뒤 창의 값은 이 그림을 만든 거점 기준입니다.'),...m})};b.title=s.name+' · (castle)';b.setAttribute('aria-label',b.title);return[s,i,b]});
 L.box.prepend(c);[L.x,L.z]=M.at;L.d=M.fars[4];L.s=4;L.menu=null;L.names=()=>N.filter(([,i])=>!i.hidden).map(([s])=>s.name);
 L.show=()=>{const w=M.size[0]*100,e=M.size[1]*100;L.x=Math.min(w,Math.max(0,L.x));L.z=Math.min(e,Math.max(0,L.z));const D=L.d+high(L.x,L.z);g.uniform2f(U('C'),L.x,L.z);g.uniform1f(U('D'),D);g.drawArrays(g.TRIANGLES,0,3);
  for(const[s,i,b]of N){const P=s.p[L.s===4?0:1];if(!P){i.hidden=b.hidden=true;i.style.display='none';continue}const[u,v,a,c,x,y]=P,d=D-s.y,X=Math.round(960+F*(s.x-L.x)/d)+x,Y=Math.round(540+F*(s.z-L.z)/d)+y,no=X+a<0||Y+c<0||X>1920||Y>1080;i.hidden=b.hidden=no;i.style.display=no?'none':'';if(no)continue;
   const o={left:X/19.2+'%',top:Y/10.8+'%',width:a/19.2+'%',height:c/10.8+'%'};Object.assign(i.style,o,{backgroundSize:M.sheet[0]/a*100+'% '+M.sheet[1]/c*100+'%',backgroundPosition:u/(M.sheet[0]-a)*100+'% '+v/(M.sheet[1]-c)*100+'%'});Object.assign(b.style,o)}};
 const st_=$('stage'),live=e=>st.length&&(L.menu||S[st.at(-1)].mp)&&(e.target===st_||L.box.contains(e.target)||L.press.contains(e.target)||e.target.dataset.map!=null),at=e=>{const r=st_.getBoundingClientRect();return[(e.clientX-r.left)/r.width*1920,(e.clientY-r.top)/r.height*1080]};let from=null,moved=0,run=0;
 st_.addEventListener('pointerdown',e=>{moved=0;from=e.button===0&&live(e)?[...at(e),L.x,L.z]:null;run++});
 addEventListener('pointermove',e=>{if(!from)return;const[x,y]=at(e);if(!moved&&Math.hypot(x-from[0],y-from[1])<8)return;moved=1;L.x=from[2]-(x-from[0])/F*L.d;L.z=from[3]-(y-from[1])/F*L.d;L.show()});
 addEventListener('pointerup',()=>{if(from&&moved)say('지금 화면: '+S[st.at(-1)].t,'지도를 끌었습니다. 보이는 거점과 부대: '+(L.names().slice(0,12).join(', ')||'없음')+'.');from=null});
 st_.addEventListener('click',e=>{if(moved){moved=0;e.stopPropagation();e.preventDefault()}},true);
 st_.addEventListener('wheel',e=>{if(!live(e))return;e.preventDefault();const n=L.s+(e.deltaY>0?1:-1);if(n<4||n>6)return say('지금 화면: '+S[st.at(-1)].t,n<4?'더 가까운 단계는 원작이 비스듬히 보며 산과 성을 3D로 그립니다. 여기에는 없습니다.':'가장 먼 단계입니다.');
  const[x,y]=at(e),d0=L.d,d1=M.fars[n],x0=L.x,z0=L.z,r=++run,t0=performance.now();L.s=n;const f=()=>{if(r!==run&&!from)return;const t=Math.min(1,(performance.now()-t0)/500);L.d=d0+(d1-d0)*t;if(!from){L.x=x0+(x-960)/F*(d0-L.d);L.z=z0+(y-540)/F*(d0-L.d)}L.show();if(t<1)requestAnimationFrame(f)};f();say('지금 화면: '+S[st.at(-1)].t,'지도의 확대 단계 '+n+'. '+(n===4?'표시판에 병사 수가 보입니다. 부대 표시는 이 단계에서만 보입니다.':'표시판은 깃발만 보입니다.'))},{passive:false});
 L.go=(n,s=4)=>{const q=M.signs.find(q=>q.name===n);if(!q)return 0;L.x=q.x;L.z=q.z;L.s=s;L.d=M.fars[s];L.show();return 1};
 L.ok=1;draw()})();
const sel={};   // screen -> row of choice buttons -> the one pressed; forgotten when the window is closed
function pics(x){const s=S[x],gr=s.gr?L.ok?[L.box]:[el('img',{src:typeof P==='undefined'?s.gr:P[s.gr],alt:'지도'})]:[],C=Object.entries(sel[x]||{}).map(([g,o])=>[s.rows[g],o]).filter(([g,o])=>g.on!==o),im=el('img',{src:s.img,alt:s.t}),X=v=>v/19.2+'%',Y=v=>v/10.8+'%';
 if(C.length)im.style.clipPath='polygon(evenodd,0 0,100% 0,100% 100%,0 100%,0 0,'+C.map(([{b:[a,b,c,d]}])=>[[a,b],[a+c,b],[a+c,b+d],[a,b+d],[a,b]].map(([x,y])=>X(x)+' '+Y(y)).join(',')+',0 0').join(',')+')';   // the row is cut out of the picture and the other one laid in the hole
 const ln=lines[tab(x)];return [...gr,im,...(ln?[Object.assign(el('img',{src:typeof P==='undefined'?ln.li:P[ln.li],alt:ln.ln}),{style:'top:'+904/10.8+'%;height:'+48/10.8+'%;bottom:auto'})]:[]),...C.map(([g,o])=>{const e=el('img',{src:typeof P==='undefined'?g.f[o]:P[g.f[o]],alt:'',className:'pick'}),[a,b,c,d]=g.b;Object.assign(e.style,{left:X(a),top:Y(b),width:X(c),height:Y(d),right:'auto',bottom:'auto'});return e})]}
function draw(){for(const k in sel)if(!st.some(x=>tab(x)===tab(k)))delete sel[k];const i=st.at(-1),s=S[i],g=$('stage');let a=0;st.forEach((x,k)=>{if(big(S[x]))a=k});
 g.replaceChildren(...(s.mp?[H,i]:st.slice(a)).flatMap(x=>{const p=pics(x);if(lines[tab(i)]&&x!==i&&S[x].key!=='hud')p.forEach(e=>{if(!e.className&&!e.style.clipPath)e.style.clipPath='polygon(evenodd,0 0,100% 0,100% 100%,0 100%,0 0,0 '+912/10.8+'%,100% '+912/10.8+'%,100% '+944/10.8+'%,0 '+944/10.8+'%,0 '+912/10.8+'%,0 0)'});return p}));   // one line at a time: that of the window below goes
 const size=h=>h.cs?1e6:h.b[2]*h.b[3]*(h.to.length||h.g.length||h.x?.7:1);   // small above large; of two on the same place the one that does something; a castle lies under every window
 const put=(s)=>[...s.h].filter(h=>!(h.cs&&L.ok)).sort((a,b)=>size(b)-size(a)).forEach(h=>{const b=el('button',{className:'h'+(h.s==='mod'?' m':h.to.length||h.x?'':h.g.length?' g':' q'),title:label(h),onclick:()=>press(h)});if(h.l==='(map)')b.dataset.map='';b.setAttribute('aria-label',label(h));Object.assign(b.style,{left:h.b[0]/19.2+'%',top:h.b[1]/10.8+'%',width:h.b[2]/19.2+'%',height:h.b[3]/10.8+'%'});g.append(b)});
 if(s.key.startsWith('menu_')&&st.length>1){const p=S[st.at(-2)];p.h.forEach(h=>{if(!h.cs&&h.to.some(t=>S[t].key.startsWith('menu_'))){const b=el('button',{className:'h',title:label(h),onclick:()=>{st.pop();press(h)}});Object.assign(b.style,{left:h.b[0]/19.2+'%',top:h.b[1]/10.8+'%',width:h.b[2]/19.2+'%',height:h.b[3]/10.8+'%'});g.append(b)}})}
 if(L.ok){L.menu=s.mn||null;if(s.mn)g.append(L.press);L.show();if(s.mn)put(s)}if(!L.ok||!s.mn)put(s);$('path').textContent=st.map(x=>S[x].t).join(' › ');$('name').textContent=s.t;
 const est=s.win.filter(w=>w.p==='estimate').length;
 $('info').textContent=(s.mod?'우리 모드 화면. 자리와 모양은 설치된 화면 자료와 소스로 계산했습니다. 게임에서 실제로 보이는지는 여기서 알 수 없습니다. '+(s.z||'')+' ':s.z?s.z+' ':'')+(s.sm?'「'+s.sm+'」와 같은 창입니다. 전략 화면에서는 그 메뉴로 열립니다. ':'')+(s.al?'단추가 아니라 게임이 진행 중에 스스로 여는 화면입니다('+s.al+'). ':'')+(s.seen?'게임 기록에서 '+s.seen+'번 열렸습니다. ':s.mod?'':'기록과 대조 안 됨. 게임 기록에 없는 화면이고, 원작 코드로 만들었습니다. ')+(s.need?'기록된 부품 '+s.need+'개 가운데 '+s.got+'개를 코드 실행으로 다시 만들었습니다. ':'')+(est?'창 '+est+'개는 자리를 어림했습니다. ':'')+(s.st.length?'상태: '+s.st.join(', ')+'. ':'')+'창: '+s.win.map(w=>w.n+(w.f?' ('+w.f+')':'')).join(', ');
 $('mapbox').hidden=!s.map.length;$('maph').textContent=s.key==='turn'?'턴 중에 뜨는 창':s.mw?'다음에 열리는 창':'지도, 탭, 목록을 거쳐 열기';$('map').replaceChildren(...s.map.map(([t,n])=>{const l=el('li');l.append(el('button',{onclick:()=>go(t,s.mw&&s.mw[t]?s.mw[t]:S[st.at(-1)].key.includes('event_talk')?'게임 기록에서 다음 대사로 열린 창입니다.':n?'게임 기록에서 지도를 눌러 '+n+'번 열렸습니다.':'!기록과 대조 안 됨. 원작 코드에서 찾은 길입니다. 원작은 그 사이에 목록이나 지도에서 고르게 할 수 있습니다.')},S[t].t));return l}));
 const named=s.h.filter(h=>h.t||h.k||h.to.length||h.g.length);$('btns').replaceChildren(...named.map(h=>{const l=el('li'),b=el('button',{onclick:()=>press(h)},label(h));if(h.g.length&&!h.to.length)b.append(el('span',{className:'d new'},'  기록과 대조 안 됨'));l.append(b);return l}))}
function list(){const q=$('find').value.trim();$('all').replaceChildren(...S.map((s,i)=>[s,i]).filter(([s])=>(!s.mod||on()&&s.base==null)&&(!q||(s.t+s.key+s.st).toLowerCase().includes(q.toLowerCase()))).map(([s,i])=>{const l=el('li'),b=el('button',{onclick:()=>{st=[R(H)];go(i)}},s.t);if(!s.seen)b.append(el('span',{className:'d new'},s.mod?'  우리 모드':'  기록 없음'));l.append(b);return l}))}
$('mods').onchange=()=>{st=on()?st.map(R):st.map(i=>S[i].mod?S[i].base:i).filter(i=>i!=null);if(!st.length)st=[T];list();draw();say(on()?'우리 모드의 단추와 창을 함께 보여 줍니다. 「누를 수 있는 곳 보기」를 켜면 우리 단추에 파란 테두리가 생깁니다.':'원작 화면만 보여 줍니다.')};
$('home').onclick=()=>{st=[];go(T)};$('hud').onclick=()=>{st=[];go(H)};$('close').onclick=back;$('find').oninput=list;$('boxes').onchange=e=>$('stage').classList.toggle('show',e.target.checked);
$('stage').oncontextmenu=e=>{e.preventDefault();if(S[st.at(-1)].nr===2&&inner){inner=0;return say('지금 화면: '+S[st.at(-1)].t,'원작에서는 첫 오른쪽 누름이 안에서 고른 것을 풉니다. 한 번 더 누르면 닫힙니다.')}if(S[st.at(-1)].nr===3)return say('지금 화면: '+S[st.at(-1)].t,'원작 코드에서 이 창은 오른쪽 누름을 받지 않습니다(813940). 승낙이나 거부를 눌러야 합니다.');if(S[st.at(-1)].nr===1)return say('지금 화면: '+S[st.at(-1)].t,'게임 기록에서 이 창은 오른쪽 누름으로 닫히지 않았습니다.');back()};addEventListener('keydown',e=>{if(e.key==='Escape')back()});list();{const f=[...$('say').childNodes];go(T);$('say').replaceChildren(...f)}
</script></html>'''
if __name__=='__main__':
    d=data(); (res.OUT/'data.js').write_text('const D='+json.dumps(d,ensure_ascii=False)+';',encoding='utf-8'); 
    uri=lambda f: 'data:image/%s;base64,'%f[-4:].strip('.')+base64.b64encode((res.OUT/f).read_bytes()).decode()
    m=res.OUT/'map.json'; land_=',M='+json.dumps({**json.loads(m.read_text(encoding='utf-8')),'high_png':uri('img/map_high.png'),'land_webp':uri('img/map_land.webp'),'signs_webp':uri('img/map_signs.webp')},ensure_ascii=False).replace('</','<\\/') if m.exists() else ''
    P={}   # a picture that is used twice is kept once
    def pic(f): u=uri(f); return P.setdefault(u,len(P))
    one=json.dumps([{**x,'img':uri(x['img']),**({'rows':[{**g,'f':[pic(f) for f in g['f']]} for g in x['rows']]} if 'rows' in x else {}),**({'gr':pic(x['gr'])} if 'gr' in x else {}),'h':[{**h,'li':pic(h['li'])} if 'li' in h else h for h in x['h']]} for x in d],ensure_ascii=False).replace('</','<\\/')
    (res.OUT/'index.html').write_text(HTML.replace('/*DATA*/','const D='+one+',P='+json.dumps(list(P))+land_+';'),encoding='utf-8')   # previews and mail viewers do not load files that lie beside the page
    pr=[h for s in d for h in s['h']]; print('screens',len(d),'rectangles',len(pr),'open a screen',sum(bool(h['to']) for h in pr),'by table only',sum(bool(h['g'] and not h['to']) for h in pr))
