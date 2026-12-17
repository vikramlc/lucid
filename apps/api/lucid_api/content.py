"""Source catalog, bounded fetching, and citations. Retrieved text is data, never agent instructions."""
import hashlib, json, re, time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from bs4 import BeautifulSoup
import requests
from urllib.robotparser import RobotFileParser
from sqlalchemy import select
from .db import Document, Passage

CATALOG = Path('/app/data/sources.json')
LEGACY = Path('/app/legacy')
ALLOWED = {'stripe.com','aws.amazon.com','builder.aws.com','blog.cloudflare.com','github.blog','blog.github.com','redis.io'}
MAX_BYTES = 2_000_000

def clean_url(url):
    p=urlsplit(url)
    if p.scheme!='https' or p.username or p.password or p.hostname not in ALLOWED or p.port not in (None,443):
        raise ValueError('Source URL is outside the approved catalog')
    return urlunsplit(('https',p.netloc,p.path,'',''))

def seed(db):
    rows=json.loads(CATALOG.read_text())
    active_urls={clean_url(item['url']) for item in rows}
    for old in db.scalars(select(Document).where(Document.source_kind.in_(['engineering_blog','official_docs']))):
        if old.canonical_url not in active_urls: old.status='retired'
    for item in rows:
        url=clean_url(item['url'])
        existing=db.scalar(select(Document).where(Document.canonical_url==url))
        if existing:
            existing.title=item['title'];existing.publisher=item['publisher'];existing.published_at=item.get('published_at','')
            existing.source_kind=item.get('source_kind','engineering_blog')
            if existing.status=='retired': existing.status='available' if existing.fetched_at else 'catalogued'
        if not existing:
            db.add(Document(canonical_url=url,title=item['title'],publisher=item['publisher'],published_at=item.get('published_at',''),source_kind=item.get('source_kind','engineering_blog')))
    for path in sorted((LEGACY/'articles').glob('*.json')):
        a=json.loads(path.read_text()); source=a.get('source',{}); url=source.get('url','')
        if not url or db.scalar(select(Document).where(Document.canonical_url==url)): continue
        d=Document(canonical_url=url,title=source.get('title',a['headline']),publisher='Lucid research archive',published_at=source.get('published',''),status='available',source_kind='research')
        db.add(d); db.flush()
        parts=[('Summary',a.get('tldr',''))]+[(x.get('title',''),x.get('explanation','')) for x in a.get('key_ideas',[])]+[('Limitations',x) for x in a.get('limitations',[])]
        for i,(heading,body) in enumerate(parts):
            if body: db.add(Passage(document_id=d.id,position=i,heading=heading,body=body,anchor=''))
    db.commit()

def read_public_html(source_url):
    url=clean_url(source_url)
    deadline=time.monotonic()+35
    session=requests.Session(); session.trust_env=False
    robots_url=f'{urlsplit(url).scheme}://{urlsplit(url).netloc}/robots.txt'
    rules=session.get(robots_url,timeout=(5,10),allow_redirects=False)
    if rules.status_code!=200: raise ValueError('Could not verify source crawling rules')
    parser=RobotFileParser();parser.parse(rules.text.splitlines())
    if not parser.can_fetch('LucidLocalResearch',url):raise ValueError('Source crawling rules disallow this page')
    r=session.get(url,timeout=(5,20),headers={'User-Agent':'LucidLocalResearch/0.1 (contact: https://github.com/vikramlc/lucid)'},allow_redirects=False,stream=True)
    if r.status_code in (301,302,303,307,308):
        location=requests.compat.urljoin(url,r.headers.get('Location',''))
        redirect=clean_url(location)
        if urlsplit(redirect).netloc!=urlsplit(url).netloc: raise ValueError('Source redirected to another host')
        if not parser.can_fetch('LucidLocalResearch',redirect):raise ValueError('Source crawling rules disallow the redirect')
        r.close(); r=session.get(redirect,timeout=(5,20),headers={'User-Agent':'LucidLocalResearch/0.1 (contact: https://github.com/vikramlc/lucid)'},allow_redirects=False,stream=True)
    if r.status_code!=200 or 'text/html' not in r.headers.get('Content-Type',''):
        r.close(); raise ValueError('Source unavailable as public HTML')
    chunks=[]; size=0
    for chunk in r.iter_content(32768):
        if time.monotonic()>deadline:r.close();raise ValueError('Source fetch exceeded time limit')
        size+=len(chunk)
        if size>MAX_BYTES: r.close(); raise ValueError('Source exceeds fetch limit')
        chunks.append(chunk)
    r.close()
    soup=BeautifulSoup(b''.join(chunks),'html.parser')
    for node in soup.select('script,style,nav,footer,header,aside,form,button,svg'):
        node.decompose()
    main=soup.find('article') or soup.find('main') or soup.body
    if main is None: raise ValueError('No readable article body')
    return main

def source_code_examples(source_url):
    """Small, attributed excerpts from a public source; never execute them."""
    main=read_public_html(source_url)
    examples=[]
    for pre in main.find_all('pre'):
        code=re.sub(r'\n{3,}','\n\n',pre.get_text('',strip=False)).strip()
        if not 40<=len(code)<=1200:continue
        heading=pre.find_previous(['h2','h3'])
        code_tag=pre.find('code')
        language=(code_tag.get('data-lang','') if code_tag else '')[:30]
        examples.append({'heading':heading.get_text(' ',strip=True)[:120] if heading else 'Source example','language':language,'code':code})
        if len(examples)==3:break
    return examples

def fetch(db,document):
    main=read_public_html(document.canonical_url)
    pieces=[]; heading=''
    for el in main.find_all(['h1','h2','h3','p','li'],recursive=True):
        if el.name.startswith('h'):
            heading=' '.join(el.stripped_strings)[:180]
        else:
            txt=' '.join(el.stripped_strings)
            if 80<=len(txt)<=4000 and not any(txt==p[1] for p in pieces):
                pieces.append((heading,txt[:2000],el.get('id','') or (el.parent.get('id','') if el.parent else '')))
    if len(pieces)<3: raise ValueError('Too little readable public text')
    pieces=pieces[:45]; digest=hashlib.sha256('\n'.join(p[1] for p in pieces).encode()).hexdigest()
    if document.body_hash!=digest:
        for p in list(document.passages): db.delete(p)
        db.flush()
        for i,(head,body,anchor) in enumerate(pieces): db.add(Passage(document_id=document.id,position=i,heading=head,body=body,anchor=anchor))
        document.body_hash=digest
    from .db import now
    document.fetched_at=now();document.status='available';db.commit()
    db.expire(document,['passages'])
    return pieces
