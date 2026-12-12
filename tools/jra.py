# JRA公式サイト（www.jra.go.jp）から出馬表を読み、scrape.pre と同じ形に直す。
# netkeiba に接続できないとき（403 など）の予備の情報源。race_id は netkeiba と同じ12桁（年+場+回+日+R）。
import re,html,os,time,urllib.request,urllib.parse
C=os.environ.get('KEIBA_CACHE','/tmp/keiba-cache'); os.makedirs(C,exist_ok=True)
BASE='https://www.jra.go.jp/JRADB/accessD.html'
T=lambda x:' '.join(html.unescape(re.sub(r'<[^>]+>',' ',x)).split())
VEN={'01':'札幌','02':'函館','03':'福島','04':'新潟','05':'東京','06':'中山','07':'中京','08':'京都','09':'阪神','10':'小倉'}

def post(cname,key=None,fresh=False,url=None):
    p=f'{C}/jra_{key}' if key else None
    if p and not fresh and os.path.exists(p): return open(p,encoding='utf-8').read()
    import subprocess
    b=None
    for i in range(3):
        r=subprocess.run(['curl','-s','-f','-X','POST','--data-urlencode',f'cname={cname}',url or BASE],capture_output=True,timeout=60)
        if r.returncode==0 and r.stdout: b=r.stdout; break
        time.sleep(2*(i+1))
    if b is None: return ''
    s=b.decode('cp932','ignore')
    if p: open(p,'w',encoding='utf-8').write(s)
    time.sleep(0.3); return s

def cnames(date):
    """その日の各レースの出馬表 CNAME を {race_id: cname} で返す"""
    d=date.replace('-','')
    top=post('pw01dli00/F3')
    out={}
    for rl in sorted(set(re.findall(r'pw01drl00\d{10}'+d+r'/[0-9A-F]{2}',top))):
        s=post(rl)
        for c in set(re.findall(r'pw01dde(\d{2})(\d{2})(\d{4})(\d{2})(\d{2})(\d{2})'+d+r'/[0-9A-F]{2}',s)):
            pass
        for m in re.finditer(r'(pw01dde\d{2}(\d{2})(\d{4})(\d{2})(\d{2})(\d{2})'+d+r'/[0-9A-F]{2})',s):
            c,ven,yr,kai,day,R=m.groups()
            out[f'{yr}{ven}{kai}{day}{R}']=c
    return out

def jshort(n):
    """JRAの騎手名（姓 名）を netkeiba 風の短い名前に"""
    n=n.strip()
    if 'ルメール' in n: return 'ルメール'
    p=n.split()
    if len(p)<2: return n.replace('　','')
    sur,giv=p[0],p[1]
    if sur=='武' and giv=='豊': return '武豊'
    if sur in('岩田','横山','鮫島','吉田','柴田','田中','小林','松本','西村','藤田','佐藤','石川') and giv: return sur+giv[0]
    return sur

def _past(td,prev_w):
    if 'date_line' not in td: return None,None
    g=lambda c: T(m.group(1)) if (m:=re.search(r'class="'+c+r'"[^>]*>(.*?)</(?:div|p|span)>',td,re.S)) else ''
    dt=re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日',td)
    if not dt: return None,None
    rc=g('rc'); nm=T(re.search(r'class="race_line">(.*?)</div>\s*</div>',td,re.S).group(1)) if 'race_line' in td else ''
    place=re.search(r'class="place">(.*?)<span',td,re.S); place=T(place.group(1)) if place else ''
    mx=re.search(r'class="max">(\d+)',td); gate=re.search(r'class="gate">(\d+)',td); pop=re.search(r'class="pop">(\d+)',td)
    jk=g('jockey'); kin=re.search(r'class="info_line1">.*?class="weight">([\d.]+)',td,re.S)
    dist=re.search(r'class="dist">(\d+)(芝|ダ|障)',td); tm=re.search(r'class="time">([\d:.]+)',td)
    cond=g('condition'); hw=re.search(r'class="h_weight">(\d+)',td)
    corners=re.findall(r'<li title="\d+コーナー通過順位">(\d+)</li>',td)
    f3=re.search(r'3F ([\d.]+)',td)
    fin=re.search(r'class="fin">(.*?)<span class="time">\(([-\d.]+)\)',td,re.S)
    w=int(hw.group(1)) if hw else None
    wd=(w-prev_w) if (w and prev_w) else 0
    diff=''
    if fin:
        dv=fin.group(2);
        if place=='1' and not dv.startswith('-'): dv='-'+dv
        diff=f"{T(fin.group(1))} ({dv})"
    s=(f"{dt[1]}.{int(dt[2]):02d}.{int(dt[3]):02d} {rc} {place or '中'} {nm} "
       f"{(dist.group(2)+dist.group(1)) if dist else ''} {tm.group(1) if tm else ''} {cond} "
       f"{mx.group(1) if mx else ''}頭 {gate.group(1) if gate else ''}番 {pop.group(1) if pop else ''}人 {jk} {kin.group(1) if kin else ''} "
       f"{'-'.join(corners) if corners else '0'} ({f3.group(1) if f3 else '00.0'}) {w or ''}({wd:+d}) {diff}")
    return ' '.join(s.split()),w

_TID=None
def tid_of(trainer):
    global _TID
    if _TID is None:
        import json
        try: d=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'trainers.json')))['trainers']
        except Exception: d={}
        _TID={v['name'].split(' ')[-1]:k for k,v in d.items()}
    n=re.sub(r'\s|\(.*?\)|（.*?）','',trainer)
    return _TID.get(n,'')
def pre(rid,date=None,cname=None,fresh=True):
    """scrape.pre と同じ形 {name,d1,d2,horses:[{tid,name,hid,waku,uma,info,jockey,rest,past,breeder,trainer}]}"""
    if not cname:
        d=date or ''
        cname=cnames(d).get(rid) if d else None
    if not cname: return dict(name='',d1='',d2='',horses=[])
    s=post(cname,f'shu{rid}',fresh=fresh)
    hd=re.search(r'class="race_header">(.*?)class="race_title"',s,re.S); head=T(hd.group(1)) if hd else ''
    rt=re.search(r'<div class="type">(.*?)<div class="cell course">',s,re.S); title=T(rt.group(1)) if rt else ''
    nm=re.search(r'class="race_name">(.*?)<(?:span|/span)',s,re.S); name=T(nm.group(1)) if nm else ''
    gr=re.search(r'class="race_name">[^<]*<span class="grade_icon[^"]*"[^>]*><img[^>]*alt="([^"]+)"',s)
    if gr:
        g=html.unescape(gr.group(1)).replace('Ⅲ','3').replace('Ⅱ','2').replace('Ⅰ','1')
        if g.startswith('G'): name=f"{name}({g})"
    if title and name and '歳' not in name and re.search(r'(\d勝クラス|オープン)',title):
        cl=re.search(r'(\d勝クラス|オープン)',title).group(1)
        if not gr: name=f"{name}({'OP' if cl=='オープン' else cl})"
    cs=re.search(r'コース：\s*([\d,]+)\s*メートル\s*（(芝|ダート|障害)',T(s))
    surf={'芝':'芝','ダート':'ダ','障害':'障'}[cs.group(2)] if cs else ''
    dist=cs.group(1).replace(',','') if cs else ''
    tm=re.search(r'発走時刻：\s*(\d+)時(\d+)分',head)
    goings=re.search(r'天候\s*(\S+)\s*(芝|ダート)\s*(\S+)',head)
    d1=f"{tm.group(1)}:{tm.group(2)}発走 / {surf}{dist}m" if tm else f"{surf}{dist}m"
    if goings: d1+=f" / 天候:{goings.group(1)} / 馬場:{goings.group(3)}"
    kd=re.search(r'(\d+)回(\S+?)(\d+)日',head)
    d2=f"{kd.group(1)}回 {kd.group(2)} {kd.group(3)}日目 {title}" if kd else title
    horses=[]
    body=s[s.find('id="syutsuba"'):]
    for tr in re.findall(r'<tr>\s*<td class="waku">.*?</tr>',body,re.S):
        waku=re.search(r'waku/(\d)\.png',tr); uma=re.search(r'<td class="num">(\d+)',tr)
        hn=re.search(r'class="name">(?:<span class="horse_icon">.*?</span>)?<a href="[^"]*CNAME=pw01dud\d{2}(\d+)/[^"]*">([^<]+)</a>',tr)
        w=re.search(r'class="cell weight">(\d+)kg<span class="transition">\(([-+]?\d+|初出走)\)',tr)
        br=re.search(r'class="breeder">(.*?)</p>',tr,re.S); tr_=re.search(r'class="trainer">(.*?)</p>',tr,re.S)
        sire=re.search(r'class="sire"><span>父：</span>([^<]+)',tr); mare=re.search(r'class="mare"><span>母：</span>([^<]+)',tr)
        bms=re.search(r'母の父：([^)）<]+)',tr)
        age=re.search(r'class="age">([^<]+)',tr); kin=re.search(r'<p class="weight">\s*([\d.]+)',tr)
        jk=re.search(r'<p class="jockey">(.*?)</p>',tr,re.S)
        head=tr.split('race_line')[0]; cancel='取消' in head or '除外' in head   # 近走欄の「取消」は数えない
        pasts=[]; ws=[]
        tds=re.findall(r'<td class="past p\d[^"]*"[^>]*>(.*?)</td>',tr,re.S)
        # 古い順に体重差を計算する
        raw=[]
        prev=None
        for td in reversed(tds):
            p,wv=_past(td,prev)
            if p: raw.append(p); prev=wv or prev
        pasts=list(reversed(raw))
        # 脚質を前走までの通過順位から推定（逃・先・差・追）
        style=''
        fr=[]
        for p in pasts[:4]:
            m=re.search(r' (\d+)頭 .*? ([\d\-]+) \(',p)
            if m and m.group(2)!='0': fr.append(int(m.group(2).split('-')[0])/max(1,int(m.group(1))))
        if fr:
            a=sum(fr)/len(fr); style='逃' if a<=0.12 else '先' if a<=0.35 else '差' if a<=0.7 else '追'
        trainer=T(tr_.group(1)) if tr_ else ''
        info=f"{T(sire.group(1)) if sire else ''} {T(hn.group(2)) if hn else ''} {T(mare.group(1)) if mare else ''} ({T(bms.group(1)) if bms else ''}) {trainer} {style} "
        info+=f"{w.group(1)}kg ({w.group(2).replace('初出走','前計不')})" if w else '---.-'
        jname=T(jk.group(1)) if jk else ''
        horses.append(dict(tid=tid_of(trainer),name=T(hn.group(2)) if hn else '',hid=hn.group(1) if hn else '',waku=waku.group(1) if waku else '',
            uma=uma.group(1) if uma else '',info=' '.join(info.split()),
            jockey=f"{T(age.group(1)).replace('/','') if age else ''} {jshort(jname)} {kin.group(1) if kin else ''}",
            rest='',past=pasts[:5],breeder=T(br.group(1)) if br else '',trainer=trainer,cancel=cancel))
    return dict(name=name,d1=d1,d2=d2,horses=horses,src='jra')

SBASE='https://www.jra.go.jp/JRADB/accessS.html'
def rcnames(date):
    """その日の確定したレースの結果ページ CNAME を {race_id: cname} で返す"""
    d=date.replace('-','')
    top=post('pw01sli00/AF',url=SBASE); out={}
    for rl in sorted(set(re.findall(r'pw01srl\d{12}'+d+r'/[0-9A-F]{2}',top))):
        s=post(rl,url=SBASE)
        for m in re.finditer(r'(pw01sde\d{2}(\d{2})(\d{4})(\d{2})(\d{2})(\d{2})'+d+r'/[0-9A-F]{2})',s):
            c,ven,yr,kai,day,R=m.groups(); out[f'{yr}{ven}{kai}{day}{R}']=c
    return out
PAYK={'win':'Tansho','place':'Fukusho','umaren':'Umaren','wide':'Wide','trio':'Fuku3','wakuren':'Wakuren','umatan':'Umatan','tierce':'Tan3'}
def result(rid,cname):
    """結果ページを読み、{rows:[{rank,waku,uma,name,jockey,nin,odds,agari,pas,c4}], pay:{Tansho:{nums,pay},...}, surf, n}。未確定なら None"""
    s=post(cname,url=SBASE)
    tb=re.search(r'<tbody>(.*?)</tbody>',s[s.find('class="place">着順'):],re.S)
    if not tb: return None
    rows=[]
    for tr in re.findall(r'<tr>(.*?)</tr>',tb.group(1),re.S):
        g=lambda c:T(m.group(1)) if (m:=re.search(r'<td class="'+c+r'">(.*?)</td>',tr,re.S)) else ''
        w=re.search(r'waku/(\d)\.png',tr); cs=re.findall(r'通過順位">(\d+)</li>',tr)
        rows.append(dict(rank=g('place'),waku=w.group(1) if w else '',uma=g('num'),name=g('horse'),jockey=g('jockey'),nin=g('pop'),odds='',
            agari=g('f_time'),pas='-'.join(cs),c4=int(cs[-1]) if cs else None,wt=g('h_weight')))
    if not rows or not rows[0]['rank'].isdigit(): return None
    pay={}
    ra=s[s.find('refund_area'):]
    for k,body in re.findall(r'<li class="(\w+)">\s*<dl>(.*?)</dl>',ra,re.S):
        nums=[];pays=[]
        for n,y in re.findall(r'<div class="num"[^>]*>([\d\-]+)</div>\s*<div class="yen"[^>]*>([\d,]+)',body):
            nums+=n.split('-'); pays.append(int(y.replace(',','')))
        if k in PAYK: pay[PAYK[k]]=dict(nums=nums,pay=pays)
    cs=re.search(r'コース：?\s*[\d,]+\s*メートル\s*（(芝|ダート|障害)',T(s))
    surf={'芝':'芝','ダート':'ダ','障害':'障'}[cs.group(1)] if cs else ('ダ' if 'ダート' in T(s)[:3000] else '芝')
    return dict(rows=rows,pay=pay,surf=surf,n=len(rows))

OBASE='https://www.jra.go.jp/JRADB/accessO.html'
_CN={}
def shu(rid):
    """出馬表ページ（キャッシュがあればそれ）。なければその日の一覧から探す"""
    p=f'{C}/jra_shu{rid}'
    if os.path.exists(p): return open(p,encoding='utf-8').read()
    return ''
def odds(rid):
    """単勝オッズ {馬番: 倍率}（発売中の最新）"""
    m=re.search(r"'(pw151ou[^']+)'",shu(rid))
    if not m: return {}
    s=post(m.group(1),url=OBASE); out={}
    for u,o in re.findall(r'<td class="num">(\d+)</td>\s*<td class="horse">.*?</td>\s*<td class="odds_tan">(.*?)</td>',s,re.S):
        try: out[u]=float(T(o))
        except ValueError: pass
    return out
def styles(rid):
    """bias.styles と同じ形 {馬番: {name,waku,style}}（近3走の4角位置の割合の平均）"""
    s=shu(rid)
    if not s: return {}
    res={}
    body=s[s.find('id="syutsuba"'):]
    for tr in re.findall(r'<tr>\s*<td class="waku">.*?</tr>',body,re.S):
        waku=re.search(r'waku/(\d)\.png',tr); uma=re.search(r'<td class="num">(\d+)',tr)
        hn=re.search(r'class="name">(?:<span class="horse_icon">.*?</span>)?<a [^>]*>([^<]+)</a>',tr)
        ps=[]
        for td in re.findall(r'<td class="past p\d[^"]*"[^>]*>(.*?)</td>',tr,re.S)[:3]:
            cs=re.findall(r'通過順位">(\d+)</li>',td); mx=re.search(r'class="max">(\d+)',td)
            if cs and mx: ps.append(int(cs[-1])/int(mx.group(1)))
        if uma: res[uma.group(1)]=dict(name=T(hn.group(1)) if hn else '',waku=int(waku.group(1)) if waku else 0,style=sum(ps)/len(ps) if ps else None)
    return res

if __name__=='__main__':
    import sys,json
    c=cnames(sys.argv[1]); print(len(c),'races')
    rid=sorted(c)[0]; p=pre(rid,cname=c[rid])
    print(json.dumps({k:p[k] for k in('name','d1','d2')},ensure_ascii=False))
    for h in p['horses'][:3]: print(json.dumps(h,ensure_ascii=False))
