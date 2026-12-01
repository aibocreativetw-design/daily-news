from html.parser import HTMLParser
import urllib.robotparser, urllib.error, time
import concurrent.futures, datetime as dt, email.utils, json, pathlib, re, sys, urllib.request, urllib.parse, xml.etree.ElementTree as ET
ROOT=pathlib.Path(__file__).resolve().parent; DATA=ROOT/'site'/'news.js'; TZ=dt.timezone(dt.timedelta(hours=8))
CNA='中央通訊社'; LTN='自由時報'; NHK='NHK NEWS WEB EASY'; DOMAINS={CNA:['cna.com.tw'],LTN:['ltn.com.tw'],NHK:['nhk.or.jp','news.web.nhk','nhkeasier.com']}
DOMAINS.update({'公視新聞':['pts.org.tw'],'報導者':['twreporter.org'],'中央廣播電臺':['rti.org.tw'],'BBC':['bbc.com','bbc.co.uk'],'台灣事實查核中心':['tfc-taiwan.org.tw'],'NHK 日本放送協會':['nhk.or.jp','news.web.nhk'],'共同社':['kyodonews.net'],'華視新聞':['cts.com.tw'],'民視新聞':['ftvnews.com.tw'],'三立新聞':['setn.com'],'鏡新聞':['mnews.tw'],'Reuters 路透社':['reuters.com']})
IMAGE_DOMAINS={'BBC':['bbci.co.uk'],'中央通訊社':['cna.com.tw'],'報導者':['twreporter.org']}
BLOCK=['ctinews.com','ctitv.com.tw','tvbs.com.tw','ettoday.net','ettoday.com','chinatimes.com','chinatv.com.tw','xinhua.net','xinhuanet.com','news.cn','people.com.cn','cctv.com','huanqiu.com']
FEEDS=[(CNA,c,'https://feeds.feedburner.com/rsscna/'+s) for c,s in [('台灣','politics'),('國際','intworld'),('財經','finance'),('科技 AI','technology'),('生活','lifehealth'),('台灣','social'),('台灣','local'),('國際','mainland')]]+[(LTN,c,'https://news.ltn.com.tw/rss/'+s+'.xml') for c,s in [('台灣','politics'),('台灣','society'),('國際','world'),('財經','business'),('生活','life'),('台灣','local')]]
FEEDS.append((NHK,'NHK NEWS','https://nhkeasier.com/feed/?no-furiganas='))
FEEDS.extend([
    ('公視新聞','台灣','https://news.pts.org.tw/xml/newsfeed.xml'),
    ('報導者','深度報導','https://www.twreporter.org/a/rss2.xml'),
    ('中央廣播電臺','台灣','https://www.rti.org.tw/rss'),
    ('BBC','國際','https://feeds.bbci.co.uk/news/world/rss.xml'),
    ('台灣事實查核中心','事實查核','https://tfc-taiwan.org.tw/feed/'),
    ('NHK 日本放送協會','國際','https://www.nhk.or.jp/rss/news/cat0.xml'),
])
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
        return p.scheme=='https' and not p.username and not p.password and p.port in (None,443) and any(match(h,d) for d in DOMAINS.get(source,[])+IMAGE_DOMAINS.get(source,[])) and not any(match(h,d) for d in BLOCK)
    except (ValueError,TypeError): return False
class FeedImages(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.urls=[]
    def handle_starttag(self,tag,attrs):
        if tag=='img':
            a=dict(attrs)
            for key in ('src','data-src','data-original'):
                if a.get(key): self.urls.append(a[key])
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
        if name.lower() in ('image','imageurl','image_url','photo','photourl','picture','pic','picurl','thumbnailurl','cover','coverimage'):
            u=node.findtext('url') or node.get('url') or node.get('src') or (node.text or '').strip()
            if u: candidates.append(u)
    for u in candidates:
        u=urllib.parse.urljoin(link,u.strip())
        if image_allowed(u,source): return u
    return ''
# Only public preview links; never download or rehost image files.
# Respect robots.txt, site restrictions and the same source-domain allowlist.
PREVIEW_AGENT='DailyNewsPersonalReader'
PREVIEW_SOURCES={CNA,LTN}
PREVIEW_LIMIT=100
PREVIEW_RETRY_HOURS=24
class PreviewMeta(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.og=[]; self.other=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='meta':
            key=(a.get('property') or a.get('name') or a.get('itemprop') or '').lower()
            value=a.get('content') or ''
            if key in ('og:image','og:image:url','og:image:secure_url'): self.og.append(value)
            elif key in ('twitter:image','twitter:image:src','image'): self.other.append(value)
        if tag=='link' and 'image_src' in (a.get('rel') or '').lower().split():
            self.other.append(a.get('href') or '')
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl): return None
PREVIEW_OPENER=urllib.request.build_opener(NoRedirect())
def preview_request(url):
    req=urllib.request.Request(url,headers={'User-Agent':PREVIEW_AGENT+'/1.4','Accept':'text/html,text/plain,*/*;q=0.1'})
    return PREVIEW_OPENER.open(req,timeout=7)
def robots_for(origin):
    rp=urllib.robotparser.RobotFileParser()
    rp.set_url(origin+'/robots.txt')
    try:
        with preview_request(origin+'/robots.txt') as res:
            raw=res.read(256001)
            if len(raw)>256000: return None
            rp.parse(raw.decode('utf-8','replace').splitlines())
    except urllib.error.HTTPError as e:
        if e.code not in (404,410): return None
        rp.parse(['User-agent: *','Disallow:'])
    except Exception: return None
    return rp
def supplement_previews(articles,now):
    robots={}; last={}; attempts=0; found=0
    for a in sorted(articles.values(),key=lambda x:x['published'],reverse=True):
        if attempts>=PREVIEW_LIMIT: break
        if a['source'] not in PREVIEW_SOURCES or a.get('image'): continue
        try:
            if a.get('image_checked') and now-dt.datetime.fromisoformat(a['image_checked'])<dt.timedelta(hours=PREVIEW_RETRY_HOURS): continue
        except (ValueError,TypeError): pass
        url=a['url']; p=urllib.parse.urlsplit(url); origin=p.scheme+'://'+p.netloc
        if not allowed(url,a['source']) or p.port not in (None,443): continue
        if origin not in robots: robots[origin]=robots_for(origin)
        rp=robots[origin]
        if rp is None or not rp.can_fetch(PREVIEW_AGENT,url): continue
        delay=max(1.0,float(rp.crawl_delay(PREVIEW_AGENT) or 0))
        rate=rp.request_rate(PREVIEW_AGENT)
        if rate and rate.requests: delay=max(delay,rate.seconds/rate.requests)
        if delay>15: continue
        time.sleep(max(0,delay-(time.monotonic()-last.get(origin,0))))
        attempts+=1; a['image_checked']=now.isoformat()
        try:
            with preview_request(url) as res:
                if 'html' not in res.headers.get('Content-Type','').lower(): continue
                raw=res.read(750000)
                charset=res.headers.get_content_charset() or 'utf-8'
            parser=PreviewMeta(); parser.feed(raw.decode(charset,'replace'))
            for value in parser.og+parser.other:
                u=urllib.parse.urljoin(url,value.strip())
                path=urllib.parse.urlsplit(u).path.lower()
                if not value.strip() or not image_allowed(u,a['source']) or re.search(r'logo|favicon|default|placeholder|no[_-]?image|share[_-]?default',path): continue
                if u==url: continue
                a['image']=u; a['image_via']='原文分享預覽圖'; found+=1; break
        except urllib.error.HTTPError as e:
            if e.code in (403,429,503): robots[origin]=None
        except Exception: pass
        finally: last[origin]=time.monotonic()
    print(f'Preview links: {found}/{attempts} newly found')
def parse(raw,source,category):
    root=ET.fromstring(raw); out=[]
    items=[x for x in root.iter() if x.tag.rsplit('}',1)[-1] in ('item','entry')]
    if not items and root.tag.rsplit('}',1)[-1].lower() not in ('rss','feed','rdf'): raise ValueError('not an RSS or Atom document')
    for item in items:
        def field(*names):
            for child in item:
                if child.tag.rsplit('}',1)[-1] in names and child.text and child.text.strip(): return child.text.strip()
            return ''
        title=field('title'); link=field('link'); stamp=field('pubDate','published','date','updated')
        if not link:
            for child in item:
                if child.tag.rsplit('}',1)[-1]=='link' and child.get('rel','alternate')=='alternate':
                    link=child.get('href',''); break
        if link.startswith('http://'): link='https://'+link[7:]
        if source=='台灣事實查核中心' and '/fact-check-reports/' not in urllib.parse.urlsplit(link).path: continue
        try:
            try: date=email.utils.parsedate_to_datetime(stamp)
            except (ValueError,TypeError): date=dt.datetime.fromisoformat(stamp.replace('Z','+00:00'))
            if date.tzinfo is None: continue
            date=date.astimezone(TZ)
        except (ValueError,TypeError,OverflowError): continue
        if not title or not allowed(link,source): continue
        cats=[category]
        tags=' '.join((x.text or '') for x in item if x.tag.rsplit('}',1)[-1]=='category')
        if category=='台灣':
            for label,pattern in [('國際',r'國際|兩岸|世界|International|World'),('財經',r'財經|產經|經濟|Business'),('生活',r'生活|文化|教育|Lifestyle'),('科技 AI',r'科技|科學|Technology')]:
                if re.search(pattern,tags,re.I): cats=[label]; break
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
            m=re.search(r'/(breakingnews|paper|article)/(\d+)/?$',p.path)
            if m: key=(a['source'],'paper' if m.group(1)=='paper' else 'breakingnews',m.group(2))
        if key in articles:
            prior=articles[key]
            a={**a,'categories':sorted(set(a['categories']+prior['categories']))}
            if not a.get('image') and prior.get('image'):
                a['image']=prior['image']
                if prior.get('image_via'): a['image_via']=prior['image_via']
            if prior.get('image_checked') and not a.get('image_checked'): a['image_checked']=prior['image_checked']
        articles[key]=a
    for a in old.get('articles',[]): merge(a)
    source_status={}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for feed,(rows,err) in zip(FEEDS,pool.map(fetch,FEEDS)):
            st=source_status.setdefault(feed[0],{'ok':0,'total':0,'items':0})
            st['total']+=1
            if err: errors.append(err)
            else: ok+=1; st['ok']+=1; st['items']+=len(rows)
            for a in rows: merge(a)
    if ok: supplement_previews(articles,now)
    result={'articles':sorted(articles.values(),key=lambda a:a['published'],reverse=True),'updated':now.isoformat() if ok else old.get('updated'),'attempted':now.isoformat(),'ok':ok,'total':len(FEEDS),'errors':errors,'source_status':source_status}
    tmp=DATA.with_suffix('.tmp'); tmp.write_text('window.NEWS_DATA = '+json.dumps(result,ensure_ascii=False).replace('\u2028','\\u2028').replace('\u2029','\\u2029')+';\n',encoding='utf-8'); tmp.replace(DATA)
    print(f'{ok}/{len(FEEDS)} feeds; {len(articles)} articles'); return result
if __name__=='__main__': sys.exit(0 if update()['ok'] else 1)
