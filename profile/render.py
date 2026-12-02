#!/usr/bin/env python3
"""Render animated, GitHub-safe SVG profile cards for codewithabhijith."""
from __future__ import annotations
import base64, json, math, os, re, sys, time, urllib.request, urllib.error
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from collections import Counter
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / 'profile'
OUT = PROFILE / 'cards'
USERNAME = 'codewithabhijith'
STATIC = os.getenv('STATIC', '0') == '1'
TOKEN = os.getenv('GITHUB_TOKEN', '')
W, HALF = 1280, 630
BG, BORDER, FG, MUTED = '#0F1012', '#26292E', '#F3EEE6', '#A29C94'
ORANGE, BUTTER, SAGE, BLUSH = '#FF8A3D', '#FFD45C', '#8FD694', '#FF9EB1'
HEAT = ['#1C1E22','#2E4429','#4C7A38','#8FD694','#FFD45C','#FF8A3D']
FONT_DATA = {}
ICONS = {}

SAMPLE = {
 'name':'Abhijith V S','login':USERNAME,'location':'Thiruvananthapuram, Kerala, India',
 'createdAt':'2022-01-01T00:00:00Z','followers':0,'following':0,'public_repos':0,'total_stars':0,
 'commits':0,'prs':0,'issues':0,'contributed_to':0,'contributions':0,'calendar':[], 'languages':{'JavaScript':42,'Dart':28,'Java':18,'TypeScript':12},
 'repos':[], 'avatar':'https://avatars.githubusercontent.com/u/0?v=4','sample':True
}

def request(url, headers=None, timeout=25):
    req=urllib.request.Request(url, headers=headers or {'User-Agent':'codewithabhijith-profile-renderer'})
    with urllib.request.urlopen(req, timeout=timeout) as r: return r.read(), r.headers.get('Content-Type','')

def github_data():
    if not TOKEN: raise RuntimeError('GITHUB_TOKEN is not set')
    query='''query($login:String!){ user(login:$login){ name login avatarUrl location createdAt followers{totalCount} following{totalCount} repositories(ownerAffiliations:OWNER,first:100,isFork:false){totalCount nodes{name description url stargazerCount primaryLanguage{name} languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}} contributionsCollection{totalCommitContributions totalIssueContributions totalPullRequestContributions totalRepositoryContributions totalRepositoriesWithContributedCommits contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}} } }'''
    body=json.dumps({'query':query,'variables':{'login':USERNAME}}).encode()
    req=urllib.request.Request('https://api.github.com/graphql',data=body,headers={'Authorization':f'Bearer {TOKEN}','Content-Type':'application/json','User-Agent':'profile-cards'})
    raw=json.loads(urllib.request.urlopen(req,timeout=30).read())
    if raw.get('errors') or not raw.get('data',{}).get('user'): raise RuntimeError(str(raw.get('errors','user not found')))
    u=raw['data']['user']; c=u['contributionsCollection']; repos=u['repositories']['nodes']
    langs=Counter()
    for repo in repos:
        for edge in repo.get('languages',{}).get('edges',[]): langs[edge['node']['name']]+=edge['size']
    days=[]
    for week in c['contributionCalendar']['weeks']:
        for d in week['contributionDays']: days.append({'date':d['date'],'count':d['contributionCount']})
    # Search counts are best-effort; private items remain private.
    def search_count(kind):
        q=f'repo:{USERNAME} is:author is:{kind}' if kind in ('pr','issue') else f'author:{USERNAME} type:{kind}'
        try:
            b=json.dumps({'query':f'query{{search(query:"{q}",type:ISSUE,first:1){{issueCount}}}}'}).encode()
            rr=urllib.request.Request('https://api.github.com/graphql',data=b,headers={'Authorization':f'Bearer {TOKEN}','Content-Type':'application/json','User-Agent':'profile-cards'})
            return json.loads(urllib.request.urlopen(rr,timeout=15).read())['data']['search']['issueCount']
        except Exception:return 0
    return {'name':u.get('name') or u['login'],'login':u['login'],'location':u.get('location') or 'Earth', 'createdAt':u['createdAt'],
      'followers':u['followers']['totalCount'],'following':u['following']['totalCount'],'public_repos':u['repositories']['totalCount'],
      'total_stars':sum(x['stargazerCount'] for x in repos),'commits':c['totalCommitContributions'],'prs':c['totalPullRequestContributions'],
      'issues':c['totalIssueContributions'],'contributed_to':c['totalRepositoriesWithContributedCommits'],'contributions':c['contributionCalendar']['totalContributions'],'calendar':days,
      'languages':dict(langs),'repos':[{'name':x['name'],'description':x.get('description') or 'A project built with curiosity and care.','language':(x.get('primaryLanguage') or {}).get('name') or 'Other','url':x['url'],'stars':x['stargazerCount']} for x in repos],
      'avatar':u['avatarUrl'],'sample':False}

def load_data():
    try:
        d=github_data(); print('Loaded live GitHub GraphQL data.'); return d
    except Exception as e:
        print(f'LIVE DATA UNAVAILABLE — using clearly labelled sample data: {e}')
        return SAMPLE.copy()

def get_achievements():
    if not TOKEN: return [{'name':'Achievement data unavailable','tier':1}]
    url=f'https://github.com/{USERNAME}?tab=achievements'
    try:
        raw,_=request(url,{'User-Agent':'Mozilla/5.0'})
        html=raw.decode('utf-8','ignore')
        names=[]
        pattern=r'(?:alt|title)="([^"]*(?:Pull Shark|YOLO|Quickdraw|Pair Extraordinaire|Galaxy Brain|Starstruck|Public Sponsor)[^"]*)"'
        for m in re.finditer(pattern,html,re.I):
            label=re.sub(r'\s+',' ',m.group(1)).strip()
            if not label: continue
            nearby=html[max(0,m.start()-500):m.end()+500]
            tier_match=re.search(r'\bx([2-9])\b',nearby,re.I)
            tier=int(tier_match.group(1)) if tier_match else 1
            if not any(x['name']==label for x in names): names.append({'name':label,'tier':tier})
        return names or [{'name':'Achievement data unavailable','tier':1}]
    except Exception:return [{'name':'Achievement data unavailable','tier':1}]

def fetch_avatar(url):
    try:
        raw,_=request(url+'?size=256' if '?' not in url else url+'&size=256')
        from PIL import Image
        import io
        im=Image.open(io.BytesIO(raw)).convert('RGB').resize((256,256))
        b=io.BytesIO(); im.save(b,format='PNG'); return im, 'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()
    except Exception:return None,''

def load_fonts():
    """Fetch full @fontsource WOFFs; exact per-card subsets are embedded after SVG text is rendered."""
    if not TOKEN:
        print('No token: skipping remote font download for local sample render.')
        return
    urls={
      'Bricolage Grotesque 800':'https://cdn.jsdelivr.net/npm/@fontsource/bricolage-grotesque@5.2.6/files/bricolage-grotesque-latin-800-normal.woff',
      'Bricolage Grotesque 700':'https://cdn.jsdelivr.net/npm/@fontsource/bricolage-grotesque@5.2.6/files/bricolage-grotesque-latin-700-normal.woff',
      'Bricolage Grotesque 500':'https://cdn.jsdelivr.net/npm/@fontsource/bricolage-grotesque@5.2.6/files/bricolage-grotesque-latin-500-normal.woff',
      'Fragment Mono':'https://cdn.jsdelivr.net/npm/@fontsource/fragment-mono@5.2.6/files/fragment-mono-latin-400-normal.woff'}
    try:
        for name,url in urls.items():
            raw,_=request(url,timeout=12)
            (PROFILE/'fonts'/f'{name.replace(" ","-")}.woff').write_bytes(raw)
            FONT_DATA[name]=raw
    except Exception as e:
        print('Font download failed; SVGs will use system fallbacks:',e)
        FONT_DATA.clear()

def embed_font_subsets(cards):
    """Subset each font to exactly the text characters present in that individual SVG."""
    if not FONT_DATA: return cards
    try:
        import io
        import xml.etree.ElementTree as ET
        from fontTools.ttLib import TTFont
        from fontTools.subset import Options, Subsetter
        for filename,svg in list(cards.items()):
            root=ET.fromstring(svg)
            text_nodes=[]
            for node in root.iter():
                if node.tag.rsplit('}',1)[-1] in ('text','title','tspan'):
                    text_nodes.extend(node.itertext())
            chars=''.join(text_nodes)
            css=[]
            for name,raw in FONT_DATA.items():
                font=TTFont(io.BytesIO(raw))
                opts=Options(); opts.flavor='woff'; opts.name_IDs=[]; opts.name_legacy=False; opts.name_languages=[]
                subset=Subsetter(options=opts); subset.populate(text=chars); subset.subset(font)
                out=io.BytesIO(); font.flavor='woff'; font.save(out)
                family='Bricolage' if name.startswith('Bricolage') else 'Fragment Mono'
                weight='800' if name.endswith('800') else '700' if name.endswith('700') else '500' if name.endswith('500') else '400'
                payload=base64.b64encode(out.getvalue()).decode()
                css.append(f"@font-face{{font-family:'{family}';font-weight:{weight};src:url(data:font/woff;base64,{payload}) format('woff')}}")
            cards[filename]=svg.replace('<style>', '<style>'+''.join(css), 1)
    except Exception as e:
        print('Font subsetting failed; retaining system fallbacks:',e)
    return cards

def font_width(text, size, weight=500, mono=False):
    # hmtx measurement where a font is available; conservative fallback otherwise.
    key='Fragment Mono' if mono else f'Bricolage Grotesque {weight}'
    try:
        from fontTools.ttLib import TTFont
        f=TTFont(PROFILE/'fonts'/f'{key.replace(" ","-")}.woff'); cmap=f.getBestCmap(); hmtx=f['hmtx'].metrics; upm=f['head'].unitsPerEm
        return sum(hmtx[cmap[ord(ch)]][0] for ch in text if ord(ch) in cmap)*size/upm
    except Exception:return sum((.62 if mono else .56)*size for _ in text)

def esc(s): return escape(str(s), {'"':'&quot;'})
def base_svg(w,h,title,card,body,defs=''):
    if STATIC:
        body=re.sub(r'<animate(?:Transform|Motion)?\b[^>]*/>', '', body)
        body=re.sub(r'<text(?=[^>]*class="mono role-alt")[^>]*>.*?</text>', '', body, flags=re.S)
        body=re.sub(r'<rect class="pulse role-alt"[^>]*>.*?</rect>', '', body, flags=re.S)
        body=re.sub(r'(<rect class="footerReveal"[^>]*width=")0(")', r'\g<1>1200\g<2>', body)
        body=body.replace('opacity="0"','opacity="1"')
    css=FONT_DATA.get(card+'_css','')
    motion='@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}animate,animateTransform,animateMotion{display:none!important}.reveal{opacity:1!important}.typing{display:none!important}.role-one{opacity:1!important}.role-alt{display:none!important}.footerReveal{width:1200px!important}}'
    if STATIC: motion+=' *{animation:none!important;transition:none!important}'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}"><title>{esc(title)}</title><defs>{defs}</defs><style>{css}*{{box-sizing:border-box}}.bg{{fill:{BG};stroke:{BORDER};stroke-width:2}}.head{{font-family:'Bricolage',Arial,sans-serif;font-weight:800;fill:{FG}}}.body{{font-family:'Bricolage',Arial,sans-serif;fill:{FG}}}.mono{{font-family:'Fragment Mono',monospace;fill:{MUTED}}}.muted{{fill:{MUTED}}}.accent{{fill:{ORANGE}}}@keyframes softPulse{{0%,100%{{opacity:.55}}50%{{opacity:1}}}}.pulse{{animation:softPulse 2s ease-in-out infinite}}.today{{animation:softPulse 1.4s ease-in-out infinite}}{motion}</style>{body}</svg>'''

def card_frame(w,h,tag):
    return f'<rect class="bg" x="1" y="1" width="{w-2}" height="{h-2}" rx="18"/><text x="34" y="40" class="mono" font-size="13" letter-spacing="2">{esc(tag.upper())}</text>'

def svg_header(d, avatar_uri, im):
    w,h=1280,390; defs='''<linearGradient id="ring"><stop stop-color="#FF8A3D"/><stop offset=".5" stop-color="#FFD45C"/><stop offset="1" stop-color="#8FD694"/></linearGradient><clipPath id="avatarClip"><circle cx="174" cy="194" r="91"/></clipPath>'''
    b=card_frame(w,h,'01 / identity')
    # radial contribution bars
    daily=d.get('calendar',[])
    weeks=[sum(x['count'] for x in daily[i:i+7]) for i in range(max(0,len(daily)-364),len(daily),7)][-52:]
    for i in range(52):
        cnt=weeks[i] if i<len(weeks) else 0; col=HEAT[min(5,int(cnt/3)+1 if cnt else 0)]
        a=2*math.pi*i/52-math.pi/2; x1=174+105*math.cos(a); y1=194+105*math.sin(a); x2=174+117*math.cos(a); y2=194+117*math.sin(a)
        b+=f'<path d="M{x1:.1f},{y1:.1f} L{x2:.1f},{y2:.1f}" stroke="{col}" stroke-width="4" stroke-linecap="round"/>'
    b+='<circle cx="174" cy="194" r="98" fill="none" stroke="url(#ring)" stroke-width="4" stroke-dasharray="12 7"><animateTransform attributeName="transform" type="rotate" from="0 174 194" to="360 174 194" dur="12s" repeatCount="indefinite"/></circle>'
    if avatar_uri:
        b+=f'<image x="83" y="103" width="182" height="182" clip-path="url(#avatarClip)" xlink:href="{avatar_uri}" preserveAspectRatio="xMidYMid slice"><animate attributeName="opacity" values=".2;1;1;.2" keyTimes="0;.2;.8;1" dur="14s" repeatCount="indefinite"/></image><rect x="83" y="103" width="182" height="5" fill="#FFF0C2" opacity=".2" clip-path="url(#avatarClip)"><animate attributeName="y" values="103;285;103" dur="4s" repeatCount="indefinite"/></rect>'
        if im:
            import random
            random.seed(17)
            for i in range(450):
                x=random.randrange(83,265); y=random.randrange(103,285); c=im.getpixel((max(0,min(255,int((x-83)*256/182))),max(0,min(255,int((y-103)*256/182)))))
                color='#%02x%02x%02x'%c; dx=random.randint(-180,180);dy=random.randint(-160,160);rot=random.randint(-160,160)
                b+=f'<rect x="{x}" y="{y}" width="5" height="5" fill="{color}" opacity=".0"><animate attributeName="opacity" values="0;.92;0" keyTimes="0;.18;1" dur="14s" begin="{i%90/100:.2f}s" repeatCount="indefinite"/><animateTransform attributeName="transform" type="translate" values="{dx} {dy};0 0;{dx} {dy}" keyTimes="0;.18;1" dur="14s" begin="{i%90/100:.2f}s" repeatCount="indefinite"/><animateTransform attributeName="transform" type="rotate" values="{rot};0;{rot}" keyTimes="0;.18;1" dur="14s" begin="{i%90/100:.2f}s" repeatCount="indefinite" additive="sum"/></rect>'
    else:b+='<circle cx="174" cy="194" r="91" fill="#30343A"/><text x="174" y="208" text-anchor="middle" class="head" font-size="48">AV</text>'
    b+='<circle class="pulse" cx="242" cy="263" r="10" fill="#8FD694" stroke="#0F1012" stroke-width="4"/>'
    # orbit tech chips
    tech=['JS','JAVA','SQL','DART','REACT','SPRING','GIT','PG']
    for i,t in enumerate(tech):
        a=2*math.pi*i/8; x=174+139*math.cos(a);y=194+139*math.sin(a)
        b+=f'<g><circle cx="{x:.1f}" cy="{y:.1f}" r="14" fill="#24272B" stroke="{[ORANGE,BUTTER,SAGE,BLUSH][i%4]}"/><text x="{x:.1f}" y="{y+4:.1f}" text-anchor="middle" class="mono" font-size="8" fill="{FG}">{t}</text></g>'
    sample_note='<rect x="990" y="24" width="250" height="24" rx="12" fill="#3A2A1D"/><text x="1115" y="40" text-anchor="middle" class="mono" font-size="10" fill="#FF8A3D">SAMPLE DATA · CONNECT TOKEN</text>' if d.get('sample') else ''
    b+=sample_note
    b+=f'''<text x="350" y="68" class="mono" font-size="15">~/github $ whoami</text><text x="350" y="145" class="head" font-size="70" textLength="{font_width('Abhijith V S',70,800):.1f}" lengthAdjust="spacingAndGlyphs">Abhijith V S</text>
    <text x="352" y="190" class="mono role-one" font-size="20" fill="{ORANGE}">Software Engineer<animate attributeName="opacity" values="1;1;0;0;0;0;0;0;1" keyTimes="0;.24;.25;.49;.5;.74;.75;.99;1" dur="12s" repeatCount="indefinite"/></text>
    <rect class="pulse role-one" x="{352+font_width('Software Engineer',20,mono=True):.1f}" y="175" width="9" height="19" fill="{ORANGE}"><animate attributeName="opacity" values="1;1;0;0;0;0;0;0;1" keyTimes="0;.24;.25;.49;.5;.74;.75;.99;1" dur="12s" repeatCount="indefinite"/></rect>
    <text x="352" y="190" class="mono role-alt" font-size="20" fill="{ORANGE}" opacity="0">Flutter Developer<animate attributeName="opacity" values="0;0;1;1;0;0;0;0;0" keyTimes="0;.24;.25;.49;.5;.74;.75;.99;1" dur="12s" repeatCount="indefinite"/></text>
    <rect class="pulse role-alt" x="{352+font_width('Flutter Developer',20,mono=True):.1f}" y="175" width="9" height="19" fill="{ORANGE}" opacity="0"><animate attributeName="opacity" values="0;0;1;1;0;0;0;0;0" keyTimes="0;.24;.25;.49;.5;.74;.75;.99;1" dur="12s" repeatCount="indefinite"/></rect>
    <text x="352" y="190" class="mono role-alt" font-size="20" fill="{ORANGE}" opacity="0">Backend Engineer<animate attributeName="opacity" values="0;0;0;0;1;1;0;0;0" keyTimes="0;.24;.25;.49;.5;.74;.75;.99;1" dur="12s" repeatCount="indefinite"/></text>
    <rect class="pulse role-alt" x="{352+font_width('Backend Engineer',20,mono=True):.1f}" y="175" width="9" height="19" fill="{ORANGE}" opacity="0"><animate attributeName="opacity" values="0;0;0;0;1;1;0;0;0" keyTimes="0;.24;.25;.49;.5;.74;.75;.99;1" dur="12s" repeatCount="indefinite"/></rect>
    <text x="352" y="190" class="mono role-alt" font-size="20" fill="{ORANGE}" opacity="0">Full-Stack Developer<animate attributeName="opacity" values="0;0;0;0;0;0;1;1;0" keyTimes="0;.24;.25;.49;.5;.74;.75;.99;1" dur="12s" repeatCount="indefinite"/></text>
    <rect class="pulse role-alt" x="{352+font_width('Full-Stack Developer',20,mono=True):.1f}" y="175" width="9" height="19" fill="{ORANGE}" opacity="0"><animate attributeName="opacity" values="0;0;0;0;0;0;1;1;0" keyTimes="0;.24;.25;.49;.5;.74;.75;.99;1" dur="12s" repeatCount="indefinite"/></rect>
    <path d="M359 218 C352 218 348 223 348 229 C348 237 359 247 359 247 S370 237 370 229 C370 223 366 218 359 218 Z" fill="none" stroke="{ORANGE}" stroke-width="2"/><circle cx="359" cy="229" r="3" fill="{ORANGE}"/><text x="382" y="234" class="body" font-size="17">Thiruvananthapuram, Kerala, India</text>
    <path d="M350 250 H369 V267 H350 Z M347 250 L359 242 L372 250 M355 255 V260 M363 255 V260" fill="none" stroke="{SAGE}" stroke-width="2"/><text x="382" y="264" class="body" font-size="17">Arunachala Hitech Engineering College</text>
    <path d="M350 281 Q359 276 368 281 V297 Q359 292 350 297 Z M359 281 V297" fill="none" stroke="{BUTTER}" stroke-width="2"/><text x="382" y="294" class="body" font-size="17">Learning: Flutter · JavaScript · React · Next.js</text>
    <text x="352" y="344" class="mono" font-size="14">{d['followers']} FOLLOWERS     {d['total_stars']} STARS     {d['public_repos']} REPOS     {d['contributions']} CONTRIBUTIONS / YEAR</text>
    <rect x="34" y="354" width="204" height="24" rx="12" fill="#2B211B"/><text x="136" y="371" text-anchor="middle" font-size="12" class="mono" fill="{ORANGE}">ENGINEERING · PRODUCT · CURIOSITY</text>'''
    return base_svg(w,h,'Abhijith V S — GitHub profile header','header',b,defs)

# SVG primitives for each of the remaining cards.
def bubble_card():
    w,h=1280,500;b=card_frame(w,h,'02 / about · chat log')
    b+='<circle cx="66" cy="83" r="23" fill="#353A40"/><text x="66" y="89" text-anchor="middle" class="head" font-size="17">AV</text><circle cx="84" cy="98" r="5" fill="#8FD694"/><text x="104" y="79" class="head" font-size="19">Abhijith</text><text x="104" y="101" class="mono" font-size="12">online · usually replies in a commit</text>'
    chats=[('What do you build?','Useful products with thoughtful interfaces and reliable backend systems.'),('Your current focus?','Flutter, JavaScript, React and Next.js.'),('Backend comfort zone?','Java, Spring, SQL and database architecture.'),('What have you shipped?','Commerce, productivity and cycling ecosystem software.'),('How do you work?','Break complex problems into small, testable steps.'),('What are you exploring?','Better engineering practices and scalable product design.'),('What matters most?','Clarity, consistency and a great user experience.'),('What is next?','Keep learning. Keep shipping. Make it useful.')]
    for i,(q,a) in enumerate(chats):
        y=143+i*42; x=36 if i%2==0 else 600; ww=550 if i%2==0 else 644; fill='#25292E' if i%2==0 else ORANGE; color=FG if i%2==0 else '#171512'; delay=i*1.8
        b+=f'<g class="reveal" opacity="0"><rect x="{x}" y="{y}" width="{ww}" height="34" rx="12" fill="{fill}"/><text x="{x+16}" y="{y+22}" font-size="14" fill="{color}" class="body">{esc(q if i%2==0 else a)}</text><animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.08;.88;1" dur="22s" begin="{delay}s" repeatCount="indefinite"/></g>'
        b+=f'<g class="typing" opacity="0"><circle cx="{x+18}" cy="{y+17}" r="3" fill="{MUTED}"/><circle cx="{x+30}" cy="{y+17}" r="3" fill="{MUTED}"/><circle cx="{x+42}" cy="{y+17}" r="3" fill="{MUTED}"><animate attributeName="cy" values="17;10;17" dur=".55s" repeatCount="indefinite"/></circle><animate attributeName="opacity" values="1;0" dur="1.3s" begin="{delay}s" repeatCount="indefinite"/></g>'
    return base_svg(w,h,'About Abhijith — chat card','about',b)

def tech_card():
    w,h=1280,500;b=card_frame(w,h,'03 / tools · orbit system')
    groups=[('LANGUAGES',['Java','JavaScript','TypeScript','Dart','SQL','HTML5','CSS3','Python','C','C++','JSON','Bash'],ORANGE),('FRAMEWORKS',['Spring','React','Flutter','Next.js','Tailwind','Node.js','Express','Vite','FastAPI','Bootstrap','Material UI','Hibernate'],SAGE),('TOOLS & DATA',['Git','GitHub','PostgreSQL','MySQL','DBeaver','Docker','Postman','VS Code','Figma','Linux','Vercel','Firebase'],BUTTER)]
    for gi,(title,items,col) in enumerate(groups):
        cy=270+gi*0; cx=215+gi*425; rx=175; ry=76
        b+=f'<text x="{cx}" y="95" text-anchor="middle" class="mono" font-size="14" fill="{col}">{esc(title)}</text><ellipse cx="{cx}" cy="260" rx="{rx}" ry="{ry}" fill="none" stroke="{col}" stroke-opacity=".42" stroke-dasharray="4 7" stroke-width="2" transform="rotate(-13 {cx} 260)"/>'
        for j,item in enumerate(items):
            a=2*math.pi*j/len(items); x=cx+rx*math.cos(a); y=260+ry*math.sin(a); delay=j*.13+gi*.3
            slug={'Java':'java','JavaScript':'javascript','TypeScript':'typescript','Dart':'dart','SQL':'postgresql','HTML5':'html5','CSS3':'css3','Python':'python','C':'c','C++':'cplusplus','JSON':'json','Bash':'gnubash','Spring':'spring','React':'react','Flutter':'flutter','Next.js':'nextdotjs','Tailwind':'tailwindcss','Node.js':'nodedotjs','Express':'express','Vite':'vite','FastAPI':'fastapi','Bootstrap':'bootstrap','Material UI':'mui','Hibernate':'hibernate','Git':'git','GitHub':'github','PostgreSQL':'postgresql','MySQL':'mysql','DBeaver':'dbeaver','Docker':'docker','Postman':'postman','VS Code':'visualstudiocode','Figma':'figma','Linux':'linux','Vercel':'vercel','Firebase':'firebase'}.get(item,'')
            depth=1.0 if math.sin(a)>=0 else .78
            icon_path=ICONS.get(slug,{}).get('path','')
            brand={'Java':'#ED8B00','JavaScript':'#B79B00','TypeScript':'#3178C6','Dart':'#0175C2','SQL':'#4169E1','HTML5':'#E34F26','CSS3':'#1572B6','Python':'#3776AB','C':'#659AD2','C++':'#00599C','React':'#087EA4','Spring':'#6DB33F','Flutter':'#02569B','Next.js':'#A29C94','Tailwind':'#718C91','Node.js':'#539E43','Express':'#A29C94','Vite':'#B89C73','FastAPI':'#009688','Bootstrap':'#9B806B','Material UI':'#5C7F9A','Hibernate':'#59666C','Git':'#F05032','GitHub':'#A29C94','PostgreSQL':'#4169E1','MySQL':'#4479A1','DBeaver':'#897A5B','Docker':'#2496ED','Postman':'#FF6C37','VS Code':'#007ACC','Figma':'#F24E1E','Linux':'#FCC624','Vercel':'#F3EEE6','Firebase':'#FFCA28'}.get(item,'#35312B')
            logo=f'<path d="{icon_path}" transform="translate({x-10*depth:.1f} {y-10*depth:.1f}) scale({.83*depth:.2f})" fill="{brand}"/>' if icon_path else f'<text x="{x:.1f}" y="{y+4:.1f}" text-anchor="middle" font-size="8" class="mono" fill="#282521">{esc(item[:7])}</text>'
            b+=f'<g><circle cx="{x:.1f}" cy="{y:.1f}" r="{24*depth:.1f}" fill="url(#ball)" stroke="#B7AD9E" stroke-width="1.2"/><circle cx="{x-7:.1f}" cy="{y-9:.1f}" r="5" fill="#fff" opacity="{.65 if depth<1 else .9}"/>{logo}<animate attributeName="opacity" values="{.7 if depth<1 else 1};1;{.7 if depth<1 else 1}" dur="4s" repeatCount="indefinite"/><animateTransform attributeName="transform" type="rotate" from="{0 if gi%2==0 else 360} {cx} 260" to="{360 if gi%2==0 else 0} {cx} 260" dur="{18 if gi%2==0 else 22}s" repeatCount="indefinite"/></g>'
    defs='<radialGradient id="ball" cx="30%" cy="22%"><stop stop-color="#fffdf7"/><stop offset=".55" stop-color="#D9D0C3"/><stop offset=".88" stop-color="#B7AD9E"/><stop offset="1" stop-color="#71695F"/></radialGradient>'
    return base_svg(w,h,'Technology stack — orbiting tools','stack',b,defs)

def stats_card(d):
    w,h=630,330;b=card_frame(w,h,'04a / github stats')
    vals=[('COMMITS',d['commits']),('PULL REQUESTS',d['prs']),('ISSUES',d['issues']),('STARS',d['total_stars']),('FOLLOWERS',d['followers']),('REPOS',d['public_repos']),('CONTRIBUTED TO',d['contributed_to'])]
    maxv=max([v for _,v in vals]+[1]);
    for i,(label,val) in enumerate(vals):
        x=34+i*82; bh=22+95*math.log1p(val)/math.log1p(maxv); y=250-bh
        b+=f'<path d="M{x} 250 l16 -9 l44 0 l-16 9 Z" fill="#5D4A31"/><path d="M{x+44} {250-bh} l16 -9 v105 l-16 9 Z" fill="#A35C2B"/><rect x="{x}" y="{y}" width="44" height="{bh}" rx="4" fill="{[ORANGE,BUTTER,SAGE,BLUSH][i%4]}"><animate attributeName="height" values="0;{bh};{bh}" dur="2.4s" begin="{i*.16:.2f}s" fill="freeze"/><animate attributeName="y" values="250;{y};{y}" dur="2.4s" begin="{i*.16:.2f}s" fill="freeze"/></rect><text x="{x+22}" y="{y-9}" text-anchor="middle" class="head" font-size="17">{val}</text><text x="{x+22}" y="274" text-anchor="middle" class="mono" font-size="9">{label}</text>'
    b+='<g><circle cx="520" cy="91" r="42" fill="#8B6424" stroke="#FFD45C" stroke-width="4"/><circle cx="520" cy="91" r="34" fill="url(#coin)" stroke="#F5D77B"/><text x="520" y="104" text-anchor="middle" class="head" font-size="38" fill="#342516">A</text><animateTransform attributeName="transform" type="rotate" values="0 520 91;180 520 91;360 520 91" dur="6s" repeatCount="indefinite"/></g>'
    return base_svg(w,h,'GitHub statistics','stats',b,'<radialGradient id="coin"><stop stop-color="#FFF0A6"/><stop offset=".7" stop-color="#D7A83F"/><stop offset="1" stop-color="#80551D"/></radialGradient>')

def languages_card(d):
    w,h=630,330;b=card_frame(w,h,'04b / languages by bytes')
    langs=sorted(d['languages'].items(),key=lambda x:x[1],reverse=True)[:6]; total=sum(v for _,v in langs) or 1; colors=[ORANGE,BUTTER,SAGE,BLUSH,'#C8B8A5','#858B91']
    cx,cy,r=174,171,88; angle=-90
    for i,(name,val) in enumerate(langs):
        pct=val/total; end=angle+pct*360; large=1 if end-angle>180 else 0
        x1=cx+r*math.cos(math.radians(angle));y1=cy+r*math.sin(math.radians(angle));x2=cx+r*math.cos(math.radians(end));y2=cy+r*math.sin(math.radians(end))
        b+=f'<path d="M{cx} {cy} L{x1:.2f} {y1:.2f} A{r} {r} 0 {large} 1 {x2:.2f} {y2:.2f} Z" fill="{colors[i]}" stroke="{BG}" stroke-width="3" transform="rotate(-8 {cx} {cy})"><animateTransform attributeName="transform" type="translate" values="0 -60;0 0;0 {(-8 if i==0 else 0)};0 0" keyTimes="0;.35;.75;1" dur="6s" begin="{i*.18:.2f}s" repeatCount="indefinite"/></path>'
        b+=f'<path d="M{x1+8:.2f} {y1+8:.2f} A{r} {r} 0 {large} 1 {x2+8:.2f} {y2+8:.2f} L{x2:.2f} {y2:.2f} A{r} {r} 0 {large} 0 {x1:.2f} {y1:.2f} Z" fill="#000" opacity=".18"/>'
        angle=end
    for i,(name,val) in enumerate(langs):
        pct=val/total*100;y=95+i*34
        b+=f'<circle cx="340" cy="{y}" r="5" fill="{colors[i]}"/><text x="356" y="{y+5}" class="body" font-size="15">{esc(name)}</text><text x="580" y="{y+5}" text-anchor="end" class="mono" font-size="14">{pct:.1f}%</text>'
    return base_svg(w,h,'Most used programming languages','languages',b)

def streak_card(d):
    w,h=1280,250;b=card_frame(w,h,'05 / contribution streak')
    days=d.get('calendar',[]); streak=0; longest=0;run=0
    for x in days:
        run=run+1 if x['count'] else 0; longest=max(longest,run)
    for x in reversed(days):
        if x['count']:streak+=1
        else:break
    longest=0; longest_start=longest_end=None; run=0; run_start=None
    for item in days:
        if item['count']:
            if run==0:run_start=item['date']
            run+=1
            if run>longest: longest=run; longest_start=run_start; longest_end=item['date']
        else:run=0;run_start=None
    current_range=f"{days[-streak]['date']} — {days[-1]['date']}" if streak and len(days)>=streak else 'No active streak'
    longest_range=f"{longest_start} — {longest_end}" if longest_start else 'No recorded streak'
    period_range=f"{days[0]['date']} — {days[-1]['date']}" if days else 'No contribution dates'
    vals=[('TOTAL CONTRIBUTIONS',d['contributions'],period_range),('CURRENT STREAK',streak,current_range),('LONGEST STREAK',longest,longest_range)]
    for i,(lab,val,date_range) in enumerate(vals):
        x=95+i*410;b+=f'<text x="{x}" y="112" class="mono" font-size="13">{lab}</text><text x="{x}" y="180" class="head" font-size="58">{val}</text><text x="{x}" y="211" class="mono" font-size="10">{esc(date_range)}</text>'
        if i==1:b+=f'<path d="M{x+205} 118 C{x+170} 150 {x+198} 168 {x+204} 174 C{x+211} 163 {x+229} 150 {x+205} 118 Z" fill="{ORANGE}"/><path d="M{x+204} 146 C{x+190} 159 {x+202} 168 {x+205} 171 C{x+216} 158 {x+210} 151 {x+204} 146 Z" fill="{BUTTER}"/><circle cx="{x+290}" cy="143" r="39" fill="none" stroke="#34383D" stroke-width="8"/><circle cx="{x+290}" cy="143" r="39" fill="none" stroke="{ORANGE}" stroke-width="8" stroke-dasharray="{min(245,streak/365*245):.1f} 245" transform="rotate(-90 {x+290} 143)"/>'
    return base_svg(w,h,'Contribution streaks','streak',b)

def contribution_card(d):
    w,h=1280,330;b=card_frame(w,h,'06 / contribution tetris')
    days=d.get('calendar',[])
    if len(days)<365:
        start=date.today()-timedelta(days=364); days=[{'date':(start+timedelta(days=i)).isoformat(),'count':0} for i in range(365)]
    days=days[-371:]; maxc=max([x['count'] for x in days]+[1]);
    # align to 53 columns x 7 rows
    days=days[-371:]; cell=13; gap=5; ox=72; oy=112
    for i,item in enumerate(days):
        col=i//7; row=i%7
        if col>52:continue
        cnt=item['count']; level=0 if cnt==0 else min(5,1+int((cnt/maxc)*4)); color=HEAT[level]
        delay=col*.13+row*.012
        today_class=' today' if i==len(days)-1 else ''
        busy_title='Busiest day · ' if cnt==maxc and cnt>0 else ''
        busy_stroke=ORANGE if cnt==maxc and cnt>0 else 'none'
        b+=f'<rect class="reveal{today_class}" x="{ox+col*(cell+gap)}" y="{oy+row*(cell+gap)}" width="{cell}" height="{cell}" rx="3" fill="{color}" stroke="{busy_stroke}" stroke-width="1.5" opacity="0"><title>{busy_title}{item["date"]}: {cnt} contributions</title><animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.08;.92;1" dur="16s" begin="{delay:.2f}s" repeatCount="indefinite"/><animate attributeName="y" values="{oy+row*(cell+gap)-90};{oy+row*(cell+gap)+3};{oy+row*(cell+gap)};{oy+row*(cell+gap)}" keyTimes="0;.12;.2;1" dur="16s" begin="{delay:.2f}s" repeatCount="indefinite"/></rect>'
    # month labels + weekday labels
    for i,m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC']):
        x=ox+i*4*(cell+gap); b+=f'<text x="{x}" y="91" class="mono" font-size="10">{m}</text>'
    for i,day in enumerate(['MON','','WED','','FRI','','']): b+=f'<text x="26" y="{oy+10+i*(cell+gap)}" class="mono" font-size="9">{day}</text>'
    b+=f'<path d="M55 70 H1225" stroke="#555" stroke-width="3"/><rect x="{ox}" y="58" width="25" height="13" rx="3" fill="{BUTTER}"><animate attributeName="x" values="{ox};1220;{ox}" dur="16s" repeatCount="indefinite"/></rect><path d="M80 70 v25 m-9 -2 l9 8 l9 -8" stroke="{BUTTER}" stroke-width="4" fill="none"><animateTransform attributeName="transform" type="translate" values="0 0;1140 0;0 0" dur="16s" repeatCount="indefinite"/></path>'
    b+='<text x="900" y="290" class="mono" font-size="11">LESS</text>'
    for i,c in enumerate(HEAT):b+=f'<rect x="945" y="278" width="15" height="15" rx="3" fill="{c}"/>'
    b+='<text x="1060" y="290" class="mono" font-size="11">MORE</text>'
    return base_svg(w,h,'Contribution calendar — animated Tetris grid','calendar',b)

def activity_card(d):
    w,h=1280,260;b=card_frame(w,h,'07 / recent activity')
    vals=[x['count'] for x in d.get('calendar',[])[-60:]] or [0]*60; vals=(vals+([0]*60))[-60:]; peak=max(vals) if vals else 0
    pts=[]
    for i,v in enumerate(vals):pts.append((80+i*18,195-v/max(peak,1)*112))
    path='M'+' L'.join(f'{x:.1f},{y:.1f}' for x,y in pts)
    b+=f'<path d="M60 200 H1220 M60 160 H1220 M60 120 H1220 M60 80 H1220" stroke="#34383D" stroke-dasharray="3 7" fill="none"/>'
    b+=f'<path d="{path}" transform="translate(0 9)" fill="none" stroke="#70462D" stroke-width="8" stroke-linejoin="round"/><path d="{path}" fill="none" stroke="url(#act)" stroke-width="5" stroke-linejoin="round"/><path d="{path} L1142 205 L80 205 Z" fill="url(#area)" opacity=".55"/><circle r="7" fill="{BUTTER}" stroke="{ORANGE}" stroke-width="3"><animateMotion dur="8s" repeatCount="indefinite" path="{path[1:]}"/></circle>'
    b+=f'<rect x="{max(80,pts[vals.index(peak)][0]-40)}" y="{max(65,pts[vals.index(peak)][1]-34)}" width="100" height="25" rx="12" fill="{ORANGE}"/><text x="{max(130,pts[vals.index(peak)][0]+10)}" y="{max(83,pts[vals.index(peak)][1]-17)}" class="mono" font-size="11" fill="#171512">PEAK · {peak}</text>'
    defs='<linearGradient id="act"><stop stop-color="#FFD45C"/><stop offset="1" stop-color="#FF8A3D"/></linearGradient><linearGradient id="area" x2="0" y2="1"><stop stop-color="#FF8A3D" stop-opacity=".55"/><stop offset="1" stop-color="#FF8A3D" stop-opacity="0"/></linearGradient>'
    return base_svg(w,h,'Contribution activity — last 60 days','activity',b,defs)

def trophies_card(d):
    w,h=1280,310;b=card_frame(w,h,'08 / trophy cabinet')
    items=[('COMMITS',d['commits']),('STARS',d['total_stars']),('PULL REQUESTS',d['prs']),('REPOSITORIES',d['public_repos']),('FOLLOWERS',d['followers']),('ISSUES',d['issues']),('YEARS',max(0,(date.today()-date.fromisoformat(d['createdAt'][:10])).days//365))]
    for i,(lab,val) in enumerate(items):
        x=100+i*178; color='#D9A93F' if val>=100 else '#AAB4BE' if val>=20 else '#B77A50'
        b+=f'<ellipse cx="{x}" cy="239" rx="47" ry="10" fill="#272A2F"/><path d="M{x-30} 220 h60 l-7 13 h-46 Z" fill="#6E552C"/><path d="M{x-18} 165 h36 v54 h-36 Z" fill="{color}"/><path d="M{x-18} 165 q-35 -10 -28 -42 q18 -6 34 24 M{x+18} 165 q35 -10 28 -42 q-18 -6 -34 24" fill="none" stroke="{color}" stroke-width="8"/><circle cx="{x}" cy="157" r="20" fill="url(#metal)" stroke="#F8D77C"/><text x="{x}" y="163" text-anchor="middle" class="head" font-size="16" fill="#2B2419">{i+1}</text><text x="{x}" y="266" text-anchor="middle" class="mono" font-size="10">{lab}</text><text x="{x}" y="288" text-anchor="middle" class="head" font-size="18">{val}</text><rect x="{x-40}" y="298" width="80" height="4" rx="2" fill="#30343A"/><rect x="{x-40}" y="298" width="{min(80,val/100*80):.1f}" height="4" rx="2" fill="{color}"/>'
    return base_svg(w,h,'GitHub achievement trophy cabinet','trophies',b,'<linearGradient id="metal"><stop stop-color="#FFF0B2"/><stop offset=".5" stop-color="#D4A23D"/><stop offset="1" stop-color="#80551D"/></linearGradient>')

def achievements_card(ach):
    w,h=1280,250;b=card_frame(w,h,'09 / github achievements')
    names=ach[:7] if ach else [{'name':'Achievement data unavailable','tier':1}]
    for i,item in enumerate(names):
        name=item['name'] if isinstance(item,dict) else str(item); tier=item.get('tier',1) if isinstance(item,dict) else 1
        x=110+i*176; col=[BUTTER,'#BFC7CE','#C58A62',SAGE,BLUSH,ORANGE,'#B8A8D6'][i%7]
        b+=f'<polygon points="{x},90 {x+44},115 {x+44},165 {x},190 {x-44},165 {x-44},115" fill="{col}" stroke="#F3EEE6" stroke-opacity=".5"/><path d="M{x} 105 l10 23 l24 2 l-18 15 l6 23 l-22 -13 l-22 13 l6 -23 l-18 -15 l24 -2 Z" fill="#27231D"/><text x="{x}" y="215" text-anchor="middle" class="mono" font-size="10">{esc(name[:20])}</text>'
        if tier>1:b+=f'<g><rect x="{x+20}" y="82" width="35" height="18" rx="9" fill="{ORANGE}"/><text x="{x+37}" y="95" text-anchor="middle" class="mono" font-size="10" fill="#21170F">x{tier}</text><animateTransform attributeName="transform" type="rotate" values="0 {x+37} 91;360 {x+37} 91" dur="8s" repeatCount="indefinite"/></g>'
    return base_svg(w,h,'GitHub achievements','achievements',b)

def competitive_card():
    w,h=1280,220;b=card_frame(w,h,'10 / problem solving')
    cards=[('LeetCode','Problem solving practice',ORANGE,'LC'),('CodeChef','Competitive programming',BLUSH,'CC'),('GeeksforGeeks','DSA and fundamentals',SAGE,'GFG'),('HackerRank','Skill-based challenges',BUTTER,'HR')]
    for i,(name,desc,col,mark) in enumerate(cards):
        x=35+i*310;b+=f'<rect x="{x}" y="75" width="285" height="118" rx="14" fill="{col}"/><text x="{x+20}" y="124" class="head" font-size="31" fill="#211D18">{mark}</text><text x="{x+75}" y="113" class="head" font-size="19" fill="#211D18">{name}</text><text x="{x+75}" y="139" class="body" font-size="11" fill="#211D18">{desc}</text><rect x="{x+20}" y="165" width="245" height="5" rx="2" fill="#211D18" opacity=".18"/><rect x="{x+20}" y="165" width="42" height="5" rx="2" fill="#211D18" opacity=".6"/><text x="{x+263}" y="92" text-anchor="end" class="mono" font-size="10" fill="#211D18">TRACKING SOON</text>'
    return base_svg(w,h,'Competitive programming platforms','competitive',b)

def projects_card(d):
    w,h=1280,260;b=card_frame(w,h,'11 / selected projects')
    projects=[('Personal Portfolio Website','Responsive portfolio for skills, projects and experience.','TypeScript',BUTTER,'https://vercel.app'),('Beoz Electronics','Full-stack electronics store with product and shopping flows.','Java',ORANGE,'https://github.com/codewithabhijith'),('Life//OS','Life planning app for goals, tasks and personal progress.','TypeScript',SAGE,'https://embarko.ai'),('truKom Ecosystem','Cycling apps, ride portal management and admin dashboards.','Dart',BLUSH,'https://github.com/codewithabhijith')]
    repo_nodes=d.get('repos',[])
    needles=['portfolio','beoz','life','trukom']
    for i,(name,desc,lang,col,url) in enumerate(projects):
        match=next((r for r in repo_nodes if needles[i] in r.get('name','').lower()),None)
        url=match.get('url') if match else 'https://github.com/codewithabhijith'
        x=35+i*310;b+=f'<a xlink:href="{url}" target="_blank"><rect x="{x}" y="75" width="285" height="150" rx="14" fill="{col}"/><text x="{x+18}" y="105" class="head" font-size="17" fill="#211D18">{esc(name)}</text><rect x="{x+218}" y="86" width="50" height="20" rx="10" fill="#211D18"/><text x="{x+223}" y="100" text-anchor="middle" class="mono" font-size="9" fill="#F3EEE6">PUBLIC</text><text x="{x+18}" y="139" class="body" font-size="12" fill="#211D18">{esc(desc[:38])}</text><text x="{x+18}" y="157" class="body" font-size="12" fill="#211D18">{esc(desc[38:76])}</text><rect x="{x+18}" y="183" width="85" height="24" rx="12" fill="#211D18"/><text x="{x+60}" y="199" text-anchor="middle" class="mono" font-size="10" fill="#F3EEE6">{lang}</text>'
        chip_sets=[['react','typescript','tailwindcss'],['html5','css3','java','spring','postgresql'],['react','typescript','tailwindcss'],['flutter','dart','postgresql']]
        for j,slug in enumerate(chip_sets[i]):
            px=x+112+j*42; icon_path=ICONS.get(slug,{}).get('path','')
            b+=f'<rect x="{px}" y="183" width="36" height="24" rx="7" fill="#211D18"/>'
            if icon_path:b+=f'<path d="{icon_path}" transform="translate({px+10} 188) scale(.58)" fill="#F3EEE6"/>'
            else:b+=f'<text x="{px+18}" y="199" text-anchor="middle" class="mono" font-size="8" fill="#F3EEE6">{slug[:3].upper()}</text>'
        b+='</a>'
    return base_svg(w,h,'Selected projects','projects',b)

def links_card():
    w,h=1280,170;b=card_frame(w,h,'12 / find me elsewhere')
    links=[('GitHub','https://github.com/codewithabhijith','github'),('Email','mailto:abhijithabhisvijayan@gmail.com','gmail'),('LinkedIn','https://www.linkedin.com/in/abhijithsvijayan/','linkedin'),('Portfolio','https://vercel.app','vercel'),('LeetCode','https://leetcode.com/','leetcode'),('CodeChef','https://www.codechef.com/','codechef'),('HackerRank','https://www.hackerrank.com/','hackerrank')]
    for i,(label,url,slug) in enumerate(links):
        x=20+i*178; icon_path=ICONS.get(slug,{}).get('path','')
        b+=f'<a xlink:href="{url}" target="_blank"><rect x="{x}" y="78" width="171" height="52" rx="13" fill="#22262A" stroke="#44494F"/>'
        if icon_path:b+=f'<path d="{icon_path}" transform="translate({x+20} 94) scale(.85)" fill="{[ORANGE,BUTTER,SAGE,BLUSH][i%4]}"/>'
        else:b+=f'<text x="{x+22}" y="111" class="head" font-size="19" fill="{[ORANGE,BUTTER,SAGE,BLUSH][i%4]}">{slug[:2].upper()}</text>'
        b+=f'<text x="{x+52}" y="109" class="body" font-size="13">{label}</text><path d="M{x+15} 139 H{x+156}" stroke="{ORANGE}" stroke-width="2"><animate attributeName="stroke-dasharray" values="0 128;128 0" dur="2.5s" repeatCount="indefinite"/></path></a>'
    return base_svg(w,h,'Contact and social links','links',b)

def footer_card():
    w,h=1280,90;footer_text="Thanks for stopping by — let’s build something that scales."
    cursor_x=640+font_width(footer_text,18,mono=True)/2+7
    b=f'<rect class="bg" x="1" y="1" width="1278" height="88" rx="18"/><defs><clipPath id="footerClip"><rect class="footerReveal" x="40" y="25" width="0" height="40"><animate attributeName="width" values="0;1200" dur="4.5s" fill="freeze"/></rect></clipPath></defs><g clip-path="url(#footerClip)"><text x="640" y="53" text-anchor="middle" class="mono" font-size="18" fill="{FG}">{footer_text}</text><rect class="pulse" x="{cursor_x:.1f}" y="37" width="9" height="18" fill="{ORANGE}"/></g>'
    return base_svg(w,h,'Thanks for stopping by','footer',b)

def refresh_icons():
    global ICONS
    path=PROFILE/'icons.json'
    try: data=json.loads(path.read_text(encoding='utf-8'))
    except Exception: data={'source':'Simple Icons','icons':{}}
    icons=data.setdefault('icons',{})
    if not TOKEN:
        ICONS=icons
        return
    for slug in ['github','java','javascript','typescript','dart','react','spring','flutter','postgresql','mysql','git','nextdotjs','tailwindcss','html5','css3','python','docker','figma','leetcode','linkedin','gmail','vercel','cplusplus','c','json','gnubash','nodedotjs','express','vite','fastapi','bootstrap','mui','hibernate','dbeaver','postman','visualstudiocode','linux','firebase','codechef','hackerrank']:
        if slug in icons: continue
        try:
            raw,_=request(f'https://raw.githubusercontent.com/simple-icons/simple-icons/develop/icons/{slug}.svg',timeout=5)
            svg=raw.decode('utf-8','ignore'); m=re.search(r'<path[^>]*d=\"([^\"]+)\"',svg)
            if m: icons[slug]={'viewBox':'0 0 24 24','path':m.group(1)}
        except Exception: pass
    path.write_text(json.dumps(data,indent=2),encoding='utf-8')
    ICONS=icons

def main():
    OUT.mkdir(parents=True,exist_ok=True); (PROFILE/'fonts').mkdir(exist_ok=True)
    d=load_data(); ach=get_achievements(); refresh_icons(); avatar,avatar_uri=fetch_avatar(d['avatar'])
    if d.get('sample'): avatar_uri=''
    load_fonts()
    cards={'01-header.svg':svg_header(d,avatar_uri,avatar),'02-about.svg':bubble_card(),'03-tech-stack.svg':tech_card(),
      '04a-github-stats.svg':stats_card(d),'04b-languages.svg':languages_card(d),'05-streak.svg':streak_card(d),
      '06-contribution-tetris.svg':contribution_card(d),'07-activity.svg':activity_card(d),'08-trophies.svg':trophies_card(d),
      '09-achievements.svg':achievements_card(ach),'10-competitive.svg':competitive_card(),'11-projects.svg':projects_card(d),
      '12-links.svg':links_card(),'13-footer.svg':footer_card()}
    cards=embed_font_subsets(cards)
    # Generate each SVG deterministically; remove stale generated cards.
    for old in OUT.glob('*.svg'):
        if old.name not in cards:old.unlink()
    for name,content in cards.items():(OUT/name).write_text(content,encoding='utf-8')
    # README is deliberately image-only so GitHub's SVG sandbox renders cards independently.
    rows=['<!-- Generated by profile/render.py. Do not edit card markup by hand. -->','# Abhijith V S · Software Engineer','']
    rows += ['<p align="center"><img src="profile/cards/01-header.svg" width="100%" alt="GitHub profile header" /></p>','']
    rows += ['<p align="center"><img src="https://komarev.com/ghpvc/?username=codewithabhijith&amp;color=FF8A3D&amp;style=flat" alt="Profile views" /></p>','']
    for f in ['02-about.svg','03-tech-stack.svg']:
        rows += [f'<p align="center"><img src="profile/cards/{f}" width="100%" alt="{f[:-4].replace("-"," ")}" /></p>','']
    rows += ['<p align="center">','  <img src="profile/cards/04a-github-stats.svg" width="49%" alt="GitHub statistics" />','  <img src="profile/cards/04b-languages.svg" width="49%" alt="Most used languages" />','</p>','']
    for f in ['05-streak.svg','06-contribution-tetris.svg','07-activity.svg','08-trophies.svg','09-achievements.svg','10-competitive.svg','11-projects.svg']:
        rows += [f'<p align="center"><img src="profile/cards/{f}" width="100%" alt="{f[:-4].replace("-"," ")}" /></p>','']
    rows += ['<p align="center">']
    for f in ['12-links.svg']:
        rows += [f'  <img src="profile/cards/{f}" width="100%" alt="Contact links" />']
    rows += ['</p>','<p align="center"><img src="profile/cards/13-footer.svg" width="100%" alt="Footer" /></p>','', '<!-- Profile cards are refreshed daily by GitHub Actions. -->']
    (ROOT/'README.md').write_text('\n'.join(rows)+'\n',encoding='utf-8')
    print(f'Rendered {len(cards)} SVG cards to {OUT}; STATIC={int(STATIC)}')

if __name__=='__main__':main()
