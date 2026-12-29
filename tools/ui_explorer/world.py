"""The scene recorder on a real game state: the original's own code starts a new game (newgame.py) and the memory is kept
(<cache>/ui_explorer/boot/world<N>.bin: page number + 4096 bytes, original addresses); the original's own screen code then runs on it.
No memory of a running game is used."""
import os,struct,collections,functools
import time as clock
import gc
gc.disable()   # an old engine cleaned up inside a hook of the running one never comes back: clean up between screens only
from unicorn import UcError,UC_HOOK_CODE
from unicorn.x86_const import *
import emu,scene,res
from emu import B,TRAP,HEAP,RET,STK,ci,IATN
from scene import SceneEmu,i32,table_of
import san14_paths
GAME=next(str(v) for k,v in vars(san14_paths).items() if 'GAME' in k.upper() and not callable(v))
WORLD=res.WORLD; TEB=0x600000200000; LATE=(0x803C,0x8080,0x80C8,0x80E0,0x11D0,0x25F0,0x1EE0,0x1760,0x2B20,0x2E90,0x32F0,0x3190)   # start-up functions the engine has no restoration of
@functools.lru_cache(1)
def runs():
    d=(res.BASE/'boot'/f'world{WORLD}.bin').read_bytes(); P=sorted((struct.unpack_from('<Q',d,o)[0],o+8) for o in range(0,len(d),4104)); R=[]
    for p,o in P:
        if R and R[-1][0]+len(R[-1][1])==p: R[-1][1].append(d[o:o+4096])
        else: R.append((p,[d[o:o+4096]]))
    return [(p<<12,b''.join(v)) for p,v in R]
@functools.lru_cache(1)
def _code():
    """function starts (.pdata) and, for every address loaded with lea, the functions that load it"""
    import numpy as np,bisect
    pe=struct.unpack_from('<I',ci.data,60)[0]; va,n=struct.unpack_from('<II',ci.data,pe+24+112+8*3); T=np.frombuffer(ci.read(va,n//12*12),'<u4').reshape(-1,3); st=[]
    for a,b,i in T.tolist():
        if a and not ci.read(i,1)[0]>>3&4: st.append(a)   # a chained piece belongs to the function before it
    st.sort(); by=collections.defaultdict(set)
    for vs,va,rs,rp in ci._sections:
        if va!=0x1000: continue
        b=np.frombuffer(ci.data[rp:rp+rs],'u1'); i=np.flatnonzero(((b[:-7]==0x48)|(b[:-7]==0x4c))&(b[1:-6]==0x8d)&(b[2:-5]&0xc7==5)); d=(b[i+3].astype('i8')|b[i+4].astype('i8')<<8|b[i+5].astype('i8')<<16|b[i+6].astype('i1').astype('i8')<<24)
        for a,t in zip((i+va).tolist(),(i+va+7+d).tolist()): by[t].add(st[bisect.bisect_right(st,a)-1])
    return st,by
@functools.lru_cache(None)
def local(name,i):   # a node's place as the file has it, y up: the engine keeps it so in the node (+0xE8 -> +0x30), counted from the point of its parent that rec[0x31] names
    n=res.layout(name)['nodes'][i]; return (0.,0.) if n['parent_raw']==0xffff else struct.unpack_from('<ff',n['rec'],8)
class WorldEmu(SceneEmu):
    def __init__(s,trace=False):
        super().__init__(); u=s.u; s.limit=int(float(os.environ.get('UI_SECONDS','12'))*1e6); s.why=collections.Counter(); s.files=[]
        for a,b in runs():
            if not B<=a<B+0x3000000: u.mem_map(a,(len(b)+0xffff)&~0xffff if False else len(b))
            u.mem_write(a,b)
        if not any(a<=TEB<=b for a,b,_ in u.mem_regions()):   # a world made from a save has no page of the thread: without its epoch (starts at 0x80000000) no table that is filled at its first use gets filled
            u.mem_map(TEB,0x3000); u.mem_write(TEB+0x58,struct.pack('<Q',TEB+0x1000)); u.mem_write(TEB+0x1000,struct.pack('<Q',TEB+0x2000)*64); u.mem_write(TEB+0x2010,struct.pack('<I',0x80000000))
        u.mem_write(B+0x2780F70,bytes(range(256)))   # the gamma table (3333B0 fills it at start): left straight, so a colour comes out as the table 1A29590 has it
        u.mem_write(B+0x1A8EBA0,struct.pack('<QQ',0,2**64-1))   # a stored function pointer of 0 decodes to 0 only with an empty key
        for a,b in((0x100000,B-1),(B+0x3000000,HEAP-1),(HEAP,HEAP+0x7ffffff),(STK-0x200000,STK+0xfff),(0x1000000000000,2**64-1)): u.hook_add(UC_HOOK_CODE,s.nullcall,begin=a,end=b)
        s.open={}
        for f,g in((0x3E6270,s.file),(0x32F4D0,s.scenario),(0x3FC6C0,s.fopen),(0x3FCE70,s.fread),(0x3FC6A0,s.fclose),(0x3F9C00,s.fclose)): s.st[f]=g; u.hook_add(UC_HOOK_CODE,s.stub,begin=B+f,end=B+f)
        u.mem_write(0x19,b'\1')   # a container that was never made: its missing head node counts as the end mark, so a walk over it stops
        for f in LATE: s.run(f)
        s.run(0x333830,s.q(B+0x2780F60),time=20_000_000)   # 4C7E20 ends with it once a save is read: every officer is given the areas he is in charge of (+1D0, their number +1E8), which the save keeps with the areas (+36)
        g=s.q(s.q(B+0x2780F60)+0x871E8); w=struct.unpack('<I',u.mem_read(g+0x16A8,4))[0]; u.mem_write(g+0x16A8,struct.pack('<I',w&~0x100))   # the engine plays its worlds as a demo (334C30); the screens are for a player: as 33C890(0) clears it
        if not u.mem_read(g+0x3A,1)[0]: u.mem_write(g+0x3A,b'\1')   # the player's force: 0 is nobody, 1 is Cao Cao in this scenario
    def file(s):   # 3E6270(archive, name, offset, size, whole, &pointer, &size)
        n=s.cstr(s.a(1)); p=os.path.join(GAME,n or '?'); s.files.append(n)
        for q in (p,p.replace('0001/','0001_KO/')):
            if os.path.isfile(q):
                b=open(q,'rb').read()
                if len(b)>0x1000000: break
                a=s.new(len(b)+16); s.u.mem_write(a,b); s.u.mem_write(s.a(5),struct.pack('<Q',a))
                if s.a(6): s.u.mem_write(s.a(6),struct.pack('<I',len(b)))
                return s.ret(1)
        s.ret(0)
    def scenario(s):   # 32F4D0(number, path to fill, &..): the scenarios that come with the game; the ones bought later have another path and are left out
        n=i32(s.a(0)); q='0010_KO/scedaexce%02d.s14'%n; s.u.mem_write(s.a(1),(q if os.path.isfile(os.path.join(GAME,q)) else '').encode()+b'\0'); s.ret(0)
    def fopen(s):   # the file class 13C6C80: open(this, path, mode), read(this, to, size) -> bytes read, close. Read only, only inside the game folder
        n=s.cstr(s.a(1)) or '?'; q=os.path.realpath(os.path.join(GAME,n)); s.files.append(n)
        ok=not s.a(2)&2 and os.path.isfile(q) and os.path.commonpath([q,os.path.realpath(GAME)])==os.path.realpath(GAME)
        if ok: s.open[s.a(0)]=[open(q,'rb').read(0x1000000),0]
        s.ret(int(ok))
    def fread(s):
        f=s.open.get(s.a(0))
        if not f: return s.ret(0)
        b=f[0][f[1]:f[1]+(s.a(2)&0xffffffff)]; f[1]+=len(b); s.u.mem_write(s.a(1),b); s.ret(len(b))
    def fclose(s): s.open.pop(s.a(0),None); s.ret(1)
    def load(s):
        p=s.a(0); n=s.cstr(s.a(4)); x,y=i32(s.a(1)),i32(s.a(2)); super().load(); L=res.layout(n); k=len(L['nodes']) if L else 0
        rec=s.new(0x30*k+16); ptr=s.new(8*k+16)   # what 92D550 fills: a record a node (kind 2) and the node objects
        s.u.mem_write(rec,(struct.pack('<I',2)+bytes(0x2c))*k); s.u.mem_write(ptr,b''.join(struct.pack('<Q',s.child(('node',p),i,f'{n}.{i}')) for i in range(k)))
        s.u.mem_write(p+0x130,struct.pack('<QQI4xQI',rec,ptr,k,p,1)); s.u.mem_write(p+0x124,struct.pack('<iiI',x,y,1))
    def run(s,rva,*args,steps=60_000_000,time=0):
        sp=getattr(s,'base',STK-0x8000); s.u.mem_write(sp,struct.pack('<Q',RET)); s.u.reg_write(UC_X86_REG_RSP,sp)
        for x,v in zip((UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_R8,UC_X86_REG_R9),args): s.u.reg_write(x,v)
        s.u.reg_write(UC_X86_REG_GS_BASE,TEB)
        at=B+rva; err=None; stop=clock.monotonic()+(time or s.limit)/1e6
        for _ in range(200):
            try: s.u.emu_start(at,RET,timeout=max(1000,int((stop-clock.monotonic())*1e6)),count=steps); err=None
            except UcError as e: err=str(e)
            at=s.r(UC_X86_REG_RIP); n=s.divide(at) if err else 0
            if not n or clock.monotonic()>stop: break
            at+=n; s.u.reg_write(UC_X86_REG_RAX,0); s.u.reg_write(UC_X86_REG_RDX,0); s.why['divide by 0 at %X'%(at-B)]+=1; err='divide'
        rip=s.r(UC_X86_REG_RIP); return err,('done' if rip==RET else ('error ' if err else 'limit ')+'%X'%(rip-B&0xffffffffffffffff))
    def divide(s,at):
        """length of the div / idiv at this address, 0 if it is something else"""
        try: b=bytes(s.u.mem_read(at,8))
        except UcError: return 0
        k=1 if 0x40<=b[0]<0x50 else 0
        if b[k]!=0xf7 or b[k+1]>>3&7 not in(6,7): return 0
        m=b[k+1]; mod,rm=m>>6,m&7; return k+2+(mod!=3 and rm==4)+(1 if mod==1 else 4 if mod==2 or mod==0 and rm==5 else 0)
    def make(s,vt,f):
        """an object of the class with this function table, made by its own constructor f (0: none was found, a blank object with the table)"""
        p=s.new(0x80000); s.ctor=f
        if f: s.run(f,p,0,0,0)
        else: s.u.mem_write(p,struct.pack('<Q',B+vt))
        return p
    def nullcall(s,u,addr,size,_):
        s.why['%X'%(s.caller()&0xffffffffffff)]+=1; super().nullcall(u,addr,size,_)
SMALL='cmn_btn_'
def abgr(v): return '#'+(v&0xffffffff).to_bytes(4,'little').hex()   # a colour of the running game is AABBGGRR; ours are #RRGGBBAA
TURNED=[(0x1A29590,61),(0x1A29690,61),(0x1A297F0,61),(0x1A298F0,61),(0x1A299F0,0x47*4),(0x1A29E60,0x4e*12)]   # 331BF0: the tables of colours are RRGGBBAA in the file and turned round when the game starts
class NativeEmu(WorldEmu):
    """Windows, buttons, lists and their positions are all made by the original's code (86E920, 9309C0, 930640, 92F1B0 run as they are).
    Ours: the resource a layout name stands for, and the picture nodes in it - what is written to a node is kept, not drawn."""
    def __init__(s):
        s.ready=False; super().__init__(); s.ready=True
        if bytes(s.u.mem_read(B+0x1A29590,4)).hex()=='ffe82828':
            for a,n in TURNED: s.u.mem_write(B+a,struct.pack('<%dI'%n,*struct.unpack('>%dI'%n,s.u.mem_read(B+a,4*n))))
        had=set(s.st)   # these addresses are watched already
        for a in(0x870470,0x9309C0,0x92F390,0x930230,0x930640,0x930880,0x8685C0,0x869690,0x1A4FB0,0x8706D0,0x932DD0,0x876580,0x931DA0,0x86E920,0x84CE30,0x9332B0,0x9314A0,0x931AB0,0x9322B0,0x862280,0x869210,0x870600,0x89D3F0,0x84F230,0x3F90E0): s.st.pop(a,None)
        s.wins=collections.OrderedDict(); s.nodes={}; s.poly={}; s.made={}; s.nt={}; s.np={}; s.nc={}; s.ni={}; s.who={}; s.ns={}; s.ev={}; s.anim=collections.Counter(); s.cur=None; s.tips={}; s.faces=[]; s.nf={}; s.icon={}; s.fill={}
        one=lambda v:(lambda:s.ret(v)); M=s.new(0x400); s.u.mem_write(M+0x128,struct.pack('<QI',M+0x200,1)); s.u.mem_write(M+0x144,struct.pack('<II',1,0x10))
        H=s.obj('setting handle',0x100); s.u.mem_write(H+0x20,struct.pack('<Q',s.obj('setting',0x100))); s.u.mem_write(H+0x38,struct.pack('<Q',1))
        s.hooks={0x157340:one(0),0x14CBA0:one(H),0x17ED10:one(0),0xB469B0:one(0),0x14EC40:one(1),0x17EBD0:one(0),0xBD0BC0:one(1),0xB3BB50:s.resource,0x14CF0:one(1),0x401130:one(0),0x17F5D0:one(0),0xB368C0:one(0),0x13330:one(0),
            0x92F1B0:s.nplace,0x92F050:s.nscreen,0x21FC30:one(0),0x89D3F0:s.tip,0x8AA240:s.face,0x8A7280:one(0),0xFFACA0:one(0),0xFFACC4:one(0),0xBAB1F0:s.nowner,0xAE10E0:one(0),0xACC350:s.nshow_,0x9333C0:s.ntext_,0x931B20:s.npic_,0x932380:s.ncol_,0x931710:s.ninkc_,0x932180:s.nforce_,0x932090:s.nrgba_,0x931530:s.ninkrgba_,0x3F90E0:s.alloc,0x3F9170:one(0),0x8AAFC0:s.icon_,0x8759D0:s.fill_,0x447100:one(1)}   # 447100: is it the player's turn of strategy (is there a CUserStrategyState) - these screens are opened in it
        for a,f in s.hooks.items():
            s.st[a]=f
            if a not in had: s.u.hook_add(UC_HOOK_CODE,s.stub,begin=B+a,end=B+a)
        s.hooks.update({0x8EE090:s.shown,0x876B9E:s.centred,0x8764E0:one(0),0x8774A0:s.sized})   # 8764E0: one flag of the engine's node (+0x66)
        for a in(0x8EE090,0x876B9E,0x8764E0,0x8774A0): s.st[a]=s.hooks[a]; s.u.hook_add(UC_HOOK_CODE,s.stub,begin=B+a,end=B+a)
        s.watch={0x86E920:s.w_load,0x9309C0:s.w_ctl,0x869690:s.w_ev,0x1A4FB0:s.w_ev2,0x932DD0:s.w_face,0x856660:s.w_title,0x930740:s.w_put,0x931FF0:s.w_rgba}; s.title=[]; s.put={}; s.pile=0
        for a in s.watch: s.u.hook_add(UC_HOOK_CODE,s.see,begin=B+a,end=B+a)
        s.run(0x14DAE0); m=s.r(UC_X86_REG_RAX); s.u.mem_write(m+0x210,struct.pack('<Q',M))
        s.lvt=s.new(0x400); [s.u.mem_write(s.lvt+8*k,struct.pack('<Q',TRAP+0x10000+16*k)) for k in range(128)]; s.lists={}
    def mark(s,f):
        """which of the functions that cannot go to their end alone (stopped.txt, from the runs before) this run goes through"""
        s.went=set(); p=res.OUT/'stopped.txt'
        for a in p.read_text().split() if p.exists() else []:
            if int(a,16)!=f: s.u.hook_add(UC_HOOK_CODE,lambda u,at,n,_:s.went.add(at-B),begin=B+int(a,16),end=B+int(a,16))
    def stub(s,u,addr,size,_):
        f=s.st.get(addr-B)
        if f: f()
    def see(s,u,addr,size,_): s.watch[addr-B]()
    def w_load(s): s.cur=(s.a(0),s.cstr(s.a(4)),'%X'%s.caller())
    def w_put(s): r=s.a(1); s.put[s.q(r+8)]=i32(s.q(r)&0xffffffff)   # 930740(window+0x130, {node, .., child}): the place a child is put on. Its own +0x80 may say something else later (a mark keeps the trait there)
    def w_title(s): s.title.append(s.wstr(s.a(1),200) if s.a(1) else '')   # 856660(the bar at the top, words, ..)
    def w_ctl(s): s.ask=(s.a(0),i32(s.a(1)),i32(s.a(2)),i32(s.a(3)),'%X'%s.caller())
    def _hv(s,f):
        try: o=s.q(f+0x38); vt=s.q(o) if o else 0; return (vt-B,s.q(vt+0x10)-B) if vt else None
        except UcError: return None
    def w_ev(s): s.ev.setdefault(s.a(0)-0x70,{})[i32(s.a(1))]=s._hv(s.a(2))
    def w_face(s): s.who[s.a(0)]=(i32(s.a(1)),i32(s.a(2)))   # 932DD0(node, kind 9 10 11, portrait number, ..)
    def w_ev2(s): s.ev.setdefault(s.a(0),{})[i32(s.a(1))]=s._hv(s.a(2))
    def resource(s):
        """what B3BB50 gives: +0x20 -> payload, payload+0x10 -> node owner, owner+0x18 -> the node list (count = slot 0x18, item = slot 0x10)"""
        if not s.cur or s.caller() not in range(0x86E920,0x86EC0A): s.why['resource for %X'%s.caller()]+=1; return s.ret(s.obj('other resource',0x400))   # a model or a picture sheet, not a window
        this,name,at=s.cur; s.cur=None; F=res.frames(name) if name else []; k=len(F); J=s.obj('job',0x100); P=s.obj('payload',0x100); L=s.obj('owner '+str(name),0x400); A=s.new(8*k+16); N=[]
        s.u.mem_write(J+0x20,struct.pack('<Q',P)); s.u.mem_write(P+0x10,struct.pack('<Q',L)); s.u.mem_write(L+0x18,struct.pack('<Q',s.lvt)); s.lists[L+0x18]=(k,A)
        nd=res.layout(name)['nodes'] if k else []
        for i,(x,y,sx,sy,al) in enumerate(F):
            n=s.new(0x1b0); r=nd[i]['rec']; w,h=struct.unpack_from('<HH',r,0x2c); m=n+0x130
            s.u.mem_write(n,struct.pack('<Q',s.vt)); s.u.mem_write(n+0xE8,struct.pack('<QHHff',m,w,h,sx,sy)); s.u.mem_write(n+0x10c,bytes([r[0x30]])); s.u.mem_write(m+0x30,struct.pack('<ff',*local(name,i))); s.nodes[n]=(this,i,L); N.append(n)
            if (v:=res.shape(name,i)): p=s.new(16+len(v)); s.u.mem_write(p,struct.pack('<QQ',p+16,0)+v); s.poly[n]=p   # a drawn shape (type 8): vt+0xD0 gives its corners, 40 bytes each, and the code writes place and colour there (85F2C0, 859B30)
        for i,n in enumerate(N):   # 930DD0 chooses the part (slider, mark ..) by the node's name (+0xB0), and goes to the nodes below (+0x18 count, +0x48 list, their numbers +0x10E) when there is none
            b=[m for m,x in zip(N,nd) if x['parent']==i and x['id']!=i]; t=s.new(len(nd[i]['name'])+8*len(b)+17); s.u.mem_write(t,struct.pack('<%dQ'%len(b),*b)+nd[i]['name'].encode()+b'\0')
            s.u.mem_write(n+0xB0,struct.pack('<Q',t+8*len(b))); s.u.mem_write(n+0x18,struct.pack('<Q',s.lvt)); s.u.mem_write(n+0x48,struct.pack('<Q',t)); s.u.mem_write(n+0x10E,struct.pack('<h',i)); s.lists[n+0x18]=(len(b),t)
        s.u.mem_write(A,struct.pack('<%dQ'%k,*N)); s.wins[this]=dict(layout=name,at=at,ids=N,byname={x['name']:N[i] for i,x in reversed(list(enumerate(nd)))},L=L,ask=getattr(s,'ask',None)); s.kids[('L',L)]=this; s.ask=None; s.ret(J)
    def shown(s):   # 8EE090(the stack of information windows, {.., window}): tells the window below, shows this one (+0x188, 1), puts it on the stack. There is no window below here
        w=s.q(s.a(1)+8); s.pile and s.u.mem_write(s.pile-0x10,struct.pack('<Q',w)); s.u.reg_write(UC_X86_REG_RCX,w); s.u.reg_write(UC_X86_REG_RDX,1); s.u.reg_write(UC_X86_REG_RIP,s.q(s.q(w)+0x188))
    def sized(s):   # 8774A0(window, w, h): the size goes to +0x28, then to the engine's node when there is one
        w=s.a(0); s.u.mem_write(w+0x28,struct.pack('<ii',i32(s.a(1)),i32(s.a(2))))
        try: n=s.q(s.q(s.q(s.q(w+0x90)+0x20)+0x10)+0x20); s.u.mem_read(n+0x60,4)
        except UcError: s.ret(0)
    def centred(s):   # 876AF0 has moved the window by now (+0x80); what is left writes the same place to the engine's node, which ours may not have: then go back at once
        try: s.u.mem_read(s.r(UC_X86_REG_R9)+0x40,16)
        except UcError:
            p=s.r(UC_X86_REG_RSP); w=s.u.reg_write; w(UC_X86_REG_RBX,s.q(p+0x48)); w(UC_X86_REG_RSI,s.q(p+0x50)); w(UC_X86_REG_RDI,s.q(p+0x30)); w(UC_X86_REG_RIP,s.q(p+0x38)); w(UC_X86_REG_RSP,p+0x40)
    def tip(s): s.tips[s.a(1)]=(s.wstr(s.a(2),1200),s.wstr(s.a(3),1200) if s.a(3) else ''); s.ret(0)   # 89D3F0(manager, control, title, words): the control's tooltip
    def face(s): s.faces.append((i32(s.a(1)),'%X'%s.caller())); s.ret(0)   # 8AA240(table, picture id, ..): which file holds a portrait
    def nplace(s):
        """92F1B0: a node's corner from its layout's Root. The engine moves the nodes with their window every frame; without it the file's place holds, plus what the code itself moved"""
        n=s.a(0); v=s.nodes.get(n)
        if not v: return s.ret(0)
        this,i,L=v; w=s._of(L); r=res.rect(w['layout'],i); F=res.frames(w['layout']); nd=res.layout(w['layout'])['nodes']; v=nd[i]['rec'][0x30]; W_,H_,sx,sy=struct.unpack('<hhff',s.u.mem_read(n+0xF0,12)); dx,dy=(v>>4)*.5*(r[2]-W_*sx),(v&15)*.5*(r[3]-H_*sy)   # a node of another size than the file's keeps its pivot, not its corner
        while i and nd[i]['parent_raw']!=0xffff:   # what is above it may have been moved too
            p=nd[i]['parent_raw']; x,y=struct.unpack('<ff',s.u.mem_read(w['ids'][i]+0x160,8)); a=local(w['layout'],i); dx+=(x-a[0])*F[p][2]; dy-=(y-a[1])*F[p][3]; i=p
        s.ret((int(r[0]+dx)&0xffffffff)|(int(r[1]+dy)&0xffffffff)<<32)
    def nscreen(s):
        """92F050: a node's corner on the screen. It follows the node's parents (+0xD0), which the nodes here do not have"""
        v=s.nodes.get(s.a(0)); s.nplace(); g=s.r(UC_X86_REG_RAX); X,Y=struct.unpack('<ii',struct.pack('<Q',g&(2**64-1))); p=v and v[0]
        for _ in range(16):
            if not p: break
            try: x,y=struct.unpack('<ii',s.u.mem_read(p+0x20,8)); p=s.q(p+8)
            except UcError: break
            if abs(x)<20000 and abs(y)<20000: X+=x; Y+=y
        s.u.reg_write(UC_X86_REG_RAX,(X&0xffffffff)|(Y&0xffffffff)<<32)
    def _of(s,L): return s.wins.get(s.kids.get(('L',L)))
    def up(s,p):
        """the loaded window above, with the places of the plain boxes between (a scrolling list, a row of tabs) added; hidden when one of them is"""
        q=s.q(p+8); dx=dy=0; vis=1; own=struct.unpack('<i',s.u.mem_read(p+0x24,4))[0]
        for _ in range(12):
            if not q or q in s.wins: break
            try: x,y,_,h=struct.unpack('<4i',s.u.mem_read(q+0x20,16)); fl=struct.unpack('<I',s.u.mem_read(q+0x40,4))[0]; q=s.q(q+8)
            except UcError: break
            if abs(x)<20000 and abs(y)<20000: vis&=fl if not 100<=h<=own+dy else 0; dx+=x; dy+=y   # a row below the end of its list is not seen
        return q,dx,dy,vis
    def nowner(s): v=s.nodes.get(s.a(0)); s.ret(v[2] if v else 0)
    def byname(s):
        w=s._of(s.a(0)); n=s.cstr(s.a(1)); s.ret(w['byname'].get(n) or (w['ids'][0] if n=='Root' and w['ids'] else 0) if w else 0)
    def byindex(s): w=s._of(s.a(0)); i=i32(s.a(1)); s.ret(w['ids'][i] if w and 0<=i<len(w['ids']) else 0)
    def nshow_(s): s.ns[s.a(0)]=s.a(1)&0xff; s.ret(0)
    def ntext_(s): s.nt[s.a(0)]=s.wstr(s.a(1),1200) if s.a(1) else ''; s.ret(0)
    def icon_(s): s.icon.setdefault(s.a(1),[]).append(i32(s.a(2))); s.ret(0)   # 8AAFC0(.., layout, picture number, name): another picture under a name of the layout. 8555D0 gives a policy its nine
    def fill_(s): s.fill.setdefault(s.a(0),{})[s.cstr(s.a(1))]=i32(s.a(2)); s.ret(0)   # 8759D0(window, motion, per cent): the motion stands at its first frame + per cent (a round gauge)
    def npic_(s): s.np[s.a(0)]=i32(s.a(1)); s.ret(1)
    def ninkc_(s): s.ni[s.a(0)]=i32(s.a(1)); s.ret(0)   # 931710(node, colour number): the ink of a word
    def ncol_(s): s.nc[s.a(0)]=i32(s.a(1)); s.ret(0)
    def nforce_(s): s.nf[s.a(0)]=i32(s.a(1)); s.ret(0)   # 932180(node, force): the four corners take the colour of that force (2AF340)
    def nrgba_(s): s.nf[s.a(0)]=abgr(s.a(1)); s.ret(0)   # 932090(node, colour): the four corners
    def w_rgba(s):   # 931FF0(window+0x130, node, colour): the same for a node by its number
        if 0<=(i:=i32(s.a(1)))<400 and (n:=s.q(s.q(s.a(0)+8)+8*i)): s.nf[n]=abgr(s.a(2))
    def ninkrgba_(s): s.ni[s.a(0)]=abgr(s.q(s.a(1))); s.ret(0)   # 931530(node, {four corners, rim, shadow}): the ink of a word given as a colour (9313D0), not as a number
    def moved(s,w):
        """the nodes that the original's code resized or shifted (932940, 933920, 932A20, 932590 write to the node): number -> x, y, w, h from the Root's corner. Everything under a shifted node goes with it"""
        nd=res.layout(w['layout'])['nodes'] if w['ids'] else []; F=res.frames(w['layout']); P=[]; Z=[]; out={}; O=None
        for i,n in enumerate(w['ids']):
            b=bytes(s.u.mem_read(n+0xF0,12)); wd,h,sx,sy=struct.unpack('<hhff',b); v=nd[i]['rec'][0x30]; p=nd[i]['parent_raw']; x,y=struct.unpack('<ff',s.u.mem_read(n+0x160,8))
            a=nd[i]['rec'][0x31]; Z.append((wd,h))
            if p!=0xffff: x+=((a>>4)-1)*.5*Z[p][0]; y-=((a&15)-1)*.5*Z[p][1]   # the point of its parent it counts from, as in res.frames
            q=(0.,0.,sx,sy) if p==0xffff else (P[p][0]+x*P[p][2],P[p][1]-y*P[p][3],sx,sy); P.append(q)   # the scale kept in the node is ours: those above it are already in
            if not all(abs(z)<1e5 for z in q): return {}
            r=(q[0]-(v>>4)*.5*wd*q[2],q[1]-(v&15)*.5*h*q[3],wd*q[2],h*q[3]); O=O or r; r=(r[0]-O[0],r[1]-O[1],r[2],r[3])
            if max(abs(a-c) for a,c in zip(r,res.rect(w['layout'],i)))>1.01: out[i]=[round(z,1) for z in r]
        return out
    def vcall(s,u,addr,size,_):
        k=(addr-TRAP-0x10000)//16*8; o=s.a(0)
        if o in getattr(s,'lists',()) and k in(0x10,0x18): n,A=s.lists[o]; return s.ret(n if k==0x18 else A+8*i32(s.a(1)))
        if k==0xD0 and o in getattr(s,'poly',()): return s.ret(s.poly[o])
        if o in getattr(s,'nodes',()): s.anim['%X from %X'%(k,s.caller())]+=1
        s.ret(0)
    def scene(s):
        name=lambda i:(lambda p:ci.read(p-B,96).split(b'\0')[0].decode('latin1') if B<p<B+0x2000000 else None)(struct.unpack('<Q',ci.read(0x1A8AC20+8*i,8))[0]) if 0<i<0x1000 else None
        O=[]; ids={}; T=collections.defaultdict(lambda:[{},{},{},[],{}])
        for n,(o,i,L) in s.nodes.items():
            if s.wins.get(o,{}).get('L')!=L: continue
            if n in s.nt: T[o][0][i]=s.nt[n]
            if name(s.np.get(n,0)): T[o][1][i]=name(s.np[n])
            if n in s.nc: T[o][2][i]=s.nc[n]
            if n in s.ni: T[o][4][i]=s.ni[n]
            if s.ns.get(n)==0: T[o][3].append(i)
        import faces
        for n,k in list(s.nf.items()):
            if n in s.nodes: w=s.q(B+0x2780F60); isinstance(k,str) or s.run(0x2AF340,s.q(w+0xDF30+8*(k if 0<=k<0x34 else 0)),0,time=200_000); T[s.nodes[n][0]][2][s.nodes[n][1]]=k if isinstance(k,str) else abgr(s.r(UC_X86_REG_RAX))
        for n,(kind,num) in list(s.who.items()):   # portraits: 2AB9F0 gives the person's own number when this one is a picture of another age
            v=s.nodes.get(n)
            if not v or num<=0: continue
            if kind==0x14: T[v[0]][1][v[1]]='texture_chara_unique_%03d'%num; continue   # not a face: the picture of this tactic (42C0 names the kinds)
            if kind==0x1D: continue   # the writing of a poem, numbered through all of them: each window of a poem has its own in the file
            if kind==0x1C: T[v[0]][1][v[1]]='stl_event_p_%03d_trim'%num; continue
            s.run(0x2AB9F0,num,0,time=200_000); own=s.r(UC_X86_REG_RAX)&0xffffffff; stem='face_%04d%s_'%((num,'') if own==num else (own,'b')); one='unique' if kind==11 else 'ctr'; body=[(i,k) for i,k in faces.spots(s.wins[v[0]]['layout']) if k!='ctr'] if v[0] in s.wins and kind!=10 else []
            for i,k in body or [(v[1],one)]:
                if stem+k in res.IDX: T[v[0]][1][i]=stem+k
                L=res.layout(s.wins[v[0]]['layout']) if v[0] in s.wins else None
                if L and i and '_unique_0' in s.wins[v[0]]['layout'] and L['nodes'][i-1]['name'].startswith('dummy_face_unique'): T[v[0]][1][i-1]=T[v[0]][1].get(i)   # a clipped picture is two nodes, its shape and itself
        for p,w in s.wins.items():
            if 'unique_offset_txt_' in w['layout'] and getattr(s,'tactic',0):   # 36C670: the letters of its name, picture kind 0x15
                for x in res.layout(w['layout'])['nodes']:
                    if x['name'].startswith('texture_senpo_xxx_'): T[p][1][x['id']]='texture_senpo_%03d@%s'%(s.tactic,x['name'].split('_')[3])
                T[p][3][:]=[i for i in T[p][3] if i!=2]   # 36C7C3 hides the first letter when the picture is not at hand: the engine has none
        say={}
        for p,w in s.wins.items():
            if w['layout']=='06_09_06_shugi_skill_btn_offset_cn' and (k:=s.icon.get(s.q(p+0x90))):   # 861DD0: the state at +1A0 is the motion btn_0, btn_3, btn_get or btn_pending_activation, each one picture of the nine
                n,z=struct.unpack('<I',s.u.mem_read(p+0x1A8,4))[0],struct.unpack('<I',s.u.mem_read(p+0x1A0,4))[0]; T[p][1][1]=name(k[{0:0,1:3,2:5,3:7}.get(z,0)]); say[p]=s.wstr(s.q(s.q(B+0x2780F60)+0x85F20+8*n)+0x10)
        for p,w in s.wins.items(): ids[p]=len(ids)
        for p,w in s.wins.items():
            x,y,wd,h=struct.unpack('<4i',s.u.mem_read(p+0x20,16)); par,dx,dy,vis=s.up(p); x+=dx; y+=dy; fl=struct.unpack('<I',s.u.mem_read(p+0x40,4))[0]; nid,on=struct.unpack('<iI',s.u.mem_read(p+0x80,8)); t=T[p]; c=s.ev.get(p,{}).get(0x7ffffffe); a=w['ask']
            O.append(dict(layout=w['layout']+'~0'*(w['layout']=='06_09_06_shugi_skill_btn_eff_offset_cn'),parent=ids.get(par),node=s.put[p] if w['layout']=='cmn_mrker' and p in s.put else nid if on else None,box=[x,y,wd,h],at=w['at'],show=fl&vis&1,gone=1-(vis&1),text=say.get(p),texts=t[0],pics=t[1],pcolors=t[2],colors=t[4],hidden=t[3],buttons=[],click=['%X'%v for v in c] if c else None,id=nid,flags=fl,ctl=[a[2],a[3],a[4]] if a else None,tip=s.tips.get(p),cls='%X'%((s.q(p)-B)&0xffffffff)))
            if z:=s.moved(w): O[-1]['sizes']=z
            if p in s.fill: O[-1]['fill']=s.fill[p]
            for i,n in enumerate(w['ids']):
                if n in s.poly: k=len(res.shape(w['layout'],i))//40; v=[struct.unpack('<2f28x4s',s.u.mem_read(s.poly[n]+16+40*j,40)) for j in range(k)]; O[-1].setdefault('poly',{})[i]=[[[round(x,2),round(y,2)] for x,y,_ in v],[c.hex() for *_,c in v]]   # colours R G B A
            if w['layout']=='05_00_01_shushi_offset_01_bar':   # 678DE0: a piece of a line of the chart of income. It hangs on a part with no layout (67BA70: 954,692 on the screen, one for each of the four lines at +180 of the chart) that is shown with the chart
                g=next((g for g,v in s.wins.items() if v['layout'].endswith('_offset_01_graph') and any(s.q(s.q(g+0x180+8*i)+0x168) and p in listing(s,s.q(g+0x180+8*i)+0x160) for i in range(4))),None)
                if g: gx,gy,*_=struct.unpack('<4i',s.u.mem_read(g+0x20,16)); O[-1].update(parent=ids[g],box=[954-gx,692-gy,0,0],show=1,gone=0)
            if w['ids'] and (z:=struct.unpack('<3f',s.u.mem_read(w['ids'][0]+0x90,12))[2]) and .01<abs(z)%360<359.99: O[-1]['turn']=round(z,2)   # 877370: turned as a whole
        return O
def fold(O):
    """the page's form: a control made on a node (9309C0) is a button of the window that holds it, not a window of its own"""
    import draw
    but={i for i,o in enumerate(O) if o['ctl'] and o['layout'] in draw.SKINS and o['parent'] is not None}; keep=[i for i,o in enumerate(O) if i not in but and not(o['parent'] in but and (o['layout'] or '').startswith('cmn_pad'))]; at={i:n for n,i in enumerate(keep)}; out=[]
    def home(i,x=0,y=0):   # the window under a button, and how far the button stands from it
        while i in but: x+=O[i]['box'][0]; y+=O[i]['box'][1]; i=O[i]['parent']
        return i,x,y
    for i in keep:
        o=dict(O[i]); p,x,y=home(o['parent']) if o['parent'] is not None else (None,0,0)
        if p!=o['parent']: o['box']=[o['box'][0]+x,o['box'][1]+y]+o['box'][2:]; o['node']=None
        o['parent']=at.get(p); out.append(o)
    for i in sorted(but):
        o=O[i]; p,x,y=home(o['parent'])
        if p not in at: continue
        out[at[p]]['buttons'].append(dict(node=o['node'] if o['node'] is not None else o['id'],id=o['id'],style=draw.SKINS.index(o['layout']),kind=o['ctl'][1],box=[o['box'][0]+x,o['box'][1]+y]+o['box'][2:],text=None,show=o['show'],pics=o['pics'],pcolors=o['pcolors'],colors=o['colors'],hidden=o['hidden'],texts=o['texts'],click=o['click'],tip=o['tip'],**({'state':2} if o['flags']&0x80 and o['layout'].startswith(('cmn_btn_radio','cmn_btn_tab')) or o['flags']&0x100 and o['layout'].startswith('cmn_btn_radio') else {})))   # +0x40 & 0x80: 523920 marks the chosen one of a group; & 0x100: vt+0x210, by which 58BFD0 shows a choice of the settings and reads it back
    return out
@functools.lru_cache(None)
def ctor(vt):
    """of the functions that load the table, the one that gives the object back with it (the fullest one). Tried on a world of their own: a wrong one breaks things"""
    best=0; n0=0; e=None
    for f in sorted(_code()[1].get(vt,()))[:6]:
        e=e or WorldEmu(); p=e.new(0x80000); r=e.run(f,p,0,0,0,time=1_000_000)
        ok=r[1]=='done' and e.r(UC_X86_REG_RAX)==p and e.q(p)==B+vt
        if ok:
            n=sum(1 for v in struct.unpack('<%dQ'%0x600,e.u.mem_read(p,0x3000)) if v)
            if n>n0: best,n0=f,n
        else: e=None
    return best
def chosen_force(e,this,force=2):   # 5D3BD0(window, {scenario, faction, its ruler}): what the faction screen before it hands over
    w=e.q(B+0x2780F60); F=e.q(w+0xDF30+8*force); n=struct.unpack('<H',e.u.mem_read(F+0x10,2))[0]; e.u.mem_write(this+0xB80,struct.pack('<QQ',F,e.q(w+0x158+8*n)))
def chosen_scenario(n):   # +0x470 of the state: the scenario number the page before it hands over
    return lambda e,this:e.u.mem_write(this+0x470,struct.pack('<I',n))
def owner(e,city):   # the number of the force that has this city: the city keeps its corps (+0x30), the corps its force (+0x10). The two numbers are the same only in some new games
    w=e.q(B+0x2780F60); return e.u.mem_read(e.q(w+0xE0D0+8*e.u.mem_read(city+0x30,1)[0])+0x10,1)[0]
def mine(e):
    """what a player would have picked on the map: the first city of the player's own corps (it has the number of the force; else any city of the force), that corps, an area of it, its governor, the faction"""
    w=e.q(B+0x2780F60); rd=lambda a,f:struct.unpack('<'+f,e.u.mem_read(a,struct.calcsize(f)))[0]; me=rd(e.q(w+0x871E8)+0x3A,'H') or 1; at=lambda t,i:e.q(w+t+8*i)
    c=min((i for i in range(1,47) if owner(e,at(0xDD38,i))==me),key=lambda i:(rd(at(0xDD38,i)+0x30,'B')!=me,i),default=0) or next(i for i in range(1,47) if owner(e,at(0xDD38,i))); C=at(0xDD38,c); me=owner(e,C); a=next((i for i in range(1,344) if rd(at(0x6CAF0,i)+0x35,'B')==c),1)
    foe=next(i for i in range(1,47) if owner(e,at(0xDD38,i)) not in(0,me)); him=at(0xDF30,owner(e,at(0xDD38,foe))); return dict(foe=him,ruler=at(0x158,rd(him+0x10,'H')),enemy=at(0xDD38,foe),gate=at(0xDED8,1),item=at(0x77B18,1),sight=at(0x85A90,next((i for i in range(1,101) if rd(at(0xE270,rd(at(0x85A90,i)+0x5C,'H')%0xBD10)+0x14,'B')==c),1)),city=C,area=at(0x6CAF0,a),officer=at(0x158,rd(C+0x2E,'H')),force=at(0xDF30,me),corps=at(0xE0D0,rd(C+0x30,'B')))
def held(**at):   # the state keeps what was picked at these places (x470='city')
    def f(e,this):
        M=mine(e)
        for k,v in at.items(): e.u.mem_write(this+int(k[1:],16),struct.pack('<Q',M[v]))
    return f
def point(x,y,at=0x478,**k):   # a map menu opens beside the place that was pressed: +10, -50 of it (72CB30 ..). The numbers are this tool's example
    def f(e,this): held(**k)(e,this); e.u.mem_write(this+at,struct.pack('<ii',x,y)); e.u.mem_write(this+at+8,struct.pack('<I',1)) if k else None
    return f
def passed(what): return lambda e,this:mine(e)[what]   # the caller hands it over
def words(lead):   # 864790 ..: a queue of messages {first, count, who speaks}; lead = bytes before it. What a box says depends on its caller: it stays empty here
    def f(e,this):
        p=e.new(0x60); n=e.new(0x40); h=e.new(0x40); t=e.new(0x40); e.u.mem_write(h,struct.pack('<QQ',n,n)); e.u.mem_write(n,struct.pack('<QQQ',h,h,t)); e.u.mem_write(p+lead,struct.pack('<QQI',h,1,0)); return p
    return f
def called(rva,ans=1):   # an answer the state machine gives in the game: the state under this one is there
    def f(e,this):
        v=e.obj('answer %X'%rva,0x1000) if ans==1 else ans; e.st[rva]=lambda:e.ret(v)
        if rva not in e.hooks: e.u.hook_add(UC_HOOK_CODE,e.stub,begin=B+rva,end=B+rva)
    return f
def both(*F):
    def f(e,this):
        r=None
        for g in F: r=g(e,this) or r
        return r
    return f
def few(e,*who):   # the game's own list of officers {table, handle}: 18AC0 makes it, 18D50 adds one (72D6F0, 7DCFB0 do the same)
    e.run(0x18AC0,B+0x27D4178,0,0,0,time=200_000); h=e.r(UC_X86_REG_RAX); p=e.new(0x20); e.u.mem_write(p,struct.pack('<QQ',B+0x1346690,h))
    for o in who: e.run(0x18D50,B+0x27D4130,struct.unpack('<I',e.u.mem_read(h,4))[0],1,0,time=200_000); e.u.mem_write(e.r(UC_X86_REG_RAX),struct.pack('<Q',o))
    return p
def corps(e,this):   # a new corps: the page reads a draft (7B4180) that 72F0A0 starts, 76C0A0 fills with the cities picked and 740A80 hands over as {draft, 0, 0}. The cities are this tool's example: up to three of the faction, its ruler's own last
    M=mine(e); w=e.q(B+0x2780F60); me=force_number(e,M['force']); C=[e.q(w+0xDD38+8*i) for i in range(1,47)]; C=[c for c in C if owner(e,c)==me]; C=sorted(C,key=lambda c:c==M['city'])[:3]
    e.run(0x7B4180,0,0,0,0); d=e.r(UC_X86_REG_RAX); e.u.mem_write(d,struct.pack('<Q',M['force'])); e.run(0x761F80,d,0,0,0); L=few(e,*C); e.u.mem_write(L,struct.pack('<Q',B+0x1346630)); e.run(0x1690C0,d+0x10,L,0,0); e.run(0x7624E0,d,0,0,0); e.run(0x741630,d,L,0,0)
    e.u.mem_write(this+0x470,struct.pack('<QQQ',d,0,0))
def recorps(e,this):   # a corps that is there already: 76C170 fills the other draft (7B40A0) from it by 7621A0 and keeps a copy at +0x110 (6AF500), 7409F0 hands over {draft, copy, 1}. The corps is this tool's example: the first of the faction after the ruler's own
    M=mine(e); w=e.q(B+0x2780F60); me=force_number(e,M['force']); K={}
    for i in range(1,47):
        c=e.q(w+0xDD38+8*i)
        if owner(e,c)==me: e.run(e.q(e.q(c)+0x80)-B,c,0,0,0,time=200_000); g=e.r(UC_X86_REG_RAX); K[e.u.mem_read(g+0x11,1)[0]]=g
    g=K[min([n for n in K if n>1] or K)]
    e.run(0x7B40A0,0,0,0,0); d=e.r(UC_X86_REG_RAX); e.u.mem_write(d,struct.pack('<Q',M['force'])); e.u.mem_write(d+0x220,struct.pack('<Q',g)); e.run(0x7621A0,d,g,0,0); e.run(0x6AF500,d+0x110,d,0,0)
    e.u.mem_write(this+0x470,struct.pack('<QQQ',d,d+0x110,1))
def keep(off,rva):   # the page keeps the officer at this place, and the function fills the page again
    def f(e,w,M): e.u.mem_write(w+off,struct.pack('<Q',M['officer'])); return e.run(rva,w,0,0,0)
    return f
def trade(e,w,M): e.u.mem_write(w+0x198,struct.pack('<I',1)); e.u.mem_write(w+0x190,bytes(e.u.mem_read(few(e,M['officer'])+8,8))); e.run(0x79F400,w,0,0,0); return e.run(0x794140,w,0,0,0)   # the page keeps the handle
def search(e,w,M):   # a ring {next, before, area, officer}, its length after it
    r=e.q(w+0x188); n=e.new(0x40); e.u.mem_write(n,struct.pack('<4Q',r,r,M['area'],M['officer'])); e.u.mem_write(r,struct.pack('<QQ',n,n)); e.u.mem_write(w+0x190,struct.pack('<Q',1)); return e.run(0x799370,w,0,0,0)
def envoy(rva):   # a page of diplomacy: +0x190 the faction it goes to, +0x198 who goes
    def f(e,w,M): e.u.mem_write(w+0x190,struct.pack('<Q',M['foe'])); e.run(e.q(e.q(w)+0x1C0)-B,w,0,0,0); e.u.mem_write(w+0x198,struct.pack('<Q',M['officer'])); return e.run(rva,w,0,0,0)
    return f
def placed(e,force): e.run(0x230350,force); return e.r(UC_X86_REG_RAX)
def treaty(shown=0x180,who=False,gold=1000):   # 827560(window, +180 one faction, +188 the place its ruler is at (230350), +190 the other faction, +198 months ..): the letter an envoy brings, written into the window before it is made. Its words are about the one at `shown`
    def f(e,w,at=None):
        M=mine(e); a,b=(M['foe'],M['force']) if shown==0x180 else (M['force'],M['foe']); at=at or placed(e,a); e.u.mem_write(w+0x180,struct.pack('<QQQII',a,at,b,12,gold))   # +19C the gold offered (+1A0 food, +1A8 an item, +1B0 an area)
        if who: t=e.q(B+0x27D4140); n=struct.unpack('<I',e.u.mem_read(B+0x27D4170,4))[0]; i=next(i for i in range(n-1,0,-1) if not e.q(t+8*i)); h=e.new(0x20); k=e.new(0x20); e.u.mem_write(k,struct.pack('<QQ',M['officer'],0)); e.u.mem_write(h,struct.pack('<I',i)); e.u.mem_write(t+8*i,struct.pack('<Q',k)); e.u.mem_write(w+0x1C0,struct.pack('<Q',h))   # 829510: the prisoners asked for, a list of the pool 27D4140 (+1C0 = its number). One, this tool's example
    return f
def barter(e,w):   # 80E980: an exchange. What the envoy wants is in the message at +1D8 (+84 the kind {1 gold, 2 food, 3 an item, 4 an area}, +88 how much, 1EF980 ..); what is given for it is empty until the player picks it
    treaty(gold=0)(e,w); r=e.new(0x100); e.u.mem_write(r+0x84,struct.pack('<II',1,1000)); e.u.mem_write(w+0x1D8,struct.pack('<Q',r))
def duel(e,w):   # 8099F0, 80B220, 80A8A0(window, the two who fight, how it ended {0 = the first won, ..}). The two are this tool's example
    M=mine(e); p=e.new(0x40); one=[]
    for o in(M['officer'],M['ruler']): q=e.new(0x200); e.u.mem_write(q+0xB0,struct.pack('<Q',o)); one.append(q)   # 22B770: a fighter keeps its officer at +B0
    return (*one,p)
def headed(e):
    """the words in the bar at the top: 856660 while the page is made, or what a list keeps for when it opens (492DC0 ..: [[list+0x1A8]+0x28])"""
    t=next((t for t in e.title[::-1] if t),'')
    for w,v in e.wins.items():
        if t or v['layout']!='00_03_00_list_re': continue
        try: p=e.q(e.q(w+0x1A8)+0x28); t=e.wstr(p,60) if p else ''
        except (UcError,UnicodeError): pass
    return t if all(c.isprintable() for c in t) else ''
def war(n):
    """a scenario of the biography mode: the day it ends stands in its file only (u16 year, u8 month, u8 day, 0; then FF and 68 zeros, library data_loaders.md 5.1) -> [world+0x871E8]+0xD0"""
    def f(e,this):
        chosen_scenario(n)(e,this); from origlib.scenario import Scenario; b=Scenario(n).body; at=[o for o in range(len(b)-2000,len(b)-80) if b[o+4]==0 and b[o+5]==255 and not any(b[o+6:o+74]) and 1<=b[o+2]<=12 and 1<=b[o+3]<=31]
        if len(at)==1: e.u.mem_write(e.q(e.q(B+0x2780F60)+0x871E8)+0xD0,bytes(b[at[0]:at[0]+4]))
    return f
def about(what): return lambda e,w,M:e.run(e.q(e.q(w)+0x188)-B,w,unit(e) if what=='unit' else M[what],0,0)   # a page about one thing: its slot +188 takes the thing (639340 calls it for each page)
HIRED={**dict.fromkeys((0x14AE778,0x1416340,0x1416508),about('officer')),0x14AD2E0:about('force'),0x14AC660:about('city'),0x14AB530:about('area'),0x141A668:about('force'),0x141AF28:about('force'),0x14ACEB0:about('corps'),0x14ABBF0:about('unit'),0x14ABD88:about('unit'),0x14ADD88:about('gate'),0x14AE1B8:about('item'),0x14AF558:about('sight'),0x14159D0:about('item'),**dict.fromkeys((0x14AEAD0,0x14AEC98,0x14AEE60),about('ruler')),
    0x1444690:keep(0x190,0x793F70),0x1444B20:keep(0x190,0x7940D0),0x1441BF0:envoy(0x793B30),0x14425D0:envoy(0x793C20),0x1441E68:envoy(0x793A80),0x14420E0:envoy(0x793980),0x1442848:envoy(0x793CA0),0x1442358:envoy(0x793D80),0x1442AC0:envoy(0x793E20),0x14472E8:keep(0x190,0x7A0100),0x1444460:lambda e,w,M:e.run(0x781340,w,M['officer'],0,0),0x144A4C8:trade,0x1449F08:search,
    0x143FB10:lambda e,w,M:e.run(0x77C3F0,w,few(e,M['officer']),0,0),0x144AFC0:lambda e,w,M:e.run(0x77C550,w,few(e,M['officer']),0,0),0x1444230:lambda e,w,M:e.run(0x77FD40,w,M['city'],0,few(e,M['officer'])),0x144BC40:lambda e,w,M:e.run(0x77F3B0,w,M['city'],0,few(e,M['officer'])),0x1447590:lambda e,w,M:e.run(0x75D620,w,M['officer'],0,0),0x1443ED0:keep(0x188,0x79E490),0x14477D8:keep(0x188,0x7A0670)}   # a page of orders by its table: the function the game calls when the player has chosen who does it
def hire(e):
    """the officer the player would choose (the governor), handed to the page the way the game does. Returns what could not be filled"""
    bad=[]
    for w in list(e.wins):
        v=e.q(w)-B
        if v in HIRED:
            err,end=HIRED[v](e,w,mine(e))
            if end!='done': bad.append('%X %s'%(v,end))
    return bad
def sortie(e,this): held(x4B8='city')(e,this); e.u.mem_write(this+0x500,bytes(8))   # 7D6D1F: how many places are filled already: none
def still(e,this):   # 640B40 opens it: {the picture now, the picture kept, a list of tabs}, and 5FD640 makes the list
    n=e.new(0x20); p=e.new(0x40); e.u.mem_write(p,struct.pack('<QQ',n,n+4)); e.run(0x5FD640,p,0,0,0); e.u.mem_write(this+0x488,bytes(e.u.mem_read(p,16))); e.u.mem_write(this+0x498,bytes(e.u.mem_read(p+16,24)))
def plot(e,this,vt):   # which plot (+0x188, +0x1C0; its name is 30D9D0's): 7322E0 makes one page class for each, and the plain class is also 13. The state itself keeps it at +0x470
    if vt in PLOT: e.u.mem_write(this+0x188,struct.pack('<I',PLOT[vt])); e.u.mem_write(this+0x1C0,struct.pack('<I',PLOT[vt]))
    if vt==0x1444610: e.u.mem_write(this+0x470,struct.pack('<I',14))
PLOT={0x1444690:14,0x14448D8:10,0x1444B20:11,0x1444D68:12,0x1444FB0:20,0x14451F8:24}
def letter(e,this):   # the state that opens the window of a letter: the letter itself is this tool's
    at=placed(e,mine(e)['foe']); called(0x827560,0)(e,this); e.st[0x827560]=lambda:(treaty()(e,e.a(0),at),e.ret(0))   # looked up before: nothing may be run while the original is running (unicorn falls over)
def number(e,p,a=0x158,b=0xDD38): w=e.q(B+0x2780F60); return next(i for i in range(1,(b-a)//8) if e.q(w+a+8*i)==p)   # its place in a table of the world
def staff(e,**at):   # somebody is in charge already, as in a game that has gone on for a while: the governor, an example
    M=mine(e); n=number(e,M['officer'])
    for k,o in at.items(): e.u.mem_write(M[k]+o,struct.pack('<H',n))
def county(e,this): called(0x572490)(e,this); held(x470='area')(e,this); staff(e,area=0x36)   # an area: +0x36 who runs it, +0x72 for what
def town(e,this): held(x470='city')(e,this); staff(e,city=0xCA); staff(e,city=0xCC)   # a city: +0xCA who drafts, +0xCC who drills
def spy(e,this):   # a faction: +0x196 three officers who watch, +0x19C the three factions they watch
    M=mine(e); foe=owner(e,M['enemy']); held(x480='force',x488='force')(e,this); staff(e,force=0x196); e.u.mem_write(M['force']+0x19C,bytes([foe])); e.u.mem_write(this+0x490,struct.pack('<I',foe))
def abroad(city):   # work in another land: +0x474 what (5, 10, 15 ..), +0x480 the number of the faction or the city, +0x484 the officer's
    def f(e,this):
        M=mine(e); held(x478='force')(e,this); e.u.mem_write(this+0x480,struct.pack('<II',number(e,M['enemy'],0xDD38,0xDED8) if city else owner(e,M['enemy']),number(e,M['officer'])))
        if not struct.unpack('<I',e.u.mem_read(this+0x474,4))[0]: e.u.mem_write(this+0x474,struct.pack('<I',10))
    return f
def writer():   # 5DF050 ..: the windows of the officer editor are handed {the officer being made, the one it is made from}. The example is a copy of an officer of the world with the number of a made one (+8 = 3001 .. 3150)
    def f(e,this):
        m=mine(e)['officer']; o=e.new(0x400); e.u.mem_write(o,bytes(e.u.mem_read(m,0x400))); e.u.mem_write(o+8,struct.pack('<H',3001)); p=e.new(0x40)
        for a,n in((0xA6,6),(0xA7,120)): 0<e.u.mem_read(o+a,1)[0]<=n or e.u.mem_write(o+a,b'\1')   # 5D93D0 takes a principle of 1 to 6 and a policy of 1 to 120
        e.u.mem_write(p,struct.pack('<QQ',o,m)); return p
    return f
def born(ct,what,more=None):   # the editors in the game keep the thing they change and a copy of it: their own constructor makes the copy from {the thing, one more value}
    def f(e,this): p=e.new(0x40); e.u.mem_write(p,struct.pack('<QQ',mine(e)[what],more(e) if more else 0)); e.run(ct,this,p,0,0)
    return f
CHOSEN={0x603800:born(0x599550,'area'),0x603F40:born(0x5997B0,'city',lambda e:e.new(0x100)),0x6040B0:born(0x599860,'force',lambda e:owner(e,mine(e)['enemy'])),**dict.fromkeys((0x5DF050,0x5D93D0,0x5E0190,0x5D99F0),writer()),0x80C0D0:treaty(),0x80E980:barter,0x80E3C0:treaty(),0x80E450:treaty(),0x80E4E0:treaty(who=True),0x80E560:treaty(),0x80C950:treaty(),0x80D440:treaty(who=True),0x80C500:treaty(0x190),0x80CD40:treaty(0x190,True),**dict.fromkeys((0x8099F0,0x80B220,0x80A8A0),duel),    0x8090C0:lambda e,this:(0,0),   # 0 a treasure, else one of the eight foreign skills (_pk): 8131A0 looks at +4DC
    0x80F120:lambda e,this:(0,mine(e)['ruler']),0x81D620:lambda e,this:letter(e,this),0x725350:county,0x729880:town,0x731240:spy,0x730D30:abroad(0),0x731EA0:abroad(1),0x6FFE90:lambda e,this:(mine(e)['corps'],1),0x7327E0:both(held(x478='corps'),lambda e,this:e.u.mem_write(this+0x470,struct.pack('<I',1))),0x72D620:held(x470='city'),0x7309E0:held(x470='corps',x478='city'),0x730AD0:held(x470='corps',x478='city',x480='sight'),0x7DEC20:lambda e,this:march(e,this),0x7DEC21:lambda e,this:recalled(e,this),0x7DCFB0:lambda e,this:building(e,this),0x7DD7C0:lambda e,this:ruse(e,this),0x605B10:lambda e,this:events(e,this),0x83C680:lambda e,this:ending(e,this),0x423D60:lambda e,this:told(e,this),0x602580:chosen_force,0x605C60:still,0x7DDD00:sortie,0x4FFDF0:called(0x89DAA0,0),0x505E20:chosen_scenario((int(WORLD) if WORLD.isdigit() else 57)),0x4FD690:war(100),0x700110:passed('city'),0x6EE150:passed('area'),0x5DB4A0:held(x1C8='city'),0x5DC090:held(x1C0='force'),0x5DB910:held(x1B0='force'),0x604260:held(x478='force'),
    0x7316B0:held(x4A8='force'),0x6F0AC0:passed('city'),0x6F8870:passed('city'),0x6F1380:passed('corps'),0x6F2E60:passed('corps'),0x6F3FF0:passed('corps'),0x6F6790:passed('corps'),0x6FD990:passed('corps'),0x6FF3C0:passed('corps'),
    0x72D0E0:held(x470='force'),0x728F50:held(x470='force'),0x72F0A0:held(x478='force'),0x72EF90:corps,0x72EF91:recorps,0x72C2C0:held(x478='force'),0x72D4D0:held(x478='force'),   # 451550 hands the player's faction or its first corps (230270) to the page of each command
    **dict.fromkeys((0x730C50,0x72C370,0x72D430,0x730530,0x7279D0,0x72B160),held(x470='corps')),**dict.fromkeys((0x72D520,0x72B270),held(x4B0='corps')),0x7322E0:held(x478='corps'),0x72B6E0:both(held(x470='corps'),lambda e,this:e.u.mem_write(this+0x478,struct.pack('<I',1))),
    **dict.fromkeys((0x727D50,0x72D6F0,0x7328F0),held(x470='city')),0x732C60:point(730,399,x470='city'),   # 771750, 459D30: the city on the map
    0x72F6C0:held(x470='force'),0x502D50:held(x470='item'),0x72CB30:point(730,399,x470='enemy'),0x72CE30:point(730,399,x470='gate'),0x72C500:lambda e,this:foreign(e,this),0x7305D0:point(730,399,x470='sight'),0x4FCB60:point(0x35C,0x160),0x8644B0:words(0),0x864790:words(0),0x864A30:words(0),0x864040:words(0),0x864260:words(0),0x864CC0:words(8)}
FAR={0x7021D0,0x7017D0,0x702AA0,0x7038A0,0x7041F0,0x7046F0,0x730D30,0x731EA0,0x702FE0,0x72B420,0x6F2BF0,0x6FFE90,0x7327E0,0x7DEC20,0x724700}   # how many days it takes to get there: the way over the map is looked for (184D60), and that is long work here
HIRE=True
def rows(e,vt,who):
    """the game's own list {table, handle} with these in it"""
    p=few(e,*who); e.u.mem_write(p,struct.pack('<Q',B+vt)); return p
def table(e,a,b,ok=lambda p:True):   # what a table of the world holds, without its place 0 (nobody)
    w=e.q(B+0x2780F60); return [p for p in(e.q(w+o) for o in range(a+8,b,8)) if ok(p)]
def screens(e,this):   # the sizes a monitor would offer (+0x330 their numbers, +0x348 width and height): this tool's example
    S=((1280,720),(1600,900),(1920,1080),(2560,1440)); a=e.new(64); b=e.new(64); e.u.mem_write(a,struct.pack('<4I',*range(4))); e.u.mem_write(b,struct.pack('<8I',*(x for s in S for x in s)))
    e.u.mem_write(this+0x330,struct.pack('<QQQQQQ',a,a+16,a+16,b,b+32,b+32))
def made(count,fill):   # things a player has made (items, traits): none here, so two blank ones as their own constructor leaves them
    return both(called(count,2),called(fill,2))
def away(e,this):   # the first campaigns are under way (+0x15): their list is empty in a new game
    for p in table(e,0x84BC8,0x84D60)[:4]: e.u.mem_write(p+0x15,b'\1')
def gems(e,this): held(x488='officer')(e,this); e.u.mem_write(this+0x4A8,bytes(e.u.mem_read(rows(e,0x13466E0,table(e,0x79118,0x79210)),16)))
def ruling(n): return lambda e,this:(held(x478='corps')(e,this),kind(n)(e,this))   # a stratagem: +470 which (0B 구호탄랑, 0E 매복지독)
def kind(n): return lambda e,this:e.u.mem_write(this+0x470,struct.pack('<I',n))
# the windows a press opens to choose from a list. They take one block of settings (columns, sort, rows, title) that the function called by the press fills in: window -> (the function that is handed the block, the one that fills it, a function of the class that keeps it, what that object holds)
OPENS={0x2DE160:(0x244F20,0x43CD80,0x44ED30,None),0x44B190:(0x433AA0,0x751CE0,0x73A080,None),0x4FC7F0:(0x45D270,0x749950,0x7374B0,held(x470='corps')),0x4FC8A0:(0x685E30,0x745700,0x73A080,held(x478='corps')),0x601700:(0x5B6D20,0x5161B0,0x50D050,None),
    0x7239B0:(0x685D40,0x763870,0x735A80,held(x470='force')),0x723A60:(0x685F20,0x6D1DA0,0x736AF0,held(x480='force')),0x723BC0:(0x686100,0x752EE0,0x736FB0,held(x470='corps')),0x723D20:(0x6C6BB0,0x6D4AE0,0x736AF0,held(x480='force')),0x6862E0:(0x6862E0,0x750B30,0x73A1C0,held(x478='corps')),
    0x4D3330:(0x45CDC0,0x518960,0x50C600,made(0x210200,0x212710)),0x4D4480:(0x45CEB0,0x517E30,0x508760,None),0x4D5410:(0x45CFA0,0x518080,0x509180,kind(1)),0x4D6370:(0x45D090,0x51AEC0,0x5089B0,made(0x210490,0x212CC0)),0x4D7300:(0x45D180,0x518080,0x509180,None),
    0x5C5C70:(0x583870,0x6194A0,0x60CE40,screens),0x5C7BF0:(0x583960,0x617950,0x60C340,held(x478='force')),0x6E7440:(0x685C50,0x734CE0,0x734CE0,away),0x6EB250:(0x686010,0x74A1E0,0x737050,gems),0x4FFB50:(0x463820,0x4A8E30,0x4A8E30,None),
    0x4FCAB0:(0x45D540,0x4A9EF0,0x5056E0,None),0x4FC950:(0x45D360,0x4A7FD0,0x5056E0,None),0x4A8940:(0x244F20,0x4A8940,0x5056E0,None),0x4A7660:(0x244F20,0x4A7660,0x5056E0,None),
    # who is chosen on the page of a command: 7372D0, 736FB0 and their like call these by the number the page keeps at +180 (the button less one). 45D850 is handed the same block as 244F20: it shows the window once before 45E090 opens it
    0x513C30:(0x244F20,0x513C30,0x50D050,None),0x50E9E0:(0x244F20,0x50E9E0,0x5097E0,None),0x74E310:(0x244F20,0x74E310,0x73A340,None),0x74B1E0:(0x244F20,0x74B1E0,0x734C00,both(held(x470='city'),called(0x3308F0,0))),0x74C4F0:(0x244F20,0x74C4F0,0x737050,held(x478='corps')),0x753370:(0x244F20,0x753370,0x736FB0,held(x470='corps')),
    0x7537F0:(0x244F20,0x7537F0,0x7372D0,held(x4b0='corps')),0x753D80:(0x244F20,0x753D80,0x739070,held(x470='corps')),0x746F10:(0x244F20,0x746F10,0x735F60,held(x470='corps')),0x748210:(0x45D850,0x748210,0x73A080,ruling(0xB)),0x748211:(0x45D850,0x748210,0x73A080,ruling(0xE)),
    0x74FDD0:(0x45D850,0x74FDD0,0x735F60,held(x470='corps')),0x6D51D0:(0x6C6BB0,0x6D51D0,0x736AF0,held(x480='force')),0x6C4960:(0x2C2BA0,0x6C4960,0x729880,held(x470='city')),0x6C64C0:(0x2C2BA0,0x6C64C0,0x729880,held(x470='city')),   # 2C2BA0 is the slot +1F8 of the list itself: the page of a city keeps that window (+490) and opens it by hand
    **{f:(0x244F20,f,0x5056E0,held(x478='officer')) for f in(0x65A310,0x65AFC0,0x65B540,0x65AA40)}}   # the editor of an officer (13EC628): its slots +B8 the tactics, +C0 the formations, +C8 whom he likes, +D0 whom he hates
SAME={0x6D51D0:0x723D20,**dict.fromkeys((0x74FDD0,0x6C4960,0x6C64C0,0x4A8940,0x4A7660,0x513C30,0x50E9E0,0x74E310,0x74B1E0,0x74C4F0,0x753370,0x7537F0,0x753D80,0x746F10,0x748210,0x748211,0x65A310,0x65AFC0,0x65B540,0x65AA40),0x2DE160)}   # a window that several presses fill: the press stands for it, this is the window
# the same windows on the pages of the collection: (the list, its table in the world). The 20 poems are the treasures 132 to 151 (6DE530)
BOOKS={0x5C9B10:(0x588850,0x1414F10,(0x77F30,0x77FD8)),0x5CCB90:(0x8B6320,0x1346710,(0x85A90,0x85DB8)),0x5D29E0:(0x8B61A0,0x13466B0,(0x158,0x158+8*1000)),0x5D1C70:(0x8B6030,0x134F6C8,(0x77B18,0x78168))}
def opened(e,f):
    """runs the function a press calls up to where it hands its block of settings over; gives the block. Its lists stay on that function's stack: what runs next runs below it"""
    at,op,cls,pre=OPENS[f]; vt=table_of(cls); st=e.make(vt,ctor(vt)); pre and pre(e,st); got=[]
    def hit(u,a,n,_): got or got.append((e.a({0x463820:2,0x2C2BA0:1}.get(at,0)),e.r(UC_X86_REG_RSP),e.a(1),e.a(2)&0xffffffff)); u.emu_stop()
    h=e.u.hook_add(UC_HOOK_CODE,hit,begin=B+at,end=B+at); err,end=e.run(op,st,0,0,0); e.u.hook_del(h)
    if not got: e.why['%X gave no settings: %s'%(op,end)]+=1; return 0
    e.base=got[0][1]-0x4000&~0xfff; g=got[0][0]
    if at==0x6C6BB0: p=e.new(0x410); e.u.mem_write(p,bytes(e.u.mem_read(g,0x400))+struct.pack('<QII',*got[0][2:],int(got[0][3]!=0xff))); g=p   # it puts the government and the place in it behind the block (FF: the military adviser)
    return g
PLACED={0x7D7B90:(0x5A9,0x130),0x7D4EF0:(0x552,0x3AC),0x6F5540:(0x1D8,0x10)}   # x, y in the call itself: 7DF678, 7E01E6, 6EFD3E
LATER={0x7D2990:(0x5E6,0x1FE),0x7D2810:(0x21,0x4C),0x851190:(0x35C,0x160)}   # the caller moves the window after making it (vt+0x78): 7E026D, 7DEC20
def picking(e,this,got):   # 463820: its block is {whose traits, the block of the list}
    e.run(0x4760E0,this,e.q(got+8)); e.u.mem_write(this,struct.pack('<Q',B+0x13ECA68)); e.u.mem_write(this+0x878,struct.pack('<Q',e.q(got)))
def order(e):   # the 26 numbers of a sortie order (7D9090, 1EDC30): the officer, 2 troops, 3 formation, 8.. the way, 13 what to do (1 go). 5,000 men in formation 1 are this tool's example
    w=e.q(B+0x2780F60); o=mine(e)['officer']; n=next(i for i in range(1,0x1771) if e.q(w+0x158+8*i)==o); c=[0]*26; c[0]=n; c[2]=5000; c[3]=1; c[13]=1
    for i in(8,9,10,11,12,0x15,0x16,0x18,0x19): c[i]=0xBD10   # no cell
    return struct.pack('<26I',*c)
def vector(e,*v): a=e.new(8*len(v)+16); p=e.new(0x20); e.u.mem_write(a,struct.pack('<%dQ'%len(v),*v)); e.u.mem_write(p,struct.pack('<3Q',a,a+8*len(v),a+8*len(v))); return p
def planned(e):   # a unit that has not left yet: 7C1AC0(0x88 bytes, 0, the order)
    p=e.new(0x100); c=e.new(0x80); e.u.mem_write(c,order(e)); e.run(0x7C1AC0,p,0,c); return p
def unit(e):   # a unit on the map: 2D4C80(the order), what 1EDC30 calls when an army leaves
    c=e.new(0x80); e.u.mem_write(c,order(e)); e.run(0x2D4C80,c); return e.r(UC_X86_REG_RAX)
def armies(e):   # the units on the map: the table 7E838, 500 places after its place 0. +12 its leader, +16 the troops, +2A the cell
    return [p for p in table(e,0x7E838,0x7F7E0) if (e.run(0x331780,p),e.r(UC_X86_REG_RAX)&0xffffffff)[1] and struct.unpack('<H',e.u.mem_read(p+0x2A,2))[0]<0xBD10]
def whose(e,p): e.run(0x22D3C0,p); return e.r(UC_X86_REG_RAX)
def foreign(e,this):   # a press on a unit of somebody else (4361F0): {the units there, the place, 1}. A new game has none on the map: one made from an order stands in
    A=[p for p in armies(e) if whose(e,p)!=mine(e)['corps']]; point(730,399)(e,this); e.u.mem_write(this+0x470,struct.pack('<Q',rows(e,0x13466B0,(A or [unit(e)])[:1]))); e.u.mem_write(this+0x480,struct.pack('<I',1))
def march(e,this): c=e.new(0x40); e.u.mem_write(c,struct.pack('<IIQQQ',0,0,vector(e,planned(e)),mine(e)['corps'],0)); e.run(0x7C1570,this,c)
def recalled(e,this):   # a press on an army of one's own that is on the map (4522B0): {3, the orders they have (7DB3E0), corps, 0, the units}. The window then has 1, 0x12, 0x11, 0xE at its foot (7DFE2C)
    called(0x89DAA0,0)(e,this)   # it takes a mark off a list that is not there here
    p=unit(e); e.run(0x7DB3E0,p); o=e.r(UC_X86_REG_RAX); c=e.new(0x40); e.u.mem_write(c,struct.pack('<IIQQQQ',3,0,vector(e,o),mine(e)['corps'],0,vector(e,p))); e.run(0x7C1570,this,c)
def building(e,this):   # 7C0E20(state, {units, corps, what to build, places, ..}), as 7ED3F0 hands it over
    c=e.new(0x80); z=e.new(0x40); p=planned(e); g=e.new(0x100); e.run(0x7C0BF0,g); e.run(0x7D3680,g,vector(e,p),0,0)   # its goal on the map
    read=lambda v:bytes(e.u.mem_read(v,24)); e.u.mem_write(c,read(vector(e,p))+struct.pack('<QQ',mine(e)['corps'],table(e,0x73958,0x73A50)[0])+read(vector(e,g))+struct.pack('<QQI',z,z+8,0)); e.run(0x7C0E20,this,c)
def ruse(e,this): c=e.new(0x40); e.u.mem_write(c,struct.pack('<4Q',mine(e)['corps'],unit(e),vector(e),vector(e))); e.run(0x7C0FC0,this,c)   # 7C0FC0(state, {corps, the unit that does it, two lists}), as 7EBE90 does
def events(e,this):   # the keepers of the events a player made and of the game's own
    e.run(0x1AB70); k=e.r(UC_X86_REG_RAX); c=TRAP+0x800000; e.u.mem_write(c,b'\x48\x89\xd1\x48\xb8'+struct.pack('<Q',B+0x3F90E0)+b'\xff\xe0'); t=e.new(0x200); e.u.mem_write(t,struct.pack('<Q',c)*2+struct.pack('<Q',TRAP+0x10000)*3+struct.pack('<Q',c)+struct.pack('<Q',TRAP+0x10000)*16)
    for o in(0x610,0x670):   # the givers of memory this reads the file into (slot 0x28: this, size): the engine has none behind them
        e.u.mem_write(k+o,struct.pack('<Q',t))
    low=bytes(e.u.mem_read(0,0x10000)); e.run(0x398260,0,0,0,0,time=20_000_000); e.run(0x3DFC60,0,0,0,0,time=20_000_000); e.u.mem_write(0,low)   # they write through a missing object to address 0..: a blank part of a window is read there
    for m,at in((0x2787010,0x40),(0x27872F0,0x18)):   # their list of events: made when one is there
        p=e.q(B+m)+at
        if not e.q(p): e.u.mem_write(p,struct.pack('<Q',e.new(0x40)))
def ending(e,this,nth=1):   # an event of the game's own that is over: its number counts from [[keeper]+0x14] (3DBA10)
    events(e,this); called(0x1027F30,0)(e,this)   # setlocale: the C library is not started here
    e.u.mem_write(this+0x470,struct.pack('<II',struct.unpack('<I',e.u.mem_read(e.q(e.q(B+0x27872F0))+0x14,4))[0]+nth,0))
def proposed(k):   # the proposals, by the steps of the original itself (73AA20, its step at +4B0): 0 those of any officer, 1 the list of those in charge of something (step 2, once such a card is pressed), 2 what came of them (step 6, once the player says yes)
    def f(e,this):
        at=lambda o:e.q(this+o); W=(0x6B8,0x6C0,0x6D0); n=lambda a:struct.unpack('<I',e.u.mem_read(a,4))[0]; duty=n(this+0x6B0)
        def step(i): e.u.mem_write(this+0x4B0,struct.pack('<I',i)); e.run(0x73AA20,this,time=30_000_000)
        e.run(0x421B10); some=e.r(UC_X86_REG_RAX)&0xffffffff
        if some and (duty or not k):
            step(0); step(1)
            if k: e.run(0x22FA40,at(0x5B8)); e.u.mem_write(at(0x6B8)+0x178,struct.pack('<I',e.r(UC_X86_REG_RAX)&0xffffffff)); step(2)
            if k==2:
                for i in range(duty): e.u.mem_write(e.q(at(0x6C0)+0x180+8*i)+0x178,struct.pack('<I',1))
                called(0x217900,1)(e,this); step(6)
            open_=[w for w in W if (e.run(0x870ED0,at(w)),e.r(UC_X86_REG_RAX)&0xffffffff)[1]]
        else: open_=[W[k]]; e.run(0x6CBE90,at(0x6D0),e.new(0x9D0))   # nobody proposes in this world: the empty window alone
        for w in W: e.run(e.q(e.q(at(w))+0xC8)-B,at(w),int(w in open_))
    return f
def told(e,this): [called(f,0)(e,this) for f in(0x844860,0x847E70,0x425D60,0x835290,0x4CB9C0)]   # a talk: each of these waits for a press or for some time
STATES={0x2DE160:0x252330,0x44B190:0x439CD0,0x4FC7F0:0x475ED0,0x4FC8A0:0x475F80,0x601700:0x5956E0,0x7239B0:0x6A3D90,0x723A60:0x6A3E40,0x723BC0:0x6A3FA0,0x723D20:0x6A4100,0x4FC950:0x476030,0x4FCAB0:0x476190}
# what a list shows: its column table -> where the world keeps the things of a row (a table, from and to). A list of the player's own officers or of the factions is taken from a list the game filled itself
ROWS={0x1A2D450:(0x77B18,0x77FD8),0x1A2DF60:(0x6CAF0,0x6D5B8),0x1A2DF00:(0x6CAF0,0x6D5B8),0x1A2E830:0x2DE160,0x1A365A0:0x4FFB50,0x1A36A40:0x6E7440,0x1A36CB0:(0xDD38,0xDED8),0x1A3A1B0:(0xDD38,0xDED8),0x1A380C0:0x5C7BF0,0x1A386B0:(0x78CF8,0x78D50),0x1A40B90:(0x85F20,0x861A0),0x1A408F0:(0x85F20,0x861A0),0x1A3DDA0:(0x78168,0x78490),0x1A3F1D0:(0x78490,0x784F8),
    0x1A39B70:(0x73958,0x73A50),0x1A3A7E0:0x4FC8A0,0x1A3BEE0:(0x85A20,0x85A48),0x1A3C330:(0x77428,0x774D0),0x1A3C8B0:(0xDED8,0xDF30),0x1A3D080:0x6EB250,0x1A3D680:(0x774D0,0x77B18),0x1A3E870:(0x78D50,0x78E98),0x1A3FAC0:(0x85A90,0x85DB8),0x1A35470:'unit',0x1A3E510:0x4D5410}
def block(f):
    """(engine, tab table, column table, the first 12 things of the rows, how many there are) of a list window: +0 of its settings is the list, +8 the tabs, +0x10 the columns"""
    e=NativeEmu(); g=opened(e,f)
    if not g: return e,0,0,[],0
    if f==0x4FFB50: g=e.q(g+8)
    l=e.q(g); h=e.q(l+8); p=e.q(e.q(B+0x27D4140)+8*struct.unpack('<I',e.u.mem_read(h,4))[0]) if h else 0; P=[]
    while p and len(P)<5000: P.append(e.q(p)); p=e.q(p+8)
    return e,e.q(g+8)-B,e.q(g+16)-B,P[:12],len(P)
def cells(e,col,ids,P):
    """what the game's own function of each column (+0x18 of its record: thing -> words) says about these things"""
    out={}
    for i in sorted(ids):
        fn=e.q(B+col+0x60*i+0x18)-B; T=[]
        for p in P if 0x1000<fn<0x1343000 else ():
            err,end=e.run(fn,p,0,0,0,time=400_000); a=e.r(UC_X86_REG_RAX)
            try: t=e.wstr(a,120) if end=='done' and a>0x10000 else None
            except (UcError,UnicodeError): t=None
            T.append(t if t is not None and all(c.isprintable() or c in '\n' for c in t) else None)
        if any(t is not None for t in T): out[i]=T
    return out
def nth(e,table,i): return e.q(e.q(B+0x2780F60)+table+8*i)
def listed(part,only=()):   # part 0: the windows a press opens; 1: what the world's own tables hold
    """rows_0.json, rows_1.json: the rows of every kind of list, told by the game about the scenario; and the two tables of each window that a press opens"""
    import lists,json; need={}; out={}
    for q in lists.every(): need.setdefault(q[2],set()).update(i for ids,_,_ in q[1] for i in ids)
    for f in only or OPENS if part==0 else ():
        e,a,b,P,N=block(f)
        if not P and f in SAME: e,_,_,P,N=block(SAME[f])   # nobody to choose on a blank officer: the officers of the window itself
        t=lists.tabs_at(a) or []; ids={i for x,_,_ in t for i in x}
        out['list_%X'%f]=dict(tabs=a,cols=b,n=len(P),all=N,cells=cells(e,b,ids,P) if P and f not in(0x5C5C70,0x4D3330,0x4D6370) else {}); print('%X'%f,'%X %X'%(a,b),len(P),sum(len(v) for v in out['list_%X'%f]['cells'].values()),flush=True)
        if f==0x74B1E0: out['list_%X'%f]['cells'].pop('102',None); out['list_%X'%f]['cells'].pop(102,None)   # how many days each needs to come: 3308F0 looks for the way from every city, which takes minutes here, so it is not asked
        for c in [c for c,w in ROWS.items() if w==f and c in need]: out['%X'%c]=dict(n=len(P),all=N,cells=cells(e,c,need[c],P)); print(' ','%X'%c,len(out['%X'%c]['cells']),'of',len(need[c]),flush=True)
        e=None; gc.collect()
    e=NativeEmu() if part else None
    for b,w in ROWS.items() if part else ():
        if b not in need or isinstance(w,int): continue
        P=[unit(e)] if w=='unit' else [p for p in table(e,*w) if p and e.q(p)]; N=len(P); P=P[:12]
        c=cells(e,b,need[b],P); out['%X'%b]=dict(n=len(P),all=N,cells=c); print('%X'%b,len(P),len(c),'of',len(need[b]),flush=True)
    if part:   # the book of poems shows the items whose kind (column 1 of the item table) says so
        P=[p for p in table(e,0x77B18,0x78168) if e.q(p)]; k=cells(e,0x1A2D450,need[0x1A2D450],P); poem=next((v for v in k.values() if '시문' in v),[]); P=[p for p,t in zip(P,poem) if t=='시문']; N=len(P); P=P[:12]; out['1A2DBD0']=dict(n=len(P),all=N,cells=cells(e,0x1A2DBD0,{0},P)); print('1A2DBD0',len(P),flush=True)
    if part:   # 첩보 (8F76B0, case 9): only the factions somebody watches, the same example as in spy()
        e=NativeEmu(); spy(e,e.obj('this',0x1000)); M=mine(e); P=[nth(e,0xDF30,n) for n in e.u.mem_read(M['force']+0x19C,3) if n]; out['tab_1A3BEB0']=dict(n=len(P),all=len(P),cells=cells(e,0x1A3A7E0,{i for x,_,_ in lists.tabs_at(0x1A3BEB0) for i in x},P)); print('tab_1A3BEB0',len(P),flush=True)
    at=res.OUT/f'rows_{part}.json'
    if only: out={**json.loads(at.read_text(encoding='utf-8')),**out}   # the others stay as they were
    at.write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8')
THEN={0x8131A0:lambda e,this:e.run(0x827000,e.q(this+0x4E0),table(e,0x77B18,0x77FD8)[0]),0x8090C0:lambda e,this:e.run(0x827000,this,table(e,0x77B18,0x77FD8)[0])}   # what the caller does with a window it just made: the caravan's present, a treasure (slot +1B8)
def force_number(e,force): w=e.q(B+0x2780F60); return next(i for i in range(1,0x34) if e.q(w+0xDF30+8*i)==force)
def edge(e):   # a city that decides who has the advantage of its state: 2C7DF0 (one more city wins it), 2C9120 (one city less loses it)
    for f in(0x2C7DF0,0x2C9120):
        for p in table(e,0xDD38,0xDEB0):
            e.run(f,p,time=400_000)
            if p and e.r(UC_X86_REG_RAX)&0xff: return p
def merits(e,this):   # the merits of the states: 927490 puts the state pointed at on two parts of the window (+178 its merit, +180 who holds its cities) and calls their slot +190; 91BBC0 has filled the list (+188)
    w=e.q(this+0x58); show=lambda o:e.run(e.q(e.q(o)+0xC8)-B,o,1); show(w)
    for k in(0x178,0x180): o=e.q(w+k); show(o); e.u.mem_write(o+0x178,struct.pack('<Q',e.q(e.q(B+0x2780F60)+0xDC98))); e.run(e.q(e.q(o)+0x190)-B,o)
    for k in(0x188,0x190,0x198,0x1A0): show(e.q(w+k))
def summary(off,what,kids=()):   # the summaries the pointer opens on the map: 927490 puts the thing at +178 of the window and calls its slot +188
    def f(e,this):
        w=e.q(this+off) if off is not None else this; M=mine(e)
        show=lambda w:e.run(e.q(e.q(w)+0xC8)-B,w,1); show(w)   # its slot +C8 shows its parts with it (9241A0, 9243A0 ..): they are made hidden
        def give(w,t): e.u.mem_write(w+0x178,struct.pack('<Q',t)); e.run(e.q(e.q(w)+0x188)-B,w)
        if kids:   # the page of two forces: the player's, and the one pointed at. 9225F0 puts the face of their rulers
            for i,(k,v) in enumerate(kids): show(e.q(w+k)); give(e.q(w+k),M[v]); e.run(0x9225F0,w,i,M[v])
            return
        if what is None: return
        if what in('unit','load'): t=unit(e); e.u.mem_write(t+0x10,b'\1' if what=='unit' else b'\2')   # +10: 1 fights, 2 carries (91E480)
        elif what=='building': t=table(e,0x6DA98,0x73860)[0]; e.u.mem_write(t+0x12,b'\7'+bytes([1])+struct.pack('<H',300))   # nothing is built in a new game: this tool's example is a band's camp of force 1
        elif what in('siege','foesiege'): t=M['area']; e.u.mem_write(t+0x73,bytes([force_number(e,M['force' if what=='siege' else 'foe'])]))   # +73: the force that cuts others off by taking this area. 0 everywhere in a new game: this tool's example
        elif what=='edge': t=edge(e) or M['city']
        elif what=='cell': w0=e.q(B+0x2780F60); t=e.q(w0+0xE270+8*(struct.unpack('<H',e.u.mem_read(M['sight']+0x5C,2))[0]%0xBD10))   # the ground a famous place stands on
        elif what=='state': t=e.q(e.q(B+0x2780F60)+0xDC98)
        else: t=M[what]
        give(w,t)
    return f
SUMMARY={0x91D620:(8,'area'),0x91D810:(0x10,'city'),0x91DAA0:(0x18,'gate'),0x91D990:(0x20,'building'),0x91DA10:(0x28,'force',((0x178,'force'),(0x180,'foe'))),0x91D910:(0x30,'corps'),0x91DCD0:(0x38,'unit'),0x91DDE0:(0x40,'state'),0x91D720:(0x48,'unit'),0x91DD50:(0xF8,'sight'),0x91D6A0:(0x50,'siege'),0x91D6A1:(0x50,'foesiege'),0x91D890:(0x60,'edge'),0x91C640:(None,'cell'),0x91DC50:(0xE8,None),0x9186A0:(None,'unit'),0x9188B0:(None,'load')}
THEN.update({f:summary(*a) for f,a in SUMMARY.items()}); THEN[0x91DB20]=merits
def lesson(e,this):   # what the lesson asks for now, by one of its own steps: 48E3C0 puts the words 9EC2 and 9EC3 on the window
    p=e.new(0x200); at=e.new(8); e.u.mem_write(at,struct.pack('<Q',p)); e.u.mem_write(B+0x27D5A78,struct.pack('<Q',this)); e.run(0x48E3C0,at)
THEN[0x4E9B30]=lesson; THEN.update({0x724700+k:proposed(k) for k in range(3)})
def garrison(e,n):   # officers of the picked city, its governor first (233600: where an officer is, kind 5 = a city, and its number; +E0 the corps)
    M=mine(e); w=e.q(B+0x2780F60); O=[M['officer']]; p=e.new(0x20); at=lambda o:e.run(0x233600,o,p,p+8,time=50_000) and bytes(e.u.mem_read(p,12)); kin=lambda o:e.u.mem_read(o+0xE0,1); here=at(O[0])
    for i in range(1,1001):
        o=e.q(w+0x158+8*i)
        if len(O)>=n: break
        if o and o not in O and kin(o)==kin(O[0]) and at(o)==here: O.append(o)
    return O
def formed(e,this):   # 7EF5C0: what the page of an army does with the officers the list hands back (5C1430 copies them out of the list): a unit for each, with the game's own first choice of formation and men
    L=e.q(few(e,*garrison(e,3))+8); a=e.new(0x300); b=e.new(0x300); c=e.new(0x40)
    e.u.mem_write(this+0x4B0,struct.pack('<Q',a)); e.u.mem_write(a+0x178,struct.pack('<IIQ',100,0,b)); e.u.mem_write(b+0x130,struct.pack('<Q',c)); e.u.mem_write(c,struct.pack('<Q',b))
    def give():
        n=lambda h: 8*struct.unpack('<I',e.u.mem_read(h,4))[0]; to=n(e.q(e.r(UC_X86_REG_RDX)+8)); at=n(L)
        for t in(0x27D4140,0x27D4148,0x27D4158): T=e.q(B+t); e.u.mem_write(T+to,struct.pack('<Q',e.q(T+at))); e.u.mem_write(T+at,bytes(8))   # its first link, its last and how many: all three, or the game loses its spare links when it lets the list go
        e.ret(0)   # the page has read its handle already: fill what it stands for
    e.st[0x5C1430]=give
    if 0x5C1430 not in e.hooks: e.u.hook_add(UC_HOOK_CODE,e.stub,begin=B+0x5C1430,end=B+0x5C1430)
    e.formed=e.run(0x7EF5C0,this)
    for tab in(1,0): e.run(0x857EB0,e.q(this+0x488),tab)   # a press on 무장정보 fills that page, one on 부대정보 brings the first back
THEN[0x7DDD00]=formed
def edited(what,copy,fill):   # the editors in the game make an empty window and ask what to change; then the state keeps the thing (+478), a copy of it (+480), and fills the window (616E00, 617370, 617E00)
    def f(e,this):
        t=mine(e)[what]; w=e.q(this+0x470); put=lambda a,*v:e.u.mem_write(a,struct.pack('<%dQ'%len(v),*v)); put(this+0x478,t); e.run(copy,this+0x480,t)
        if what=='city': e.run(0x22E110,t); e.u.mem_write(this+0x5F8,struct.pack('<I',e.r(UC_X86_REG_RAX)&0xffffffff)); put(w+0x180,t,this+0x480,this+0x5F8)
        if what=='force': put(w+0x338,t,this+0x480); e.u.mem_write(this+0x6EC,struct.pack('<II',*e.u.mem_read(t+0x47,2)))
        e.run(fill,this if what=='area' else w)
        if what=='force': e.u.mem_write(w+0x348,struct.pack('<I',1)); e.run(0x656640,e.q(w+0x330),t)   # the page of the other forces, one row for each
    return f

THEN.update({0x603950:edited('area',0x5A4760,0x6558A0),0x603C40:edited('city',0x5A4960,0x653520),0x6043B0:edited('force',0x5A4DF0,0x656A60)})
THEN[0x8E7C60]=lambda e,this:e.run(0x8F3050,this,e.q(this+0x560))   # the list of the chronicle is filled at the second step of the state (8E90E0)
def amount(e,this):   # the number editor (6049F0) as the editor of an area asks for its people (60BC90, case 3): name of the window, where the number is, least and most, step, words, help. 599C90 keeps the block and the number
    a=mine(e)['area']; k=e.new(0x80); e.run(0x5A4760,k,a); e.run(0x30F010,0x298); t=e.r(UC_X86_REG_RAX); n=e.new(0x10); v=struct.unpack('<H',e.u.mem_read(k+0x52,2))[0]; low=struct.unpack('<i',e.u.mem_read(B+0x1A4AF04,4))[0]
    e.u.mem_write(n,struct.pack('<I',v)); b=struct.pack('<QQiiIIQQQQ',0x78,n,low,60000,1,0,t,0x5F35,0,0); e.u.mem_write(this+0x490,b); e.u.mem_write(this+0x478,struct.pack('<QI',n,v)); e.u.mem_write(this+0x4D8,b[-8:])
CHOSEN[0x6049F0]=amount
def person(e,this):   # the editor of an officer of history (503480) is made with the number of the one who was picked: 47BA00 takes the changed one, or, when nobody changed him, the game's own (51C210)
    p=e.new(0x10); e.u.mem_write(p,struct.pack('<I',struct.unpack('<H',e.u.mem_read(mine(e)['officer']+0x10,2))[0])); e.run(0x47BA00,this,p,0,0)
CHOSEN[0x503480]=person
def blank(e,this):   # the editor of a new officer (5056E0) is made with the number of the first free place (20E720): 47C280 then gives the officer his first values (21BC20)
    e.run(0x208DD0); e.run(0x20E720,e.r(UC_X86_REG_RAX)); p=e.new(0x10); e.u.mem_write(p,struct.pack('<II',e.r(UC_X86_REG_RAX)&0xffffffff,0)); e.run(0x47C280,this,p,0,0)
CHOSEN[0x5056E0]=blank
def looked(e,this):   # the first event of the list is the one looked at: 842390 puts its row in +1A0 of the window and calls 8471E0, which fills the right side (what it is, its conditions, who is in it)
    w=e.q(this+0x4D0); a,b=struct.unpack('<QQ',e.u.mem_read(e.q(w+0x190),16)) if w else (0,0)
    if b>a: e.u.mem_write(w+0x1A0,struct.pack('<I',0)); e.run(0x8471E0,w,time=30_000_000)
THEN[0x83C320]=looked
def aimed(e,this):   # where an officer's tactic is to fall (88CEC0): 894620 hands over the officer and the tactic, whose name is the title. The officer here is the one of the examples, with his own first tactic
    o=mine(e)['officer']; w=e.q(B+0x2780F60); t=next(x for x in e.u.mem_read(o+0x130,10) if 0<x<201); e.u.mem_write(this+0x470,struct.pack('<QQ',o,e.q(w+0x774D0+8*t)))
CHOSEN[0x88CEC0]=aimed
def condition(e,this):   # what a condition of an event says (501410): 509B70 hands over {0 a condition or 1 a result, its row of the table 59B7C0 writes, ..}, then {which one, 1 added}. The example is row 13, whether two forces are allied: three things to choose. Whoever an event has not named yet is officer 0x1394, the messenger (5BF810)
    e.u.mem_write(this+0x4A8,struct.pack('<ii',0,13)); e.u.mem_write(this+0x4C8,struct.pack('<ii',0,1))
CHOSEN[0x501410]=condition
def sums(state):   # the window of three sums and a free one (06_11_02_20_gold). A command works out the sums and hands over {words, pictures, title, help, answer}: here 743950, the food to sell to the merchant (72D620), runs for the city of the examples as it is, and its block is caught at 6880B0
    def f(e,this):
        x=e.new(0x800); e.u.mem_write(x+0x470,struct.pack('<Q',mine(e)['city'])); c=e.new(0x200)
        def take():
            q=struct.unpack('<5Q',e.u.mem_read(e.a(2),40)); W=struct.unpack('<4Q',e.u.mem_read(q[0],32))
            for i,p in enumerate(W): e.u.mem_write(c+0x100+0x40*i,bytes(e.u.mem_read(p,0x40)))
            e.u.mem_write(c,struct.pack('<5Q4Q',c+0x28,c+0x50,q[2],q[3],c+0x70,*(c+0x100+0x40*i for i in range(4)))); e.u.mem_write(c+0x50,bytes(e.u.mem_read(q[1],16))); e.ret(0)
        for a in(0x335110,0x572480,0x574750,0x6880B0): called(a,0)(e,this)
        e.st[0x572480]=lambda:e.ret(x); e.st[0x6880B0]=take; e.run(0x743950,x,0)
        if state: e.u.mem_write(this+0x478,bytes(e.u.mem_read(c,40)))
        else: return c
    return f
CHOSEN.update({0x723E10:sums(1),0x6EFDC0:sums(0),0x6F0560:sums(0)})
def talk(e,this):   # 5463F0 hands over a list of words and the officer who says them (+10); as 4C1CC0 does it: words 9CD7, the officer at the world's +5F0
    h,n,L=e.new(0x18),e.new(0x18),e.new(0x20); e.run(e.q(e.q(B+0x1A26440)+8)-B,B+0x1A26440,0x9CD7,time=300_000); t=e.r(UC_X86_REG_RAX); who=struct.unpack('<H',e.u.mem_read(e.q(e.q(B+0x2780F60)+0x5F0)+0x10,2))[0]
    e.u.mem_write(h,struct.pack('<QQQ',n,n,0)); e.u.mem_write(n,struct.pack('<QQQ',h,h,t)); e.u.mem_write(L,struct.pack('<QQI',h,1,who)); return L
def lost(how):   # 36AEA0(command, {how, .., the commander}): a unit is gone. how: 0, 1, 2 have a window each
    def f(e,this): c=e.new(0x20); e.u.mem_write(c,struct.pack('<IIQ',how,0,mine(e)['officer'])); return c
    return f
def spoken(kind):   # three states whose strip of talk stands empty until their first step. The step makes the words and hands them on; here it runs as it is, what it hands on is caught, and the original writes it into the strip: 846510 with an officer, 8437E0 without
    def f(e,this):
        got=[]; w=e.q(B+0x2780F60); num=lambda p:struct.unpack('<H',e.u.mem_read(p+0x10,2))[0]; M=mine(e); at=lambda n:e.q(w+0x158+8*n); keep=lambda p:bytes(e.u.mem_read(p,0x800))
        def take(fn):
            def g(): got.append(fn()); e.ret(0)
            return g
        for a in(0x335110,0x406D30): called(a,0)(e,this)
        if kind=='prisoner':   # 66EAA0 -> 1F1DA0(officer, words): the one who holds them, and the first of the list
            who=at(num(M['force'])); h=e.new(0x20); foe=at(num(M['foe'])); e.run(0x18AC0,B+0x1B5FA28,0,0,0,time=200_000); l=e.r(UC_X86_REG_RAX); n=struct.unpack('<I',e.u.mem_read(l,4))[0]; e.run(0x18D50,B+0x27D4130,n,1,0,time=200_000); r=e.r(UC_X86_REG_RAX)
            if r: e.u.mem_write(r,struct.pack('<Q',foe))
            e.u.mem_write(h+8,struct.pack('<Q',l)); e.u.mem_write(this+0x4B0,struct.pack('<Q',h)); e.u.mem_write(this+0x4C0,struct.pack('<Q',who)); called(0x1F1DA0,0)(e,this); e.st[0x1F1DA0]=take(lambda:(at(e.a(0)&0xFFFF),keep(e.a(1)))); e.run(0x66EAA0,this)
        elif kind=='bonus':   # 290E60: {force, city, 2A, 14, words 5EE4, the sum, what it comes to}; 75C920 -> 844390(state, 1, words)
            c=M['city']; b=struct.unpack('<H',e.u.mem_read(c+0x4E,2))[0]; e.run(e.q(e.q(M['force'])+0x60)-B,M['force']); f=e.r(UC_X86_REG_RAX)&0xFFFFFFFF; e.run(e.q(e.q(c)+0x90)-B,c); now=e.r(UC_X86_REG_RAX)&0xFFFFFFFF; sum_=struct.unpack('<I',e.u.mem_read(B+0x1A4B7A0,4))[0]
            e.u.mem_write(this+0x4B0,struct.pack('<8I',f,b,0x2A,0x14,0x5EE4,sum_,now+sum_,0)); called(0x844390,0)(e,this); e.st[0x844390]=take(lambda:(0,keep(e.a(2)))); e.run(0x75C920,this)
        else:   # 43F9B0 -> 2D4560({officer, words}, 1): the ruler names his country
            called(0x2D4560,0)(e,this); e.st[0x2D4560]=take(lambda:(e.q(e.a(0)),keep(e.q(e.a(0)+8)))); e.run(0x43F9B0)
        e.spoken=len(got)
        if not got: return
        who,t=got[0]; p=e.new(0x800); e.u.mem_write(p,t); win=e.q(this+0x478)
        if who: e.run(0x846510,win,who,p,1)
        else: e.run(0x8437E0,win,p,e.q(B+0x1A4AB88))
    return f
THEN.update({0x66E040:spoken('prisoner'),0x83C5F0:spoken('modal'),0x724070:spoken('bonus')})
def scored(e,this):   # the score window belongs to the challenge games: the number of the one being played is at the player's +BC, its ruler at +64. An ordinary game has none, so the first with the player's own ruler
    p=e.q(e.q(B+0x2780F60)+0x871E8); e.u.mem_write(p+0xBC,b'\0'); e.u.mem_write(p+0x64,bytes(e.u.mem_read(mine(e)['force']+0x10,2))+b'\0\0')
def poem(e,this): e.u.mem_write(this+0x4B8,bytes(e.u.mem_read(B+0x1434260,28)))   # the first of the poems (6C6CE0: a table of 28 bytes each)
def asked(fill):   # a request to attack: who asks (+180), who is asked (+190), the city (+1C8); its slot +190 writes them. The condition stays empty until one is picked
    def f(e,this): M=mine(e); [e.u.mem_write(this+a,struct.pack('<Q',M[k])) for a,k in((0x180,'force'),(0x190,'foe'),(0x1C8,'enemy'))]; e.run(fill,this)
    return f
def says(n):   # 865120, CEventNarrationState {words, the officer's number at +4B8}: many hand it their own words. 7CD820 with 0: an army is about to leave, its leader (name 0; name 1 his ruler) speaks 5668
    def f(e,this):
        M=mine(e); num=lambda p:struct.unpack('<H',e.u.mem_read(p+0x10,2))[0]; T=B+0x1A26440
        for i,k in enumerate(('officer','ruler')): e.run(0x30FC40,T,num(nth(e,0x158,num(M['force'])) if k=='ruler' else M[k]),i)
        e.run(e.q(e.q(T)+8)-B,T,n); a=e.r(UC_X86_REG_RAX); p=e.new(0x800); e.u.mem_write(p,bytes(e.u.mem_read(a,0x7F0))); e.run(0x846510,e.q(this+0x478),M['officer'],p,1)
    return f
THEN[0x865120]=says(0x5668)
def listing(e,l): h=e.q(l+8); p=e.q(e.q(B+0x27D4140)+8*struct.unpack('<I',e.u.mem_read(h,4))[0]); return iter(lambda s=[p]:(e.q(s[0]),s.__setitem__(0,e.q(s[0]+8)))[0] if s[0] else 0,0)   # what a list of the game's own holds
def ranked(e,this):   # 72B270, the merits: 74BB20 lets the player pick from those 6D9960 finds and hands them to 77C910. The first two of them are this tool's example
    for _ in 0,1:
        l=few(e); e.run(0x6D9960,e.q(this+0x4B0),l); P=[o for _,o in zip(range(2),listing(e,l))]
        if P: break
        for o in table(e,0x158,0x158+8*1001,e.q):   # nobody yet: each one's rank (+1BC, 407E0) one lower, as before the last merits were rewarded
            r=e.u.mem_read(o+0x1BC,1)[0]; r>2 and e.u.mem_write(o+0x1BC,bytes([r-1]))
    e.run(0x77C910,e.q(this+0x4C8),few(e,*P))
def locked(e,this):   # 8A5380: six effects of a rank for each officer. One that cannot be picked yet (3 of 6DBAA0) is a white plate with a lock and a word on it, two loose parts (86E510, 86F270) this engine does not make: the layout's own samples of them, nodes 41 and 43 and 14 more each, are lit instead
    ranked(e,this); at={(o,i):n for n,(o,i,L) in e.nodes.items()}
    for w,v in e.wins.items():
        if v['layout']!='06_07_07_ronkou_info_busho_offset_cn' or not (o:=e.q(w+0x178)): continue
        a=e.new(0x20); e.run(0x6DBAA0,e.q(w+8),o,a)
        for i,k in enumerate(struct.unpack('<6i',e.u.mem_read(a,24))):
            if k!=3: continue
            e.run(0x358BF0,i+1); t=e.wstr(e.r(UC_X86_REG_RAX),60)
            for n in 41+14*i,43+14*i: e.ns[at[w,n]]=1
            e.nt[at[w,43+14*i]]=t; e.ni[at[w,43+14*i]]=0xE; e.nc[at[w,41+14*i]]=10
THEN[0x72B270]=locked
CHOSEN.update({0x44B2C0:scored,0x7240C0:poem}); THEN.update({0x80DB10:asked(0x829F60),0x80DF80:asked(0x82A170)})
ALIAS={0x7DEC21:0x7DEC20,0x724701:0x724700,0x724702:0x724700,0x91D6A1:0x91D6A0,0x72EF91:0x72EF90,0x36AEA1:0x36AEA0,0x36AEA2:0x36AEA0,**{0x36BDE0+i:0x36BDE0 for i in range(1,5)}}   # the same function with another thing in hand: a number of this tool's own, one or more past the real one
def cutin(friends):   # 36BDE0(command, {tactic, commander, {list of commanders who join}}), as 36C850 hands it over. The commander here is the ruler of the player's force, with his own tactic
    def f(e,this):
        o=mine(e)['force']; o=struct.unpack('<H',e.u.mem_read(o+0x10,2))[0]; w=e.q(B+0x2780F60); at=e.q(w+0x158+8*o); ids=[x for x in e.u.mem_read(at+0x130,10) if 0<x<201]; h=0
        if friends:
            e.run(0x18AC0,B+0x1B5FA28,0,0,0,time=200_000); h=e.r(UC_X86_REG_RAX); n=struct.unpack('<I',e.u.mem_read(h,4))[0]
            for i in range(friends): e.run(0x18C30,B+0x1B5F9E0,n,1,0,time=200_000); e.u.mem_write(e.r(UC_X86_REG_RAX),struct.pack('<I',o+1+i))
        e.tactic=ids[0]; c=e.new(0x40); e.u.mem_write(c,struct.pack('<QIIQQ',e.q(w+0x774D0+8*ids[0]),o,0,B+0x13453E0,h)); return c
    return f
# windows that no list of makers has: their class makes them when it is opened (its slot +188, or +288 for a list), so the runs on blanks never saw them
CLASS={0x4E5180:(0x13F0348,0x863300),0x91C640:(0x14BB888,0x915880)}   # functions that no class table names: the class their caller makes for them
EXTRA=(0x7DEC21,0x724701,0x724702,0x91D6A1,0x72EF91,0x5D29E0,0x5D1C70,0x5DF050,0x5D93D0,0x5E0190,0x5D99F0,0x4FCAB0,0x4FC950,*SAME,*(0x7322E0+k for k in(0xC,0xD,0x14,0x18)),*(0x36AEA0+i for i in range(3)),*(0x36BDE0+i for i in range(5)))
def book(e,f,at,L,first):
    k=e.obj('stack of windows',0x3000); e.pile=e.new(0x80)+0x60; e.u.mem_write(k+8,struct.pack('<Q',e.pile)); err,end=e.run(at,k,L,first,0); return dict(f='%X'%f,hired=[],title=headed(e),went=sorted('%X'%a for a in e.went),vt='%X'%table_of(f) if table_of(f) else None,end=end,objects=e.scene()),e
DIPLO={0x7021D0:4,0x7017D0:5,0x7041F0:7,0x7038A0:9,0x7046F0:0x13,0x702AA0:6,0x702FE0:8,0x72B420:6}   # a page of diplomacy: the state 72B420 makes it whole, with the officer's place on it, from the number at +0x470
RUSE={0x7322E0+k:k for k in(0xC,0xD,0x14,0x18)}   # a page of a stratagem: 7322E0 makes it from the number at +0x470. C 이간, D 지역회유, 14 건물파괴, 18 비어
CUTS={**{0x36AEA0+i:lost(i) for i in range(3)},**{0x36BDE0+i:cutin(i) for i in range(5)}}
def build(f,e=None):
    if f in DIPLO:
        e=e or NativeEmu(); vt=table_of(0x72B420); this=e.make(vt,ctor(vt)); e.mark(0x72B420); e.limit=max(e.limit,60_000_000); held(x478='corps')(e,this); e.u.mem_write(this+0x470,struct.pack('<I',DIPLO[f]))
        err,end=e.run(0x72B420,this,e.obj('parent',0x3000),0,0); bad=hire(e) if end=='done' and HIRE else []
        return dict(f='%X'%f,hired=bad,title=headed(e),went=sorted('%X'%a for a in e.went),vt='%X'%table_of(f),end=end,objects=e.scene()),e
    if f in RUSE:
        e=e or NativeEmu(); vt=table_of(0x73A080); this=e.make(vt,ctor(vt)); e.mark(0x7322E0); e.limit=max(e.limit,60_000_000); ruling(RUSE[f])(e,this)
        err,end=e.run(0x7322E0,this,e.obj('parent',0x3000),0,0); bad=hire(e) if end=='done' and HIRE else []
        return dict(f='%X'%f,hired=bad,title=headed(e),went=sorted('%X'%a for a in e.went),vt='%X'%vt,end=end,objects=e.scene()),e
    if e is None: gc.collect()
    name=f; f=ALIAS.get(f,SAME.get(f,f)); vt=CLASS[f][0] if f in CLASS else table_of(f); c=CLASS[f][1] if f in CLASS else ctor(vt) if vt else 0; e=e or NativeEmu(); this=e.make(vt,c) if vt else e.obj('this',0x80000); par=e.obj('parent',0x3000)
    e.mark(f)
    if f in FAR: e.limit=max(e.limit,60_000_000)
    plot(e,this,vt); got=CUTS[name](e,this) if name in CUTS else talk(e,this) if f==0x4E5180 else CHOSEN[name if name in CHOSEN else f](e,this) if f in CHOSEN else None
    if name in OPENS:
        got=opened(e,name)
        if got and vt and f in STATES: e.run(STATES[f],this,got); got=0
        if got and f==0x4FFB50: picking(e,this,got); got=0   # the state keeps a copy of the block
        if f==0x6862E0 and got: this,got=got,0   # it is handed the block alone
    if f==0x605600: e.run(0x3F6740)   # the keys of the player, as the game first has them (2788408); 5BA1D0 writes their names
    if f in BOOKS: at,l,t=BOOKS[f]; L=table(e,*t,lambda p:e.q(p)); return book(e,f,at,rows(e,l,L),L[0])
    x,y,*z=got if isinstance(got,tuple) else PLACED.get(f,(got or par,0)); err,end=e.run(f,this,x,y,z[0] if z else 0)
    if (g:=THEN.get(name) or THEN.get(f)): g(e,this)
    if f in LATER: e.u.mem_write(this+0x20,struct.pack('<ii',*LATER[f]))
    bad=hire(e) if end=='done' and HIRE else []
    O=e.scene()
    return dict(f='%X'%name,hired=bad,title=headed(e),went=sorted('%X'%a for a in e.went),vt='%X'%vt if vt else None,end=end,objects=O),e
if __name__=='__main__':
    import sys,time,json,gc
    if sys.argv[1]=='all':   # all <part> <parts>: every function in builders.json, saved as it goes; a second call carries on
        part,parts=int(sys.argv[2]),int(sys.argv[3]); old=[json.loads(p.read_text(encoding='utf-8')) for p in sorted(res.OUT.glob('scenes*.json')) if 'world' not in p.name]
        fs=sorted({s['f'] for S in old for s in S})[part::parts]; at=res.OUT/f'world_{part}.json'; out=json.loads(at.read_text(encoding='utf-8')) if at.exists() else []; have={s['f'] for s in out}; t0=time.time()
        if part==0: fs+=['%X'%f for f in EXTRA if '%X'%f not in fs]
        for n,f in enumerate(fs):
            if f in have: continue
            t=time.time()
            try: r,e=build(int(f,16)); r.update(objects=fold(r['objects']),ctor=e.ctor if hasattr(e,'ctor') else 0,why=[k for k in e.why.most_common(12)],files=e.files)
            except Exception as x: r=dict(f=f,vt=None,end='raise '+repr(x)[:80],objects=[])
            r['sec']=round(time.time()-t,2); e=None; out.append(r); gc.collect()
            if n%20==0 or f==fs[-1]: at.write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8'); print(part,n,'of',len(fs),round(time.time()-t0),'s',flush=True)
        at.write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8'); print(part,'end',len(out),round(time.time()-t0),'s'); sys.exit()
    if sys.argv[1]=='some':   # some <part> <parts> [f,f,..]: only these, or else the functions that are handed something (the tables above), put into the saved runs. The limit is clock time: on a busy PC run what says limit again with UI_SECONDS=40
        part,parts=int(sys.argv[2]),int(sys.argv[3]); at=res.OUT/f'some_{part}.json'; out=[]
        for f in sorted([int(x,16) for x in sys.argv[4].split(',')] if len(sys.argv)>4 else {*CHOSEN,*PLACED,*LATER})[part::parts]:
            try: r,e=build(f)
            except OSError as x: print('%X'%f,'fell over, the saved run stays:',repr(x)[:90],flush=True); e=None; continue   # unicorn itself, as when something is run while the original is running
            r.update(objects=fold(r['objects']),ctor=getattr(e,'ctor',0),why=[k for k in e.why.most_common(12)],files=e.files); e=None; out.append(r); print(r['f'],r['end'],len(r['objects']),flush=True)
            if len(out)%50==0: at.write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8')
        at.write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8'); sys.exit()
    if sys.argv[1]=='rows': listed(int(sys.argv[2]),[int(x,16) for x in sys.argv[3].split(',')] if len(sys.argv)>3 else ()); sys.exit()
    if sys.argv[1]=='join':
        new={r['f']:r for p in res.OUT.glob('some_*.json') for r in json.loads(p.read_text(encoding='utf-8'))}
        for p in sorted(res.OUT.glob('world_[0-9].json')):
            old=json.loads(p.read_text(encoding='utf-8')); n=sum(r['f'] in new for r in old); p.write_text(json.dumps([{**r,**new.pop(r['f'])} if r['f'] in new else r for r in old],ensure_ascii=False),encoding='utf-8'); print(p.name,n,'replaced')
        more=[new.pop(f) for f in list(new) if int(f,16) in EXTRA]; at=res.OUT/'world_0.json'; at.write_text(json.dumps(json.loads(at.read_text(encoding='utf-8'))+more,ensure_ascii=False),encoding='utf-8')
        print('not in the saved runs:',sorted(new)); sys.exit()
    for f in sys.argv[1:]:
        t=time.time(); e=NativeEmu(); t1=time.time(); r,e=build(int(f,16),e); O=r['objects']; print('==',f,r['end'],'ctor','%X'%e.ctor if getattr(e,'ctor',0) else None,'setup %.2f run %.2f'%(t1-t,time.time()-t1),'windows',len(O),'texts',sum(len(o['texts']) for o in O),'null',[k for k in e.why.most_common(9) if k[0] not in('FFACF0','FFAAC9')],e.files,'faces',e.faces[:4],'tips',len(e.tips),'node calls',e.anim.most_common(6))
        for n,o in enumerate(O[:40]): print('  ',n,o['layout'],'<',o['parent'],o['node'],o['box'],'show' if o['show'] else 'HIDDEN',str(o['texts'])[:170],str(o['pics'])[:80],o['ctl'],o['click'])
