"""Recording + rebuilt scenes -> screens (what opens together), their pictures and what each press leads to.
Every pressable rectangle says where it comes from: 'scene' (the original's code, offline), 'record' (the box the game reported), 'table' (docs/orig/ui_native.md)."""
import bisect,collections,functools,json,os,re,struct,sys,time
from PIL import Image,ImageFilter
import res,draw,lists
import settings   # one module a line: feature_deps.py follows the first name only
import faces
import ui_record as u, current_image as ci
REC=res.ROOT/'research/ui_viewer_probe/record_20261225_later.csv'
NOISE=('cmn_ani_info','cmn_tooltip','cmn_blur','cmn_narration','00_81_','00_82_','cmn_mrker','cmn_out_white','cmn_movie','cmn_bg','13_00_','02_02_01_loading','11_00_01_offset','11_01_05_00_info','11_01_06_00_info')
COMMON=('cmn_','00_03_00_list','11_00_01_offset')
DONOR={'12_01_01_help_offset_04_en','06_07_03_item_en','09_01_01_event_list_offset_00_en','11_01_08_00_item_en','11_01_05_00_info_area0_en','11_01_06_00_info_gundan0_en','11_01_01_00_info_seiryoku0_en','06_03_05_naisei_city_en'}   # layouts whose body the mod replaced with a window of its own; the mod was on while the recording ran
LATER=res.ROOT/'research/ui_viewer_probe/record_20261227.csv'   # a long game recorded after the pictures were right: only what its presses opened and closed is taken (later)
SHIFT=191+1546+360+8-1920   # src/native_officer_filter.inl make_room: a list with the mod's find panel stands this much further left
K=1.5   # client 1280x720 -> the game's 1920x1080
def msg(i):
    t=res.message(i); return re.sub(r'\x1b..|\[.*?\]','',t) if t else ''
# HUD group: first row and (value, message, state) in the order the original registers them (ui_native.md 4.9)
MENU=[('임면',0,[(0xc,0x15,'CStrategyGovernmentState'),(0xd,0x19,'CStrategyPostState'),(0xe,0xa3,'CStrategyDoctrinePanelState'),(0xf,0x16,'CStrategyNewDistrictState'),(0x10,0x17,'CStrategyEditDistrictState'),(0x12,0x73b,'CStrategyPersonGroupMoveState'),(0x11,0x73a,'CStrategyPersonGroupEditState')]),
 ('인재',2,[(0x13,0x11,'CStrategySearchState'),(0x14,0x12,'CStrategyEmployState'),(0x1c,0x859,'CStrategyHireState'),(0x15,0x13,'CStrategyItemState'),(0x16,0x23,'CStrategyRewardState'),(0x1a,0x9e,'CStrategyCreditRankupState'),(0x1b,0x9f,'CStrategyCreditGiveState'),(0x17,0x14,'CStrategyBanishState'),(0x18,0x1a,'CStrategyLearnState'),(0x19,0x7e5,'CStrategyMediationState')]),
 ('계략',4,[(0x23,9,'CStrategyStrategicState'),(0x22,8,'CStrategyStrategicState'),(0x24,0xa,'CStrategyStrategicState'),(0x21,7,'CStrategyStrategicState'),(0x20,6,'CStrategyStrategicState'),(0x25,0x6f0,'CStrategyStrategicState'),(0x26,0xc5,'CStrategyStrategicState')]),
 ('외교',6,[(0x27,0xb,'CStrategyDiplomacyState'),(0x28,0xc,'CStrategyDiplomacyState'),(0x29,0xd,'CStrategyDiplomacyState'),(0x2a,0xe,'CStrategyDiplomacyState'),(0x2c,0x10,'CStrategyDiplomacyState'),(0x2b,0xf,'CStrategyDiplomacyState'),(0x2d,0x92,'CStrategyDiplomacyState')]),
 ('군정',8,[(0x1d,0x9c,'CStrategySpyHomeState'),(0x1e,0x9d,'CStrategySpyAwayState'),(0x1f,0xc6,'CStrategySpyInspectState')]),
 ('결재',10,[(0x2e,0x1b,'CProposalAdoptState'),(0x2f,0x1c,'CEventCommandState'),(0x30,0x2eb,'CEventEditChangeEventListState'),(0x32,0x7e,'CStrategyTradeState')])]
def sane(t):   # a number the game had not filled when the code ran
    return re.sub(r'-?\d{7,}|\d{4,}(?=[%％])','0',t) if isinstance(t,str) else t
SUBROW=[29,34,40,45,50,55,60,65,70,75,80,85,90,95,100]   # 00_02_00_mein_offset_30_cn: the node of each of the 15 rows
def load_scenes():
    S=[]
    for p in sorted(res.OUT.glob('scenes*.json')): S+=json.loads(p.read_text(encoding='utf-8'))
    N={s['f']:s for p in sorted(res.OUT.glob('world_*.json')) for s in json.loads(p.read_text(encoding='utf-8'))}   # the same functions run on a real game state (world.py)
    S+=[q for f,q in N.items() if f not in {s['f'] for s in S}]   # world.EXTRA: the runs on blanks never saw these
    return [s for s in (spare(better(s,N.get(s['f']))) for s in S) if s['objects']]
def spare(q):
    """a part the game keeps hidden at the corner, with no size and no owner, to copy rows from: never on the screen"""
    O=q['objects']; out=set()
    for i,o in enumerate(O):
        if o['parent'] in out or o['parent'] is None and o.get('show')==0 and not any(o['box']) and ('_offset' in o['layout'] or o['layout']=='cmn_bar'): out.add(i)
    if out:
        at={i:n for n,i in enumerate(i for i in range(len(O)) if i not in out)}; q['objects']=[dict(O[i],parent=at.get(O[i]['parent'])) for i in at]
    return q
def size(s): return sum(1+len(o['buttons'])+sum(1 for t in o['texts'].values() if t) for o in s['objects'])
PINNED=('02_00_title_','02_01_menu_')   # the title: already set right against a photo of the game; its pages follow one another and the run makes them all at once
def better(a,b):
    """the run on the game state, unless it stopped early and holds less than the run on blanks did, or came out empty for want of what its caller passes"""
    if not b or not b['objects'] or os.environ.get('UI_BLANK') or any(o['layout'].startswith(PINNED) for q in(a,b) for o in q['objects']): return a
    page=lambda q:{o['layout'] for o in q['objects'] if o['parent'] is None and o['box'][2]>=1900 and o['box'][3]>=1000 and not o['layout'].startswith('cmn_')}
    if page(a) and not page(a)&{o['layout'] for o in b['objects']}: return a   # its own page never opened in the run on the game state
    known={}
    for o in a['objects']: known.setdefault(o['layout'],o['box'])
    for o in b['objects']:   # a place its caller hands over: run alone the function gives a number far outside the screen
        if max(map(abs,o['box'][:2]))>6000: o['box'][:2]=known.get(o['layout'],[0,0])[:2]
    said={(o['layout'],k.get('id')):k['text'] for o in a['objects'] for k in o['buttons'] if k.get('text')}
    whole={(o['layout'],*o['box'][:2]):o for o in a['objects'] if o['parent'] is not None and o['buttons'] and o['box'][2]}
    for o in b['objects']:   # a button window with neither size nor button: its caller gives it both
        p=whole.get((o['layout'],*o['box'][:2]))
        if p and o['parent'] is not None and not o['box'][2] and not o['buttons'] and not o['texts']: o['box'][2:]=p['box'][2:]; o['buttons']=[dict(k) for k in p['buttons']]
    for o in b['objects']:   # a word the caller hands over: the run on blanks followed it from the caller's own code
        for k in o['buttons']:
            if not k.get('text') and not any((k.get('texts') or {}).values()) and not any('txt' in str(v) for v in (k.get('pics') or {}).values()) and (o['layout'],k.get('id')) in said: k['text']=said[o['layout'],k.get('id')]
    if not(size(b)>=size(a) or b['end']=='done' and size(b)*2>=size(a)): return a
    if b['end']!='done':   # stopped before it reached its title and its bottom buttons: the run on blanks got there
        for i,o in enumerate(a['objects']):
            if o['parent'] is None and o['layout'].startswith(('cmn_header_re','cmn_footer_re')) and not any(q['layout'].startswith(o['layout'][:10]) for q in b['objects']):
                at={i:len(b['objects'])}; b['objects'].append(dict(o))
                for j,q in enumerate(a['objects']):
                    if j>i and q['parent'] in at: at[j]=len(b['objects']); b['objects'].append(dict(q,parent=at[q['parent']]))
    return rest(b)
REST={'cmn_header_re':0,'cmn_header_re_new':0,'cmn_footer_re_cn':904,'cmn_narration':912,'00_11_08_00_offset_02':904}   # these slide in from outside the screen: where they come to stand
def shut(objs):
    """for a screen nobody pressed in the recording: what the game's code left hidden stays hidden. A recorded screen keeps it, for the game may show it later (the strategy HUD)"""
    if any('gone' in o for o in objs):   # only a run on the game state knows
        for o in objs:
            if not o['show'] and o['parent'] is not None: o['pile']=1
            o['buttons']=[b for b in o['buttons'] if b['show']]
    return objs
def rest(s):
    O=s['objects']; first={}
    for o in O:
        if o['layout'] in REST and o['box'][3] and (o['parent'] is None or O[o['parent']]['box'][:4]==[0,0,1920,1080]): o['box'][:2]=[0,REST[o['layout']]]
        if o.get('gone'): o['pile']=1   # in a box that is shut: another page's
        if o['parent'] is not None and o['box'][2]>=1000 and o['box'][3]>=400 and first.setdefault((o['parent'],*o['box']),o) is not o and not (o['layout']=='09_01_02_message_offset_00' and any(o['texts'].values())): o['pile']=1   # pages on the same place: the first one is open
    if any(o['layout']=='09_01_02_message_offset_00' and any(o['texts'].values()) for o in O):   # something is being said: the band for the name of a place has nothing in it
        for o in O:
            if o['layout']=='09_01_02_location_offset' and not any(o['texts'].values()): o['pile']=1
    return s
SC=load_scenes(); AT=collections.defaultdict(list)
for si,s in enumerate(SC):
    for i,o in enumerate(s['objects']): AT[o['layout']].append((si,i))
def under(objs,i,seen=None):
    seen=seen if seen is not None else []; seen.append(i)
    for k in draw.subtree(objs,i):
        if k not in seen: under(objs,k,seen)
    return seen
_pd=struct.unpack_from('<I',ci.data,60)[0]; _r,_s=struct.unpack_from('<II',ci.data,_pd+24+112+24); _rt=sorted(struct.iter_unpack('<III',ci.read(_r,_s//12*12))); _st=[x[0] for x in _rt]
def owner(x):
    i=bisect.bisect_right(_st,x)-1
    if i<0 or x>_rt[i][1]: return 0
    e=_rt[i]
    for _ in range(8):
        h=ci.read(e[2],4)
        if not (h[0]>>3)&4: break
        e=struct.unpack('<III',ci.read(e[2]+4+2*((h[2]+1)&~1),12))
    return e[0]
def copy(objs,i):
    """object i and what is on it, as its own list; i becomes 0"""
    ids=under(objs,i); at={k:n for n,k in enumerate(ids)}; out=[]
    for k in ids:
        o=json.loads(json.dumps(objs[k])); o['parent']=at.get(o['parent']) if k!=i else None; o['texts'],o['pics'],o['pcolors']=[{int(a):b for a,b in o.get(z,{}).items()} for z in('texts','pics','pcolors')]; o['texts']={a:sane(b) for a,b in o['texts'].items()}; o['colors']={int(a):b for a,b in o.get('colors',{}).items()}
        for b in o['buttons']: b['pics'],b['texts'],b['pcolors']=[{int(x):y for x,y in b.get(z,{}).items()} for z in('pics','texts','pcolors')]; b['colors']={int(x):y for x,y in (b.get('colors') or {}).items()}; b['text']=b.get('text') or b['texts'].get(16) and o['layout']=='06_03_08_yusou' and b['texts'][16] or o['texts'].get(b['node'])   # 9332B0 puts the word of a tab or button on the node it stands on
        out.append(o)
    return out
BARE={'838C40':'83C320'}   # makes the page of events without its rows; the second one calls it and fills them in
def words(si,i): return sum(1 for k in under(SC[si]['objects'],i) for t in SC[si]['objects'][k]['texts'].values() if str(t).strip())
def pick(name,fns,kids):
    """the scene window that best explains a recorded one: made by a function on its call chain, holding the most of its recorded children"""
    best=None; full=[]
    for si,i in AT.get(name,()):
        if SC[si]['f'] in BARE and any(SC[q]['f']==BARE[SC[si]['f']] and int(SC[q]['f'],16) in fns for q,_ in AT[name]): continue
        ids=under(SC[si]['objects'],i); have=collections.Counter(SC[si]['objects'][k]['layout'] for k in ids[1:])
        for k in ids:
            for b in SC[si]['objects'][k]['buttons']:
                if b['style'] is not None and 0<=b['style']<len(draw.SKINS): have[draw.SKINS[b['style']]]+=1
        same=sum((have&kids).values()); extra=sum((have-kids).values()); v=(int(SC[si]['f'],16) in fns,same-.2*extra,-SC[si]['objects'][i]['box'][0]**2)
        if best is None or v>best[0]: best=(v,si,i,same)
        if v[0]: full.append((si,i,same))
    if best and best[0][0] and not name.startswith(('cmn_','00_03_00_list','02_03_06_setup_scenario_cn')):   # the constructor alone leaves the page empty; a function further up the same call chain calls it and fills the page in (72D0E0 -> 6F4B00)
        w=words(best[1],best[2]); m=max(((words(si,i),same,-si,si,i) for si,i,same in full if same>=best[3]-2),default=(0,))
        if m[0]>=w+3 or m[0]>w==0: best=(best[0],m[3],m[4],m[1])
    return best
def plain(name): 
    r=res.rect(name,0) or (0,0,0,0); return dict(layout=name,parent=None,node=None,box=[0,0,round(r[2]),round(r[3])],at='',show=1,text=None,texts={},hidden=[],buttons=[],click=None,id=0)
class Screen:
    def __init__(s,key): s.key=key; s.wins=[]; s.hits=[]; s.title=''; s.seen=0; s.need=s.got=0; s.files=[]; s.states=[]
def replay(rows_of):
    """one pass over the recorded sessions: which windows opened together, where the presses landed, what each press opened or closed"""
    screens=collections.OrderedDict(); presses=[]
    for si,s in enumerate(rows_of):
        obj={}; stack=[]; home={}; order={}; moved=set(); G=u.groups(s)
        for gi,(c,ls) in enumerate(G):
            press=None
            if c:
                chain=[p for p in c['parents'] if p.strip('0')]; me=c['control'] if c['control'].strip('0') else None
                full=([me] if me else [])+chain; root=next((p for p in reversed(full) if p in home),None)
                lv=next((n for n in range(len(stack)-1,-1,-1) if root and root in stack[n][1]),None)
                if root and lv is None: stack[:]=[(home[root],{root})]; lv=0   # an older window came back (the HUD under everything)
                part=next((obj.get(p) for p in chain if obj.get(p)),'') or ''; city=next((k for k in reversed(screens) if k.startswith('00_02_00_kyoten_command_cn+')),None)
                if part.startswith('00_02_00_kyoten_command') and city and lv is not None and not stack[lv][0].startswith('00_02_00_kyoten_command'):   # the menu of a city came back in the place in memory where a list had been
                    stack[:]=[('hud',set()),(city,{root})]; lv=1; home[root]=city
                press=dict(ord=next((order[p] for p in chain if p in order),0),root_ord=order.get(root,0),s=si,t=c['t'],at=(c['at'][0]*K,c['at'][1]*K),box=c['box'],id=c['id'],button=c['button'],ctl=obj.get(me),chain=[obj.get(p) for p in chain],objs=full,root=root,handler=c['handler'],screen=stack[lv][0] if lv is not None else None,top=stack[-1][0] if stack else None,to=None,back=False)
                if lv is not None and lv<len(stack)-1:
                    for q in reversed(presses):   # something closed before this press: the press before it did it, when it opened nothing itself
                        if q['s']==si and q['to'] is None: q['back']=True
                        break
                    del stack[lv+1:]
                press['mod']=any(x in DONOR for x in press['chain']) or (next((x for x in press['chain'] if x),None)=='00_02_00_mein_offset_14' and press['id'] in(8,10)) or '02_01_menu_btn_offset_00_cn' in press['chain'] and press['id']>=37;   # 37 and up: src/native_ccz_title.inl
                press['raw']=press['at']
                if any(o in moved for o in full): press['at']=(press['at'][0]+SHIFT,press['at'][1]); press['shift']=1
                presses.append(press)
            if not ls: continue
            here={r['object'] for r in ls}; tops=[]
            for r in ls:
                r['up']=r['parent'] if r['parent'] in obj or r['parent'] in here else None
            cnt=collections.Counter()
            for r in ls: obj[r['object']]=r['name']; order[r['object']]=cnt[r['name']]; cnt[r['name']]+=1
            mine=[r for r in ls if r['name'] in DONOR]; lists={r['up'] for r in mine if r['name']=='12_01_01_help_offset_04_en'}; moved|=lists
            kids=collections.defaultdict(list)
            for r in ls:
                if r['name'] in DONOR: continue
                if r['up']: kids[r['up']].append(r)
                else: tops.append(r)
            tops=[r for r in tops if not r['name'].startswith(NOISE)]
            if not tops:
                if mine and stack:
                    stack[-1][1].update(here)
                    for o in here: home[o]=stack[-1][0]
                continue
            def below(o):
                n=collections.Counter()
                for r in kids.get(o,()): n[r['name']]+=1; n+=below(r['object'])
                return n
            uniq=collections.OrderedDict()
            for r in tops: uniq.setdefault(r['name'],[]).append(r)
            if '00_02_00_mein_pk' in uniq or '00_02_00_mein_command' in uniq: uniq=collections.OrderedDict((n,v) for n,v in uniq.items() if n.startswith('00_02_00_mein_'))   # the game loads event windows and 51 force flags with the HUD and shows them later
            lead=[n for n in uniq if not n.startswith(COMMON)]; lst=[n for n in uniq if n.startswith('00_03_00_list')]; tabs=sum(len(v) for n,v in uniq.items() if n.startswith('cmn_btn_tab'))
            if not lead and not lst and set(uniq)<={'cmn_btn_clm','cmn_btn_clm_pk','cmn_btn_list_set','cmn_face_type_04','cmn_header_re'}: 
                if stack:
                    stack[-1][1].update(here)
                    for o in here: home[o]=stack[-1][0]
                continue   # a list refilled itself: same screen
            key=next((r['name'] for r in ls if lst and DETAIL.match(r['name'])),None) or ('hud' if '00_02_00_mein_pk' in uniq or '00_02_00_mein_command' in uniq else '+'.join(lead[:3])) or (f'list_{tabs}tabs' if lst else '+'.join(list(uniq)[:2])); key+='#new' if key=='02_03_00_scenario_sel_re' and press and press['id']==22 else ''; k=screens.setdefault(key,Screen(key)); k.seen+=1; k.filter=getattr(k,'filter',0)+len(lists)   # new game and tutorial share their window
            fns={owner(x) for r in ls for x in r['callers']}
            if not k.wins or key=='hud':
                for n,rs in uniq.items():
                    if any(w['name']==n for w in k.wins): continue
                    f={owner(x) for x in rs[0]['callers']}; k.wins.append(dict(name=n,count=len(rs),fns=f,kids=below(rs[0]['object']),objs=[r['object'] for r in rs]))
                now=sorted({st for st,e in STATES if e in fns}); k.states=now if not getattr(k,'states',None) or len(now)<len(k.states) else k.states   # the strategy screen comes back after an event with the event's callers too
            stack.append((key,set(here)))
            for o in here: home[o]=key
            if press: press['to']=key
    return screens,presses
DETAIL=re.compile(r'11_01_0[1-8]_00_(?!info_\w+_offset)\w+0(_pk)?(_cn|_en)$')   # the window about one force, city, area, officer: the list beside it is only a way to the next one
STATES=[]
# --- a screen's windows and rectangles -------------------------------------------------------------------------------------------------
PRESET=re.compile(r'^(?:Preset_)?((?:cmn_btn|\d\d_\d\d_\d\d).*?)(?:_\d{1,4})?$')
def preset_hits(objs):
    """places the layout file itself reserves for a button (a node named after the button's layout) that no scene button took"""
    n=0
    for i,o in enumerate(objs):
        L=res.layout(o['layout']); used={b['node'] for b in o['buttons']}|set(o.get('hidden',()))|{k['node'] for k in objs if k['parent']==i}; have=[b['box'] for b in o['buttons']]
        if not L: continue
        for x in L['nodes']:
            if x['size']!=88 or x['id'] in used or x['parent_raw'] in used: continue
            m=PRESET.match(x['name']); 
            if not m or 'btn' not in m[1] or 'badge' in m[1]: continue
            r=[round(v) for v in res.rect(o['layout'],x['id'])]
            if r[2]<16 or r[3]<16 or r in have: continue
            have.append(r); o['buttons'].append(dict(node=x['id'],id=None,style=None,kind=None,box=r,text=None,show=1,click=None,src='preset')); n+=1
    return n
def absolute(objs,i):
    x=y=0; g=0
    while i is not None and g<12: x+=objs[i]['box'][0]; y+=objs[i]['box'][1]; i=objs[i]['parent']; g+=1
    return x,y
def settle(objs):
    """children the code places after loading: the layout file reserves a node named after them, one each in order; the rest of a pile on one spot is not drawn"""
    used=collections.defaultdict(set); pile=collections.Counter()
    for o in objs:
        if o['parent'] is not None and o['node'] is not None: used[o['parent']].add(o['node'])
    for i,o in enumerate(objs):
        p=o['parent']
        if p is None or o['node'] is not None: continue
        L=res.layout(objs[p]['layout'])
        if o['box'][:2]==[0,0] and L:
            base=re.sub(r'_(?:cn|pk|kr|en|jp|new|re)+$','',o['layout'])
            for x in L['nodes']:
                n=x['name'].replace('Preset_','')
                if x['id'] not in used[p] and x['size']==88 and n.startswith(base) and re.fullmatch(r'(?:_(?:cn|pk|kr|en|jp|new|re|\d+))*',n[len(base):]):
                    o['box'][:2]=[round(v) for v in res.rect(objs[p]['layout'],x['id'])[:2]]; o['node']=x['id']; used[p].add(x['id']); o['by']='preset'; break
        k=(p,o['layout'],*o['box'][:2]); pile[k]+=1
        if pile[k]>1: o['show']=0; o['pile']=1
PART=('cmn_btn','cmn_face','cmn_flag','cmn_map','cmn_mrk','cmn_chart','cmn_slider','cmn_scr','00_03_00_list_colum')
def berth(s):
    """windows of a screen that have no place yet: another window of the screen reserves one by name; small parts with no place are left out, not piled in a corner"""
    taken=set(); keep=[]; s.roots=[r for r in s.roots if r['name']!='cmn_face_type_04' or len(s.roots)==1]   # the list's portrait shows only while the pointer is on a row
    for r in s.roots:
        o=r['objs'][0]; b=o['box']
        if b[0]>=16000: b[0]-=16384; r['moved']='estimate'   # the tab pages wait 16384 to the right until their tab is chosen
        if b[0]<=16 and b[1]<=16 and b[2]<1900:
            base=re.sub(r'_(?:cn|pk|kr|en|jp|new|re)+$','',r['name']); spot=None
            for q in s.roots:
                if q is r or spot: continue
                L=res.layout(q['name'])
                for x in L['nodes'] if L else ():
                    n=x['name'].replace('Preset_','')
                    if x['size']==88 and (q['name'],x['id']) not in taken and n.startswith(base) and re.fullmatch(r'(?:_(?:cn|pk|kr|en|jp|new|re|\d+))*',n[len(base):]):
                        z=res.rect(q['name'],x['id']); spot=[round(z[0])+q['objs'][0]['box'][0],round(z[1])+q['objs'][0]['box'][1]]; taken.add((q['name'],x['id'])); break
            if spot: b[:2]=spot; r['moved']='edge'
            elif r['name'].startswith(PART): s.dropped.append(r['name']); continue
        keep.append(r)
    s.roots=keep or s.roots; s.pages=[r for r in s.roots if re.search(r'_tab[2-9]_',r['name']) and any('_tab1_' in q['name'] for q in s.roots)]; s.roots=[r for r in s.roots if r not in s.pages]
def compose(s,presses):
    """turn the recorded windows into scene objects and add the pressed rectangles the scene does not have"""
    s.roots=[]; got=collections.Counter()
    for w in s.wins:
        if any(w['name']==o['layout'] for r in s.roots for o in r['objs'][1:]): continue
        b=pick(w['name'],w['fns'],w['kids'])
        if b: objs=copy(SC[b[1]]['objects'],b[2]); s.got+=b[3]; fn=SC[b[1]]['f']
        else: objs=[plain(w['name'])]; fn=None
        s.need+=sum(w['kids'].values()); s.roots.append(dict(name=w['name'],objs=objs,fn=fn,count=w['count'],moved='scene' if b else 'layout'))
    own=next((r for r in s.roots if r['fn'] and not r['name'].startswith(COMMON)),None)
    for r in s.roots:   # the bar at the top of the run that made the page itself, not of another page the same code opens
        if own and r['name'].startswith('cmn_header_re') and r['fn'] and r['fn']!=own['fn']:
            q=next(((si,i) for si,i in AT.get(r['name'],()) if SC[si]['f']==own['fn'] and SC[si]['objects'][i]['texts'].get('2')),None)
            if q: r['objs']=copy(SC[q[0]]['objects'],q[1]); r['fn']=own['fn']
    berth(s)
    P=[p for p in presses if p['screen']==s.key and not p['mod']]; by={r['name']:r for r in s.roots}
    s.roots=[r for r in s.roots if not(r['name'].startswith('cmn_btn') and 'gone' in r['objs'][0] and not r['objs'][0]['show'] and not r['objs'][0]['box'][2])]   # a button skin run without its caller: no size, hidden
    for r in s.roots: settle(r['objs'])
    flat=[(r,i) for r in s.roots for i in range(len(r['objs']))]; same_name=collections.defaultdict(list)
    for r,i in flat: same_name[r['objs'][i]['layout']].append((r,i))
    def target(p):   # the scene object a press was on: the same instance in loading order
        n=next((x for x in p['chain'] if x),None); q=same_name.get(n,())
        if len(q)>1 and p['box'][2]:   # the game's code placed them: the one the pointer was on
            for r,i in q:
                o=r['objs'][i]; x,y=absolute(r['objs'],i)
                if i and 'gone' in o and o['show'] and o['box'][2]>0 and all(-3<=p['at'][a]-(x,y)[a]-p['box'][a]<=p['box'][2+a]+3 for a in(0,1)): return r,i
        return q[min(p['ord'],len(q)-1)] if q else None
    for p in P: p['tgt']=target(p) if p['chain'] and p['chain'][0] else None
    for r,i in flat:
        o=r['objs'][i]; b=o['box']
        if i==0:   # the window itself was the control: its box is a screen position
            ex=[p['box'][:2] for p in P if p['ctl']==r['name'] and not any(p['chain']) and p['box'][2]]
            if ex: b[:2]=list(collections.Counter(ex).most_common(1)[0][0]); r['moved']='record'; continue
        D=[p for p in P if p['tgt'] and p['tgt'][0] is r and p['tgt'][1]==i and p['box'][2]]
        if not D: continue
        px,py=absolute(r['objs'],o['parent']) if o['parent'] is not None else (0,0); lo=[-9999,-9999]; hi=[9999,9999]
        for p in D:
            for a in(0,1): lo[a]=max(lo[a],p['at'][a]-p['box'][a]-p['box'][2+a]-(px,py)[a]); hi[a]=min(hi[a],p['at'][a]-p['box'][a]-(px,py)[a])
        if any(lo[a]>hi[a] for a in(0,1)): o['moves']=1; continue   # it stood in more than one place
        if all(lo[a]-3<=b[a]<=hi[a]+3 for a in(0,1)): continue
        full=(1920,1080); new=[]
        for a in(0,1):   # slide-in windows keep their off-screen start in the file: screen edges and the centre come before a guess
            org=(px,py)[a]; new.append(next((v for v in (b[a],-org,full[a]-b[2+a]-org,(full[a]-b[2+a])//2-org) if lo[a]-3<=v<=hi[a]+3),None))
        r['moved']='edge' if None not in new else 'estimate'
        for a in(0,1): b[a]=new[a] if new[a] is not None else round((lo[a]+hi[a])/2)
    for p in P:   # pressed controls the scene does not have
        w,h=p['box'][2:]
        if not w or not h: continue
        tgt=None
        if p['tgt']: objs,tgt=p['tgt'][0]['objs'],p['tgt'][1]
        full=w>=1900 and h>=1000
        if tgt is not None and p['chain'][0] is not None and not full:
            o=objs[tgt]; x,y=absolute(objs,tgt); same=next((b for b in o['buttons'] if b['box']==list(p['box'])),None)
            bare=None if same else next((b for b in o['buttons'] if b['box'][2:]==[0,0] and b['id']==p['id'] and b.get('text') and not b.get('skin')),None)
            if bare: bare.update(box=list(p['box']),skin=p['ctl'] if p['ctl'] in draw.SKINS or (p['ctl'] or '').startswith('cmn_btn') else None); continue   # a part whose layout file is not there: the code gives the word, the recording the place (the two orders of the event list)
            if same:
                if same.get('src')=='preset': same.update(src='record',id=p['id'],skin=p['ctl'] if p['ctl'] in draw.SKINS else None)
                continue
            o['buttons'].append(dict(node=None,id=p['id'],style=None,kind=None,skin=p['ctl'] if p['ctl'] in draw.SKINS or (p['ctl'] or '').startswith('cmn_btn') else None,box=list(p['box']),text=None,show=1,click=None,src='record')); 
        else:
            # its parent is not a window the recording names (list rows, tabs): put the rectangle under the pointer
            q=s.loose.setdefault((tuple(p['chain']),p['box'],p['id'],p['ctl'] if (p['ctl'] or '').startswith('cmn_btn') else None),[]); q.append(p['at'])
    # loose rectangles of one container share its corner
    for ch in {k[0] for k in s.loose}:
        ks=[k for k in s.loose if k[0]==ch and not (k[1][2]>=1900 and k[1][3]>=1000)]; lo=[-9999,-9999]; hi=[9999,9999]
        for k in ks:
            for at in s.loose[k]:
                for a in(0,1): lo[a]=max(lo[a],at[a]-k[1][a]-k[1][2+a]); hi[a]=min(hi[a],at[a]-k[1][a])
        ok=all(lo[a]<=hi[a] for a in(0,1)); q=by.get('00_03_00_list_re'); c=None
        if q and ch[-1:]==('00_03_00_list_re',):
            # measured on both sessions: every tab press fits a row starting at the list's own top edge (140..153, list 147) and the row presses fit a start 117 below it.
            # sideways the lists differ from screen to screen, so x comes from the presses of the screen: the corner most of them allow, nearest to the usual one
            z=q['objs'][0]['box']; tab=any((k[3] or '').startswith('cmn_btn_tab') for k in ks); row=any(k[1][2]==1464 for k in ks)
            if tab or row:
                want=(z[0]+(46 if tab else 22),z[1]+(0 if tab else 117)); c=[]
                for a in(0,1):
                    R=[(at[a]-k[1][a]-k[1][2+a],at[a]-k[1][a]) for k in ks if (k[3] or '').startswith('cmn_btn_tab') or k[1][2]==1464 for at in s.loose[k]]
                    T=[want[a]]+[v for r in R for v in(r[0]+1,r[1]-1)]; c.append(round(min(T,key=lambda t:(-sum(l<=t<h for l,h in R),abs(t-want[a])))))
                c=tuple(c)
        s.corner[ch]=c or (tuple(round((lo[a]+hi[a])/2) for a in(0,1)) if ok else None)
    told(s); lists.rebuild(s,P); seat(s); told(s); footer(s)   # the title first: it helps to know which list this is
SEAT={'06_01_01_unit_setup_list_offset_00':(88,165,0),'cmn_btn_pulldown_a':(494,798,1),'cmn_btn_pulldown_b':(494,798,1),'cmn_btn_pulldown_c':(494,798,1)}   # nodes 18 and 54 of 06_01_01_unit_setup; 1 = the recorded place counts from there
FOOT='cmn_footer_re_cn'; DECIDE,BACK='000_cmn_txt_decision_kettei','000_cmn_txt_decision_modoru'
FOOTTEXT={'06_01_01_unit_setup':{14:0x32f,17:0x5f,18:0x60}}   # the sortie screen fills them from its data; read off a photo of the game
SAY={'505E20':(0x36d,{2:0,1:1,3:2},{14:0x36e,17:0x242,18:0x371}),'602580':(0x615,{2:0,1:1,3:2},{}),'500210':(0x2e7,{},{}),'606860':(0x7c,{},{}),'6F3810':(0x4b7,{},{}),'6043B0':(0x76,{},{})}   # title (856660), round buttons node:kind (862280) and plain words (862220), read out of the function that makes the screen; a list's title comes from its caller and stays empty
ROUND={0:DECIDE,1:BACK,2:'000_cmn_txt_decision_chushi'}
STRIP,PIECE='02_03_01_seiryoku_sel_offset_01_en','02_03_01_seiryoku_sel_offset_00'
@functools.lru_cache(None)
def titles():   # what each function writes into the bar at the top, or hands to its list (world.headed)
    return {r['f']:r['title'] for p in res.OUT.glob('world_[0-9].json') for r in json.loads(p.read_text(encoding='utf-8')) if r.get('title')}
@functools.lru_cache(None)
def plots(): return {r['f']:o['texts']['2'] for p in res.OUT.glob('world_[0-9].json') for r in json.loads(p.read_text(encoding='utf-8')) for o in r['objects'] if o['layout']=='cmn_header_re_new' and o['texts'].get('2')}
def told(s):
    F={'%X'%f for w in s.wins for f in w['fns']}|{r['fn'] for r in s.roots}; T={titles()[f] for f in F if f in titles()}
    for f in F&{'7074B0','705AE0','706CB0','7064A0'}:   # a plot with a page class of its own: 6FFBD0, which it shares with the others, was run as another plot
        for r in s.roots:
            for o in r['objs']:
                if o['layout']=='cmn_header_re_new' and f in plots(): o['texts']={**(o.get('texts') or {}),2:plots()[f]}
    if len(T)==1:   # one page, one title: two would mean the record holds functions of two pages
        for r in s.roots:
            for o in r['objs']:
                if o['layout']=='cmn_header_re' and not (o.get('texts') or {}).get(2): o['texts']={**(o.get('texts') or {}),2:min(T)}
    for f,(title,rounds,words) in SAY.items():
        if f not in F: continue
        for r in s.roots:
            for o in r['objs']:
                if o['layout']=='cmn_header_re' and not (o.get('texts') or {}).get(2): o['texts']={**(o.get('texts') or {}),2:msg(title)}
                if o['layout']!=FOOT: continue
                at={tuple(round(v) for v in res.rect(FOOT,n)):n for n in(*rounds,*words)}; have={}
                for k in o['buttons']: have[k['node'] if k['node'] is not None else at.get(tuple(k['box']))]=k
                for n,kind in rounds.items():
                    if n not in have: have[n]=dict(node=n,id=n,style=None,kind=None,skin='cmn_btn_yesno_pk',box=[round(v) for v in res.rect(FOOT,n)],text=None,show=1,click=None,src='table'); o['buttons'].append(have[n])
                    have[n].update(skin='cmn_btn_yesno_pk',pics={16:ROUND[kind]})
                for n,m in words.items():
                    if n in have: have[n]['text']=msg(m)
    for r in s.roots:   # 4E4910: the strip of rulers, one round button a place; the page's own nodes under 12 are only a sketch of it
        if r['name']=='02_03_01_seiryoku_sel_pk_kr_cn' and not any(o['layout']==STRIP for o in r['objs']):
            L=res.layout(STRIP)['nodes']; o=plain(STRIP); o.update(box=[0,757,1920,146],parent=0,node=12,texts={39:'1/2'},hidden=[n['id'] for n in L if n['name'].startswith('dummy_face') or n['id'] in(34,35,36)])
            o['buttons']=[dict(node=n['id'],id=n['id'],style=None,kind=1,skin=PIECE,box=[round(v) for v in res.rect(STRIP,n['id'])],text=None,show=1,click=None,src='table') for n in L if n['name'].startswith(PIECE)]
            r['objs'][0]['hidden']=[*r['objs'][0].get('hidden',()),12]; r['objs'].append(o)
def footer(s):
    """words of the round and plain buttons of the bottom bar: the ones 862280 was called with by a function of this screen, else decide on the left and back on the right"""
    F={'%X'%f for w in s.wins for f in w['fns']}|{r['fn'] for r in s.roots}; known={}; at={tuple(round(v) for v in res.rect(FOOT,n)):n for n in(1,2,3,4,5,14,17,18)}   # a run on the game state notes the button's own number, not its node: the place tells
    for q in SC:
        if q['f'] in F:
            for o in q['objects']:
                if o['layout']==FOOT:
                    for k in o['buttons']:
                        word=k.get('text') or next((t for t in (k.get('texts') or {}).values() if t),None)
                        if k.get('pics') or word: n=at.get(tuple(round(v) for v in k['box']),k['node']); q_=dict(k,text=word); known.setdefault(n,q_); known.setdefault((n,k['id']),q_)   # two words can share a place: the number tells which
    say={n:msg(m) for r in s.roots for n,m in FOOTTEXT.get(r['name'],{}).items()}
    for r in s.roots:
        for o in r['objs']:
            if o['layout']!=FOOT: continue
            have={}
            for k in o['buttons']:
                n=at.get(tuple(round(v) for v in k['box']),k['node'])
                if n is None: continue
                have[n]=k; q=known.get((n,k['id'])) or known.get(n,{})
                if n in(14,17,18): k['text']=k.get('text') or None if (k.get('texts') or {}).get(16) else k.get('text') or q.get('text') or say.get(n)
                elif not k.get('pics'): k['pics']={int(a):v for a,v in q['pics'].items()} if q.get('pics') else {16:DECIDE if n==5 else BACK} if n in(1,4,5) else {}
            for a,c in((5,4),(4,5)):   # the two-button bar always has both
                if a in have and c not in have: o['buttons'].append(dict(node=c,id=0x7ffffffe if c==4 else 0x7ffffffd,style=None,kind=None,skin='cmn_btn_yesno_pk',box=[round(v) for v in res.rect(FOOT,c)],text=None,pics={int(a):v for a,v in known[c]['pics'].items()} if known.get(c,{}).get('pics') else {16:BACK if c==4 else DECIDE},show=1,click=None,src='table')); break
def armies(s):
    """the sortie screen with armies in it: the recorded one was pieced together from many moments, so its rows, the numbers above and the page of the army come from 7DDD00 whole (world.formed)"""
    F=next((q['objects'] for q in SC if q['f']=='7DDD00'),None); row='06_01_01_unit_setup_list_offset_00'
    if not F or not any(r['name']=='06_01_01_unit_setup' for r in s.roots) or not any(o['texts'].get('20') for o in F if o['layout']==row): return
    new={}
    for i,o in enumerate(F):
        if o['parent'] is None and o['layout'] in(row,'06_01_01_unit_setup_offset_00','06_01_01_unit_setup_tab1_offset_01_pk','06_01_01_unit_setup_tab2_offset_02') and o.get('show') and o['box'][2]:
            O=copy(F,i); O[0].update(parent=None,node=None)
            for k in O:
                if k is not O[0] and not k.get('show',1): k['pile']=1   # shut is shut here: the places of a unit or a tactic there is none for
                if k['layout']=='cmn_btn_fnc' and k['node'] in O[0].get('hidden',()): k['pile']=1   # the empty row has nothing to take away
                if k['layout']=='cmn_face_type_04' and str(k['pics'].get(1,'')).startswith('face_'): k['hidden']=[]   # its picture comes a moment later
            new.setdefault(o['layout'],[]).append(O)
    out=[]
    for r in s.roots:
        if r['name'] not in new: out.append(r)
        elif new[r['name']]: out+=[dict(r,objs=O,fn='7DDD00',filled=1,count=1,moved='scene',off=0) for O in new[r['name']]]; new[r['name']]=[]
    s.roots=out
def seat(s):
    """the sortie screen: its army rows and pull-down were recorded from the corner of a container that has no name"""
    if any(r['name']=='06_01_01_unit_setup' for r in s.roots):
        for r in s.roots:
            if r['name'] in SEAT and r['objs'][0]['box'][0]<88: x,y,add=SEAT[r['name']]; o=r['objs'][0]; o['rel']=list(o['box']); o['box'][:2]=[x+add*o['box'][0],y+add*o['box'][1]]; r['moved']='edge'
        i,u=next((i,r) for i,r in enumerate(s.roots) if r['name']=='06_01_01_unit_setup'); x,y,w,h=(round(v) for v in res.rect(u['name'],40)); u['objs'][0]['hidden']=[*u['objs'][0].get('hidden',()),40,53,55,57,59,61]
        armies(s); s.roots.insert(i+1,dict(name='(frame)',objs=[draw.pane(x,165,w,h,[('frame',0,0,w,h)])],fn=None,count=1,moved='edge'))   # its place is set at run time: the page's own top edge below the tabs (photo)
        for r in s.roots:
            if r['name'].startswith('cmn_btn_pulldown'): r['off']=1   # opens only when its button is pressed
            if r['name']=='06_01_01_unit_setup_list_offset_00' and not r.get('filled'):
                for o in r['objs'][1:]:
                    if o['layout'].endswith('list_offset_01'): o['box'][1]=124   # the empty row for one more army stands below the last one
    if not any(r['name']==lists.NAME for r in s.roots): s.roots=[r for r in s.roots if not(r['name'].startswith(('cmn_btn_tab','cmn_btn_clm','cmn_btn_list')) and r['objs'][0]['box'][1]<=16 and len(s.roots)>1)]   # pieces of a list that stood somewhere else
def rects(s):
    """every pressable rectangle of the screen, top one last"""
    H=[]
    for n,r in enumerate(s.roots):
        h=[]; hits_of(r['objs'],0,0,0,h); 
        for q in h: q['win']=n; H.append(q)
    if getattr(s,'list',None): s.loose={k:v for k,v in s.loose.items() if not next((x for x in k[0] if x),'').startswith(('00_81_07_','00_02_00_kyoten'))}   # a press on the map's own signs before the list was gone from the recording
    for (ch,box,i,ctl),at in s.loose.items():
        full=box[2]>=1900 and box[3]>=1000; c=(0,0) if full else s.corner.get(ch) or (round(at[0][0]-box[0]-box[2]/2),round(at[0][1]-box[1]-box[3]/2)); top=next((x for x in ch if x),ctl or s.roots[0]['name'])
        if ch==() and not full: c=(0,0)
        H.append(dict(root=s.roots[0]['name'],layout=top or '',obj=None,node=None,id=i,text='',box=[box[0]+c[0],box[1]+c[1],box[2],box[3]],rel=list(box),click=None,src='record',cond=False,skin=ctl,full=full,win=None))
    q=next((r for r in s.roots if r['name']=='00_03_00_list_re'),None); n=sum(w['count'] for w in s.wins if w['name'].startswith('cmn_btn_tab'))
    if q and n and not getattr(s,'list',None) and not lists.paged(q) and not any(o['layout'].startswith('cmn_btn_tab') and o.get('show') for o in q['objs'][1:]):   # unless the scene made them, with their words
        z=q['objs'][0]['box']; have={h['id'] for h in H if (h.get('skin') or '').startswith('cmn_btn_tab')}
        tx=next((c[0] for ch,c in s.corner.items() if c and any(k[0]==ch and (k[3] or '').startswith('cmn_btn_tab') for k in s.loose)),z[0]+46)
        for i in range(min(n,18)):
            if i not in have: b=[tx+86*i,z[1],92,64]; H.append(dict(root=q['name'],layout='00_03_00_list_re',obj=None,node=None,id=i,text='',box=b,rel=[86*i,0,92,64],click=None,src='record',cond=False,skin='cmn_btn_tab_l' if i==0 and n>1 else 'cmn_btn_tab_r' if i==n-1 and n>1 else 'cmn_btn_tab',win=None))
    return H
def hits_of(objs,i,ox,oy,H,d=0):
    o=objs[i]; x,y=ox+o['box'][0],oy+o['box'][1]
    for b in o['buttons']: H.append(dict(layout=o['layout'],obj=i,node=b['node'],id=b['id'],text=b.get('text') or '',box=[x+b['box'][0],y+b['box'][1],b['box'][2],b['box'][3]],rel=list(b.get('rel') or b['box']),part=b.get('part'),skin=b.get('skin') if b.get('part') else None,click=b.get('click'),src=b.get('src','scene'),cond=not b.get('show',1),oid=o.get('id')))
    if o['layout'].startswith('cmn_slider') and o.get('show') and not o.get('click') and o['box'][2]>0: H.append(dict(layout=o['layout'],obj=i,node=None,id=o.get('id'),text='',box=[x,y,o['box'][2],o['box'][3]],rel=list(o.get('rel') or o['box']),click=None,src='scene',cond=False,oid=o.get('id')))
    if o.get('click') and o['box'][2]*o['box'][3]>0: H.append(dict(layout=o['layout'],obj=i,node=None,id=o['id'],text=o.get('text') or '',box=[x,y,o['box'][2],o['box'][3]],rel=list(o.get('rel') or o['box']),click=o['click'],src='scene',cond=not o.get('show',1),oid=o['id']))
    if d<8:
        for k in draw.subtree(objs,i):
            if draw.away(o,objs[k]) or objs[k].get('pile'): continue
            n=len(H); hits_of(objs,k,x,y,H,d+1); e=objs[k].get('clip')
            if e:   # a row the list cuts off
                for h in H[n:]: h['box'][3]=min(h['box'][3],round(y+e)-h['box'][1])
                H[n:]=[h for h in H[n:] if h['box'][3]>6]
BARE_PAIR='cmn_header_re+cmn_footer_re_cn'
MARKS=('06_01_01_10_goal_offset_07','02_02_03_auto_save')   # a goal's mark on the map and the notice of a save: they come with any window, or with none
def known(k,K):
    """the explorer's name of a screen the later recording names after what happened to open with it"""
    if not k or k in K: return k
    if k.startswith(MARKS[0]+'+06_01_01_10_goal_offset_08'): return MARKS[0]   # an army on the map gets a new goal
    p=[x for x in k.split('+') if x not in MARKS]
    if not p: return None
    q='+'.join(p); first=lambda x: next((y for y in K if y.split('+')[0]==x and '#' not in y),None)
    if q in K: return q
    if p[0]=='02_00_title_pk_cn': return next(y for y in K if y.startswith('map_cover+02_00_title'))
    if len(p)>1 and p[1].startswith('06_01_01_10_goal_offset_08'): return next(y for y in K if y.startswith('06_01_01_unit_setup_offset_00+06_01_01_10_goal_offset_08'))
    return first(p[0]) or q
def later(screens,n,old):
    """the presses of the last session of the later recording, with this explorer's names; n: its number, old: the presses of the first recording"""
    if not LATER.exists(): return []
    _,P=replay(u.sessions(LATER.read_text(encoding='utf-8',errors='replace'))[-1:]); K=list(screens); at={}; swap={}
    L=collections.defaultdict(set)   # which list a window opened in the first recording: the later one names a list by the number of its tabs, and the mod adds tabs
    for p in old:
        if p['button']=='L' and (p['to'] or '').startswith('list_'): L[p['screen'],p['id']].add(p['to']); L[p['screen']].add(p['to'])
    for p in P:
        p['s']=n; p['later']=1
        for f in('screen','top','to'):
            v=p[f]; at[v]=at[v] if v in at else known(v,K); p[f]=at[v]
        for f in('screen','top'): p[f]=swap.get(p[f],p[f])
        if (p['to'] or '').startswith('list_') and p['button']=='L':
            one=L.get((p['screen'],p['id'])) or L.get(p['screen']) or (); swap={}
            if len(one)==1 and p['screen'].startswith(('06_01_01_unit_setup+','06_03_07')): swap={p['to']:next(iter(one))}; p['to']=swap[p['to']]
        if p['to']==MARKS[0] and (p['screen'] or '').startswith('list_') or (p['to'] or '').startswith('00_02_01_butai') and (p['screen'] or '').startswith('06_01_01_unit_setup'): p['to']=None   # the map's own sign came back with the map
        if p['to']==BARE_PAIR and not (p['screen'] or '').startswith('06_09_02_gundan'): p['to']=None; p['back']=False   # a bar above and one below: also the step where a city is chosen on the map
        if p['screen']==BARE_PAIR and not (p['top'] or '').startswith(('06_09_02_gundan',BARE_PAIR)): p['screen']=None
        if p['to'] and p['to'] not in screens: p['to']=None; p['back']=False   # a window the explorer has no screen for
        if (p['screen'] or '').startswith(('00_02_00_kyoten','00_02_01_butai')): p['free']=1   # it floats beside its city or army
    return P
def link(screens,presses):
    """attach what each press opened or closed to the rectangle under it"""
    n=collections.Counter()
    for p in presses:
        if p['mod']: n['a button of the mod']+=1; p['hit']=None; continue
        s=screens.get(p['screen']) or screens.get(p['top'])
        if not s: n['no screen']+=1; p['hit']=None; continue
        names=[x for x in p['chain'] if x]; cand=[h for h in s.hits if h['rel']==list(p['box']) and (not names or h['layout']==names[0] or h['obj'] is None or h.get('part') and names[-1]==h['layout'])]; t=p.get('tgt'); one=[h for h in cand if t and h['obj']==t[1] and s.roots[h['win']] is t[0]]; cand=one or cand
        x,y=p['at']; inside=[h for h in cand if p.get('free') or h['box'][0]-2<=x<=h['box'][0]+h['box'][2]+2 and h['box'][1]-2<=y<=h['box'][1]+h['box'][3]+2]
        idm=[h for h in inside if h['id']==p['id']]; h=(idm or inside or [None])[0]
        if not h and p['box'][2]:   # the window was still on its way in, or stands where it was opened (the calculator): the same button by window, number and place inside the window
            same=[h for h in cand if h['id']==p['id']] or cand
            if len({tuple(h['box']) for h in same})==1: h=same[0]; p['moving']=1
        p['hit']=h
        if p.get('map'): n['map marker']+=1; s.empty.append(p); continue
        if not p['box'][2]: n['empty place']+=1; s.empty.append(p); continue
        n['inside '+h['src'] if h else 'rectangle elsewhere' if cand else 'no rectangle']+=1
        if h:
            h['seen']=h.get('seen',0)+1
            if p['handler'] and 'fn' not in h: h['fn']=p['handler']
            if p['button']=='R': continue   # a right press closes a window; what comes back is not opened by the button under it
            if p.get('later') and (h.get('back') and not h.get('to') or h.get('to') and p['to'] not in h['to'] and not h.get('later')): continue   # what the first recording showed stays: the later game stood in another situation
            if p.get('later') and p['to'] and not h.get('to'): h['later']=1
            if p['to']: h.setdefault('to',collections.Counter())[p['to']]+=1
            elif p['back']: h['back']=h.get('back',0)+1
    return n
def adding(screens,presses):
    """the row that adds an army: the recording pressed it in the first place, with no army made yet; here it stands under the three"""
    for k,s in screens.items():
        if not k.startswith('06_01_01_unit_setup+') or not any(r.get('filled') for r in s.roots): continue
        lost=[p for p in presses if p['screen']==k.split('#')[0] and p['to']=='list_sortie' and not p['hit']]
        for h in s.hits:
            if h['layout']=='06_01_01_unit_setup_list_offset_01' and h['id']==0 and lost:
                h['to']=collections.Counter({'list_sortie':len(lost)}); h['seen']=len(lost)
                for p in lost: p['hit']=h
def lone(s):
    """the bottom bar has either one round button in the middle or a pair: a screen recorded in both shapes shows the pair, the other stays pressable only"""
    a,b,c=[[round(v) for v in res.rect(FOOT,n)] for n in(1,5,4)]; put=lambda k,y: [round(v) for v in k['box']]==[*[a,b,c][y][:2],*[a,b,c][y][2:]]
    B=[(k,0) for r in s.roots for o in r['objs'] if o['layout']==FOOT for k in o['buttons']]+[(dict(h,box=[h['box'][0],h['box'][1]-REST[FOOT],*h['box'][2:]]),h) for h in s.hits if h['obj'] is None]
    if not(any(put(k,1) for k,_ in B) and any(put(k,2) for k,_ in B)): return
    for k,h in B:
        if put(k,0): (h or k)['ghost']=1
def look(s,new=None):   # new: report only the texts of this window and the ones after it (preview.py)
    img=Image.new('RGBA',(1920,1080),(0,0,0,0)); rep=[]
    for n,r in enumerate(s.roots):
        if n==new: rep.clear()
        if r.get('off'): continue
        try:
            if r.get('blur'): t=Image.new('RGBA',img.size,(0,0,0,0)); draw.window(t,r['objs'],0,0,0,None,rep); img.alpha_composite(t.filter(ImageFilter.GaussianBlur(5)))
            else: draw.window(img,r['objs'],0,0,0,None,rep)
        except Exception as x: s.errors.append(f"{r['name']}: {x!r}"[:120])
    for h in s.hits:
        if h.get('skin') and h['obj'] is None and not h.get('ghost') and not (not h.get('text') and h['skin'].startswith(('cmn_btn_pulldown','cmn_btn_hanyou'))):   # a row of a pull-down that is shut; a skin pressed once with no word and no window of its own
            draw.button(img,dict(skin=h['skin'],box=h['box'],text=h.get('text') or None),0,0,report=rep)
    return img.resize((1280,720),Image.LANCZOS),rep
def paint(s,path,new=None):
    img,rep=look(s,new); img.save(path,quality=88,method=3); return rep
def main(argv):
    global STATES
    import events; t=time.time(); STATES=u.states(res.LIB,ci.read); raw=REC.exists() and 'table' not in argv   # events.json where the recording is not
    if raw: import info; screens,presses=replay(u.sessions(REC.read_text(encoding='utf-8'))); info.paged(presses); keep=__import__('copy').deepcopy((screens,presses))   # events.py make
    else: screens,presses,after=events.load(Screen)
    for s in screens.values(): s.loose={}; s.corner={}; s.empty=[]; s.errors=[]; s.dropped=[]
    import extra; extra.add(screens,sys.modules[__name__])
    for s in screens.values():
        if not s.states or s.wins: compose(s,presses) if s.wins else None
        pass
    extra.own(screens,sys.modules[__name__]); settings.pages(screens,sys.modules[__name__]); extra.pages(screens,sys.modules[__name__]); extra.city(screens,sys.modules[__name__]); extra.unit(screens,sys.modules[__name__]); extra.first(screens,sys.modules[__name__]); extra.turn(screens)
    for s in screens.values():
        if not getattr(s,'list',None): lists.rebuild(s,[])
    lists.sortie(screens,presses); lists.choices(screens); extra.picks(screens,sys.modules[__name__]); import info; info.pages(screens,presses,sys.modules[__name__]); extra.helps(screens,sys.modules[__name__]); extra.words(screens,sys.modules[__name__]); extra.region(screens,sys.modules[__name__]); extra.pulls(screens,sys.modules[__name__])
    for s in screens.values():
        if s.roots and not any(r['objs'][0].get('show',1) for r in s.roots):   # made shut, all of it: the game opens it afterwards, so show it open
            for r in s.roots:
                if len(s.roots)>1 and r['moved']=='scene' and '_offset' in r['name'] and list(r['objs'][0]['box'][:2])==[0,0] and r['objs'][0]['box'][2]<1000: continue   # a box whose place nobody knows: left shut below
                r['objs'][0].update(show=1,pile=None); r['objs'][0].pop('gone',None)
        for r in s.roots:
            for o in r['objs']:
                if o['layout']=='cmn_face_type_02' and o.get('show') and str(o['pics'].get(1,'')).startswith('face_'): o['hidden']=[]   # the windows of an envoy give this frame its officer and light it later, with an animation
                if o['layout']=='cmn_ani_chara_sprite_cn' and o.get('show') and not o['pics'] and o['parent'] is not None: o['show']=0; r['objs'][o['parent']]['hidden']=[]   # a portrait that moves (its film is not drawn here): the still one of the same officer
                if o['layout']=='02_31_14_event_edit_offset_00' and o['parent'] is not None and r['objs'][o['parent']]['layout']=='02_31_14_event_edit_offset_01': o['box'][2:]=[296,162]   # the picture is drawn at the size of its cell
        for r in s.roots:   # shut, and still at the corner it was made at: a box that follows the pointer over the map
            o=r['objs'][0]
            if len(s.roots)>1 and r['moved']=='scene' and '_offset' in r['name'] and o.get('show')==0 and list(o['box'][:2])==[0,0] and 0<o['box'][2]<1000: r['off']=1
        if any(o['layout']=='09_01_01_event_list_offset_00_cn' for r in s.roots for o in r['objs'][1:]): s.roots=[r for r in s.roots if r['name']!='09_01_01_event_list_offset_00_cn']   # its rows are on the page already
        have={r['name']:r for r in s.roots}; region=have.get('06_03_01_naisei_city_cn'); lst=have.get(lists.NAME)
        if region and lst: (region if s.roots.index(region)<s.roots.index(lst) else lst)['blur']=1   # 725350: a cmn_blur stands between the two, so the one below is out of focus
        if '00_40_05_doumei_answer_pk_cn' in have:   # the recording kept three pages of the same event together: the answer page is the last
            for n in('02_02_03_auto_save','cmn_dlg_msg_jikkobusyo'):
                if n in have: have[n]['off']=1
        if '00_02_01_butai_command_pk' in have:   # 7C8050: beside its army on the map, the first button 8, 8 inside. The place is this tool's example
            for n,p in(('00_02_01_butai_command_pk',(740,349)),('00_02_01_btn_offset_00',(748,357))):
                if n in have: have[n]['objs'][0]['box'][:2]=p; have[n]['moved']='estimate'
        if len(s.roots)==1 and s.roots[0]['name']=='00_02_00_kyoten_command_cn' and s.roots[0]['objs'][0]['box'][3]==382:
            n=sum(h['layout']=='00_02_00_kyoten_command_cn' for h in getattr(s,'more',[]))
            if n: s.roots[0]['objs'][0]['box'][3]=12+46*n   # 6A6320's window is as long as its rows
        goal=have.get('06_01_01_10_goal_offset_07')
        if goal and len(s.roots)>1: goal['off']=1
        if s.key.startswith('state_') and any(r['name'].startswith('cmn_footer_re') for r in s.roots):   # 72B270 makes the band the outcome is told on and does not open it (no vt+0x38, unlike the window itself)
            for r in s.roots:
                if r['name']=='09_01_02_event_talk' and not any(str(t).strip() for o in r['objs'] for t in o['texts'].values()): r['off']=1
        elif goal: goal['objs'][0]['box'][:2]=(936,510); goal['moved']='estimate'   # a mark on the map's goal: the place is this tool's example
        for q in s.roots:   # rows made as windows of their own belong to the window with the scroll bar beside them
            bar=next((o for o in q['objs'] if o['layout']=='cmn_scr_put' and o['parent']==0 and o['box'][3]>100),None); a=q['objs'][0]['box']
            if not bar: continue
            row=[r for r in s.roots if r is not q and not r['name'].startswith('cmn_btn_pulldown') and sum(p['name']==r['name'] for p in s.roots)>3 and r['objs'][0]['box'][0]+r['objs'][0]['box'][2]<=a[0]+bar['box'][0]+8]
            if not any(r['objs'][0]['box'][1]+r['objs'][0]['box'][3]>a[1]+bar['box'][1]+bar['box'][3]+12 for r in row): continue
            for r in row:
                n=len(q['objs']); r['objs'][0]['box'][0]-=a[0]; r['objs'][0]['box'][1]-=a[1]
                for o in r['objs']: o['parent']=0 if o['parent'] is None else o['parent']+n
                r['objs'][0]['node']=None; q['objs']+=r['objs']
            s.roots=[r for r in s.roots if r not in row]
        for r in s.roots:
            if r['name'].startswith('cmn_btn_pulldown') and '06_03_01_naisei_offset_00' in have and not s.key.startswith('pull_'): r['off']=1   # opens only when its button is pressed
            if r['name']=='06_01_01_unit_setup_offset_00' and r['objs'][0]['box'][:2]==[0,0]: r['objs'][0]['box'][:2]=(482,17); r['moved']='edge'; r['off']=0   # 7DDD00 alone makes it, there
        for r in s.roots:   # a list shows its rows only as far down as its scroll bar goes
            O=r['objs']; many=collections.Counter((o['parent'],o['layout']) for o in O)
            for b in O:
                if b['layout']!='cmn_scr_put' or b['box'][3]<=100 or not b.get('show',1): continue
                e=b['box'][1]+b['box'][3]
                for o in O:   # a long page that scrolls inside a frame
                    f=O[o['parent']] if o['parent'] is not None else None
                    if f and f['parent']==b['parent'] and f['box'][3]>300 and o['box'][3]>1.5*f['box'][3]: o['clip']=f['box'][3]
                for o in O:
                    if o['parent']==b['parent'] and o is not b and many[o['parent'],o['layout']]>2 and max(p['box'][0]+p['box'][2] for p in O if (p['parent'],p['layout'])==(o['parent'],o['layout']))>=b['box'][0]-160 and b['box'][1]-40<=o['box'][1]<=(e+30 if sum((p['parent'],p['layout'],p['box'][0])==(o['parent'],o['layout'],o['box'][0]) for p in O)>5 else e) and o['box'][1]+o['box'][3]>e+12 and o['box'][0]<b['box'][0]: o['clip']=e
            o=O[0]
            if len(s.roots)>1 and list(o['box'][:2])==[0,0] and r['name'].startswith((*PART,'cmn_pad','cmn_area')) and o['box'][2]<200 and r['moved']!='record': r['off']=1   # a small part made without a place: another window takes it later
            sent(O)
            for o in O:
                if o['layout']=='02_21_01_dmode_offset_00' and str(o['texts'].get(13,'')).startswith('0'): o['texts'].pop(13)   # the last day comes with the chosen scenario's own file, which is not read here
        s.preset=sum(preset_hits(r['objs']) for r in s.roots); s.hits=rects(s)+getattr(s,'more',[]); lone(s)
    if raw: after=later(screens,1+max(p['s'] for p in presses),presses); extra.grouped([*keep[1],*after]); extra.grouped([*presses,*after]); 'save' in argv and events.save(*keep,after)
    for p in after:   # a window this world has no screen for
        if p['to'] and p['to'] not in screens: p['to']=None; p['back']=False
    presses+=after; extra.redirect(screens,presses)
    for h in [h for h in screens['hud'].hits if h['layout'] in('00_02_00_mein_offset_30_cn','00_02_00_mein_command')]: screens['hud'].hits.remove(h)
    for r in screens['hud'].roots:
        for o in r['objs']:
            if o['layout']=='00_10_01_saihai_offset_15': o['pile']=1   # the armies to step in for: the game's code leaves it hidden, on the same place as the list of officers sent out
            if o['layout']=='00_02_00_mein_offset_30_cn': o['pile']=1   # the sub menu is shut until a heading is pressed: the menu_ screens show it open
    if 'state_CGameState' in screens: s=screens['state_CGameState']; s.roots=__import__('copy').deepcopy(screens['hud'].roots); s.hits=rects(s)   # the state of the strategy screen itself: the recorded one is complete
    opened(screens); closed(screens); import notes; notes.put(screens,sys.modules[__name__]); n=link(screens,presses); adding(screens,presses); info.links(screens); extra.targets(screens,sys.modules[__name__]); settings.links(screens); lists.pages(screens,sys.modules[__name__]); extra.help_links(screens)
    print('faces',faces.cast(screens)); print(len(presses),'presses:',dict(n)); print('screens',len(screens),'rectangles',collections.Counter(h['src'] for s in screens.values() for h in s.hits))
    print('recorded children rebuilt',sum(s.got for s in screens.values()),'of',sum(s.need for s in screens.values()),round(time.time()-t),'s')
    (res.OUT/'img').mkdir(exist_ok=True); (res.OUT/'model.pkl').write_bytes(__import__('pickle').dumps((dict(screens),presses)))
def opened(screens):
    """the windows that hang on a node which slides while its window opens (res.REST) go along"""
    for s in screens.values():
        moved=0
        for r in s.roots:
            O=r['objs']
            for i,o in enumerate(O):
                if o['layout'] not in res.REST: continue
                go={}
                for k,c in enumerate(O):
                    if c['parent']==i and c.get('node') is not None: go[k]=res.slid(o['layout'],c['node'],c['box'])
                for k,(x,y) in go.items():
                    if x or y: O[k]['box']=[O[k]['box'][0]+x,O[k]['box'][1]+y,*O[k]['box'][2:]]; moved+=1; print('opened',s.key[:40],O[k]['layout'],x,y)
        if moved: s.hits=rects(s)
SHUT={'02_03_01_seiryoku_sel_offset_00','cmn_btn_clm_pk'}   # parts of a window ..
SHUTB={'02_03_01_seiryoku_sel_offset_01_en','02_03_01_seiryoku_sel_offset_01','06_09_02_tab2_offset_00_new','11_01_02_00_info_busho0_cn'}   # .. and windows with buttons that stay away when the game's code shuts them
def closed(screens):
    """most buttons the code leaves shut open with a choice, so they are drawn; these do not: the places of the strip of rulers past the last one with its arrows (541D90: only with more than 14), the check column of a list without one, the spare places for buildings of 군단신설, the two of 무장상세"""
    for s in screens.values():
        n=0
        for r in s.roots:
            if len(s.roots)>1 and r['objs'][0]['layout']=='02_04_00_offset_02' and not r['objs'][0].get('pile'):   # the name of a city over the map: its place comes from the map, and without one it stays in the corner
                for o in r['objs']: o['pile']=1
                n+=1
            for o in r['objs']:
                if o['layout'] in SHUT and o['parent'] is not None and not o.get('show',1) and not o.get('pile'): o['pile']=1; n+=1
                if o['layout'] in SHUTB:
                    B=[b for b in o['buttons'] if b.get('show')==0 and b.get('src')!='preset']
                    if B: o['buttons']=[b for b in o['buttons'] if b not in B]; o['hidden']=[*(o.get('hidden') or ()),*(b['node'] for b in B if b['node'] and tuple(round(v) for v in res.rect(o['layout'],b['node']) or ())==tuple(b['box']))]; n+=len(B)   # a button's number is not always its node: only a node on the button's own place
        if n: s.hits=rects(s); print('closed',s.key[:40],n)
def sent(O):
    """the ten rows of the officers sent out (892320): a row without an officer is shut, and with nobody out the first one shows its message alone, without its bar, mark and face"""
    for i,l in enumerate(O):
        if l['layout']!='00_82_02_jump_offset_20': continue
        rows=[(k,o) for k,o in enumerate(O) if o['parent']==i and o['layout']=='00_82_02_jump_offset_21']; out=[o for _,o in rows if o['texts'].get(4)]
        for n,(k,o) in enumerate(rows):
            if o in out: o['texts'].pop(5,None); continue
            if n or out: o['pile']=1
            for c in O:
                if c['parent']==k: c['pile']=1
def paint_all(part,parts,only=''):
    """pictures of a share of the screens; a screen whose windows did not change keeps its picture"""
    import pickle,hashlib,radio
    rows=0; screens,_=pickle.loads((res.OUT/'model.pkl').read_bytes()); code=b''.join((res.ROOT/'tools/ui_explorer'/f).read_bytes() for f in('draw.py','res.py'))+__import__('inspect').getsource(look).encode(); t=time.time(); n=kept=0
    for i,(k,s) in enumerate(screens.items()):
        if i%parts!=part or (only and only not in k): continue
        h=hashlib.md5(code+repr([(r['name'],r['objs'],r.get('off'),r.get('blur')) for r in s.roots]).encode()+repr([(x.get('skin'),x['box'],x.get('text')) for x in s.hits if x['obj'] is None]).encode()).hexdigest()[:12]; f=res.OUT/'img'/f'{i:03d}.webp'; j=f.with_suffix('.json')
        if f.exists() and j.exists() and json.loads(j.read_text(encoding='utf-8'))['h']==h: kept+=1; rows+=radio.cut(s,f,h,look); continue
        rep=paint(s,f); j.write_text(json.dumps(dict(h=h,text=rep,errors=s.errors),ensure_ascii=False),encoding='utf-8'); n+=1; rows+=radio.cut(s,f,h,look)
    print('rows of',rows,'screens; painted',n,'kept',kept,round(time.time()-t),'s',draw.res.MISSING.most_common(4))
if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='paint': paint_all(int(sys.argv[2]),int(sys.argv[3]),*sys.argv[4:5])
    else: main(sys.argv)
