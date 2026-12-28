"""Run an original screen-building function offline. Loading, drawing and allocation are answered by us; the game's own code decides
which windows, buttons, labels and handlers it makes. Every such request is recorded."""
import sys,struct,json,os,collections
from pathlib import Path
from place import ROOT
from unicorn import *; from unicorn.x86_const import *
import current_image as ci
from origlib.msg import table
B=0x140000000; HEAP=0x200000000; STK=0x7f0000000; TRAP=0x300000000; RET=TRAP+0xfff000; OBJ=0x310000000
J=json.load(open(ROOT/'docs/orig/ui_layouts.json',encoding='utf-8'))['layouts']; KNOWN={x['name'] for x in J}
IATN={}
def _imports():
    o=struct.unpack_from('<I',ci.data,struct.unpack_from('<I',ci.data,60)[0]+24+112+8)[0]
    while True:
        ilt,_,_,nm,iat=struct.unpack('<IIIII',ci.read(o,20))
        if not nm: break
        k=0
        while True:
            v=struct.unpack('<Q',ci.read((ilt or iat)+8*k,8))[0]
            if not v: break
            if not v>>63: IATN[ci.read(v+2,60).split(b'\0')[0].decode('latin1')]=iat+8*k
            k+=1
        o+=20
_imports()
class Emu:
    def __init__(s,trace=False):
        s.u=u=Uc(UC_ARCH_X86,UC_MODE_64); s.log=[]; s.miss=collections.Counter(); s.vcalls=[]; s.names={}; s.kids={}; s.zero=0
        u.mem_map(B,0x3000000)
        for va_size in ci._sections:
            vs,va,rs,rp=va_size; u.mem_write(B+va,ci.data[rp:rp+min(rs,vs or rs)])
        u.mem_write(B,ci.data[:0x1000])
        u.mem_map(HEAP,0x8000000); s.h=HEAP+0x1000; s.limit=400_000
        u.mem_map(STK-0x200000,0x201000); u.mem_map(TRAP,0x1000000)
        # generic vtable: 512 slots -> TRAP+0x10000*k... one shared table, slot index from address
        s.vt=TRAP; [u.mem_write(TRAP+8*i,struct.pack('<Q',TRAP+0x10000+16*i)) for i in range(1024)]
        s.st={0x3F90E0:s.alloc,0x870470:s.load,0x9309C0:s.ctl,0x92F390:s.get,0x930230:s.sub,0x930640:s.attach,0x930880:s.attach2,0x8685C0:s.attach3,
              0x869690:s.event,0x1A4FB0:s.event2,0x30F010:s.msg,0x8706D0:s.nop,0x401370:s.nop,0x932DD0:s.image,0x876580:s.show,0x931DA0:s.nshow,
              0x86E920:s.load,0x870600:s.nop,0x869210:s.nop,0x84CE30:s.newobj,0x103FCD0:s.flsget,0x103FD28:s.flsset,0xAD4540:s.byname,0xAD44E0:s.byindex,0x9332B0:s.ntext,0x9314A0:s.ncolor,0x931AB0:s.pic,0x9322B0:s.pcolor,
              0x89D3F0:s.nop,0x84F230:s.nop}   # 89D3F0 fills words into a message and never ends on blank data; 84F230 divides by a scroll range of 0
        u.hook_add(UC_HOOK_CODE,s.code,begin=B+0x1000,end=B+0x1343000) if trace else None
        for a in s.st: u.hook_add(UC_HOOK_CODE,s.stub,begin=B+a,end=B+a)
        u.hook_add(UC_HOOK_CODE,s.nullcall,begin=0x800000000,end=0x7fffffffffff)   # data used as a function address: do not run zeros
        u.hook_add(UC_HOOK_CODE,s.nullcall,begin=TRAP,end=TRAP+0xffff)   # a blank object called as a function
        u.hook_add(UC_HOOK_CODE,s.vcall,begin=TRAP+0x10000,end=TRAP+0x10000+16*1024)
        u.hook_add(UC_HOOK_MEM_READ_UNMAPPED|UC_HOOK_MEM_WRITE_UNMAPPED|UC_HOOK_MEM_FETCH_UNMAPPED,s.bad)
        u.mem_map(0,0x100000); u.hook_add(UC_HOOK_CODE,s.nullcall,begin=0,end=0xfffff)
        # imports: every IAT slot -> trap that returns 0
        pe=struct.unpack_from('<I',ci.data,60)[0]; irva,isz=struct.unpack_from('<II',ci.data,pe+24+112+8*12)
        s.iat=(irva,isz); base=TRAP+0x100000
        for i in range(isz//8): u.mem_write(B+irva+8*i,struct.pack('<Q',base+16*i))
        u.hook_add(UC_HOOK_CODE,s.imp,begin=base,end=base+16*(isz//8))
    def r(s,x): return s.u.reg_read(x)
    def a(s,i):
        return s.r([UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_R8,UC_X86_REG_R9][i]) if i<4 else struct.unpack('<Q',s.u.mem_read(s.r(UC_X86_REG_RSP)+8+8*i,8))[0]
    def ret(s,v=0):
        sp=s.r(UC_X86_REG_RSP); s.u.reg_write(UC_X86_REG_RIP,struct.unpack('<Q',s.u.mem_read(sp,8))[0]); s.u.reg_write(UC_X86_REG_RSP,sp+8); s.u.reg_write(UC_X86_REG_RAX,v&(2**64-1))
    def caller(s): return struct.unpack('<Q',s.u.mem_read(s.r(UC_X86_REG_RSP),8))[0]-B
    def cstr(s,p,n=120):
        try: return bytes(s.u.mem_read(p,n)).split(b'\0')[0].decode('latin1')
        except UcError: return None
    def wstr(s,p,n=200):
        try: return bytes(s.u.mem_read(p,n)).decode('utf-16-le','replace').split('\0')[0]
        except UcError: return None
    def new(s,n):
        p=s.h; s.h+=(n+31)&~15; return p
    def obj(s,label,size=0x600):
        p=s.new(size); s.u.mem_write(p,struct.pack('<Q',s.vt)); s.names[p]=label; return p
    def lab(s,p):
        for q,off in ((p,''),(p-0x130,'')): 
            if q in s.names: return s.names[q]
        return hex(p)
    def stub(s,u,addr,size,_): s.st[addr-B]()
    def alloc(s): s.ret(s.new(s.a(0)&0xffffff))
    def nop(s): s.ret(0)
    def flsget(s): s.ret(getattr(s,'fls',0))
    def flsset(s): s.fls=s.a(1); s.ret(1)
    def byname(s): n=s.cstr(s.a(1)) or '?'; s.log.append(('node by name',s.lab(s.a(0)),n)); s.ret(s.child(s.a(0),n,'node '+n))
    def byindex(s): i=s.a(1)&0xffffffff; s.ret(s.child(s.a(0),('n',i),'node %d'%i))
    def ntext(s): s.log.append(('text',f'{s.lab(s.a(0))}#{s.a(1)&0xffffffff}',s.wstr(s.a(2)))); s.ret(0)
    def ncolor(s): s.ret(0)
    def pic(s): s.ret(1)
    def pcolor(s): s.ret(0)
    def newobj(s): p=s.a(0); s.u.mem_write(p,struct.pack('<Q',s.vt)); s.names[p]='obj@%X'%s.caller(); s.ret(p)
    def load(s):
        p=s.a(0); n=s.cstr(s.a(4)); s.names[p]=n; s.log.append(('window',n,s.lab(s.a(3)) if s.a(3) else None,'%X'%s.caller())); s.ret(1)
    def child(s,t,i,make): 
        k=(t,i)
        if k not in s.kids: s.kids[k]=s.obj(make)
        return s.kids[k]
    def ctl(s):
        t,i,st,kd=s.a(0),s.a(1)&0xffffffff,s.a(2)&0xffffffff,s.a(3)&0xffffffff; b=s.child(t,i,f'{s.lab(t)}#{i}'); s.log.append(('button',s.lab(t),i,'style',st,'kind',kd,'%X'%s.caller())); s.ret(b)
    def get(s): t,i=s.a(0),s.a(1)&0xffffffff; s.ret(s.child(t,i,f'{s.lab(t)}#{i}'))
    def sub(s): n=s.cstr(s.a(1)); s.log.append(('subwindow',n,s.lab(s.a(0)),'%X'%s.caller())); s.ret(s.obj(n))
    def attach(s): s.log.append(('put',s.lab(s.a(2)),'on',s.lab(s.a(0)),s.a(1)&0xffffffff)); s.ret(s.a(2))
    def attach2(s): s.log.append(('put2',s.lab(s.a(2)),'on',s.lab(s.a(0)),s.a(1)&0xffffffff)); s.ret(s.a(2))
    def attach3(s): s.log.append(('parent',s.lab(s.a(2)),'on',s.lab(s.a(0)),s.a(1)&0xffffffff)); s.ret(1)
    def _ev(s,who,i,f):
        g=lambda p:struct.unpack('<Q',s.u.mem_read(p,8))[0]
        o=g(f+0x38); vt=g(o) if o else 0; h=g(vt+0x10)-B if vt else 0; code=bytes(s.u.mem_read(B+h,16)) if h else b''
        s.log.append(('click' if i==0x7ffffffe else 'event',s.lab(who),hex(i),'functor %X'%(vt-B if vt else 0),'handler %X'%h))
    def event(s): s._ev(s.a(0)-0x70,s.a(1)&0xffffffff,s.a(2)); s.ret(0)
    def event2(s): s._ev(s.a(0),s.a(1)&0xffffffff,s.a(2)); s.ret(0)
    def msg(s):
        i=s.a(0)&0xffffffff; t=table('msgdata_exce').get(1,i); p=s.new(2*len(t)+2); s.u.mem_write(p,t.encode('utf-16-le')+b'\0\0'); s.ret(p)
    def image(s): s.log.append(('image',hex(s.a(0)),s.a(1)&0xffffffff,s.a(2)&0xffffffff)); s.ret(1)
    def show(s): s.log.append(('show',s.lab(s.a(0)),s.a(1)&0xff)); s.ret(0)
    def nshow(s): s.log.append(('node show',s.lab(s.a(0)),s.a(1)&0xffffffff,s.a(2)&0xff)); s.ret(0)
    def vcall(s,u,addr,size,_):
        k=(addr-TRAP-0x10000)//16*8; o=s.a(0)
        if k==0x1d8: s.log.append(('text',s.lab(o),s.wstr(s.a(1))))
        else: s.vcalls.append((s.lab(o),hex(k)))
        s.ret(0)
    def nullcall(s,u,addr,size,_):
        s.miss[('null call from','%X'%(s.caller()&0xffffffffff))]+=1; s.ret(0)
    def imp(s,u,addr,size,_):
        if not hasattr(s,'heap'): s.heap=IATN.get('HeapAlloc')
        i=(addr-TRAP-0x100000)//16*8+s.iat[0]
        s.ret(s.new(s.a(2)&0xffffff) if i==s.heap else 1 if i==IATN.get('GetProcessHeap') else 0)
    def bad(s,u,ac,addr,size,val,_):
        s.miss[(hex(s.r(UC_X86_REG_RIP)-B),hex(addr))]+=1; s.zero+=1
        if s.zero>400: return False
        try: u.mem_map(addr&~0xffff,0x10000); return True
        except UcError: return False
    def run(s,rva,*args,steps=5_000_000):
        sp=STK-0x8000; s.u.mem_write(sp,struct.pack('<Q',RET)); s.u.reg_write(UC_X86_REG_RSP,sp)
        for x,v in zip((UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_R8,UC_X86_REG_R9),args): s.u.reg_write(x,v)
        s.u.reg_write(UC_X86_REG_GS_BASE,STK-0x100000)
        try: s.u.emu_start(B+rva,RET,timeout=s.limit,count=steps); err=None
        except UcError as e: err=str(e)
        rip=s.r(UC_X86_REG_RIP); return err,('done' if rip==RET else hex(rip-B))
if __name__=='__main__':
    import time; t=time.time(); e=Emu(); st=e.new(0x2000)
    print(e.run(int(sys.argv[1],16),st),round(time.time()-t,2),'s')
    print(len(e.log),'records')
    for l in e.log[:70]: print(l)
    print('...'); [print(l) for l in e.log[-6:]]
    print('other virtual calls',collections.Counter(k for _,k in e.vcalls)); print('missing',list(e.miss.items())[:14])
