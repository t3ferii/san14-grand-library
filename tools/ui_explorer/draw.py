"""Draw a scene with the original sprites, nine-slices, button skins and font. Coordinates are the game's 1920x1080, y down."""
import collections,struct
from PIL import Image,ImageChops,ImageDraw
import res
import re
SKINS=['cmn_btn_clm','cmn_btn_clm_pk','cmn_btn_hanyou','cmn_btn_hanyou_defo','cmn_btn_hanyou_l','cmn_btn_hanyou_s','cmn_btn_icon','cmn_btn_list','cmn_btn_tab','cmn_btn_tab_l','cmn_btn_tab_r',
 'cmn_btn_tab_s','cmn_btn_tab_s_l','cmn_btn_tab_s_r','cmn_btn_yesno_pk','cmn_btn_yesno_pk_cn','cmn_btn_pad_win_l_arrow','cmn_btn_pad_win_r_arrow','cmn_btn_radio_l','cmn_btn_radio_c','cmn_btn_radio_r',
 'cmn_btn_radio_s_l','cmn_btn_radio_s_c','cmn_btn_radio_s_r','cmn_btn_fnc','cmn_btn_ft','cmn_btn_ft_cn']   # style number -> skin, answered by the original 856AA0(style) -> vt+0x20
def _preset(k):   # 32E350's table: 48 bytes a number, corner colours A,B,G,R
    import current_image as ci
    r=ci.read(0x1A29E60+48*k,16); return [(r[4*i+3],r[4*i+2],r[4*i+1],r[4*i]) for i in range(4)]
def _pcol(k):   # 32F290's table of picture colours: 16 bytes a number (0..0x46), four corners A,B,G,R; 9322B0(table, node, number) sets it, and node names carry the resting number counted from one (_pc026 = 25)
    import current_image as ci
    r=ci.read(0x1A299F0+16*(k if 0<=k<0x47 else 0),16); return [(r[4*i+3],r[4*i+2],r[4*i+1],r[4*i]) for i in range(4)]
PC=re.compile(r'_pc(\d{3})')
def near(L):   # sprite tables that hold most of this layout's pictures: the same sprite name can exist in several
    c=collections.Counter(k for t in L['tex'] for k,_ in res.IDX.get(t,[])); m=max(c.values(),default=0); return frozenset(k for k,v in c.items() if v==m)|{0xfea5f28c}
def tint(im,cols,alpha):
    c=[sum(q[i] for q in cols)/4 for i in range(4)]
    if min(c)>=254 and alpha>=.999: return im
    f=[c[0]/255,c[1]/255,c[2]/255,c[3]/255*alpha]; return Image.merge('RGBA',[ch.point(lambda v,m=m:int(v*m)) for ch,m in zip(im.split(),f)])
# Node bytes +0x55 (source) and +0x56 (destination) are D3D blend factors, low nibble colour, high nibble alpha: 0 zero, 1 one, 4 source alpha,
# 5 one minus it, 8 destination alpha, 9 one minus it. The game keeps clip shapes in the destination alpha: a clip node writes only there, the
# clipped picture is drawn twice (alpha pass, then colour pass).
def mode(r):
    a,b=(r[0x6d],r[0x6e]) if len(r)==0x2e0 else (r[0x55],r[0x56])   # a nine-slice keeps its own a set further (62 masks say 10 01 there and 44 55 here)
    if r[0x38]==6: return 'skip'                       # a screen filter (Blur), not a picture
    if a==0x44 and b==0x55: return 'over'
    if a&15==0 and b&15==1: return 'clip' if a>>4 in(1,4) or a==0 else 'pass'
    if a&15==8: return 'clipped'
    return 'add' if b&15==1 else 'over'
def mask(img):
    if not hasattr(img,'clip'): img.clip=Image.new('L',img.size,0); img.part=None
    return img.clip
def put(img,im,x,y,w,h,how='over'):
    x,y,w,h=round(x),round(y),round(x+w)-round(x),round(y+h)-round(y)
    if how=='skip' or w<=0 or h<=0 or w>6000 or h>6000: return
    if im.size!=(w,h): im=im.resize((w,h),Image.BILINEAR)
    a,b=max(0,-x),max(0,-y); c,d=min(w,img.width-x),min(h,img.height-y)
    if c<=a or d<=b: return
    im=im.crop((a,b,c,d)); at=(x+a,y+b); box=(*at,at[0]+im.width,at[1]+im.height)
    if how=='clip': mask(img).paste(im.getchannel('A'),at); return
    if how=='pass': img.part=(box,ImageChops.multiply(im.getchannel('A'),mask(img).crop(box))); return
    if how=='clipped':
        m=mask(img).crop(box); p=getattr(img,'part',None)
        im=im.copy(); im.putalpha(p[1] if p and p[0]==box else ImageChops.multiply(im.getchannel('A'),m))
    if how=='add':   # light on a see-through layer: its brightness is its opacity
        r,g,bl,al=im.split(); top=ImageChops.lighter(ImageChops.lighter(r,g),bl); im=Image.merge('RGBA',(*(ImageChops.lighter(ch,ch.point(lambda v:min(255,v+40))) for ch in (r,g,bl)),ImageChops.multiply(top,al)))
    img.alpha_composite(im,at)
CODE=re.compile(r'\^(?:0([789])~([^~]*)~|([0-9A-F]{2})(?:~\d+~)?)')   # colour codes inside a text (154EA0): 00 back to its own, 01-05 a table colour, 07~N~ number N-1, 08 raw (AABBGGRR as in the running game), 09 a picture
def plain(s): return CODE.sub('',s)
def paints(s):
    """the text without its codes, and the table colour number of each letter (None: the text's own)"""
    o=[]; c=None; i=0
    while i<len(s):
        m=CODE.match(s,i)
        if m: c=int(m[2])-1 if m[1]=='7' and m[2].isdigit() else -int.from_bytes((int(m[2])&0xFFFFFFFF).to_bytes(4,'little'),'big')-1 if m[1]=='8' else {'01':0,'02':38,'03':40,'05':39}.get(m[3]) if m[3] else c; i=m.end()
        else: o.append((s[i],c)); i+=1
    return ''.join(a for a,_ in o),[c for a,c in o if a!='\n']
def write(img,s,x,y,w,h,size,cols,align,valign):
    """returns the width the text needs; a line wider than its box is squeezed sideways to fit it, as the game does (measured on two photos)"""
    s,paint=paints(s.replace('\r',''))
    if w>0 and h>=2*size and max(res.text_width(t,size) for t in s.split('\n'))>1.5*w:   # a paragraph in a tall box runs on to the next line
        out,line='',''
        for word in re.findall(r'\S+[^\S\n]*|[^\S\n]+|\n',s):
            if word=='\n': out+=line+'\n'; line=''; continue
            if line and res.text_width(line+word.rstrip(),size)>w: out+=line+'\n'; line=''
            line+=word
        s=out+line
    s=s.split('\n'); at=0; k=size/64; W=[res.text_width(t,size) for t in s]; top=y+(h-size*len(s))/2 if valign==1 else y+h-size*len(s) if valign==2 else y
    full=max(1,round(size)); ramps={}
    def rampof(c):
        if c not in ramps:
            q=cols if c is None else _preset(c) if c>=0 else [tuple((-c-1).to_bytes(4,'big'))]*4; up,dn=[tuple((q[a][i]+q[b][i])//2 for i in range(4)) for a,b in((0,1),(2,3))]; r=Image.new('RGBA',(1,full)); ramps[c]=(r,up[3])
            for v in range(full): r.putpixel((0,v),tuple(round(up[i]+(dn[i]-up[i])*v/max(1,full-1)) for i in range(4)))
        return ramps[c]
    for t,tw in zip(s,W):
        f=min(1,w/tw) if tw>0 and w>0 else 1; tw*=f
        cx=x+(w-tw)/2 if align==1 else x+w-tw if align==2 else x
        for ch in t:
            im,l,base,adv=res.glyph(ch); ramp,al=rampof(paint[at]); at+=1
            if im: m=im.resize((max(1,round(im.width*k*f)),max(1,round(im.height*k))),Image.LANCZOS); g=ramp.resize(m.size); g.putalpha(m.point(lambda v:v*al//255)); put(img,g,cx+l*k*f,top+(64-base)*k,*m.size)
            cx+=adv*k*f
        top+=size
    return max(W)
def _slots(r):   # nine (1.0,1.0,part,used) entries, column by column
    o=r.find(struct.pack('<ff',1.,1.),0x60); s=[]
    while len(s)<9 and o+12<=len(r):
        a,b,i,f=struct.unpack_from('<ffHH',r,o)
        if (a,b)!=(1.,1.): break
        s.append(None if i==0xffff or f!=1 else i); o+=12
    s+=[None]*(9-len(s)); return [s[3*c+row] for row in range(3) for c in range(3)]
FRAME=re.compile(r'mrk_check')
BARS=[{'bar_%d'%b for b in range(5) if b!=a} for a in range(5)]   # the handle of a scroll bar by state, like a button's pictures
STATE=re.compile(r'(?:(?:btn|tab|list|clm)_(?=[0-9](?:_\d{4})?$)|bt(?=[0-9](?:_2)?$))([0-9])')   # a button's pictures by state: 0 is the resting one
def turned(img,im,X,Y,W,H,p,M,at,how):
    """a picture turned about its pivot (p: which point of it, at: where that point is)"""
    w,h=max(1,round(W)),max(1,round(H))
    if w>6000 or h>6000: return
    im=im.convert('RGBA').resize((w,h),Image.BILINEAR); u,v=(p>>4)*.5*W,(p&15)*.5*H; a,b,c,d=M; q=[(a*(x-u)+b*(y-v),c*(x-u)+d*(y-v)) for x,y in((0,0),(W,0),(0,H),(W,H))]; x0,y0=min(z[0] for z in q),min(z[1] for z in q); bw,bh=max(z[0] for z in q)-x0,max(z[1] for z in q)-y0; e=a*d-b*c
    if bw<.5 or bh<.5 or abs(e)<1e-6: return
    n=(max(1,round(bw)),max(1,round(bh))); A,B,C,D=d/e,-b/e,-c/e,a/e; put(img,im.transform(n,Image.AFFINE,(A,B,A*x0+B*y0+u,C,D,C*x0+D*y0+v),Image.BICUBIC),at[0]+x0,at[1]+y0,*n,how)
def wedge(im,deg):   # what a gauge shows of its picture: so many degrees clockwise from the top
    im=im.convert('RGBA'); w,h=im.size; m=Image.new('L',(w*4,h*4)); deg=max(0,min(180,deg))
    if deg>0: ImageDraw.Draw(m).pieslice([-w*4,-h*4,w*8,h*8],-90,-90+deg,fill=255)
    im.putalpha(ImageChops.multiply(im.getchannel('A'),m.resize((w,h),Image.BILINEAR))); return im
def nodes(img,name,ox,oy,hide=(),texts=None,box=None,states=None,report=None,at=None,pics=None,colors=None,pcolors=None,tall=0,wide=0,sizes=None,fill=None,poly=None):
    """at: node number -> what is attached there, drawn at that node's turn; hide: node numbers left out with everything under them; box: a button skin is resized the way 932A20 does it (every node, corners of nine-slices kept)"""
    L=res.layout(name)
    if not L: return
    texts=texts or {}; F=res.frames(name); T4,T5=L['tabs'].get(4,[]),L['tabs'].get(5,[]); nr=near(L); off={}; base=res.rect(name,0); kx=box[0]/base[2] if box and base[2] else 1; ky=box[1]/base[3] if box and base[3] else 1
    T=res.turns(name); flare=res.flares(name); hide=set(hide)|{i for i,a in flare.items() if not a}; dial=res.dials(name) if fill else {}; fill={int(m[0])-1 if (m:=re.findall(r'\d',k)) else 0:v for k,v in (fill or {}).items()}   # gauge_2_ani moves the second gauge
    def part(i):
        if i is None or i>=len(T4): return None,None
        t,u=struct.unpack_from('<H',T4[i],8)[0],struct.unpack_from('<H',T4[i],6)[0]; return (res.sprite(L['tex'][t],nr) if t<len(L['tex']) else None),(struct.unpack_from('<8f',T5[u],4) if u<len(T5) else None)
    def veil(i,im):
        """a part may name a second picture (+0x24, how at +0x26): with 0x103 its alpha lies over the first one, whatever picture the code puts there. 800 places for a face have one: a circle, a soft edge. 0xD (120 places: the bars of a talk, the ring round the six creeds), 0x10D and 3 name a mask as well"""
        if not im or i is None or i>=len(T4) or len(T4[i])<0x28: return im
        t,how=struct.unpack_from('<2H',T4[i],0x24)
        if how not in(0x103,0xD,0x10D,3) or t>=len(L['tex']): return im
        m=res.sprite(L['tex'][t],nr)
        if not m or 'A' not in m.getbands(): return im
        im=im.convert('RGBA'); im=im.resize(m.size) if im.width*4<m.width else im   # a plain colour (4x4) cut to a pattern: the pattern gives the size
        im.putalpha(ImageChops.multiply(im.getchannel('A'),m.getchannel('A').resize(im.size))); return im
    def spot(i,X,Y,W,H,p): return (X+(p>>4)*.5*W,Y+(p&15)*.5*H) if sizes and str(i) in sizes else (ox+T[i][1]*kx,oy+T[i][2]*ky)
    for n in L['nodes']:
        i=n['id']; p=n['parent_raw']; off[i]=(p!=0xffff and off.get(p,False)) or i in hide or ((m:=STATE.match(n['name'])) is not None and (m[1]!=str(states or 0) and (m[0][:3]!='bt'+m[1] or any(q['name']=='bt0' for q in L['nodes'])) or n['name']=='bt0_2')) or name=='cmn_scr_put' and n['name'] in BARS[int(states or 0)]   # bt0_2: the second dress of a row, on the same place
        if at and i in at:
            for f in at.pop(i): f()
        if off[i] or n['size']==88 or n['name'].startswith(('dummy_base_pad','dummy_pad','000_cmn_mask_jump_blur','ktglkids_scl_ofsrender')): continue   # key hints of a game pad; the shape of a blur filter; the place of a picture the game renders at run time
        r=n['rec']; al=F[i][4]*flare.get(i,1.); X,Y,W,H=res.rect(name,i); sx,sy=F[i][2],F[i][3]; rim=box and FRAME.search(n['name']) and name.startswith('cmn_btn_radio'); X,Y,W,H=(ox+X,oy+Y,box[0]-2*X,box[1]-2*Y) if rim else (ox+X*kx,oy+Y*ky,W*kx,H*ky); cols=[tuple(r[0x40+4*k:0x44+4*k]) for k in range(4)]; c=(pcolors or {}).get(i); m=PC.search(n['name'])
        if sizes and not box and (z:=sizes.get(str(i))): X,Y,W,H=ox+z[0],oy+z[1],z[2],z[3]   # the original's code moved or resized it
        if tall and not sizes and name=='cmn_scr_put': Y,H=(Y,H+tall-base[3]) if i==2 else (Y+tall-base[3] if 17<=i<=30 else Y,H)   # the scroll bar is as long as its list: the line stretches, the lower arrow moves
        if wide>0 and not sizes and name=='cmn_slider': X,W=(X,W+wide-base[2]) if i<=3 else (X-91,W) if 4<=i<=15 else (X+wide-base[2],W) if i>=18 else (X,W)   # the bar is as long as its window; the handle of a value not given yet stands at the left end
        if i==13 and box and name in('cmn_btn_clm','cmn_btn_clm_pk'): X-=box[0]*6/52; W*=1.4285   # 2C1360: 932A20 and 932740 on the word of a column head
        if i==16 and box and name=='cmn_btn_list_checkbox': X=ox+((X-ox)/kx-4)*box[0]/48; W=28*box[0]/48   # its body is 48 wide with 4 of shadow on both sides (measured on the city menu's photo: a word of four letters is 99 wide)
        if i==16 and box and name in('cmn_btn_tab','cmn_btn_tab_l','cmn_btn_tab_r'): X,W=ox+18,box[0]-36   # 84F5D0 gives a tab 28 a letter and 36 more; on the photo a tab of five letters is not squeezed
        if n['size'] in(0x90,0x2e0) and (c is not None or m): cols=[tuple(bytes.fromhex(c[1:]))]*4 if isinstance(c,str) else _pcol(c if c is not None else int(m[1])-1)
        elif n['size']==0x90 and r[0x72:0x74]==b'\1\0' and r[0x78:0x7c]!=b'\xff'*4: cols=[tuple(a*b//255 for a,b in zip(q,r[0x78:0x7c])) for q in cols]   # the colour of the picture itself: 32 nodes have one (the dark and the flash of a scene)
        if n['size']==0x90:
            if pics and str(pics.get(i)).startswith('#'): put(img,Image.new('RGBA',(8,8),pics[i]),X,Y,W,H); continue   # a plain field our code paints
            im=res.sprite(pics[i],nr) if pics and i in pics else part(struct.unpack_from('<H',r,0x70)[0])[0]
            if im and n['name'].startswith('dummy') and not(pics and i in pics) and im.convert('RGB').getextrema()==((255,255),)*3: continue   # a white stand-in: the game puts an event picture there
            im=veil(struct.unpack_from('<H',r,0x70)[0],im)
            if im and pics and str(pics.get(i)).startswith('face_') and W>2 and H>2:   # the picture is taller than its frame, the next node: what hangs out is cut off
                z=next((q['id'] for q in L['nodes'][i+1:i+4] if 'prt_face_frame' in q['name']),None)
                if z is not None:
                    a=res.rect(name,z); q=(max(X,ox+a[0]*kx),max(Y,oy+a[1]*ky),min(X+W,ox+(a[0]+a[2])*kx),min(Y+H,oy+(a[1]+a[3])*ky))
                    if q[2]-q[0]>2 and q[3]-q[1]>2: im=im.crop((round((q[0]-X)*im.width/W),round((q[1]-Y)*im.height/H),round((q[2]-X)*im.width/W),round((q[3]-Y)*im.height/H))); X,Y,W,H=q[0],q[1],q[2]-q[0],q[3]-q[1]
            if im and i in dial and dial[i][0] in fill: im=wedge(im,(fill[dial[i][0]]-dial[i][1])*3.6)
            if im and i in T: turned(img,tint(im,cols,al),X,Y,W,H,r[0x30],T[i][0],spot(i,X,Y,W,H,r[0x30]),mode(r))
            elif im: put(img,tint(im,cols,al),X,Y,W,H,mode(r))
        elif n['size']==0x2e0:
            g=[]
            if r[0x1b0:0x1b4]!=b'\xff'*4: cols=[tuple(a*b//255 for a,b in zip(q,r[0x1b0:0x1b4])) for q in cols]   # every slice has a colour of its own too: ten name plates are black
            for k,s in enumerate(_slots(r)):
                im,u=part(s)
                if im and pics and i in pics: im=res.sprite(pics[i],nr) or im   # 931B20 on a nine-slice: another picture, cut the same way (the marks of a state: yellow, red, better, worse)
                if im and u:
                    a,b,c_,d=round(min(u[0::2])*im.width),round(min(u[1::2])*im.height),max(1,round(max(u[0::2])*im.width)),max(1,round(max(u[1::2])*im.height))
                    if k%3==1 and c_<=a: a=min(a,im.width-1); c_=a+1   # a middle cut from one point: that point is stretched
                    if k//3==1 and d<=b: b=min(b,im.height-1); d=b+1
                    im=im.crop((a,b,c_,d))
                if im and u and u[0]>u[2]: im=im.transpose(Image.FLIP_LEFT_RIGHT)   # a corner made of the opposite one, mirrored
                if im and u and u[1]>u[5]: im=im.transpose(Image.FLIP_TOP_BOTTOM)
                g.append(im if im and im.width and im.height else None)
            cw=[max([g[j+3*k].width for k in range(3) if g[j+3*k]] or [0])*sx for j in range(3)]; ch=[max([g[3*k+j].height for j in range(3) if g[3*k+j]] or [0])*sy for k in range(3)]
            ws=[cw[0],max(0,W-cw[0]-cw[2]),cw[2]] if cw[0] or cw[2] else [0,W,0]; hs=[ch[0],max(0,H-ch[0]-ch[2]),ch[2]] if ch[0] or ch[2] else [0,H,0]
            to=(img,X,Y,mode(r)) if i not in T else (Image.new('RGBA',(max(1,min(6000,round(W))),max(1,min(6000,round(H))))),0,0,'over')
            for k in range(3):
                for j in range(3):
                    if g[3*k+j]: put(to[0],tint(g[3*k+j],cols,al),to[1]+sum(ws[:j]),to[2]+sum(hs[:k]),ws[j],hs[k],to[3])
            if i in T: turned(img,to[0],X,Y,W,H,r[0x30],T[i][0],spot(i,X,Y,W,H,r[0x30]),mode(r))
        elif n['size']==0xe4 and r[0x38]==8:   # a drawn shape: the ability pentagon. Corner 1 of six is its middle, the others go round as 0 2 3 5 4. White, or as the file has it (every value at its most): no code gave it a value
            v=(poly or {}).get(str(i)) or (poly or {}).get(i)
            if v and len(v[0])==4 and not all(abs(a-c)<.02 for (a,b),c in zip(v[0],struct.unpack('<'+'f36x'*4,res.shape(name,i)))): pentagon(img,[(X+(r[0x30]>>4)*.5*W+a,Y+(r[0x30]&15)*.5*H-b) for a,b in v[0]],tuple(bytes.fromhex(v[1][0])),al)   # a piece of a line: 678DE0 puts the node's own scale (a tenth in the file) to one
            if v and len(v[0])==6 and v[1][0]!='ffffffff' and any(abs(a-c)>.02 for (a,b),c in zip(v[0],struct.unpack('<'+'f36x'*6,res.shape(name,i)))): pentagon(img,[(X+(r[0x30]>>4)*.5*W+v[0][k][0]*sx*kx,Y+(r[0x30]&15)*.5*H-v[0][k][1]*sy*ky) for k in(0,2,3,5,4)],tuple(bytes.fromhex(v[1][0])),al)
        elif n['size'] in(0xe0,0xe4):
            s=texts.get(i,texts.get('*'))
            if not s: continue
            size=32*struct.unpack_from('<f',r,0x88)[0]*(ky if base[2]>=1900 else 1); k=(colors or {}).get(i) or (colors or {}).get('*'); c=[tuple(bytes.fromhex(k[1:]))]*4 if isinstance(k,str) else _preset(k) if k else [tuple(r[0x78+4*q:0x7c+4*q]) for q in range(4)]
            need=write(img,s,X,Y,W,H,size,[q[:3]+(int(q[3]*al),) for q in c],r[150]>>4,r[150]&15)
            if report is not None: report.append(dict(text=plain(s),node=i,need=round(need),width=round(W),over=need>W+1,box=[round(v) for v in(X,Y,W,H)]))
def pentagon(img,P,c,al):
    x,y=int(min(p[0] for p in P)),int(min(p[1] for p in P)); w,h=int(max(p[0] for p in P))-x+2,int(max(p[1] for p in P))-y+2; m=Image.new('L',(4*w,4*h)); ImageDraw.Draw(m).polygon([(4*(a-x),4*(b-y)) for a,b in P],fill=round(c[3]*al))
    im=Image.new('RGBA',(w,h),c[:3]+(0,)); im.putalpha(m.resize((w,h),Image.BOX)); put(img,im,x,y,w,h)
def ink(skin,state):
    """colour number of a button's word: the state functions of the button class (vtable 5 normal, 6 pointer on it, 7 chosen, 9 off, 10 off with the pointer) set it on the text node by 9314A0"""
    base=8 if skin.startswith('cmn_btn_tab') else 28 if skin in('cmn_btn_hanyou_defo','cmn_btn_hanyou_s','cmn_btn_hanyou_s_check') else 3; return base+min(state,3 if base==8 else 4)
def button(img,b,ox,oy,state=0,report=None):
    st=b.get('style'); skin=b.get('skin') or (SKINS[st] if st is not None and 0<=st<len(SKINS) else None); x,y,w,h=b['box']
    hide=set(b.get('hidden',()))
    if skin in('cmn_btn_list_checkbox','cmn_btn_hanyou_s_check') and not b.get('checked'): hide|={n['id'] for n in (res.layout(skin) or dict(nodes=()))['nodes'] if n['name'].endswith('mrk_check')}
    if (skin or '').startswith('cmn_btn_radio') and state!=2: hide|={n['id'] for n in (res.layout(skin) or dict(nodes=()))['nodes'] if FRAME.search(n['name'])}   # the gold rim is the chosen one's
    if skin in('cmn_btn_clm','cmn_btn_clm_pk'): hide|={14,15,16,17}   # 859C70: word, list mark or cross; the arrows stand on the sorted column
    if skin=='00_02_00_mein_offset_02': hide|={5,6,10,14,18,23}   # its other states (pointed at, pressed, shut), the second copy of the word and the mark of attention (732C60 leaves 5 and 23 out)
    if skin=='02_03_01_seiryoku_sel_offset_00': hide|={6,12,17,21}   # its other states
    if skin=='cmn_btn_list_set': hide|={18,37,39}|(set() if b.get('checked') else {19})   # the portrait shows only with the pointer on the row
    if skin=='cmn_btn_yesno_pk' and not b.get('pics') and b.get('id') in(0x7ffffffd,0x7ffffffe): b=dict(b,pics={16:'000_cmn_txt_decision_'+('kettei' if b['id']==0x7ffffffd else 'modoru')})   # 85EAB0 numbers of decide and back
    if skin=='cmn_btn_yesno_pk': hide|={17,18,21,24} if 17 not in b.get('pics',{}) else {16,18,21,24}   # one word at a time (decide / next); the pad hints are off with a mouse
    if skin=='cmn_btn_yesno_pk' and not b.get('pics') and b.get('id')!=5: hide.add(16)   # its word is chosen at run time (8597B0): no word rather than the file's placeholder
    if skin: nodes(img,skin,ox+x,oy+y,hide=hide,pics=b.get('pics'),pcolors=b.get('pcolors'),texts={**({'*':b['text']} if b.get('text') else {}),**b.get('texts',{})},box=(w,h) if w>0 and h>0 else None,states=state,report=report,colors={'*':ink(skin,int(state or 0)),**({} if state==2 and skin.startswith(('cmn_btn_radio','cmn_btn_tab')) else b.get('colors') or {})})
    for t,(cx,cy,cw,ch,size,al),ink_ in b.get('cells',()):   # texts a list row makes inside itself (871CD0): place relative to the row, alignment 3 left, 4 centre
        need=write(img,t,ox+x+cx,oy+y+cy,cw,ch,size,_preset(ink_),{4:1,5:2}.get(al,0),1)
        if report is not None: report.append(dict(text=t,node=b.get('node'),need=round(need),width=cw,over=need>cw+1,box=[round(v) for v in(ox+x+cx,oy+y+cy,cw,ch)]))
def pane(x,y,w,h,items,buttons=(),name='(descriptor)'):
    """a window that has no layout file (870410): items = ('frame',x,y,w,h) and ('text',x,y,w,h,words[,size,colour number,align]) relative to the window; buttons carry their own box"""
    return dict(layout=name,parent=None,node=None,box=[x,y,w,h],at='',show=1,text=None,texts={},hidden=[],buttons=list(buttons),click=None,id=0,items=list(items))
def frame(img,x,y,w,h):   # the picture 000_cmn_base_dialog_00 that 92DAC0 gives a type 8 item, taken from node 3 of the list window
    n='00_03_00_list_re'; a,b,c,d=res.rect(n,3); _,_,W,H=res.rect(n,0); L=res.layout(n)['nodes']; up={3}; p=L[3]['parent_raw']
    while p!=0xffff: up.add(p); p=L[p]['parent_raw']
    nodes(img,n,x-a*w/c,y-b*h/d,hide={q['id'] for q in L}-up,box=(W*w/c,H*h/d))
def panel(img,o,x,y,report):
    for t,ix,iy,w,h,*q in o['items']:
        if t=='frame': frame(img,x+ix,y+iy,w,h); continue
        if t=='img':   # a window our DLL paints itself
            import own
            put(img,own.picture(q[0]),x+ix,y+iy,w,h); continue
        s,size,col,al=(*q,24,18,'center')[:4] if len(q)<2 else (*q,18,'center')[:4] if len(q)<3 else (*q,'center')[:4]
        need=write(img,s,x+ix,y+iy,w,h,size,_preset(col),dict(left=0,center=1,right=2)[al],1)
        if report is not None: report.append(dict(text=s,node=None,need=round(need),width=round(w),over=need>w+1,box=[x+ix,y+iy,w,h]))
def pressable(objs,i): return bool(objs[i]['buttons'] or objs[i].get('click')) or any(pressable(objs,k) for k in subtree(objs,i) if k!=i)
# Pictures of another phase of the same window: the title keeps its "press a key" page and its menu page in one layout and shows one of them.
# (the click-to-start page and the Chinese logo; the Korean logo is node 35 itself)
PHASE={'02_00_title_pk_cn':{5,8,9,10,35}}
FIRST={3,8,9,10}   # what stands on that first page (step 9 of CTitleState); a press moves it out (title_out) and the menu in (menu_in)
def away(o,q): return q.get('node') not in FIRST if o.get('first') else q.get('node') in PHASE.get(o['layout'],())
OFF={'02_00_title_pk_cn':{34,1,4,7},'07_02_04_01_ikkiuchi_vs':{18,19},'02_03_00_shoki_bg_offset_00':{2},'cmn_map_s_icon':{2,3},'02_03_01_seiryoku_sel_offset_00':{6,12,17,21},'02_03_01_seiryoku_sel_offset_01':{*range(1,30,2)},'02_03_01_seiryoku_sel_offset_01_en':{*range(1,30,2)}}   # pictures the game keeps hidden there: the other language's logo, capture planes, the ring that runs round the chosen place of the small map, the dark and the white flash before a duel, the other states of a ruler's round button and the strip's own samples of the faces
def subtree(objs,i): return [j for j,o in enumerate(objs) if o.get('parent')==i]
def small(o):   # a whole screen shown small inside another one (the event editor's scene)
    r=res.rect(o['layout'],0) if res.layout(o['layout']) else (0,0,0,0); w,h=o['box'][2:]; return r[2]>=1900 and r[3]>=1000 and 300<w<1700 and abs(w/r[2]-h/r[3])<.01
def framed(img,objs,k,o,x,y,report,depth):
    """a portrait shows only inside the frame that stands with it: a frame window beside it, else the frame picture of the row it is on"""
    q=objs[k]; a,b,w,h=q['box']
    if q.get('cut') and depth<90:   # the first row of a list, cut at the top of the list
        t=img.copy(); framed(t,objs,k,dict(o),x,y,report,depth+90); e=max(0,min(img.height,round(y+q['box'][1]+q['cut']))); img.paste(t.crop((0,e,img.width,img.height)),(0,e)); return
    if q.get('clip') and depth<90:   # the last row of a list, cut at the end of the list
        t=img.copy(); framed(t,objs,k,dict(o),x,y,report,depth+90); e=max(0,min(img.height,round(y+q['clip']))); img.paste(t.crop((0,0,img.width,e)),(0,0)); return
    depth%=90
    if q['layout'].startswith('cmn_face_type') and w>0:
        R=[f['box'] for f in objs if f['layout']=='cmn_face_frame' and f['parent']==q['parent']]+[res.rect(o['layout'],n['id']) for n in (res.layout(o['layout']) or dict(nodes=()))['nodes'] if 'face_frame' in n['name']]
        R=[f for f in R if a-9<=f[0]+f[2]/2<=a+w+9 and b-9<=f[1]+f[3]/2<=b+h+9]
        if R:
            c,d,e,f=min(R,key=lambda f:abs(f[0]+f[2]/2-a-w/2)+abs(f[1]+f[3]/2-b-h/2)); box=(max(0,round(x+c)),max(0,round(y+d)),min(img.width,round(x+c+e)),min(img.height,round(y+d+f)))
            if box[0]<box[2] and box[1]<box[3]:
                t=img.copy(); window(t,objs,k,x,y,None,report,depth); img.paste(t.crop(box),box[:2]); return
    window(img,objs,k,x,y,None,report,depth)
def window(img,objs,i=0,ox=0,oy=0,hits=None,report=None,depth=0):
    """draw object i and everything on it; hits collects the pressable rectangles"""
    o=objs[i]; x,y=ox+o['box'][0],oy+o['box'][1]
    if o.get('turn'):   # a window turned about its pivot (877370)
        t=Image.new('RGBA',img.size); p=res.layout(o['layout'])['nodes'][0]['rec'][0x30]; objs=[*objs]; objs[i]=dict(o,turn=0); window(t,objs,i,ox,oy,hits,report,depth); img.alpha_composite(t.rotate(o['turn'],Image.BICUBIC,center=(x+(p>>4)*.5*o['box'][2],y+(p&15)*.5*o['box'][3]))); return
    kids=[k for k in subtree(objs,i) if k!=i]
    over=[k for k in kids if objs[k]['layout']=='09_01_02_message_offset_00' and any(objs[k]['texts'].values())]; over+=[k for q in('09_01_02_00_event_talk_offset_02','09_01_02_message_offset_01') for k in kids if over and objs[k]['layout']==q]; kids=[k for k in kids if k not in over]+over   # what is said (node 3) lies over whoever says it (node 2), the three buttons (node 6) and the sign to go on over that
    def stands(n,x,y,w,h):   # is the part on node n the thing the node is a sample of? One much smaller than the node is only fixed to it (node 0: the whole window): the node stays, the part lies on it
        if n is None or n<0 or str((o.get('pics') or {}).get(n)).startswith('face_'): return False   # a face the code put there is no sample (the card of proposal 4 has its face on node 4)
        r=res.rect(o['layout'],n) if res.layout(o['layout']) and n<len(res.layout(o['layout'])['nodes']) else None
        return n>0 and (not r or (w<=0 or h<=0) and (x==y==0 or abs(x-r[0])<=8 and abs(y-r[1])<=8) or r[2]*r[3]<=3*w*h and w*h<=4*max(r[2]*r[3],1) and (x==y==0 or x<r[0]+r[2]+8 and r[0]<x+w+8 and y<r[1]+r[3]+8 and r[1]<y+h+8))   # and a list numbers its rows 0, 1, 2: those are no nodes
    on={id(q):q['node'] if q not in [objs[k] for k in over] and stands(q['node'],*q['box']) else None for q in [*o['buttons'],*(objs[k] for k in kids)] if q.get('node') is not None}
    if kids and res.layout(o['layout']):   # a part numbered by what it stands for (a formation, a tactic) and not by its node: the sample with its name at its very place is the one it replaces
        N={n['id']:n for n in res.layout(o['layout'])['nodes']}; out=set(o.get('hidden',())); dark=set()   # the game puts a sample out itself when the part comes; one in a group that is out says nothing about the part
        for i,n in N.items():
            if n['parent_raw'] in out or n['parent_raw'] in dark: dark.add(i)
        S=[(i,n['name'],res.rect(o['layout'],i)) for i,n in N.items() if n['size']==0x58 and i>0 and i not in dark]
        for q in (objs[k] for k in kids if objs[k]['box'][2]>0):
            m=[n for n,name,r in S if name.startswith(q['layout']) and all(abs(a-b)<=2 for a,b in zip(q['box'],r))]
            if len(m)==1: on[id(q)]=m[0]
            elif (on.get(id(q)) or 0)>=len(N):   # a number no node has (the second officer of the merits counts on from 286): the first node at its very place, so that what the layout puts over it stays over it
                m=[i for i in sorted(N) if i>0 and all(abs(a-b)<=2 for a,b in zip(q['box'],res.rect(o['layout'],i)))]
                if m: on[id(q)]=m[0]
    hide=(set(o.get('hidden',()))|{on[id(b)] for b in o['buttons'] if on.get(id(b)) is not None and b.get('src')!='preset' and not b.get('self')}|{on[id(objs[k])] for k in kids if on.get(id(objs[k])) is not None}|OFF.get(o['layout'],set()))-({35} if o['layout']=='02_00_title_pk_cn' and not o.get('first') else set())
    at=collections.OrderedDict(); late=[]
    def add(node,f): (at.setdefault(node,[]) if node is not None and node>=0 else late).append(f)
    for b in o['buttons']:
        if b.get('src')=='preset' or b.get('self') or b.get('ghost'): continue   # the layout's own preview picture is already drawn
        if b.get('src')=='record' and not b.get('text') and any(objs[k]['layout']==b.get('skin') and all(abs(p-q)<=1 for p,q in zip(objs[k]['box'],b['box'])) for k in kids): continue   # the press record of a button the code has already made here, with its word
        add(on.get(id(b)),lambda b=b: button(img,b,x,y,b.get('state',0),report))
    if depth<8:
        for k in kids:
            if away(o,objs[k]) or objs[k].get('pile') or (objs[k]['layout']=='cmn_narration' and not objs[k]['texts']) or ('_smes' in objs[k]['layout'] and 'gone' in objs[k] and not any(objs[k]['texts'].values())): continue   # a speech bubble with nothing said
            if objs[k]['layout']=='cmn_ofs_layout': continue   # the board the game keeps off the screen for a picture it copies
            if objs[k].get('show',1) or pressable(objs,k): add(on.get(id(objs[k])),lambda k=k: framed(img,objs,k,o,x,y,report,depth+1))
    if o.get('items') is not None: panel(img,o,x,y,report)
    elif (o['layout'].startswith(('cmn_btn_','00_90_00_calculator_offset_00')) or o.get('fit')) and o['box'][2]>0 and o['box'][3]>0 and not o['buttons'] and not kids:   # a button skin attached as a part: resized and coloured like any button
        button(img,dict(skin=o['layout'],box=[0,0,*o['box'][2:]],text=o.get('text'),texts=o['texts'],pics=o.get('pics') or {},colors=o.get('colors'),pcolors=o.get('pcolors'),hidden=o.get('hidden',()),id=o.get('id')),x,y,int(o.get('state') or 2*(o['layout'].startswith('cmn_btn_tab') and o.get('flags',0)>>7&1)),report)
    elif o['layout']=='cmn_flag_force' and min(z:=((o.get('sizes') or {}).get('0') or o['box'])[2:])>0: nodes(img,o['layout'],x,y,box=z,hide=hide,texts=o['texts'],report=report,at=at,pics=o.get('pics'),colors=o.get('colors'),pcolors=o.get('pcolors'))   # a flag takes the size of the place it is put on (30x39, 34x44), as the file shows it there
    else: nodes(img,o['layout'],x,y,box=o['box'][2:] if min(o['box'][2:])>0 and (o['layout'].startswith(('cmn_face_type','cmn_mrker','02_31_14_event_edit_offset_00','cmn_ani_chara_3parts')) or small(o) or o['layout']=='00_02_00_kyoten_command_cn') else None,hide=hide,texts=o['texts'],states=4 if o['layout']=='02_07_03_offset_movie' and 32 in (o.get('colors') or {}).values() else 2 if o['layout'].startswith('02_03_02_setup_btn_offset_0') and o.get('flags',0)&0x100 else 3 if o['layout']=='cmn_scr_put' and not o.get('flags',4)&4 else None,report=report,at=at,pics=o.get('pics'),colors=o.get('colors'),pcolors=o.get('pcolors'),tall=o['box'][3],wide=o['box'][2],sizes=o.get('sizes'),fill=o.get('fill'),poly=o.get('poly'))
    for f in [f for v in at.values() for f in v]+late: f()
