"""The line over the bottom buttons that says what to do there (cmn_narration in the footer, its node 19). 8A3590(line, message) writes it, and most states and dialogs do that once in the function that makes their window; the table is that function and the message, read from its code.
A number after + is the word for the blank in the message. Where the code asks first, the common case is taken: a new officer and not one of history (5DFA40, 5D93D0, 5D99F0, 5D8240). The diplomacy windows get theirs from their class (slot 77 of the table of functions)."""
import re,struct
import origlib,res
import current_image as ci
MADE={int(a,16):b for a,b in(q.split(':') for q in '''
    4E0B20:2857 4E1AE0:2812 4FD690:2739 4FE300:2734 4FE7A0:2928+23D 4FF310:2929+23D 4FF820:2915+23D 4FFBA0:27ED 4FFDF0:2887
    500940:2892 500C00:2892 501410:28CB 501FC0:28A0 5021C0:28A6 502390:28A5 502640:288F 502A10:288E 502D50:28B1
    503E30:28B1 504340:5F3B 504930:28B1 504F60:28F0 505380:28EA 505A10:27BD 505E20:2739 506AE0:2734 506F20:9C49
    5AF200:5F19 5D0460:2724 5D2060:2847 5D32D0:5F00 5D8240:281B 5D8C80:281C 5D93D0:2818 5D99F0:282B 5DA760:5F36
    5DB4A0:5F32 5DB910:5F26 5DC090:5F29 5DE970:2848 5DF050:2813 5DFA40:2816 5E0190:2815 5E08B0:2917 5E5F50:2850
    5E9650:2850 5EA0A0:28A7 5ED910:28AC 5EEE00:284F 5F0A80:28F3 601920:287D 601D20:2722 602580:2761 602830:27D4
    603550:287C 603950:5F1B 603C40:5F1A 604490:5F18 604C20:28B9 605C60:28CE 606860:2804 6076A0:28B4 607980:28B2
    607C20:28B6 607F00:2910 608490:27E7 608A50:287D 608C30:28CE+304 608E40:2980 609100:2979 609830:2978 627210:27D4
    6F0AC0:57A7 6F1380:5C55 6F1B70:5C4E 6F3810:56CE 6F3FF0:58F7 6F6070:5CDE 6F6790:5869 6F7E30:5835 6F9510:578A
    6FCF80:5978 6FD990:57E6 6FE6A0:5C87 6FED30:5C87 6FF3C0:5837 700110:57AA 7017D0:59B5 7021D0:59C9 702AA0:59A2
    702FE0:59EC 7038A0:5A0C 7041F0:59DB 7046F0:5BF7 707FF0:5BE7 727E50:5809 7284B0:580C 729120:5806 73CF60:5978
    75AE40:593B 75C180:594A 75C2D0:590E 75C790:5916 780AE0:4F16 792BC0:59EB 792F90:314B 7DDD00:567F 838590:28E3
    838C40:2886 88C900:5F02 88CEC0:C965 88D540:5F49 8E4340:5F00 8E7C60:5F37'''.split())}
LISTS={'list_4A8940':'2828','list_4A7660':'2829','list_65A310':'2823','list_65AFC0':'2824','list_65AA40':'2825','list_659570':'2826','list_65B540':'2827','list_513C30':'27EC','list_74C4F0':'5980','list_7537F0':'5835','list_743DD0':'5BFA','list_6D51D0':'57EA','list_6C4960':'575C','list_6C64C0':'5774','list_7461F0':'59A3','list_7461F1':'59A3'}   # these are named after the function that opens them: it calls 51D520(what the list is made from, message), or 2EEF80(the same, the words)
FOOT,LINE='cmn_footer_re_cn','cmn_narration'
# A list that many buttons open gets its line from the button: the function behind it hands the message over (51D520). window, id of the button, the function, the message
PICKS=[('02_04_00_edit_top_new+',6,'512A30','27D3'),('02_04_00_edit_top_new+',24,'5161B0','2864'),('menu_인재',75,'7279D0','5884'),
    ('06_07_06_koyou_cn',3,'74C090','5CDF'),('06_07_08_kousho_cn',2,'74B6B0','5C55'),('state_CStrategyCreditRankupState',2,'74BB20','5C4E'),('06_03_04_shounin_pk',2,'74C760','5A33'),('06_03_07_yobiyose',2,'74B1E0','57A7'),('06_03_06_ido',2,'74CFF0','578B'),
    *((k,6,'749D40','59B9') for k in('06_11_01_shinzen_pk','06_11_02_00_doumei_pk','06_11_06_kougekiyousei_pk','06_11_07_koukan'))]
def picks(D):
    """page.py: the words such a button brings (ln) and the picture of the line (li), which the page lays over the list for as long as it is open"""
    import build,draw; from PIL import Image
    at={d['key']:i for i,d in enumerate(D)}; n=0
    for key,i,f,m in PICKS:
        for d in D:
            if not d['key'].split('#')[0].startswith(key) or d.get('mod'): continue
            for h in d['h']:
                if h['i']!=i or not(h['l'].startswith(('cmn_dlg_officer','cmn_btn_radio_r','02_04_00_','00_02_00_mein_offset_30')) or h['l']=='06_07_07_ronkou_cn'): continue
                if f=='74BB20' and not h['to'] and 'list_8tabs' in at: h.update(g=[at['list_8tabs']],x=0)   # the same tabs and columns as the list of 포상 (1A35030 = 1A350C0)
                if not any(D[t]['key'].startswith('list_') for t in(*h['to'],*h['g'])): continue
                h['ln']=words(None,m); h['li']=f'img/line_{m}.webp'; p=res.OUT/h['li']; n+=1
                if not p.exists(): im=Image.new('RGBA',(1920,48)); o=build.plain(LINE); o.update(texts={4:h['ln']}); draw.window(im,[dict(o,box=[0,8,1920,32])],0,0,0,None,None); im.resize((1280,32),Image.LANCZOS).save(p,quality=90)
    print('buttons that bring a list its line',n)
def words(B,code):
    m,_,w=code.partition('+'); t=re.sub(r'\x1b..|\[.*?\]','',origlib.msg(int(m,16)) or ''); t=t.replace('지력 이상','지력 %d 이상'%struct.unpack('<i',ci.read(0x1A4B570,4))[0]) if m=='57EA' else t;   # 6D51D0 hands it the bound (70)
    return (B.msg(int(w,16)) if w else '')+t
def classes():
    out={}
    for line in res.graph():
        c=line.split('\t')
        try: out[c[0]]=struct.unpack('<Q',ci.read(int(c[1],16)+8,8))[0]-0x140000000
        except (ValueError,IndexError,StopIteration): pass
    return out
def makers(s):
    """the functions that made the screen's windows"""
    for w in s.wins:
        for f in w['fns'] or (): yield int(f,16) if isinstance(f,str) else f
    for r in s.roots:
        if re.fullmatch('[0-9A-Fa-f]+',str(r.get('fn') or '')): yield int(r['fn'],16)
def put(screens,B):
    ENTER=classes(); n=0
    for k,s in screens.items():
        base_key=k.split('#')[0]
        if k.startswith('list_') and not k.startswith('list_sortie') and base_key not in LISTS: continue   # the opener hands a list its line, and most lists have many openers
        foot=next((r for r in s.roots if r['name']==FOOT and not r.get('off')),None)
        if not foot or any(o['layout']==LINE and any(o['texts'].values()) for r in s.roots for o in r['objs']): continue
        base=screens.get(k.split('#')[0],s); F=[ENTER.get(c) for c in (*s.states,*base.states)]+[*makers(s),*makers(base)]; code='5690' if k.startswith('list_sortie') else LISTS.get(base_key) or next((MADE[f] for f in F if f in MADE),None)   # 7CA2B0 opens the officers of the sortie
        if not code: continue
        o=B.plain(LINE); o.update(parent=0,node=19,box=[0,8,1920,32],texts={4:words(B,code)}); foot['objs'].append(o); s.note=o['texts'][4]; n+=1
    print('lines over the bottom buttons',n)
