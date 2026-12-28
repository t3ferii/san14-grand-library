"""The ground under the strategy screen: the land of the game's own files and the signs of its castles and gates, made by the original code.
usage: ground.py signs   (runs the original: CFootholdInfoLayout for every castle and gate -> signs.json)
       ground.py         (draws img/ground.webp and writes ground.json: the castles and gates in sight, their places and the menus they open; and map.json with img/map_*: what the page needs to draw the same land itself, from any place and at the steps 4, 5 and 6)
Seen from zoom step 4 (55000 away) at first, where the camera of the original looks straight down (steps 4..6; C910). The nearer steps tilt and show the 3D land: not drawn. Not drawn: the 3D mountains and castles,
the colours of the forces, villages. The units are there when the world has some (a save): their signs show at the step 4 alone. The colour of the water and the angle of the camera are estimates."""
import functools,json,math,struct,sys
import res
STEP,FARS=4,{4:55000.,5:120000.,6:200000.}; FAR=FARS[STEP]            # 19FC40: at steps 0..3 a sign shows the name of the place (0), at 4 its troops (1), at 5 and 6 its flag alone (2)
ANGLE=1.0                            # the width of the view in radians: measured in the scene of a duel (34.17 degrees high), not on the map
WATER=450.; LAND,TEX=0x99461fe5,0xf7c960b0
MENU={(0,1):'CStrategyUserCityHexState',(0,0):'CStrategyEnemyCityHexState',(1,1):'CStrategyUserGateHexState',(1,0):'CStrategyEnemyGateHexState',(2,1):'CStrategyUnitTargetState',(2,0):'CStrategyEnemyArmyUnitHexState'}   # 459D30: (gate 1 or unit 2, mine). A unit is mine when the corps the player leads himself has it (4522B0), and anybody's else brings the small menu
def cell(c): x,y=c%220,c//220; r=234*3**.5; return x*702+37594.,y*2*r+(0 if x&1 else r)+r+12930   # 189A90
def signs():
    import world as W; from world import B
    e=W.NativeEmu(); u=lambda a,f='<I':struct.unpack(f,e.u.mem_read(a,struct.calcsize(f)))[0]; w=e.q(B+0x2780F60); T=e.q(B+0x27d4140); node=e.q(T+8*u(e.q(w+0x80))); F=[]
    while node: F.append(e.q(node)); node=e.q(node+8)
    call=lambda f,*a: (e.run(f,*a),e.r(W.UC_X86_REG_RAX))[1]; m=e.obj('the signs',0x3000); out=[]; home=W.mine(e).get('city')
    for f,mode in((f,mode) for mode in(1,2) for f in F):
        e.u.mem_write(B+0x1A23588,struct.pack('<I',mode))
        n=u(f+0x4e,'<H')
        if not call(0x331780,f)&0xffffffff: continue
        at=len(e.wins); s=e.make(0x139C9F8,0x19BCE0); err,end=e.run(0x1A2650,s,m,f); a=[e.run(0x1AC810,s,1)[1],e.run(0x1ABA30,s,STEP+mode-1,0)[1]]
        out.append(dict(n=n,mode=mode,cell=call(0x22F190,f)&0xffffffff,seat=int(f==home),mine=int(call(0x235270,f)&0xffffffff!=0),end=[end,*a],at=[at,len(e.wins)],flag=[struct.unpack('<4i',e.u.mem_read(p+0x20,16)) if (p:=e.q(s+o)) else None for o in(0x220,0x228)]))
    O=e.scene()   # the sign itself is no loaded window, so its parts count as shut there: their own bit 0 says what is shown
    for s in out: a,b=s.pop('at'); s['objs']=[dict(o,parent=o['parent']-a) if o['parent'] is not None and o['parent']>=a else dict(o,parent=None,show=o['flags']&1,gone=1-(o['flags']&1)) for o in O[a:b]]
    far={s['n']:s for s in out if s['mode']==2}; out=[dict(s,far=far[s['n']]['objs']) for s in out if s['mode']==1]+units()   # far: the same sign at the steps 5 and 6
    (res.OUT/'signs.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8'); print(len(out),'signs',sorted({x for s in out for x in s['end']}))
def units():
    """the signs of the units on the map (CArmyInfoLayout): the face of the leader, the traits at work, and the formation or the number of the corps"""
    import world as W; from world import B
    out=[]; k=0; n=1
    while k<n:   # twenty to an engine: the signs of a whole war do not fit its memory at once
        e=W.NativeEmu(); u=lambda a,f:struct.unpack(f,e.u.mem_read(a,struct.calcsize(f)))[0]; A=W.armies(e); n=len(A); some=A[k:k+20]; names=W.cells(e,0x1A35470,[0],some).get(0) or [] if some else []   # the first column of the list of units
        m=e.obj('the signs',0x3000); lead=W.mine(e)['corps']; e.u.mem_write(B+0x1A23584,struct.pack('<I',1)); at=[]   # the look of a unit's sign (19F910): 19FCC0 says 0 at the steps 0..3, 1 at 4, and none further away
        for p in some: a=len(e.wins); s=e.make(0x139BA98,0x19BB20); end=[e.run(0x1A0430,s,m,p)[1],e.run(0x1AC320,s,1)[1],e.run(0x19D3F0,s,1)[1],e.run(0x1AB3F0,s,STEP,0)[1]]; at.append((a,len(e.wins),end))
        O=e.scene()
        for i,(p,name,(a,b,end)) in enumerate(zip(some,names,at)):
            Q=[dict(o,parent=o['parent']-a) if o['parent'] is not None and o['parent']>=a else dict(o,parent=None,show=o['flags']&1,gone=1-(o['flags']&1)) for o in O[a:b]]; assert Q and end==['done']*4,(name,end); Q[0].update(show=1,gone=0)
            for o in Q:   # 1B4750: the face lies in the box where the numbers and the tactics of a fight fly up; those and the plates of that box come with their animation alone
                if o['layout']=='00_81_09_unit_action_ot': o['hidden']=[x['id'] for x in res.layout(o['layout'])['nodes']]
                if o['layout'].startswith(('00_81_09_senpo','cmn_ani_senpo')) or o['parent'] is not None and Q[o['parent']].get('cut'): o.update(show=0,gone=1,cut=1)
            out.append(dict(n=1000+k+i,name=name,unit=1,mode=1,cell=u(p+0x2A,'<H'),seat=0,mine=int(W.whose(e,p)==lead),end=end,flag=[],objs=Q,far=[]))
        k+=20; e=None
    return out
def menus():
    """the rows the game itself puts in the menu of each base (732C60, 72CB30, 733230, 72CE30), into signs.json"""
    import world as W; from world import B
    f=res.OUT/'signs.json'; S=json.loads(f.read_text(encoding='utf-8')); F={(0,1):0x732C60,(0,0):0x72CB30,(1,1):0x733230,(1,0):0x72CE30}; e=None
    for k,s in enumerate(s for s in S if not s.get('unit')):
        if k%12==0: e=W.NativeEmu()
        g=int(s['n']>51); a=F[g,s['mine']]; vt=W.table_of(a); this=e.make(vt,W.ctor(vt)); T=e.q(B+0x2780F60); e.u.mem_write(this+0x470,struct.pack('<Q',e.q(T+(0xDED8+8*(s['n']-51) if g else 0xDD38+8*s['n'])))); e.u.mem_write(this+0x478,struct.pack('<iiI',730,399,1)); at=len(e.wins)
        err,end=e.run(a,this,e.obj('parent',0x3000),0,0,time=20_000_000); O=e.scene()[at:]; s['frame']=next([o['box'],o['hidden'],o['sizes']] for o in O if o['layout']=='00_02_00_kyoten_command_cn'); s['rows']=[o['texts'][16] for o in O if o['layout']=='cmn_btn_list_checkbox' and o['show'] and o['texts'].get(16)]; assert end=='done' and len(s['rows'])>2,(s['n'],end,s['rows'])
    f.write_text(json.dumps(S,ensure_ascii=False),encoding='utf-8'); print({'·'.join(r):sum(s.get('rows')==list(r) for s in S) for r in {tuple(s['rows']) for s in S if s.get('rows')}})
def view():   # the middle: the seat of the player's ruler, as DF30 goes to a base of the player's
    S=json.loads((res.OUT/'signs.json').read_text(encoding='utf-8')); c=next((s for s in S if s.get('seat')),None) or next(s for s in S if s['mine']); return S,cell(c['cell'])
def height():
    import numpy as np; from origlib import rdb
    b=rdb.open('FieldEditor4').read(LAND); w,h,_,lo,hi=struct.unpack_from('<HHfff',b,16); return lo+np.frombuffer(b,'<u4',(w+1)*(h+1),32).reshape(h+1,w+1)/2.**32*(hi-lo)
@functools.lru_cache(1)
def paint():
    from origlib import rdb
    old=res.read; F=rdb.open('FieldEditor4'); res.read=lambda k:F.read(k) if k==TEX else old(k)
    try: return res._page(TEX,2).convert('RGB')
    finally: res.read=old
def ground(H,cx,cz,w=1920,h=1080,far=FAR):
    """what lies under every pixel: straight down, so a high place lies further from the middle than its spot on the plan"""
    import numpy as np; from PIL import Image
    P=np.asarray(paint(),float)
    at=lambda A,x,z,u:A[np.clip((z/u).astype(int),0,A.shape[0]-1),np.clip((x/u).astype(int),0,A.shape[1]-1)]
    f=w/2/math.tan(ANGLE/2); Y,X=np.mgrid[0:h,0:w]; X=(X+.5-w/2)/f; Y=(Y+.5-h/2)/f; base=at(H,np.array([cx]),np.array([cz]),100.)[0]; z=np.zeros(X.shape)
    for _ in range(6): z=at(H,cx+X*(far+base-z),cz+Y*(far+base-z),100.)
    x,y=cx+X*(far+base-np.maximum(z,WATER)),cz+Y*(far+base-np.maximum(z,WATER)); C=at(P,x,y,50.); hx=at(H,x+100,y,100.)-at(H,x-100,y,100.); hz=at(H,x,y+100,100.)-at(H,x,y-100,100.)
    C=C*np.clip(1+(-hx-hz)/900,.45,1.9)[...,None]*1.35; deep=np.clip((WATER-at(H,x,y,100.))/WATER,0,1)[...,None]; C=np.where(deep>0,np.array([34,62,92])*(1-.45*deep),C)
    return Image.fromarray(np.clip(C,0,255).astype('uint8')),f,base
def spot(H,c,cx,cz,f,base,w=1920,h=1080,far=FAR,up=1000):   # 12530: a point 1000 above the ground of the castle's cell (19F790), and on the ground for a unit (19F780)
    x,z=cell(c); d=far+base-(float(H[int(z/100),int(x/100)])+up); return w/2+f*(x-cx)/d,h/2+f*(z-cz)/d
def flat(s,key,x,y):   # the parts of one sign that show, and the box they fill
    for o in s[key]:
        for k in('texts','pics','pcolors','colors'): o[k]={int(a):b for a,b in o[k].items()}
    L=[i for i,o in enumerate(s[key]) if o['parent'] is None and o['show'] and o['layout']!='00_81_09_unit_action_ot']   # that one is where the numbers of a fight fly up: nothing without its animation
    if not L: return L,None
    B=[s[key][i]['box'] for i in L]; return L,[round(x+min(q[0] for q in B)),round(y+min(q[1] for q in B)),max(q[0]+q[2] for q in B)-min(q[0] for q in B),max(q[1]+q[3] for q in B)-min(q[1] for q in B)]
def off(s): return (-39,-40) if s.get('unit') else (-sum(b[0]+b[2]//2 for b in s['flag'] if b),-40)   # 1AC110; a unit's sign of 78 by 80 stands with its middle on the unit (19F800: half its height, as long as that is more than 100 - (this step - step 0) / step 4)
def called(s): return s.get('name') or next((v for o in s['objs'] for k,v in o['texts'].items() if o['layout'].endswith('city_offset_01') and int(k)==14),'')
def kind(s): return MENU[2 if s.get('unit') else int(s['n']>51),s['mine']]
def picture(cx=None,cz=None,step=STEP,to=None):
    """the picture of the land from one place; the first one, of the player's seat, is kept with its presses"""
    import draw; from PIL import Image
    S,(x0,z0)=view(); first=cx is None; cx,cz=(x0,z0) if first else (cx,cz); far=FARS[step]; key='objs' if step==STEP else 'far'; H=height(); img,f,base=ground(H,cx,cz,far=far); img=img.convert('RGBA'); out=[]
    for s in sorted(S,key=lambda s:(bool(s.get('unit')),s['cell'])):
        if s.get('unit') and step!=STEP: continue
        x,y=spot(H,s['cell'],cx,cz,f,base,far=far,up=0 if s.get('unit') else 1000); x+=off(s)[0]; y+=off(s)[1]; L,b=flat(s,key,x,y)
        if not L or b[0]+b[2]<0 or b[1]+b[3]<0 or b[0]>1920 or b[1]>1080: continue
        t=Image.new('RGBA',img.size,(0,0,0,0)); rep=[]
        for i in L: draw.window(t,s[key],i,round(x),round(y),None,rep)
        img.alpha_composite(t); out.append(dict(n=s['n'],b=b,name=called(s),state=kind(s)))
    img=img.convert('RGB').resize((1280,720),Image.LANCZOS)
    if not first: img.save(to); return out
    img.save(res.OUT/'img/ground.webp',quality=85,method=4); (res.OUT/'ground.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8'); print(len(out),'in sight',[o['name'] for o in out][:20])
def pieces():
    """map.json, img/map_high.png, map_land.webp, map_signs.webp: the page draws ground() and spot() itself (WebGL), so it can be dragged and drawn near and far"""
    import draw,numpy as np; from PIL import Image
    S,(cx,cz)=view(); H=height(); lo,hi=float(H.min()),float(H.max()); q=np.round((H-lo)/(hi-lo)*65535).astype('uint16'); Image.fromarray(np.dstack([q>>8,q&255,0*q]).astype('uint8')).save(res.OUT/'img/map_high.png',optimize=True)
    P=paint(); P.save(res.OUT/'img/map_land.webp',quality=88,method=4); W,G=240,120; sheet=Image.new('RGBA',(W*8,G*((2*len(S)+7)//8)),(0,0,0,0)); out=[]; n=0
    for s in S:
        x,z=cell(s['cell']); r=dict(n=s['n'],name=called(s),state=kind(s),x=x,z=z,y=float(H[int(z/100),int(x/100)])+(0 if s.get('unit') else 1000),p=[])
        for key in('objs','far') if not s.get('unit') else('objs',):
            L,b=flat(s,key,0,0); assert L and b[2]<=W and b[3]<=G,(s['n'],b); t=Image.new('RGBA',(W,G),(0,0,0,0)); rep=[]
            for i in L: draw.window(t,s[key],i,-b[0],-b[1],None,rep)
            at=(n%8*W,n//8*G); sheet.paste(t,at); n+=1; r['p'].append([*at,b[2],b[3],b[0]+off(s)[0],b[1]+off(s)[1]])
        out.append(r)
    sheet.save(res.OUT/'img/map_signs.webp',lossless=True); (res.OUT/'map.json').write_text(json.dumps(dict(at=[cx,cz],fars=FARS,angle=ANGLE,water=WATER,low=lo,high=hi,size=[H.shape[1],H.shape[0]],land=list(P.size),sheet=list(sheet.size),signs=out),ensure_ascii=False),encoding='utf-8'); print('map',H.shape,P.size,sheet.size,round(lo),round(hi))
if __name__=='__main__': (signs(),menus()) if sys.argv[1:]==['signs'] else menus() if sys.argv[1:]==['menus'] else (picture(),pieces())
