"""The state the screens are made from, by the original's own code alone: a new game of a scenario, started on empty memory from the EXE and the game's files.
No restored engine, no memory of a running game. The memory is kept as boot/world<name>.bin for world.py (UI_WORLD=<name>).
  newgame.py <scenario number> <name> [force number, 1] [difficulty 0..4, 0]      e.g. newgame.py 57 new ; then UI_WORLD=new world.py <function>
Order: the start-up functions of the EXE, the makers of the lasting objects, a new game (338630), what the settings page does when
it is left, and what is done before the first turn (4C7E20, the parts of 44CBE0 that touch the game's state). Ours: memory, files, locks (there is one thread)."""
import sys,os,re,struct,time,collections
from pathlib import Path
import res,san14_paths   # noqa: puts tools/ on the path
from emu import B,HEAP,STK,ci
from scene import SceneEmu
from world import GAME,TEB
from save import SaveEmu,M
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_RAX,UC_X86_REG_RSP
INIT=(0x1343B78,0x13447C0); CRT=0xFFCA60   # the start-up functions (_initterm); the first one is the C library's own start
MAKERS=((0x937C20,),(0x3EC1A0,),(0x335910,),(0x335950,),(0x331730,),(0x3358D0,),(0x2178C0,),(0x16FDE0,B+0x1BB6660,M+0x38+4*0xF8+0x68),(0x428450,B+0x2144B08),(0x30CDA0,),(0x30CC40,),(0x3DFC60,1),(0xC11E0,),(0x187A80,))
def owned():
    """the DLC of this computer: {file DLC/DLCInfoNN.s14: app number}. The game asks Steam; here Steam's own list next to the game (appmanifest) answers. The EXE's table 13B8240 names the app of each file"""
    g=Path(os.path.realpath(GAME)); f=g.parents[1]/'appmanifest_872410.acf'; have=set(re.findall(r'"dlcappid"\s+"(\d+)"',f.read_text(encoding='utf-8',errors='replace'))) if f.is_file() else (); out={}
    for p in sorted((g/'DLC').glob('DLCInfo*.s14')):
        i=int(re.sub(r'\D','',p.stem) or 99); k=i*i
        if i>=72: continue
        b=bytearray(ci.read(0x13B8240+4*i,4))
        for o in range(4): k=(k*0x6C078965+0x3039)&0xffffffff; b[o]^=(k>>16^k>>24)&255
        a=struct.unpack('<I',b)[0]
        if str(a) in have: out[p]=(i,a)
    return out
class NewGame(SaveEmu):
    def __init__(s):
        SceneEmu.__init__(s); u=s.u; w=u.mem_write; s.limit=20_000_000; s.why=collections.Counter(); s.files=[]; s.open={}; s.lost=[]
        u.mem_map(TEB,0x3000); w(TEB+0x58,struct.pack('<Q',TEB+0x1000)); w(TEB+0x1000,struct.pack('<Q',TEB+0x2000)*64); w(TEB+0x2000,ci.read(0x2904000,20)); w(TEB+0x2010,struct.pack('<I',0x80000000))
        for a,b in((0x100000,B-1),(B+0x3000000,HEAP-1),(STK-0x200000,STK+0xfff),(0x1000000000000,2**64-1)): u.hook_add(UC_HOOK_CODE,s.nullcall,begin=a,end=b)
        for f,g in((0x3E6270,s.file),(0x3FC6C0,s.fopen),(0x3FCE70,s.fread),(0x3FC6A0,s.fclose),(0x3F9C00,s.fclose),(0x3FB210,s.size),(0x3FCF10,s.seek),(0x3FC960,s.opened),(0x32F4D0,s.scenario)): s.at(f,g)
        s.at(0x32E120,lambda:(w(s.a(0),b'0010_KO/fixdataexce.s14\0'),s.ret(0)))
        for f,k in((0x939BE0,1),(0x3F90E0,0),(0x939300,1),(0x93A860,1),(0x93A6F0,1)): s.at(f,lambda k=k:s.ret(s.new(s.a(k)&0xfffffff)))
        for f in(0x939F90,0x3F9170,0x937730,0x93AAF0,0xFFAC70,0xFFAC40,0xFFACA0,0xFFACC4): s.at(f,lambda:s.ret(0))   # giving memory back, and the locks (_Mtx_*)
        u.hook_add(UC_HOOK_CODE,lambda u,a,n,_:u.mem_write(M+0xA98,struct.pack('<Q',1<<40)),begin=B+0x3FB9A0,end=B+0x3FB9A0)   # 3FB9A0 (unpack) wants a heap that is not empty
        w(0x19,b'\1'); w(B+0x2780F70,bytes(range(256))); w(B+0x1A8EBA0,struct.pack('<QQ',0,2**64-1))   # as in world.py
    def opened(s):   # a scenario or the shared data: a packed file, where save.py answers with the save
        n=s.cstr(s.a(1)) or ''; q=os.path.join(GAME,n); s.files.append(n)
        if not n or not os.path.isfile(q): return s.ret(0)
        s.data=open(q,'rb').read(); super().opened()
    def go(s,f,*a,t=60):
        """one step; one that does not come back is kept in .lost"""
        r=s.run(f,*a,time=t*1_000_000,steps=0)
        if r[1]!='done': s.lost.append(('%X'%f,*r))
        return s.r(UC_X86_REG_RAX)
    def heaps(s):   # the ten heaps of the memory manager are never made: each gets the function tables its users look for
        w=s.u.mem_write; s.go(0x1AB70); w(M,struct.pack('<I',1)); T=struct.pack('<QQ',B+0x14BDBE0,B+0x14BDB18)
        for i in range(10): k=M+0x38+0xF8*i; w(k+8,T[8:]); w(k+0x68,T); w(k+0xE8,struct.pack('<I',1))
        b=s.new(0x1000000); w(M+0x9E8,struct.pack('<QQQQ',b,b,0x1000000,0x1000000)); w(M+0xA30,T); m=s.new(0x118); w(m,struct.pack('<Q',B+0x14BDCC8)); w(m+0x18,struct.pack('<QQ',1000,M+0xA0)); w(B+0x27DF6F0,struct.pack('<Q',m))
    def dlc(s):
        """3721C0 without its walk through the folder and its questions to Steam (owned() answers those): the original reads each file and fills its own table (371DB0)"""
        u=s.u; w=u.mem_write; box={}
        def openfile(): o=s.a(0); k=u.mem_read(s.a(2),4); w(o+8,struct.pack('<Q',1)); w(o+0x38,bytes(k)); w(o+0x50,bytes(4)+bytes(k)*2); s.ret(1)
        def read(): d=box['d'][:0x800]; w(s.a(2),d); w(s.q(s.r(UC_X86_REG_RSP)+0x28),struct.pack('<Q',len(d))); s.ret(0)
        s.at(0x371720,openfile); s.at(0x93D410,read); s.go(0x370E70); s.go(0x3707E0,B+0x2784E10); n=[]
        for p,(i,a) in owned().items():
            box['d']=p.read_bytes(); x=s.new(64); t=s.new(256); q=str(p.name).encode(); w(t,q+b'\0'); w(x,struct.pack('<QQQQII',t,0,len(q),255,a+i,0)); s.go(0x371DB0,B+0x2784E10,x,x+32,x+36); n.append(i)
        return n
    def start(s,no,force=1,hard=0):
        """a new game of scenario no; True when the game's own loader said it was read to the end"""
        w=s.u.mem_write; s.heaps(); w(B+0x1BA2BC0,struct.pack('<Q',s.new(0x4000)))   # 14DAE0: the application, empty. scene.py hangs its stand-in for the files of the layouts on it (+0x210)
        for o in range(*INIT,8):
            f=struct.unpack('<Q',ci.read(o,8))[0]
            if f and f-B!=CRT: s.go(f-B,t=5)
        for x in MAKERS: s.go(*x)
        print('DLC of this computer:',s.dlc())
        W=s.q(B+0x2780F60); G=s.q(W+0x871E8); S=B+0x1A49C90   # the world, the game, the settings
        def level(first):
            if hard:
                for k,v in((0x28,hard),(0x134,first),(0xE58,1),(0x718,hard),(0x824,hard)): w(S+k,struct.pack('<I',v))
        level(hard); ok=s.go(0x338630,W,no,t=90)&0xff==1; ed=s.go(0x208DD0)
        for x in((0x272DE0,1),(0x206760,ed),(0x321990,),(0x219420,),(0x219650,ed),(0x330BC0,),(0x33DFC0,)): s.go(*x)
        level(1); w(B+0x1A4AB80,struct.pack('<I',0x14140001)); w(G+0x45C,struct.pack('<H',1)); w(G+0x3A,bytes([force]))   # one fixed seed: the same screens every time
        for x in((0x4C7E20,),(0x2593E0,),(0x28CBE0,),(0x300970,),(0x305670,1),(0x33C650,G,0),(0x2EE5B0,)): s.go(*x)
        return ok
def make(no,name,force=1,hard=0):
    t=time.time(); e=NewGame(); ok=e.start(no,force,hard); print('scenario',no,'read' if ok else 'NOT READ','; steps that did not come back:',e.lost,'; %.0f s'%(time.time()-t))
    if not ok: return 0
    p=res.BASE/'boot'/f'world{name}.bin'; p.parent.mkdir(parents=True,exist_ok=True); return e.dump(p)
if __name__=='__main__':
    n=make(int(sys.argv[1]),sys.argv[2],*map(int,sys.argv[3:5])); print(n,'pages'); sys.exit(not n)
