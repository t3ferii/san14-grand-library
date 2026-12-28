"""Look at the original's screens without the game: its own layout files, pictures, font and window-building code. Read only.
  cli.py check                                  is everything here (game folder, unpacked EXE, packages)
  cli.py find <part of a name>                  layouts and pictures with that name
  cli.py layout <name> [--png F] [--marks]      the nodes of a layout: number, name, box, parent; --marks draws the numbers
  cli.py sprite <name> --png F                  one picture
  cli.py make <RVA> [--png F] [--json F]        run a window-building function of the EXE: its windows, buttons, words, handlers
       [--button "window,x,y,w,h,style,words"]  put your own button on window number n of that answer (again for more buttons)
Boxes are x y w h in the game's 1920x1080, y down. How to use it: README.md beside this file."""
import argparse,json,os,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; sys.path[:0]=[str(HERE),str(HERE.parents[1]),str(HERE.parent)]
def box(b): return [round(v) for v in b]
def canvas(): from PIL import Image; return Image.new('RGBA',(1920,1080),(52,70,60,255))
def save(im,p): Path(p).parent.mkdir(parents=True,exist_ok=True); im.convert('RGB').save(p); print('그림:',p)
def check():
    bad=0
    for n in('PIL','numpy','unicorn'):
        try: __import__(n); print('있음 ',n)
        except ImportError: bad=1; print('없음 ',n,'-> python -m pip install pillow numpy unicorn')
    try: import origlib.rdb as r; print('있음  게임 자료',Path(r.open('ScreenLayout').path).name)
    except Exception as e: bad=1; print('없음  게임 자료:',e,'-> SAN14_GAME=<게임 폴더>')
    try: import image; print('있음  푼 EXE (빌드 1a4a447d)')
    except SystemExit as e: bad=1; print('없음 ',e)
    return bad
def find(q):
    import res
    for n in sorted(n for n in res.NAMES if q.lower() in n.lower())[:60]: print('layout',n)
    for n in sorted(n for n in res.IDX if q.lower() in n.lower())[:60]: print('sprite',n)
def layout(name,png,marks):
    import res
    L=res.layout(name)
    if not L: raise SystemExit('그런 레이아웃이 없거나 옛 형식입니다. find로 이름을 찾으세요.')
    for n in L['nodes']: print(n['id'],n['name'],box(res.rect(name,n['id'])),'부모',n['parent_raw'] if n['parent_raw']!=0xffff else '-')
    if png:
        import draw; from PIL import ImageDraw
        im=canvas(); _,_,w,h=res.rect(name,0); x,y=(0,0) if w>=1900 else (max(0,(1920-w)//2),max(0,(1080-h)//2)); draw.nodes(im,name,x,y)
        if marks:
            d=ImageDraw.Draw(im)
            for n in L['nodes'][1:]: a,b,c,e=res.rect(name,n['id']); d.rectangle((x+a,y+b,x+a+c,y+b+e),outline=(255,220,0,255)); d.text((x+a+2,y+b+1),str(n['id']),fill=(255,60,60,255))
        save(im,png)
def sprite(name,png):
    import res
    im=res.sprite(name)
    if im is None: raise SystemExit('그런 그림이 없습니다. find로 이름을 찾으세요.')
    print(name,im.size); Path(png).parent.mkdir(parents=True,exist_ok=True); im.save(png); print('그림:',png)
def overlap(a,b): return min(a[0]+a[2],b[0]+b[2])>max(a[0],b[0]) and min(a[1]+a[3],b[1]+b[3])>max(a[1],b[1])
def make(f,png,js,mine=()):
    import scene
    r=scene.build(int(f,16)); O=r['objects']; print('함수',r['f'],'vtable',r['vt'],'끝',r['end'],'창',len(O))
    if r['end']!='done': print('주의: 함수가 끝까지 돌지 않았습니다. 아래는 멈춘 데까지입니다.')
    for i,o in enumerate(O):
        print(f"[{i}] {o['layout']} 위={o['parent']} 노드={o['node']} 자리={box(o['box'])}",'숨김' if not o['show'] else '',{k:v for k,v in o['texts'].items() if v} or '')
        for b in o['buttons']: print('    단추 노드',b['node'],'번호',b['id'],'모양',b['style'],box(b['box']),b['text'] or '','functor/처리',b['click'] or '-')
    for m in mine:
        n,x,y,w,h,st,*t=m.split(',',6); n=int(n); b=dict(node=None,id=0,style=int(st),kind=0,box=[int(x),int(y),int(w),int(h)],text=t[0] if t else '',show=1,pics={},click=None)
        if not 0<=n<len(O): raise SystemExit(f'창 번호는 0~{len(O)-1}입니다.')
        for q in O[n]['buttons']:
            if q['show'] and overlap(q['box'],b['box']): print('겹침: 내 단추',b['box'],'과 원작 단추 노드',q['node'],box(q['box']))
        w0,h0=O[n]['box'][2:]
        if b['box'][0]<0 or b['box'][1]<0 or b['box'][0]+b['box'][2]>w0 or b['box'][1]+b['box'][3]>h0: print('창 밖: 내 단추',b['box'],'창 크기',[w0,h0])
        O[n]['buttons'].append(b); print('내 단추를 얹음: 창',n,O[n]['layout'],b['box'],b['text'])
    if js: Path(js).write_text(json.dumps(r,ensure_ascii=False,indent=1),encoding='utf-8'); print('자료:',js)
    if png:
        import draw; im=canvas()
        for i,o in enumerate(O):
            if o['parent'] is None and o['show']: draw.window(im,O,i)
        save(im,png)
def main():
    for s in(sys.stdout,sys.stderr): s.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); c=p.add_subparsers(dest='c',required=True); c.add_parser('check')
    c.add_parser('find').add_argument('name'); q=c.add_parser('layout'); q.add_argument('name'); q.add_argument('--png'); q.add_argument('--marks',action='store_true')
    q=c.add_parser('sprite'); q.add_argument('name'); q.add_argument('--png',required=True); q=c.add_parser('make'); q.add_argument('rva'); q.add_argument('--png'); q.add_argument('--json'); q.add_argument('--button',action='append',default=[])
    a=p.parse_args()
    try: import place; place.game()
    except ValueError as e: print('게임 폴더를 못 찾았습니다:',e)
    if a.c=='check': return check()
    if a.c=='find': find(a.name)
    elif a.c=='layout': layout(a.name,a.png,a.marks)
    elif a.c=='sprite': sprite(a.name,a.png)
    else: make(a.rva,a.png,a.json,a.button)
if __name__=='__main__': raise SystemExit(main())
