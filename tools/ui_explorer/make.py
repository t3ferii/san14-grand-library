"""Make the UI explorer (one index.html) from the game on this computer. The game is not started and none of its files is changed.
  make.py                        scenario 57 as the example state
  make.py --scenario 1           another scenario (the number in 0010_KO/scedaexce01.s14)
  make.py --saves                the saves on this computer
  make.py --save svdexceKO05     a saved game as the state (the save is only read)
  --force 2  whom the player is in a new game      --hard 0..4  difficulty      --jobs 2  programs at a time      --again  from the start      --open  show it when done
A run that was broken off goes on where it stopped. Everything is written to <cache>/ui_explorer (SAN14_LIBRARY_CACHE, else %LOCALAPPDATA%/San14GrandLibrary)."""
import argparse,json,os,re,shutil,subprocess,sys,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE=Path(__file__).resolve().parent
def main():
    sys.stdout.reconfigure(encoding='utf-8',errors='replace')
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); a=p.add_argument
    a('--scenario',type=int,default=57); a('--save'); a('--saves',action='store_true'); a('--force',type=int,default=1); a('--hard',type=int,default=0,choices=range(5)); a('--jobs',type=int,default=2); a('--again',action='store_true'); a('--open',action='store_true'); o=p.parse_args()
    if o.save and not re.fullmatch(r'\w+',o.save): p.error('a save is named as --saves lists it')
    if not 1<=o.jobs<=8: p.error('--jobs 1..8')
    if o.saves: return subprocess.run([sys.executable,'-X','utf8',str(HERE/'save.py'),'list'],env={**os.environ,'UI_WORLD':'none'}).returncode
    import place; BASE=place.CACHE/'ui_explorer'; name=o.save or str(o.scenario)+('' if o.force==1 else '_f%d'%o.force)+('' if not o.hard else '_h%d'%o.hard); OUT=BASE/name; t0=time.time()
    import current_image   # noqa: says at once when the unpacked EXE is missing or of another build
    K=json.loads((HERE/'known.json').read_text(encoding='utf-8'))
    ENGINE=('emu.py','res.py','current_image.py','known.json'); USES=dict(scenes=('scene.py',),world=('newgame.py','save.py'),screens=('scene.py','world.py','ground.py'),menus=('scene.py','world.py','ground.py')); PARTS=dict(screens=('world_[0-7].json','rows_*.json','tried.json'))   # a step is done again when one of its files changed; the short steps always
    import hashlib; stamp=lambda what: hashlib.md5(b''.join((HERE/f).read_bytes() for f in(*ENGINE,*USES[what]))+(state() if what in('screens','menus') else b'')).hexdigest()
    state=lambda: hashlib.md5((BASE/'boot'/f'world{name}.bin').read_bytes()).digest()   # another state of the game: the save was written anew
    if o.again and OUT.is_dir(): shutil.rmtree(OUT)
    def run(world,script,*args,seconds=None):
        """one program at low priority; it is started again once when it falls over (world.py goes on where it was)"""
        d=BASE/world; d.mkdir(parents=True,exist_ok=True); log=d/('log_'+'_'.join([script[:-3],*args]).replace('/','')[:60]+'.txt'); env={**os.environ,'UI_WORLD':world,'PYTHONUTF8':'1',**({'UI_SECONDS':str(seconds)} if seconds else {})}
        for _ in range(2):
            with log.open('w',encoding='utf-8') as f: rc=subprocess.run([sys.executable,'-X','utf8',str(HERE/script),*args],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,env=env,creationflags=getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0)).returncode
            if not rc: return
        raise SystemExit(f'{script} {" ".join(args)} 실패. 기록: {log}\n'+'\n'.join(log.read_text(encoding='utf-8',errors='replace').splitlines()[-6:]))
    def step(world,what,jobs):
        """the programs of one step, some at a time"""
        d=BASE/world; mark=d/('done_'+what); d.mkdir(parents=True,exist_ok=True)
        if what in USES and mark.is_file() and mark.read_text()==stamp(what): print('  [있음]',what,flush=True); return
        if what in USES:   # go on with the parts of the same sources only, and only with whole files
            begun=d/('begun_'+what); go=begun.is_file() and begun.read_text()==stamp(what)
            for g in PARTS.get(what,()):
                for f in d.glob(g):
                    try: whole=go and json.loads(f.read_text(encoding='utf-8')) is not None
                    except ValueError: whole=False
                    if not whole: f.unlink()
            begun.write_text(stamp(what))
        t=time.time(); print('  ',what,'...',end='',flush=True)
        with ThreadPoolExecutor(o.jobs) as x: list(x.map(lambda j:run(world,*j[0],**j[1]),jobs))
        what in USES and mark.write_text(stamp(what)); print(' %d초'%(time.time()-t),flush=True)
    def lay(d):
        d.mkdir(parents=True,exist_ok=True); (d/'builders.json').write_text(json.dumps([int(f,16) for f in K['builders']])); (d/'skins.json').write_text(json.dumps(K['skins'])); (d/'stopped.txt').write_text(' '.join(K['stopped']))
    j=lambda *a,**k:(a,k)
    print(name,'->',OUT); lay(BASE/'blank'); lay(OUT); (OUT/'img').mkdir(exist_ok=True)
    step('blank','scenes',[*(j('scene.py','all',str(i),'8') for i in range(8)),j('scene.py','states')])   # every window-making function on blank memory
    if o.save:   # read on top of a new game
        if not (BASE/'boot/world57.bin').is_file(): run('57','newgame.py','57','57')
        run('57','save.py',o.save,name)   # every time: the game may have written the save anew
    else: step(name,'world',[j('newgame.py',str(o.scenario),name,str(o.force),str(o.hard))])
    for f in (BASE/'blank').glob('scenes*.json'): shutil.copy2(f,OUT/f.name)
    step(name,'screens',[j('ground.py','signs'),*(j('world.py','all',str(i),'8') for i in range(8)),j('world.py','rows','0'),j('world.py','rows','1')])   # the same functions on the state of the game: the long step
    slow=sorted({r['f'] for f in OUT.glob('world_[0-7].json') for r in json.loads(f.read_text(encoding='utf-8')) if r['end'].startswith('limit') and r['f'] not in K['stuck']}-set(json.loads((OUT/'tried.json').read_text()) if (OUT/'tried.json').is_file() else ()))
    if slow:   # the limit is clock time: those that ran out of it once more, with more of it
        for f in OUT.glob('some_*.json'): f.unlink()
        step(name,'late',[j('world.py','some',str(i),str(o.jobs),','.join(slow),seconds=150) for i in range(o.jobs)]); run(name,'world.py','join'); (OUT/'tried.json').write_text(json.dumps(slow))
    step(name,'menus',[j('ground.py','menus')]); step(name,'build',[j('build.py')]); step(name,'land',[j('ground.py')]); step(name,'pictures',[j('build.py','paint',str(i),str(o.jobs)) for i in range(o.jobs)]); step(name,'page',[j('page.py')])
    print('다 됨: %d분. 이 파일을 브라우저로 여세요:'%((time.time()-t0)/60)); print(OUT/'index.html')
    if o.open and os.name=='nt': os.startfile(OUT/'index.html')
    return 0
if __name__=='__main__': sys.exit(main())
