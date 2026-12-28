"""One original window-building function -> one scene: which layouts, buttons, texts and handlers it makes, and where they sit.
The game's own code runs offline (emu.py); only loading, drawing and allocation are answered here. Positions are the game's: a control put on a
node takes the node's rectangle (930640 / 9309C0 -> 92F1B0), everything else keeps what the code wrote with vt+0x78 (+0x20, +0x24)."""
import collections,struct
from unicorn import UC_HOOK_CODE,UcError
from emu import Emu,B,ci,TRAP
import res
_s=next(x for x in ci._sections if x[1]<=0x1345530<x[1]+x[2]); _blob=ci.data[_s[3]:_s[3]+_s[2]]; _ptr=collections.defaultdict(list)
for _i,(_v,) in enumerate(struct.iter_unpack('<Q',_blob[:len(_blob)&~7])):
    if B+0x1000<=_v<B+0x1343000: _ptr[_v-B].append(_s[1]+8*_i)
def _is(r): return _s[1]<=r<_s[1]+len(_blob)-8 and B+0x1000<=struct.unpack_from('<Q',_blob,r-_s[1])[0]<B+0x1343000
def table_of(f):
    for r in _ptr.get(f,[]):
        while _is(r-8): r-=8
        return r
i32=lambda v:(v&0xffffffff)-(1<<32 if v&0x80000000 else 0)
WORD={0:0x2EA,1:0x2EC,2:0x2E6,3:0x2E9,4:0x2E7,9:0x2E7,5:0x2EB,8:0x2EB,6:0x2EF,7:0x2E8,10:0x2ED,11:0x2F1,12:0x2EE,13:0x30D,14:0x30C,15:0x333}   # 8597B0: picture number of a round button's word by kind
def word(k):
    if k not in WORD: return {}
    p=struct.unpack('<Q',ci.read(0x1A8AC20+8*WORD[k],8))[0]; return {17 if k==10 else 16:ci.read(p-B,96).split(b'\0')[0].decode('latin1')}
class SceneEmu(Emu):
    def __init__(s):
        super().__init__(); s.obj_=collections.OrderedDict(); s.ctls={}; s.txt={}; s.clicks={}; s.vis={}; s.nodevis={}; s.color={}; s.pics={}; s.pcol={}; s.word={}; s.st[0x862280]=s.foot; s.u.hook_add(UC_HOOK_CODE,s.stub,begin=B+0x862280,end=B+0x862280)
    def foot(s): s.word[(s.a(0),i32(s.a(1)))]=i32(s.a(2))   # 862280(footer, node, kind): only noted, the original goes on and makes the button
    def q(s,p): return struct.unpack('<Q',s.u.mem_read(p,8))[0]
    def owner(s,p):   # a table (object + 0x130) or the object itself
        return p-0x130 if p-0x130 in s.obj_ or p-0x130 in s.ctls else p
    def place(s,child,table,node):
        o=s.owner(table); n=s.obj_.get(o,{}).get('layout'); r=res.rect(n,node) if n else None
        s.u.mem_write(child+0x80,struct.pack('<iI',i32(node),1))
        if r: s.u.mem_write(child+0x20,struct.pack('<4i',*(int(v) for v in r)))
        return o
    def load(s):
        p=s.a(0); n=s.cstr(s.a(4)); s.names[p]=n; par=s.a(3); x,y=i32(s.a(1)),i32(s.a(2)); f=res.rect(n,0)
        s.obj_[p]=dict(layout=n,parent=par,at='%X'%s.caller(),arg=(x,y))
        s.u.mem_write(p+0x20,struct.pack('<4i',x,y,int(f[2]) if f else 0,int(f[3]) if f else 0)); s.log.append(('window',n)); s.ret(1)
    def ctl(s):
        t,i,st,kd=s.a(0),s.a(1)&0xffffffff,s.a(2)&0xffffffff,s.a(3)&0xffffffff; k=(t,i); new=k not in s.kids
        b=s.child(t,i,'button'); o=s.place(b,t,i); s.ctls[b]=dict(owner=o,node=i32(i),style=st,kind=kd,at='%X'%s.caller()); s.ret(b)
    def attach(s):
        t,i,c=s.a(0),s.a(1)&0xffffffff,s.a(2)
        if c and s.owner(t) not in s.obj_ and s.obj_.get(c,{}).get('parent') in s.obj_: t=s.obj_[c]['parent']+0x130   # the table member was not filled in this blank state: the parent it was loaded under
        if c: s.kids[(t,i)]=c; o=s.place(c,t,i); (s.obj_.get(c) or s.ctls.setdefault(c,dict(style=None,kind=None,at=None))).update(owner=o,node=i32(i))
        s.ret(c)
    attach2=attach
    def attach3(s):
        o,i,c=s.a(0),s.a(1)&0xffffffff,s.a(2)
        if o not in s.obj_ and s.obj_.get(c,{}).get('parent') in s.obj_: o=s.obj_[c]['parent']
        if c in s.obj_: s.obj_[c].update(owner=o,node=i32(i)); s.place(c,o+0x130,i)
        s.ret(1)
    def sub(s):
        n=s.cstr(s.a(1)); p=s.obj(n); s.obj_[p]=dict(layout=n,parent=s.a(0)-0x130,at='%X'%s.caller(),arg=(0,0)); s.names[p]=n; s.ret(p)
    def ntext(s): s.txt[(s.owner(s.a(0)),i32(s.a(1)))]=s.wstr(s.a(2)); s.ret(0)
    def pic(s):   # 931AB0(table, node, picture number): the names are the pointer table 1A8AC20
        i=i32(s.a(2))
        if 0<i<0x1000:
            p=struct.unpack('<Q',ci.read(0x1A8AC20+8*i,8))[0]
            if B<p<B+0x2000000: s.pics[(s.owner(s.a(0)),i32(s.a(1)))]=ci.read(p-B,96).split(b'\0')[0].decode('latin1')
        s.ret(1)
    def pcolor(s): s.pcol[(s.owner(s.a(0)),i32(s.a(1)))]=i32(s.a(2)); s.ret(0)
    def ncolor(s): s.color[(s.owner(s.a(0)),i32(s.a(1)))]=i32(s.a(2)); s.ret(0)
    def _ev(s,who,i,f):
        try:
            o=s.q(f+0x38); vt=s.q(o) if o else 0
            if vt: s.clicks.setdefault(who,{})[i]=(vt-B,s.q(vt+0x10)-B)
        except UcError: pass
    def show(s): s.vis[s.a(0)]=s.a(1)&0xff; s.ret(0)
    def nshow(s): s.nodevis[(s.owner(s.a(0)),i32(s.a(1)))]=s.a(2)&0xff; s.ret(0)
    def vcall(s,u,addr,size,_):
        k=(addr-TRAP-0x10000)//16*8; o=s.a(0)
        if k==0x1d8: s.txt[(o,None)]=s.wstr(s.a(1))
        elif k==0x78 and o: u.mem_write(o+0x20,struct.pack('<2i',i32(s.a(1)),i32(s.a(2))))
        elif k==0x80 and o: u.mem_write(o+0x20,bytes(u.mem_read(s.a(1),8)))
        s.ret(0)
    def scene(s):
        ids={p:n for n,p in enumerate(s.obj_)}; O=[]
        def up(p):   # the nearest enclosing loaded layout: the passed parent or the object it was put on
            for q in (p,p-0x130): 
                if q in ids: return ids[q]
            return None
        for p,d in s.obj_.items():
            x,y,w,h=struct.unpack('<4i',s.u.mem_read(p+0x20,16)); par=up(d['owner']) if 'owner' in d else up(d['parent']) if d['parent'] else None
            O.append(dict(layout=d['layout'],parent=par,node=d.get('node'),box=[x,y,w,h],at=d['at'],show=s.vis.get(p,1),text=s.txt.get((p,None)),
                texts={k[1]:v for k,v in s.txt.items() if k[0]==p and k[1] is not None},pics={k[1]:v for k,v in s.pics.items() if k[0]==p},pcolors={k[1]:v for k,v in s.pcol.items() if k[0]==p},colors={k[1]:v for k,v in s.color.items() if k[0]==p},hidden=[k[1] for k,v in s.nodevis.items() if k[0]==p and not v],buttons=[],
                click=['%X'%v for v in s.clicks[p][0x7ffffffe]] if 0x7ffffffe in s.clicks.get(p,{}) else None,id=i32(struct.unpack('<I',s.u.mem_read(p+0x80,4))[0])))
        for p,d in s.ctls.items():
            o=ids.get(d.get('owner'))
            if o is None: continue
            x,y,w,h=struct.unpack('<4i',s.u.mem_read(p+0x20,16)); c=s.clicks.get(p,{})
            O[o]['buttons'].append(dict(node=d['node'],id=i32(struct.unpack('<I',s.u.mem_read(p+0x80,4))[0]),style=d['style'],kind=d['kind'],box=[x,y,w,h],text=s.txt.get((p,None)),show=s.vis.get(p,1),pics={**word(s.word.get((d.get('owner'),d['node']))),**{k[1]:v for k,v in s.pics.items() if k[0]==p}},pcolors={k[1]:v for k,v in s.pcol.items() if k[0]==p},hidden=[k[1] for k,v in s.nodevis.items() if k[0]==p and not v],texts={k[1]:v for k,v in s.txt.items() if k[0]==p and k[1] is not None},
                click=['%X'%v for v in c[0x7ffffffe]] if 0x7ffffffe in c else None))
        return O
def build(f):
    e=SceneEmu(); this=e.new(0x3000); vt=table_of(f); e.u.mem_write(this,struct.pack('<Q',B+vt if vt else e.vt)); par=e.obj('parent',0x3000)
    err,end=e.run(f,this,par,0,0); return dict(f='%X'%f,vt='%X'%vt if vt else None,end=end,objects=e.scene())
if __name__=='__main__':
    import sys,time,json
    if sys.argv[1] in('all','states'):   # all <part> <parts>: every function seen loading a window; states: the entry function of every screen state not in that list
        fs=json.loads((res.OUT/'builders.json').read_text())
        if sys.argv[1]=='all': part,parts=int(sys.argv[2]),int(sys.argv[3]); fs=fs[part::parts]
        else: import ui_record,current_image; part='_states'; fs=sorted({e for _,e in ui_record.states(res.LIB,current_image.read)}-set(fs))
        t0=time.time(); out=[]
        for f in fs:
            if time.time()-t0>170: break
            try: out.append(build(f))
            except Exception as x: out.append(dict(f='%X'%f,vt=None,end=repr(x)[:80],objects=[]))
        (res.OUT/f'scenes{part}.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8'); print(part,len(out),'of',len(fs),round(time.time()-t0),'s')
    else:
        t=time.time(); r=build(int(sys.argv[1],16)); print(r['end'],round(time.time()-t,2))
        for n,o in enumerate(r['objects']): print(n,o['layout'],'<',o['parent'],o['node'],o['box'],o['texts'],[(b['node'],b['id'],b['style'],b['text'],b['box'],b['click']) for b in o['buttons']][:9])
