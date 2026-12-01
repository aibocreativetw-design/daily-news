from html.parser import HTMLParser
import concurrent.futures, datetime as dt, email.utils, json, pathlib, re, sys, urllib.request, urllib.parse, xml.etree.ElementTree as ET
ROOT=pathlib.Path(__file__).resolve().parent; DATA=ROOT/'site'/'news.js'; TZ=dt.timezone(dt.timedelta(hours=8))
CNA='中央通訊社'; LTN='自由時報'; NHK='NHK NEWS WEB EASY'; DOMAINS={CNA:['cna.com.tw'],LTN:['ltn.com.tw'],NHK:['nhk.or.jp','news.web.nhk','nhkeasier.com']}
BLOCK=['ctinews.com','ctitv.com.tw','tvbs.com.tw','ettoday.net','ettoday.com','chinatimes.com','chinatv.com.tw','xinhua.net','xinhuanet.com','news.cn','people.com.cn','cctv.com','huanqiu.com']
FEEDS=[(CNA,c,'https://feeds.feedburner.com/rsscna/'+s) for c,s in [('台灣','politics'),('國際','intworld'),('財經','finance'),('科技 AI','technology'),('生活','lifehealth'),('台灣','social'),('台灣','local'),('國際','mainland')]]+[(LTN,c,'https://news.ltn.com.tw/rss/'+s+'.xml') for c,s in [('台灣','politics'),('台灣','society'),('國際','world'),('財經','business'),('生活','life'),('台灣','local')]]
FEEDS.append((NHK,'NHK NEWS','https://nhkeasier.com/feed/?no-furiganas='))
def match(host,domain): return host==domain or host.endswith('.'+domain)
def allowed(url,source):
    p=urllib.parse.urlsplit(url); h=(p.hostname or '').lower().rstrip('.')
    if source==NHK:
        if h=='nhkeasier.com':
            if not re.fullmatch(r'/story/[0-9]+/?',p.path): return False
        elif not p.path.startswith('/news/easy/'): return False
    return p.scheme=='https' and not p.username and not p.password and any(match(h,d) for d in DOMAINS.get(source,[])) and not any(match(h,d) for d in BLOCK)
def image_allowed(url,source):
    try:
        p=urllib.parse.urlsplit(url); h=(p.hostname or '').lower().rstrip('.')
        return p.scheme=='https' and not p.username and not p.password and p.port in (None,443) and any(match(h,d) for d in DOMAINS.get(source,[])) and not any(match(h,d) for d in BLOCK)
    except (ValueError,TypeError): return False
class FeedImages(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.urls=[]
    def handle_starttag(self,tag,attrs):
        if tag=='img':
            a=dict(attrs)
            if a.get('src'): self.urls.append(a['src'])
def thumbnail(item,source,link):
    candidates=[]
    for node in item.iter():
        name=node.tag.rsplit('}',1)[-1]
        if name in ('thumbnail','content','enclosure') and node.get('url'):
            kind=node.get('type','').lower(); medium=node.get('medium','').lower()
            if name=='thumbnail' or kind.startswith('image/') or medium=='image' or (not kind and not medium and re.search(r'\.(?:jpe?g|png|webp|gif)(?:[?#]|$)',node.get('url'),re.I)):
                candidates.append(node.get('url'))
        if name in ('description','encoded','summary','content') and node.text:
            parser=FeedImages()
            try: parser.feed(node.text); candidates.extend(parser.urls)
            except Exception: pass
        if name=='image':
            u=node.findtext('url') or node.get('url') or (node.text or '').strip()
            if u: candidates.append(u)
    for u in candidates:
        u=urllib.parse.urljoin(link,u.strip())
        if image_allowed(u,source): return u
    return ''
def parse(raw,source,category):
    root=ET.fromstring(raw); out=[]
    for item in root.findall('.//item'):
        title=(item.findtext('title') or '').strip(); link=(item.findtext('link') or '').strip(); stamp=item.findtext('pubDate') or ''
        try:
            date=email.utils.parsedate_to_datetime(stamp)
            if date.tzinfo is None: continue
            date=date.astimezone(TZ)
        except (ValueError,TypeError,OverflowError): continue
        if not title or not allowed(link,source): continue
        cats=[category]
        for label,pattern in [('旅遊',r'旅遊|觀光|航班|機票|旅宿|旅行|航空|景點|飯店|民宿|遊客|自由行|郵輪|出國|旅客|國旅|賞楓|賞櫻'),('健康',r'健康|醫療|醫師|疾病|疫苗|健保|癌|流感'),('科技 AI',r'\bAI\b|人工智慧|科技|晶片|ChatGPT')]:
            if re.search(pattern,title,re.I) and label not in cats: cats.append(label)
        if source==NHK: cats=['NHK NEWS']
        image=thumbnail(item,source,link)
        out.append({'title':title,'image':image,'url':link,'source':source,'categories':cats,'published':date.isoformat(),**({'via':'NHK Easier（非官方 RSS）'} if source==NHK else {})})
    return out
def fetch(feed):
    source,cat,url=feed
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'DailyNewsPersonalReader/1.0'})
        with urllib.request.urlopen(req,timeout=20) as res: raw=res.read(4_000_001)
        if len(raw)>4_000_000: raise ValueError('feed too large')
        return parse(raw,source,cat),None
    except Exception as e: return [],f'{source} / {cat}: {e}'
def load():
    try: return json.loads(DATA.read_text(encoding='utf-8').removeprefix('window.NEWS_DATA = ').strip().removesuffix(';'))
    except Exception: return {'articles':[],'updated':None}
def update():
    now=dt.datetime.now(TZ); old=load(); articles={}; errors=[]; ok=0
    def merge(a):
        if not allowed(a['url'],a['source']): return
        a={**a,'categories':[c for c in a.get('categories',[]) if c not in ('日本','社群行銷')]}
        if a['source']==NHK: a['categories']=['NHK NEWS']
        if not image_allowed(a.get('image',''),a['source']): a.pop('image',None)
        try: day=dt.datetime.fromisoformat(a['published']).astimezone(TZ)
        except (ValueError,TypeError): return
        if not now.date()-dt.timedelta(days=13)<=day.date()<=now.date() or day>now+dt.timedelta(minutes=5): return
        p=urllib.parse.urlsplit(a['url']); key=(a['source'],p.hostname,p.path)
        if a['source']==LTN:
            m=re.search(r'/(?:breakingnews|paper|article)/(\d+)/?
        articles[key]=a
    for a in old.get('articles',[]): merge(a)
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for rows,err in pool.map(fetch,FEEDS):
            if err: errors.append(err)
            else: ok+=1
            for a in rows: merge(a)
    result={'articles':sorted(articles.values(),key=lambda a:a['published'],reverse=True),'updated':now.isoformat() if ok else old.get('updated'),'attempted':now.isoformat(),'ok':ok,'total':len(FEEDS),'errors':errors}
    tmp=DATA.with_suffix('.tmp'); tmp.write_text('window.NEWS_DATA = '+json.dumps(result,ensure_ascii=False).replace('\u2028','\\u2028').replace('\u2029','\\u2029')+';\n',encoding='utf-8'); tmp.replace(DATA)
    print(f'{ok}/{len(FEEDS)} feeds; {len(articles)} articles'); return result
if __name__=='__main__': sys.exit(0 if update()['ok'] else 1)
,p.path)
            if m: key=(a['source'],'paper' if '/paper/' in p.path else 'breakingnews',m.group(1))
        if key in articles:
            prior=articles[key]
            a={**a,'categories':sorted(set(a['categories']+prior['categories']))}
            if not a.get('image') and prior.get('image'): a['image']=prior['image']
        articles[key]=a
    for a in old.get('articles',[]): merge(a)
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for rows,err in pool.map(fetch,FEEDS):
            if err: errors.append(err)
            else: ok+=1
            for a in rows: merge(a)
    result={'articles':sorted(articles.values(),key=lambda a:a['published'],reverse=True),'updated':now.isoformat() if ok else old.get('updated'),'attempted':now.isoformat(),'ok':ok,'total':len(FEEDS),'errors':errors}
    tmp=DATA.with_suffix('.tmp'); tmp.write_text('window.NEWS_DATA = '+json.dumps(result,ensure_ascii=False).replace('\u2028','\\u2028').replace('\u2029','\\u2029')+';\n',encoding='utf-8'); tmp.replace(DATA)
    print(f'{ok}/{len(FEEDS)} feeds; {len(articles)} articles'); return result
if __name__=='__main__': sys.exit(0 if update()['ok'] else 1)
