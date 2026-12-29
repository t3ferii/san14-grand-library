"""Press the original's windows from a command line, for Claude.
  cli.py press [button text or screen title ...] [--png out.png]   start at the title (or --from <screen>) and press in order
                              a button with no word: the title of the screen it opens, or @x,y (1920x1080); 닫기 goes back
  --mod                                                             the same screens with our mod's buttons and windows
  cli.py find <text>          screens and buttons with that text
  cli.py map <place|x,z> [4|5|6] --png out.png                     the land of the strategy screen from there, at that step of the wheel, and the castles in sight
Every answer lists the buttons of the screen that is open, their 1920x1080 boxes, and where each fact comes from."""
import json,sys
from PIL import Image
sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent)); import page,res
D=json.loads((res.OUT/'data.js').read_text(encoding='utf-8')[len('const D='):-1])
def big(s): return s['key']!='hud' and any(w['b'][2]>=1900 and w['b'][3]>=1000 for w in s['win'])
def at(q): return next((i for i,s in enumerate(D) if q in(s['t'],s['key'])),None)
def on(i): return D[i].get('m',i) if MOD else i
def show(st,png):
    s=D[st[-1]]; print('화면:',' > '.join(D[i]['t'] for i in st)); print('  기록',s['seen'],'번' if s['seen'] else '번 (기록과 대조 안 됨)','| 상태',s['st'] or '-','| 창',[(w['n'],w['b'],w['p']) for w in s['win']][:6])
    for h in s['h']:
        if h['t'] or h['k'] or h['to'] or h['g'] or h.get('kd'): print('  -',h['t'] or '(이름 없음)',h['b'],h['l'],'node',h['n'],'id',h['i'],{'scene':'코드 실행','record':'기록 상자','table':'조사 표','preset':'화면 자료','mod':'우리 모드','code':'원작 코드'}[h['s']],'->',[D[i]['t'] for i in h['to']] or ([D[i]['t']+' (기록과 대조 안 됨)' for i in h['g']] or ('닫기' if h['x'] else '창을 엶(여기에서는 잇지 않음): '+h['nt'] if h.get('op') else '새 화면 없음: '+h['nt'] if h.get('nt') else '새 화면 없음' if h['k'] else '모름')),h['f'])
    if s.get('z'): print('  설명:',s['z'])
    for i,n in s['map']: print('  - 지도에서 누르기 ->',D[i]['t'],n,'번')
    for o in s['over']: print('  글자가 칸에 맞춰 가로로 눌림: %d%%'%round(100*o['width']/o['need']),o['text'][:40],o['box'])
    if png:
        a=max([k for k,i in enumerate(st) if big(D[i])] or [0]); W=Image.new('RGBA',(1280,720),(52,70,60,255))
        for i in st[a:]:
            if D[i].get('gr'): W.alpha_composite(Image.open(res.OUT/D[i]['gr']).convert('RGBA'))   # the land and the castles
            im=Image.open(res.OUT/D[i]['img']).convert('RGBA'); W.alpha_composite(im)
        W.convert('RGB').save(png); print('  그림:',png)
def hit(s,q):   # @x,y: the smallest box under the point; else the button that opens the screen called q
    if q[0]=='@':
        x,y=map(int,q[1:].split(',')); return min((h for h in s['h'] if h['b'][0]<=x<h['b'][0]+h['b'][2] and h['b'][1]<=y<h['b'][1]+h['b'][3]),key=lambda h:1e6 if h.get('cs') else h['b'][2]*h['b'][3],default=None)
    return next((h for h in s['h'] if any(D[i]['t']==q for i in h['to']+h['g'])),None)
MOD=False
def main(a):
    global MOD
    MOD='--mod' in a; a=[x for x in a if x!='--mod']
    png=a[a.index('--png')+1] if '--png' in a else None; start=a[a.index('--from')+1] if '--from' in a else '시작 화면'
    for f in('--png','--from'):
        if f in a: i=a.index(f); del a[i:i+2]
    if a[:1]==['find']:
        for i,s in enumerate(D):
            if a[1] in s['t'] or a[1] in s['key']: print('화면',s['t'],'|',s['key'],'| 기록',s['seen'])
            for h in s['h']:
                if a[1] in h['t']: print('단추',h['t'],h['b'],'화면',s['t'])
        return 0
    if a[:1]==['map']:
        import ground; S=json.loads((res.OUT/'map.json').read_text(encoding='utf-8'))['signs']; q=next((s for s in S if s['name']==a[1]),None); p=(q['x'],q['z']) if q else tuple(map(float,a[1].split(','))) if ',' in a[1] else None
        if not p: print('그런 거점 없음:',a[1],'|',' '.join(s['name'] for s in S)); return 1
        for s in ground.picture(*p,int(a[2]) if len(a)>2 else 4,png or res.OUT/'map.png'): print('  -',s['name'],s['b'],s['state'])
        print('  그림:',png or res.OUT/'map.png'); return 0
    st=[on(at(start))]
    for q in a[1:]:
        s=D[st[-1]]
        h=next((h for h in s['h'] if h['t']==q and (h['to'] or h['g'])),None) or next((h for h in s['h'] if h['t']==q),None) or hit(s,q)
        if q=='닫기':
            if len(st)>1: st.pop()
            continue
        if h and h['s']!='mod' and (h['to'] or h['g'] or h['x']): st=[on(i) for i in page.step(D,st,h)]; continue
        if h and h['x'] and not h['to']:
            if len(st)>1: st.pop()
            continue
        t=(h['to'] or h['g'])[:1] if h else [i for i,_ in s['map'] if D[i]['t']==q][:1]
        if not t: print('열리지 않음:',q,'화면',s['t'],'단추는 있음' if h else '그런 단추 없음'); show(st,png); return 1
        n=on(t[0])
        if D[n]['key'].split('#tab')[0]==D[st[-1]]['key'].split('#tab')[0]: st.pop()   # another tab of the same window
        st.append(n)
    show(st,png); return 0
if __name__=='__main__': sys.exit(main(sys.argv[1:]) if len(sys.argv)>1 else print(__doc__))
