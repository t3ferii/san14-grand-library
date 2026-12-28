"""A saved game as the state the screens are made from: the original's own loader (32BA90) reads the save on top of the memory the restored engine
made, and the memory is kept as <cache>/ui_explorer/boot/world<name>.bin for world.py (UI_WORLD=<name>). The save is only read, never written.
  save.py list                  the saves on this computer
  save.py <save name> <name>    e.g. save.py svdexceKO05 s05 ; then UI_WORLD=s05 world.py <function>
The result holds game data of the user's own save: it stays on this computer."""
import sys,os,glob,struct,time
from pathlib import Path
import emu,res,san14_paths
from emu import B,HEAP,STK,TRAP,ci
from world import WorldEmu,GAME,TEB,i32
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_RAX
KEEP=0x710000000000; SIZE=0x8000000   # what is handed out while loading lives here, apart from the memory a later run hands out (HEAP)
M=B+0x1B98250   # 1AB70(): the memory manager. The engine's memory has not got its heaps
def folder():
    g=os.path.realpath(GAME); s=g[:g.lower().index('steamapps')]; return next(iter(glob.glob(os.path.join(s,'userdata','*','872410','remote'))),None)
class SaveEmu(WorldEmu):
    def new(s,n):
        if not hasattr(s,'keep'):
            s.base=KEEP; busy=[(a,b) for a,b,_ in s.u.mem_regions()]
            while any(a<s.base+SIZE and b>=s.base for a,b in busy): s.base+=1<<32   # the new game under the save has things here
            s.u.mem_map(s.base,SIZE); s.keep=s.base+0x1000
        p=s.keep; s.keep+=(n+0x4f)&~15
        if s.keep>s.base+SIZE: raise MemoryError('the loader asked for more than %X'%SIZE)
        return p
    def at(s,f,g):
        had=f in s.st; s.st[f]=g
        if not had: s.u.hook_add(UC_HOOK_CODE,s.stub,begin=B+f,end=B+f)
    def opened(s):   # 3FC960(stream, name, 1 = read, ..): Steam's store of saves. The stream's fields: data_loaders.md 10
        S=s.a(0); b=s.data; a=s.new(len(b)+64); v=s.new(16); w=s.u.mem_write; w(a,b); w(v,struct.pack('<Q',a)); w(S+0x20,struct.pack('<I',1))
        w(S+0x28,struct.pack('<QQQQ',len(b),a,a+len(b),a)); w(S+0x58,struct.pack('<QQQ',v,v+8,v+16)); w(S+0x8c,b'\0'); s.ret(1)
    def size(s): f=s.open.get(s.a(0)); s.ret(len(f[0]) if f else 0)
    def seek(s):
        f=s.open.get(s.a(0))
        if f: f[1]=i32(s.a(1))
        s.ret(1)
    def load_save(s,data):
        """32BA90(world, slot, name): the shared data, the save, then what a save does not hold is made again (331FE0, 3271F0, 3314D0). 1 = read to its end"""
        s.data=data; none=lambda:s.ret(0); u=s.u
        for f,k in((0x939BE0,1),(0x3F90E0,0),(0x939300,1)): s.at(f,lambda k=k:s.ret(s.new(s.a(k)&0xfffffff)))
        for f in(0x939F90,0x3F9170,0x937730): s.at(f,none)
        s.at(0x3FC960,s.opened); s.at(0x3FB210,s.size); s.at(0x3FCF10,s.seek); s.at(0x32E120,lambda:(u.mem_write(s.a(0),b'0010_KO/fixdataexce.s14\0'),s.ret(0)))
        for o in[0x38+i*0xF8+k for i in range(10) for k in(8,0x68)]:
            if not s.q(M+o): u.mem_write(M+o,struct.pack('<Q',B+0x14BDB18))
        u.hook_add(UC_HOOK_CODE,lambda u,a,n,_:u.mem_write(M+0xA98,struct.pack('<Q',1<<40)),begin=B+0x3FB9A0,end=B+0x3FB9A0)   # 3FB9A0 (unpack) wants a heap that is not empty
        p=s.new(64); u.mem_write(p,b'save\0'); err,end=s.run(0x32BA90,s.q(B+0x2780F60),0,p,time=55_000_000,steps=0); return err,end,s.r(UC_X86_REG_RAX)&0xff
    def dump(s,path):
        blank=bytearray(0x3000000); blank[:0x1000]=ci.data[:0x1000]
        for vs,va,rs,rp in ci._sections: n=min(rs,vs or rs); blank[va:va+n]=ci.data[rp:rp+n]
        out=[]; zero=bytes(4096)
        for a,b,_ in s.u.mem_regions():
            if a<0x100000 or HEAP<=a<HEAP+0x8000000 or STK-0x200000<=a<STK+0x1000 or TRAP<=a<TRAP+0x1000000 or a==TEB: continue
            d=bytes(s.u.mem_read(a,b-a+1)); image=a==B
            for o in range(0,len(d),4096):
                q=d[o:o+4096]
                if q!=(bytes(blank[o:o+4096]) if image else zero) or not image and (a!=getattr(s,'base',0) or a+o<s.keep): out.append(struct.pack('<Q',(a+o)>>12)+q)
        Path(path).write_bytes(b''.join(out)); return len(out)
if __name__=='__main__':
    d=folder()
    if not d: sys.exit('no saves on this computer')
    if sys.argv[1]=='list':
        for f in sorted(Path(d).glob('*svdexce*.s14'))+sorted(Path(d).glob('autosdexce*.s14')): print(f.stem,time.strftime('%Y-%m-%d %H:%M',time.localtime(f.stat().st_mtime)))
        sys.exit()
    t=time.time(); e=SaveEmu(); err,end,ok=e.load_save((Path(d)/(sys.argv[1]+'.s14')).read_bytes()); print(err,end,'ok' if ok==1 and end=='done' else 'NOT READ',round(time.time()-t,1),'s')
    if ok!=1 or end!='done':
        if any((e.run(f)[1],e.r(UC_X86_REG_RAX)&0xffffffff)==('done',0) for f in(0x372DE0,0x372D60)): print('이 세이브는 이 PC에 없는 DLC의 무장이나 명품을 씁니다. 원작도 이런 세이브를 읽지 않습니다. Steam에서 DLC를 설치했는지 확인하세요.')
        sys.exit(1)
    g=e.q(e.q(B+0x2780F60)+0x871E8); print('the player is force',e.u.mem_read(g+0x3A,1)[0]); n=e.dump(res.BASE/'boot'/f'world{sys.argv[2]}.bin'); print(n,'pages')

