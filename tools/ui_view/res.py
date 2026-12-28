"""Original UI files, read only: ScreenLayout layouts, their node rectangles, sprites and the game font (uiview1225)."""
import base64,collections,functools,io,json,math,os,pickle,struct,sys
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[2]; sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import place; place.game()
OUT=Path(os.environ.get('SAN14_LIBRARY_CACHE') or Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'San14GrandLibrary')/'ui_view'   # what is made from the game stays on this computer
from origlib import rdb
from origlib.msg import table
A=rdb.open('ScreenLayout')
# The game folder's index points at the installed mod's bank for some keys. UI_MOD=1 reads what is installed (the mod's screens); otherwise those
# keys are read from the place the bundle recorded for the original entry, so the original's screens never show a mod part.
MOD=os.environ.get('UI_MOD')=='1'
def _bundle():
    p=Path(A.path).parent.parent/'AI_TacticsMod/build/input_package/traits9_layout.json'
    return json.loads(p.read_text(encoding='utf-8-sig')) if p.exists() else dict(records=[],bank_sha256='none')
BUNDLE=_bundle(); SWAPPED={r['ktid']:r for r in BUNDLE['records'] if r['ktid'] in A.by_ktid and (A.by_ktid[r['ktid']][0].bank_file or '').endswith('.bin30')}
@functools.lru_cache(8)
def pristine(k):
    loc=base64.b64decode(SWAPPED[k]['original_entry']).rstrip(b'\0').split(b'\0')[-1].decode(); o,_,s=loc.partition('@'); s,_,b=s.partition('#'); b=b.split('&')[0]
    with open(Path(A.path).parent/('ScreenLayout.rdb.bin'+(str(int(b,16)) if b else '')),'rb') as f: f.seek(int(o,16)); return rdb.decompress_entry(f.read(int(s,16)))
def read(k): return A.read(k) if MOD or k not in SWAPPED else pristine(k)
NAMES={x['name']:int(x['layout'],16) for x in json.loads((ROOT/'docs/orig/ui_layouts.json').read_text(encoding='utf-8'))['layouts']}
def message(i): return table('msgdata_exce').get(1,i)
def _parse(b):
    h,nodes=rdb.parse_lcsk_nodes(b); p=0x4c; sec={}
    while p<len(b):
        k,s=struct.unpack_from('<II',b,p); sec[k]=(p,s); p+=s
    p,s=sec[0]; hs=struct.unpack_from('<I',b,p+0x14)[0]; n=struct.unpack_from('<H',b,p+0x12)[0]
    q=p+hs+8*n; _,c,_=struct.unpack_from('<III',b,q); offs=struct.unpack_from('<%dI'%c,b,q+12); base=q+12+4*c
    tex=[b[base+o+4:base+o+4+struct.unpack_from('<I',b,base+o)[0]].rstrip(b'\0').decode('cp932') for o in offs]
    p,s=sec[1]; nsize,_=struct.unpack_from('<II',b,p+8); st=p+struct.unpack_from('<I',b,p+0x14)[0]; q=st+nsize; tabs={}
    while q<p+s:
        kk,c,sz=struct.unpack_from('<III',b,q)
        if c:
            of=struct.unpack_from('<%dI'%c,b,q+12); ba=q+12+4*c
            tabs[kk]=[b[ba+o:ba+(of[i+1] if i+1<c else sz-12-4*c)] for i,o in enumerate(of)]
        q+=sz
    for x in nodes: x['rec']=b[st:st+x['size']]; st+=x['size']
    return dict(nodes=nodes,tex=tex,tabs=tabs)
def tracks(b):
    """what moves in a layout: {(node, channel): [(frame, value)]}. Channels 0 1 2 place, 3 4 5 turn in degrees, 6 7 scale, 10 alpha. One time line holds every named motion of the file (sections 3 and 4 have their names and frames).
    Section 2 binds a track to a node (12 bytes: track, node, group, channel); the tracks stand in it as well, or in section 9. A key is 8 doubles: frame, .., value at +0x30"""
    p=0x4c; sec={}
    while p+8<=len(b):
        k,s=struct.unpack_from('<II',b,p); sec.setdefault(k,b[p:p+s]); p+=max(s,8)
    out={}; d=sec.get(2)
    if not d: return out
    n,h=struct.unpack_from('<HI',d,0x12); own=9 not in sec
    if n and len(d)<h+(40 if own else 12)*n: return out
    bind=[struct.unpack_from('<IH2B',d,h+(40*i+28 if own else 12*i)) for i in range(n)]
    v,size=(d,40) if own else (sec[9],32); m,h=struct.unpack_from('<HI',v,0x12); q=h+size*m; c=struct.unpack_from('<I',v,q+4)[0]; of=struct.unpack_from('<%dI'%c,v,q+12); at=q+12+4*c
    for i,(t,node,_,ch) in enumerate(bind):
        t=i if own else t
        if t>=c: continue
        z=struct.unpack_from('<I',v,at+of[t])[0]//64; K=[struct.unpack_from('<8d',v,at+of[t]+4+64*j) for j in range(z)]
        if K: out[node,ch]=[(x[0],x[6]) for x in K]
    return out
def at_frame(K,t):   # straight between two keys: the game's own curve bends a little there
    if t<=K[0][0]: return K[0][1]
    for (a,x),(b,y) in zip(K,K[1:]):
        if t<=b: return x+(y-x)*(t-a)/(b-a) if b>a else y
    return K[-1][1]
# windows whose file holds their nodes as they are when shut: the frame their opening motion ('in') ends at. The large picture of 세력 선택 is 1.2 times in the file and 0.95 on the screen, the strip of rulers under it 10 higher (video of the game, uiview1227-48)
REST={'02_03_01_seiryoku_sel_pk_kr_cn':20,'02_21_01_dmode_seiryoku':20,'04_00_02_00_kessai':10,'00_82_08_sum_force':15,'00_82_02_jump_offset_20':16}
def slid(name,i,box):
    """how far node i of a window of REST goes while it opens: what the game's code hung on it when it was made goes along. A number that is no node is the child's own: the node that has its box in the file"""
    if not 0<=i<len(frames(name)): i=next((n for n in range(1,len(frames(name))) if tuple(round(v) for v in rect(name+'~file',n))==tuple(box)),0)
    a,b=rect(name+'~file',i),rect(name,i); return round(b[0]-a[0]),round(b[1]-a[1])
@functools.lru_cache(None)
def layout(name):
    if '~' in name or name in REST:   # name~frame: the layout as its motion has it at that frame; name~file: as the file has it
        rest='~' not in name; name,t=(name,REST[name]) if rest else name.split('~'); L=_file(name)
        if L is None or t=='file': return L
        N=[dict(n) for n in L['nodes']]
        for (i,ch),K in tracks(read(NAMES[name])).items():
            if i>=len(N) or ch not in((0,1,6,7) if rest else (0,1,5,6,7,10)): continue
            v=at_frame(K,float(t)); r=bytearray(N[i]['rec'])
            if ch==10: N[i]['al']=v; continue
            if ch==5: struct.pack_into('<4f',r,0x14,0.,0.,math.sin(math.radians(v)/2),math.cos(math.radians(v)/2))
            else: struct.pack_into('<f',r,{0:8,1:12,6:0x24,7:0x28}[ch],v)
            N[i]['rec']=bytes(r)
            if ch<2: N[i]['xy'[ch]]=v
        return dict(L,nodes=N)
    return _file(name)
@functools.lru_cache(None)
def _file(name):
    """None when the file does not have this layout or keeps its nodes in the older, shorter form (09_01_01_event_list_offset_03)"""
    if name not in NAMES: return None
    L=_parse(read(NAMES[name])); return L if L['nodes'] and all('parent_raw' in x for x in L['nodes']) else None
def shape(name,i):
    """the corners of a drawn shape (node type 8), 40 bytes each as vt+0xD0 gives them: x, y (y up, from the node's pivot), .., colour at +0x24. They stand in section 7 of the layout, 80 bytes each: corner, x, y, .., colour at +0x18, node at +0x34.
    Table 0xB of section 1 holds a pentagon of 60 for every chart, whatever its frame: a pattern, not what is shown (the frames are 45, 58.3 and 99 big, as in section 7)"""
    L=layout(name); r=L['nodes'][i]['rec'] if L else b''
    if len(r)!=0xe4 or r[0x38]!=8: return b''
    b=read(NAMES[name.split('~')[0]]); p=0x4c; out={}
    while p+8<=len(b):
        k,s=struct.unpack_from('<II',b,p)
        if k==7:
            n,h=struct.unpack_from('<HI',b,p+0x12)
            for q in range(p+h,p+h+80*n,80):
                if struct.unpack_from('<I',b,q+0x34)[0]==i: out[struct.unpack_from('<I',b,q)[0]]=b[q+4:q+16]+bytes(24)+b[q+0x18:q+0x1c]
        p+=max(s,8)
    return b''.join(out[c] for c in sorted(out))
@functools.lru_cache(None)
def frames(name):
    """every node: (x,y of its pivot, scale x,y, alpha) from the layout's Root, y down - the origin 92F1B0 uses"""
    L=layout(name); out=[]
    if not L: return out
    for n in L['nodes']:
        r=n['rec']; x,y=struct.unpack_from('<ff',r,8); sx,sy=struct.unpack_from('<ff',r,0x24); al=n.get('al',1.); p=n['parent_raw']
        if p==0xffff: out.append((0.,0.,sx,sy,al)); continue
        a=r[0x31]; w,h=struct.unpack_from('<HH',L['nodes'][p]['rec'],0x2c); x+=((a>>4)-1)*.5*w; y-=((a&15)-1)*.5*h   # which point of the parent the place counts from: 0x11 for 43,767 nodes, another one for 460 - with this all 460 lie inside their parent, without it 252 do not
        q=out[p]; out.append((q[0]+x*q[2],q[1]-y*q[3],q[2]*sx,q[3]*sy,q[4]*al))
    return out
@functools.lru_cache(None)
def turns(name):
    """the nodes that stand turned or mirrored, themselves or with the node they hang on: number -> (2x2 matrix, y down; the pivot from the Root's corner). +0x14..+0x20 of a node is a unit quaternion (all 45,423 nodes of the game's files); rect() gives the place before the turn"""
    L=layout(name); out=[]; T={}
    if not L: return T
    o=_raw(name,0); F=frames(name)
    for n in L['nodes']:
        r=n['rec']; x,y,z,w=struct.unpack_from('<4f',r,0x14); m=(1-2*(y*y+z*z),-2*(x*y-z*w),-2*(x*y+z*w),1-2*(x*x+z*z)); p=n['parent_raw']; i=n['id']
        if p==0xffff: out.append((0.,0.,m)); continue
        a,b,c,d=P=out[p][2]; dx,dy=F[i][0]-F[p][0],F[i][1]-F[p][1]; out.append((out[p][0]+a*dx+b*dy,out[p][1]+c*dx+d*dy,(a*m[0]+b*m[2],a*m[1]+b*m[3],c*m[0]+d*m[2],c*m[1]+d*m[3])))
        if max(abs(u-v) for u,v in zip(out[-1][2],(1,0,0,1)))>1e-4: T[i]=(out[-1][2],out[-1][0]-o[0],out[-1][1]-o[1])
    return T
@functools.lru_cache(None)
def flares(name):
    """pictures of an effect (their names say so) whose motions begin and end at the same strength: node -> how strong while the window stands still, mostly 0"""
    if '~' in name or name not in NAMES: return {}
    K=tracks(read(NAMES[name])); return {n['id']:v[0][1] for n in layout(name)['nodes'] if (v:=K.get((n['id'],10))) and ('_eff' in n['name'] and v[0][1]==v[-1][1] or n['name'].startswith(('focus','forcus','push')) and v[0][1]==0)}   # focus, push: the frame round what the pointer is on or what is pressed
@functools.lru_cache(None)
def dials(name):
    """the halves of a round gauge: node -> (which gauge of the window, its first per cent). Channel 45 of their motion is the angle still hidden, 180 to 0 in 50 frames; the picture opens clockwise from its own top"""
    K={i:min(t for t,_ in v) for (i,c),v in tracks(read(NAMES[name])).items() if c==45 and {z for _,z in v}=={0.,180.}} if name in NAMES else {}; t0=min(K.values(),default=0); a=sorted(i for i in K if K[i]==t0); b=sorted(i for i in K if K[i]!=t0)
    return {**{i:(n,0) for n,i in enumerate(a)},**{i:(n,50) for n,i in enumerate(b)}}
def _raw(name,i):
    r=layout(name)['nodes'][i]['rec']; w,h=struct.unpack_from('<HH',r,0x2c); x,y,sx,sy,_=frames(name)[i]; p=r[0x30]
    return x-(p>>4)*.5*w*sx,y-(p&15)*.5*h*sy,w*sx,h*sy
def rect(name,i):
    """node rectangle from the top left corner of the layout's Root (a Root with a centred pivot starts half its size to the left and up)"""
    if not 0<=i<len(frames(name)): return None
    a,b=_raw(name,i),_raw(name,0); return a[0]-b[0],a[1]-b[1],a[2],a[3]
def _sprites():
    OUT.mkdir(parents=True,exist_ok=True); z=Path(A.path).stat(); p=OUT/('sprites_%s_%d_%d.pkl'%(BUNDLE['bank_sha256'][:8] if MOD else 'original',z.st_size,z.st_mtime))   # made again when the game's index changes
    if p.exists(): return pickle.loads(p.read_bytes())
    with rdb.open('KIDSSystemResource') as k: b=k.read(0x2865e466)
    H=rdb.layout_name_hash; ki=H('LayoutTexturesInfoDataResourceHash'); kt=H('LayoutTexturesRenderStateObjectHash'); pair={}; byid={}
    for off,size,oid,cls in rdb.parse_dok(b)[1]:
        byid[oid]=off
        if cls!=0x79991e79: continue
        d={key:v for key,kind,c,v in rdb.dok_properties(b,off)}; pair[struct.unpack('<I',d[ki][:4])[0]]=struct.unpack('<I',d[kt][:4])[0]
    idx={}; tex={}
    for e in A.entries:
        if e.typeinfo!=0xf20de437 or not e.has_body: continue
        for s in rdb.parse_sprite_table(read(e.ktid)): idx.setdefault(s['name'],[]).append((e.ktid,s))
    for t,v in pair.items():
        if v in A.by_ktid: tex[t]=v
        elif v in byid:
            for key,kind,c,val in rdb.dok_properties(b,byid[v]):
                if kind==5:
                    for w in struct.unpack('<%dI'%c,val):
                        if w in A.by_ktid: tex[t]=w
    p.write_bytes(pickle.dumps((idx,tex))); return idx,tex
IDX,TEX=_sprites()
FMT={0x59:71,0x5b:77,0x5e:95,0x5f:98,0x10:71,0x12:77}
@functools.lru_cache(8)
def _pages(k):
    b=read(k); _,to,cnt=struct.unpack_from('<III',b,8); return b,[to+o for o in struct.unpack_from('<%dI'%cnt,b,to)]
@functools.lru_cache(24)
def _page(k,i):
    b,hs=_pages(k); h=hs[i]; fmt=b[h+1]; w=1<<(b[h+2]&15); hh=1<<(b[h+2]>>4)
    ext=struct.unpack_from('<I',b,h+8)[0] if any(b[h+4:h+8]) else 0; data=h+8+(ext if 0<ext<=0x20 else 0)
    if ext>=0x14: w,hh=struct.unpack_from('<II',b,h+8+0xc)
    if fmt in(1,2):   # 1 keeps blue first (the dialog plate is brown and gold in the game's own picture, not teal); 2 is not used by any sprite
        im=Image.frombytes('RGBA',(w,hh),b[data:data+w*hh*4]); q=im.split(); return Image.merge('RGBA',(q[2],q[1],q[0],q[3])) if fmt==1 else im
    if fmt not in FMT: raise ValueError('texture format %X'%fmt)
    n=max(1,(w+3)//4)*max(1,(hh+3)//4)*(8 if fmt in(0x59,0x10) else 16)
    hd=struct.pack('<4s7I44x',b'DDS ',124,0x1007,hh,w,n,0,1)+struct.pack('<II4s5I',32,4,b'DX10',0,0,0,0,0)+struct.pack('<5I',0x1000,0,0,0,0)+struct.pack('<5I',FMT[fmt],3,0,1,0)
    return Image.open(io.BytesIO(hd+b[data:data+n])).convert('RGBA')
MISSING=collections.Counter()
@functools.lru_cache(4000)
def sprite(name,near=frozenset()):
    if '@' in name:   # letter n of a tactic's name: the letters stand side by side, each a square
        n,k=name.split('@'); im=sprite(n); h=im.height if im else 0; return im and im.crop(((int(k)-1)*h,0,int(k)*h,h))
    c=IDX.get('kr_'+name) or IDX.get(name)
    if not c: MISSING[name]+=1; return None
    k,s=next((x for x in reversed(c) if x[0] in near),c[-1])
    try: im=_page(TEX[k],s['page'])
    except (KeyError,ValueError) as e: MISSING[f'{name}: {e}']+=1; return None
    u=s['uv']; return im.crop((round(min(u[0::2])*im.width),round(min(u[1::2])*im.height),round(max(u[0::2])*im.width),round(max(u[1::2])*im.height)))
@functools.lru_cache(1)
def _font():
    with rdb.open('RRPreview') as r: b=r.read(0xbc32a530)
    return b,struct.unpack_from('<I',b,20)[0],struct.unpack_from('<%dI'%struct.unpack_from('<I',b,28)[0],b,32)
@functools.lru_cache(4000)
def glyph(ch,face=3):
    b,at,o=_font(); o=o[face]; g=struct.unpack_from('<H',b,o+2*min(ord(ch),0xffff))[0]; w,h,l,base,adv,_,_,off=struct.unpack_from('<BBbbBBHI',b,o+0x20000+12*g)
    if not w or not h: return None,l,base,adv
    st=(w+1)//2; px=b[at+off:at+off+st*h]; return Image.frombytes('L',(w,h),bytes(((px[y*st+x//2]>>4) if x%2==0 else px[y*st+x//2]&15)*17 for y in range(h) for x in range(w))),l,base,adv
def text_width(s,size): return sum(glyph(c)[3] for c in s)*size/64
