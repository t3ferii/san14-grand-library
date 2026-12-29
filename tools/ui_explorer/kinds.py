"""Puts what walk.py read from the machine code on the buttons no recording and no table tells anything of (kinds.json): the press opens a window (h.g, or h.op when the
explorer has no picture of it or it is one of several), it closes this one (h.x), or it only changes what this window shows (h.nt). kd marks them."""
import json,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
# handlers that the rule of walk.py leaves open and that were read by hand: first handler (or the last one heard) -> (the numbers it is about, the screens, what it does)
ENV='02_03_02_01_setup_system'
READ=[('84C800',None,'','도움말의 쪽을 넘깁니다(84C825, 8498B0, 849630).'),
 ('660FC0',(1,),'','막대의 값을 가장 작게 합니다(62FD00).'),('660FC0',(2,),'','막대의 값을 한 칸 줄입니다(62FD00).'),('660FC0',(3,),'','막대의 값을 한 칸 늘립니다(62FD00).'),('660FC0',(4,),'','막대의 값을 가장 크게 합니다(62FD00).'),
 ('7A9EE0',None,'','고른 방책의 설명을 보여 줍니다(772FF0).'),
 ('662240',None,ENV,'설정 값을 바꿉니다(63D010).'),('661350',None,ENV,'설정 값을 바꿉니다(6379E0, 637B80).'),('6613D0',None,ENV,'고른 줄의 설명을 보여 줍니다(631350).'),('661C10',None,ENV,'다른 줄의 고른 표시를 지웁니다(6312B0).'),
 ('662640',None,'','고른 곡을 들려주거나 멈춥니다(637760).'),
 ('7AA840',None,'','군단에 맡길 건설을 켜고 끕니다(766FD0).'),('7A98B0',(4,6,19,29,31,33,35,37,39,41,43),'','군단에 맡길 일을 켜고 끕니다(767330).'),
 ('862920',range(16),'','계산기에 숫자를 넣습니다(85F640).'),('862670',range(18),'','계산기에 숫자를 넣습니다(85F720).'),
 ('862920',(16,17),'','!계산기를 닫습니다(85F640).'),('862670',(18,19),'','!계산기를 닫습니다(85F720).'),
 ('84C7D0',None,'','도움말의 묶음을 펼치거나 접습니다(84C2A0).'),
 *[(h,None,'','표의 줄을 이 칸의 값으로 다시 늘어놓습니다(%s).'%f) for h,f in(('661420','63D960'),('7A9DE0','778C60'),('307640','2F4360'),('564570','53F370'),('4590D0','455B00'),('848380','845BB0'))],
 ('662270',None,'','목소리를 들려줍니다(62FEC0).'),('6615B0',range(7),'','보여 줄 그림의 종류를 바꿉니다(62E9A0).'),('661070',None,'','보여 줄 그림의 종류를 바꿉니다(63CBE0).'),
 ('564BF0',(12,13,14),'','창의 쪽을 바꿉니다(52F560).'),('87B9B0',None,'','보여 줄 그림의 종류를 바꿉니다(878F90).'),('7AA9C0',(3,4,5),'','무장마다 줄 상을 스스로 고릅니다(6C6810).'),
 ('6847B0',(1,2,3,4,5,6,7,8,11,12,13,14),'','그래프에 보일 군단과 항목을 고릅니다(682D70).')]
CALC='00_90_00_calculator'; DLG='CDialogGameStateBase<%s>'
# the state or dialog that is named on the way -> (the screen, what to say)
WHERE={DLG%'CCalculatorDialog':(CALC,'수를 넣는 계산기가 열립니다'),DLG%'CMCalculatorDialog':('own_8558A0','수를 넣는 계산기가 열립니다'),DLG%'CStrategyButtonSelect3Dlg':('own_6EFFA0','기간을 고르는 창이 열립니다'),DLG%'CStrategyAmountSelectDlg':(None,'금액을 고르는 창이 열립니다'),
 DLG%'CCmnWaitTimeDialog':(None,'창을 잠시 치우고 지도를 보여 줍니다'),'CInputStringState':(None,'글자를 넣는 창이 열립니다'),'CCmnYesNoState':('cmn_dlg_msg_yesno','예, 아니오를 묻습니다. 물을 것이 없으면 묻지 않기도 합니다'),'CInfoMenuState':('11_01_00_info_menu_pk_cn','정보 메뉴가 열립니다'),
 'CNewItemSelectState':(None,'신명품을 고르는 목록이 열립니다'),'CEditPersonSelectState':(None,'신무장을 고르는 목록이 열립니다'),'CHistoryItemSelectState':('list_55B510','명품을 고르는 목록이 열립니다'),'CHistoryPersonSelectState':(None,'사실무장을 고르는 목록이 열립니다'),
 'CEditNewPersonalitySelectState':(None,'신개성을 고르는 목록이 열립니다'),'CEditPersonImportState':(None,'신무장 데이터를 고르는 창이 열립니다'),'CEditPersonSan13ImportState':(None,'「삼국지13」의 무장 데이터를 고르는 창이 열립니다'),
 'CEventNarrationState':(None,'알릴 말이 있으면 대사 창이 열립니다'),'CStrategyStrategicState':('own_7322ED','지역회유 창이 열립니다'),'CEventPlaybackState':('09_01_02_event_talk','이벤트를 처음부터 보여 줍니다')}
INFO={'CInfoDlgState','CCollectionMenuState','CInfoMenuState','CPersonSelectState','CReportDisplayState'}   # 8B7CD0 / 8EE090: the detail window of one thing
def blank(h):
    """a button of the original of which neither the recording nor a table says what it does"""
    l=h.get('l') or ''; return not(h['s']=='mod' or h['to'] or h['g'] or h['x'] or 'ch' in h or any(h.get(k) for k in('kd','w','nt','talk')) or l=='00_03_00_list_re' or l.startswith('cmn_btn_tab'))
def judge(q):
    """[kind, screen, words] of one walked button (walk.py), or None"""
    r=q.get('r')
    if not r: return None
    N=dict(r['names'])
    for z in r['poll'].values(): N.update(z['names'])
    at=sorted({w[2] if len(w)>2 else w[1] for w in N.values()}); ev='(원작 코드 %s).'%', '.join(at[:2]); W=r['went']; first=W[0] if W[0] not in('862870','564990') or len(W)<2 else W[1]
    if W[0]=='660FC0' and q['i']==5 and len(W)==2: return ['o',CALC,'수를 넣는 계산기가 열립니다(원작 코드 62FD00).'] if W[1]!='5655B0' else None
    if q['b'].startswith('11_01_12_edit_seiryoku') and q['i']==0 and 'CCmnYesNoState' in N: return ['o',None,'작위를 고르는 목록이 열립니다. 작위를 바꾸면 예, 아니오를 묻기도 합니다(원작 코드 618DF0, 583C30).']   # the list has no state of its own
    if N:
        if INFO<=set(N):
            import links
            w=re.sub(r'[^가-힣]','',q['w']); t='list_45F2E0' if w=='무장' else '11_01_01_00_info_seiryoku0_cn' if w=='세력확인' else links.ABOUT.get(w); return ['o',t if isinstance(t,str) else None,'상세 창이나 목록이 열립니다'+ev]
        if len(N)>1:
            if set(N)=={'CStrategyCityDomesticState','CStrategyDomesticState','CStrategySceneryInvestSceneryState'}: return ['o',None,'알림의 종류에 따라 도시내정, 지역내정, 명승투자 창이 열립니다'+ev]
            if set(N)=={DLG%'CCalculatorDialog',DLG%'CStrategyAmountSelectDlg'}: return ['o',None,'금액을 고르는 창이나 계산기가 열립니다'+ev]
            if set(N)=={'CSetUpScenarioSeniorState','CSetUpScenarioState'}: return ['o','CSetUpScenarioState','이 판의 시나리오 설정이 열립니다'+ev]
            return None
        n=next(iter(N)); t,s=WHERE.get(n,(n,'이 창이 열립니다')); return ['o',t,s+ev]
    if q['v']=='value': return ['v',None,'이 창의 값이나 표시만 바꿉니다(원작 코드 %s).'%', '.join(dict.fromkeys(W[-2:]))]
    for h,I,b,s in READ:
        if h==first and (I is None or q['i'] in I) and q['b'].startswith(b): return ['x' if s[0]=='!' else 'v',None,s.lstrip('!')]   # '!': it closes the window
def put(D):
    K=json.loads((HERE/'kinds.json').read_text(encoding='utf-8')); at={}
    for i,d in enumerate(D):
        if d.get('mod'): continue
        at.setdefault(d['key'],i)
        for s in d['st'][:1]: at.setdefault(s,i)
    n=dict(v=0,o=0,g=0,x=0); lost=set()
    for d in D:
        if d.get('mod') or d['key'].split('#')[0] not in K: continue
        T=K[d['key'].split('#')[0]]
        for h in d['h']:
            z=T.get('%s@%s'%(h['i'],h.get('l')))
            if not z or h['s']=='mod' or h['to'] or h['g'] or h['x'] or h['k'] or any(h.get(k) for k in('w','nt','ch','talk')): continue
            kind,t,s=z; h['kd']=1; h['nt']=s
            if kind=='o':
                if t and t not in at: lost.add(t)
                if t in at: h['g']=[at[t]]; n['g']+=1
                else: h['op']=1; n['o']+=1
                if t=='cmn_dlg_msg_yesno':   # 634B00, 5556D0, 4EA020, 4EA0F0, 4EA4D0, 50C6A0, 7425C0: a yes changes the values and the window that asked stays
                    k=d['key'].split('#tab')[0]
                    for y in(y for a in D for y in a['h'] if 'y' in y): y['y'].setdefault('%s|%s'%(k,h['i']),at[k])
            elif kind=='x': h['x']=1; n['x']+=1
            else: n['v']+=1
    print('buttons told from the machine code: only this window',n['v'],', closes it',n['x'],', opens a screen here',n['g'],', opens a window not linked here',n['o'],'; no such screen:',sorted(lost)); return n
