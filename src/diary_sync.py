"""Local two-way adapter. Only title and slots leave the diary."""
import datetime as dt, hashlib, json, os, re, sys, tempfile, uuid, fcntl
from collections import defaultdict
from pathlib import Path
from urllib.request import build_opener, ProxyHandler, Request
from urllib.error import HTTPError

START = dt.date.today().isoformat()
DAY = re.compile(r"^#\s+(\d{4})[年./-](\d{1,2})[月./-](\d{1,2})(?:日|\b)")
CLOCK = r"(\d{1,2})\s*[:：]\s*(\d{2})"
LINE = re.compile(r"^((?:#{3}\s+|[-*]\s+(?:\[[ xX]\]\s+)?)?)(上午|下午|晚上|中午|早上|凌晨)?\s*"+CLOCK+r"(?:\s*[—–~～至到-]\s*"+CLOCK+r")?(?:\s*[:：、]\s*|\s+)(\S.*)$")
TAG = re.compile(r"\s*<!--zx:([a-f0-9]{16}):(\d+)-->\s*$")
STATUS = re.compile(r"\s*[（(](已完成|待办|已取消|进行中|未完成)[)）]$")
PHASES = ['未开始','PRD 中','PRD 待评','设计稿待评','技术方案待评','待排期','开发中','测试中','已上线']
def norm(s):
    return re.sub(r'[\s·：:，,、｜|【】\[\]《》]', '', s.lower().replace('－','-').replace('–','-'))
def sha(b):return hashlib.sha256(b).hexdigest()
def key(id):return sha(id.encode())[:16]
def section(hour):
    return '上午' if hour<12 else '中午' if hour<14 else '下午' if hour<18 else '晚上'
def atomic(path,b):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(b);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def write_json(p,data):atomic(p,json.dumps(data,ensure_ascii=False,indent=2).encode())
def parse(line,period):
    raw=line.rstrip('\r\n')
    text=raw;marker=None
    z=LINE.fullmatch(text.rstrip())
    if not z:return
    prefix,part,h,a,k,b,title=z.groups()
    part=part or period
    h,a=int(h),int(a)
    if len(z[3])==1 and 1<=h<12 and part in ('下午','晚上','中午'):h+=12
    if h>=24 or a>=60:return
    t=h*60+a
    if k:
        k,b=int(k),int(b)
        if k==0 and b==0 and h>0:k=24
        if len(z[5])==1 and 1<=k<12 and (part in ('下午','晚上','中午') or k<h<=12):k+=12
        if b>=60:return
        end=k*60+b
    else:end=min(1440,t+30)
    if not t<end<=1440:return
    fmt=lambda n:f'{n//60:02}:{n%60:02}'
    status=STATUS.search(title)
    suffix=title[status.start():] if status else ''
    title=STATUS.sub('',title).strip()
    if not title or len(title)>240 or '<!--' in title or title.startswith(('![[','http://','https://')):return
    return dict(title=title,slot=[fmt(t),fmt(end)],marker=marker,prefix=prefix,suffix=suffix,
        done=bool(re.search(r'\[[xX]\]',prefix)) or bool(status and status[1]=='已完成'),raw=text)

EMPTY=['','']
GROUPS={'W1':['PRD','设计','开发','测试'],'W2':['数据分析','知识库维护','周报复盘','其他任务'],'W3':['软件技巧','AI 自动化']}
HEADERS={'工作':'工作','个人':'生活','生活':'生活','购物':'购物','待买':'购物','购物清单':'购物','W2 业务':'W2','W3 提效':'W3'}
def classify(r,group):
    text=r['title']
    tag=re.match(r'^【((?:工作|生活|个人|购物|需求|W1|W2|W3)(?:[·｜|：:][^】]+)?)】\s*',text)
    label=tag[1] if tag else group
    if tag:text=text[tag.end():].strip()
    bits=[t.strip() for t in re.split('[·｜|：:]',label)]
    area=bits[0]
    if not text:return False
    price=re.search(r'\s*[（(]实付\s*[¥￥]?\s*(\d{1,9}(?:\.\d{1,2})?)\s*元?[)）]$',text)
    if price and (area=='购物' or shop(text)):
        from decimal import Decimal
        r['cents']=int(Decimal(price[1])*100)
        r['price']=text[price.start():];text=text[:price.start()]
    r.update(label=tag[0] if tag else '',title=text,kind=area,parts=bits)
    return bool(text)
def quote(s):
    # Only a single balanced outer pair is a task. Book titles may nest.
    m=re.fullmatch(r'((?:### |[-*] (?:\[[ xX]\] )?)?)「(.*)」',s.strip())
    if not m:return
    depth=0
    for c in m[2]:
        depth+=(c=='「')-(c=='」')
        if depth<0:return
    if depth==0:return m[1],m[2].strip()

def migrate():
    if state.get('format')=='quotes':return
    known={key(id):id for id in state['base']}
    for p,lines in texts.items():
        for n,line in enumerate(lines):
            raw=line.rstrip('\r\n')
            m=TAG.search(raw)
            if not m or m[1] not in known or state['base'][known[m[1]]]['day']<START:continue
            id=known[m[1]];body=raw[:m.start()]
            old=state['base'][id]
            if not quote(body):
                if body.startswith('### ') and old['title'] in body and int(m[2])<len(old['slots']):
                    slot=old['slots'][int(m[2])]
                    expected='–'.join(slot)
                    if body.startswith('### '+expected+' '):
                        body='「'+expected+' '+old['title']+'」'
                    else:body='「'+body[4:]+'」'
                else:
                    state.setdefault('detached',{})[id]=True
            lines[n]=body+line[len(raw):]
    state['format']='quotes'

def bind(rows):
    # Match exact rows first, then only unambiguous single-field edits.
    saved={(id,i):(v['day'],v['title'],slot) for id,v in state['base'].items()
           for i,slot in enumerate(v['slots'])}
    for level in (3,2):
        proposals=defaultdict(list)
        for r in rows:
            if r['marker'] or r.get('skip'):continue
            matches=[]
            for k,(day,title,slot) in saved.items():
                if level==2 and (k[0] in state.get('detached',{}) or k[0] not in tasks):continue
                if level==2 and (slot==EMPTY or r['slot']==EMPTY) and title!=r['title']:continue
                if sum((day==r['day'],title==r['title'],slot==r['slot']))==level:matches.append(k)
            if len(matches)>1:
                issue(r['day']+' 多个可能的原任务，未合并');r['skip']=True
            elif matches:proposals[matches[0]].append(r)
        for (id,i),candidates in proposals.items():
            if len(candidates)>1:
                for r in candidates:r['skip']=True
                issue(candidates[0]['day']+' 重复或歧义时间行');continue
            r=candidates[0]
            r['marker']=(key(id),i)
            state.get('detached',{}).pop(id,None)
            del saved[id,i]
    for r in rows:
        if r['marker'] or r.get('skip'):continue
        # Both title and time changed: safer to ask than create a duplicate.
        if any(day==r['day'] and k[0] in tasks and k[0] not in state.get('detached',{})
               for k,(day,title,slot) in saved.items()):
            issue(r['day']+' 原引号行缺失，新增项待核对');r['skip']=True
    return [r for r in rows if not r.get('skip')]

def scan(texts):
    days=defaultdict(list);rows=[];phases=[]
    for path,lines in texts.items():
        day=None;period='';group='';planning=False;fence=None;private=False
        for i,line in enumerate(lines):
            s=line.rstrip().lstrip('\ufeff')
            if not fence and (private or s.lstrip().startswith('%%')):
                if s.count('%%')%2:private=not private
                continue
            if s.lstrip().startswith(('```','~~~')):
                ch=s.lstrip()[:3]
                if not fence or fence==ch:fence=None if fence else ch
                continue
            if fence:continue
            if s.startswith('# '):
                day=None;period='';group='';planning=False
                m=DAY.match(s)
                if m:
                    try:day=dt.date(*map(int,m.groups())).isoformat()
                    except ValueError:continue
                    if day>=START:days[day].append((path,i))
                continue
            if not day or day<START:continue
            if s.startswith('## '):
                period=s[3:].strip();group='';planning=period in ('今日未排时间','接下来任务','今日任务');continue
            if period.strip('：: ') in ('感想','随笔','仅记录','私人记录','思考','资源','心得','随想') or s.startswith(('>','    ','\t','【仅记录】')):continue
            if re.match('^(感想|心得|备注|想法|记录|随笔)[：:]',s):
                group='';continue
            pair=quote(s)
            if not pair:
                # An unwrapped row is inert. It cannot be used as an edit.
                continue
            outer,inside=pair
            if inside.startswith(('新建需求：','新建项目：','需求：')):
                phases.append((day,inside));continue
            if inside.startswith('全天 '):
                inside='00:00 '+inside[3:].strip()
                r=parse(inside,'')
                if r:r['slot']=EMPTY
            else:r=parse(inside,period)
            if not r or r['prefix'] or r['title'].startswith('【仅记录】'):
                if re.match(r'^(?:上午|下午|晚上|中午)?\d+[:：]',inside):issue(day+' 引号内时间或标题待核对')
                continue
            if classify(r,''):
                r.update(day=day,path=path,line=i,period=period,outer=outer)
                rows.append(r)
    return days,rows,phases
def api(endpoint,data=None):
    req=Request(url+endpoint,json.dumps(data).encode() if data else None,{'Content-Type':'application/json'})
    with client.open(req,timeout=5) as r:return json.load(r)
def apply(x,patch,action='edit',source='Obsidian'):
    response=api('/items',dict(action=action,id=x['id'],version=x.get('version'),item=patch,source=source,eventId=str(uuid.uuid4())))
    x.update(patch);x.update(version=response['version'],status=response['status'])
    if action=='undo':x['cents']=None
def slots(x):return [[s['startTime'],s['endTime']] for s in x.get('slots') or []]
def slotdict(xs):return [dict(startTime=a,endTime=b) for a,b in xs if a]
def snap(x):return dict(day=x.get('date',''),title=x['title'],slots=slots(x) or [EMPTY])
def issue(msg):
    if msg not in issues:issues.append(msg)
def target(day):
    places=days.get(day,[])
    if len(places)>1:raise ValueError('日期重复')
    if places:return places[0][0]
    return root/'今日笔记-工作.md'
def add(day,slot,block):
    path=target(day);lines=texts[path];nl=newline[path]
    period=section(int(slot[0][:2])) if slot[0] else '今日未排时间'
    head=next((i for i,line in enumerate(lines) if DAY.match(line) and tuple(map(int,DAY.match(line).groups()))==tuple(map(int,day.split('-')))),None)
    if head is None:
        d=dt.date.fromisoformat(day)
        name=f"# {d.year}年{d.month}月{d.day}日 周{'一二三四五六日'[d.weekday()]}"
        lines.extend([nl*2,name+nl]);head=len(lines)-1
        days[day]=[(path,head)]
    stop=next((i for i in range(head+1,len(lines)) if lines[i].startswith('# ') or lines[i].strip()=='---'),len(lines))
    part=next((i for i in range(head+1,stop) if lines[i].strip()=='## '+period),None)
    if part is None:
        order=['上午','中午','下午','晚上','今日未排时间']
        pos=next((i for i in range(head+1,stop) if lines[i].startswith('## ') and lines[i][3:].strip() not in order[:order.index(period)+1]),stop)
        lines[pos:pos]=[nl,'## '+period+nl,nl,block+nl,nl]
    else:
        pos=stop;fence=None
        for i in range(part+1,stop):
            line=lines[i].strip()
            if line.startswith(('```','~~~','%%')):
                key=line[:2]
                if fence==key:fence=None
                elif not fence and not (key=='%%' and line.count('%%')%2==0):fence=key
                continue
            if fence:continue
            if lines[i].startswith('## '):pos=i;break
            pair=quote(lines[i].splitlines()[0]) if lines[i] else None
            nxt=parse(pair[1],period) if pair else None
            if nxt and nxt['slot'][0]>slot[0]:pos=i;break
        lines[pos:pos]=[nl,block+nl,nl]
def req_match(day,title):
    hits=[]
    for x in reqs:
        if x.get("month") and x["month"]!=day[:7]:continue
        num=x.get("number","").strip()
        if (num and re.search(r'(?<![\d-])'+re.escape(num)+r'(?![\d-])',title)) or norm(x['title'])==norm(title) or (len(norm(x['title']))>=3 and norm(x['title']) in norm(title)):hits.append(x)
    if len(hits)>1:issue(day+' 需求匹配不唯一')
    return hits[0] if len(hits)==1 else None
def new_parents(inputs):
    for day,t in inputs:
        m=re.fullmatch(r'新建(需求|项目)[：:]\s*([^|｜]{1,100})(?:[｜|]\s*(.+))?',t)
        if not m:continue
        kind='req' if m[1]=='需求' else 'project'
        title=m[2].strip()
        stage=m[3] or '未开始'
        number=''
        n=re.match(r'^(\d+-\d+-\d+)\s+(.+)',title)
        if n and kind=='req':number,title=n.groups()
        if stage not in PHASES or not title:issue(day+' 新建格式待核对');continue
        ident=key(day+kind+title+number)
        if ident in state.setdefault('created',{}):continue
        if any(x.get('kind')==kind and (kind=='project' or day[:7]==x.get('month')) and (norm(x['title'])==norm(title) or number and x.get('number')==number) for x in items.values()):continue
        id=str(uuid.uuid4());x={'id':id}
        apply(x,dict(kind=kind,month=day[:7],area='work' if kind=='req' else 'life',title=title,number=number,phase=stage),'create')
        items[id]=x
        if kind=='req':reqs.append(x)
        state['created'][ident]=id
        counts['created']+=1

def progress(inputs):
    # Only explicit states, never infer releases from a deadline or a subtask.
    changes=defaultdict(list)
    for day,t in inputs:
        if day>today or t.startswith('新建'):continue
        m=re.fullmatch(r'(.+?)\s*(?:[｜|：:→]|状态为|进入|改为)\s*([^｜|：:→]{1,12})[。]?',t)
        if m:
            label=re.sub(r'^(?:###\s+|[-*]\s+)?(?:需求|【需求】)[：: ]+', '', m[1])
            x=req_match(day,label)
            if x:changes[x['id']].append((day,m[2].rstrip('。')))
            elif label!=m[1]:issue(day+' 需求编号或标题待核对')
    for id,events in changes.items():
        x=items[id];day=max(t[0] for t in events)
        stages={norm(t[1]) for t in events if t[0]==day}
        if len(stages)!=1:issue(day+' 同一需求有多个阶段');continue
        phase={**{norm(s):s for s in PHASES},'待开发排期':'待排期','需求设计':'PRD 中'}.get(stages.pop())
        if not phase or state['phases'].get(id)==[day,phase]:continue
        if day < x.get('created','')[:10] or day < state['phases'].get(id,[''])[0]:continue
        if x.get('phase')!=phase:
            if x.get('phase') in PHASES and PHASES.index(phase)<PHASES.index(x['phase']):
                issue(day+' 阶段回退待核对');continue
            apply(x,dict(phase=phase),source='本地需求');counts['progress']+=1
        state['phases'][id]=[day,phase]


def read_rules(path):
    if not path.is_file() or path.is_symlink():
        if path.name=='分类关键词.md' and root.name=='测试日记':
            path=Path('分类关键词模板.md')
        else:
            issue('分类关键词.md 不可用，沿用上次规则')
            return state.get('rules',[])
    rules=[]
    allowed={'购物动作','购物物品','生活',*['购物·'+s for s in ['个人','对象','家人','宠物']],
             *[k+'·'+v for k in GROUPS for v in GROUPS[k]]}
    for n,line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(),1):
        if not line.strip().startswith('|'):continue
        cells=[s.strip() for s in line.strip()[1:].removesuffix('|').split('|')]
        if cells[0]=='分到哪里' or cells[0].startswith(('- -','---',':--')):continue
        if len(cells) not in (2,3) or (cells[0] not in allowed and not re.fullmatch(r'(生活|需求)·[^·]+',cells[0])):
            issue(f'关键词表第 {n} 行格式有误，沿用上次规则')
            return state.get('rules',[])
        split=lambda s:[v.strip() for v in re.split('[、,，]',s) if norm(v)]
        if cells[1]:rules.append([cells[0],split(cells[1]),split(cells[2] if len(cells)>2 else '')])
    if not rules:
        issue('关键词表为空，沿用上次规则')
        return state.get('rules',[])
    state['rules']=rules
    return rules

def matches(t):
    title=norm(t)
    for dest,yes,no in rules:
        if any(norm(w) in title for w in no):continue
        word=next((w for w in yes if norm(w) in title),None)
        if word:yield dest,word

def buy_signal(t):
    if re.search('购买率|购买流程|购买转化|买家|买方|买点分析|下单流程|下单转化|购买意愿|购买按钮',t):return ''
    intent=re.match(r'^(?:购物[：: ]|(?:给.{1,8})?(?:买(?!家|方|点分析|单率)|购买|采购|下单))',t)
    if intent:return intent[0]
    return next((word for dest,word in matches(t) if dest in ('购物动作','购物物品')),'')

def shop(t):return bool(buy_signal(t))
def category(v):
    keys=['area','parent']+({'work':['module','group'],'shop':['recipient']}.get(v.get('area'),[]))
    return {k:v.get(k,'') or (0 if k=='group' else '') for k in keys}

def route(r):
    day,t,bits=r['day'],r['title'],r['parts']
    label=bits[0];name=bits[1] if len(bits)>1 else ''
    hits=list(matches(t))
    signal=buy_signal(t)
    r['reason']='手写分类' if r['label'] else '日记分组'
    if label=='购物' or signal and (not r['label'] or re.match('^(给.{1,8})?(买|购买|采购|下单)',t)):
        rec=name if label=='购物' else ''
        if not rec:
            rec=next((d.split('·')[1] for d,w in hits if d.startswith('购物·')),'个人')
            r['reason']='购物关键词「'+signal+'」' if signal else '购物分组'
        if rec not in ['个人','对象','家人','宠物']:issue(day+' 购买对象待核对');return
        return dict(area='shop',recipient=rec,parent='')
    aliases=[(dest,word) for dest,word in hits if dest.startswith(('需求·','生活·'))]
    if not r['label'] and aliases:
        if len(set(a for a,b in aliases))>1:
            issue(day+' 多个项目别名命中，请标明归属');return
        label,name=aliases[0][0].split('·')
        r['reason']='别名「'+aliases[0][1]+'」'
    x=req_match(day,name or t) if label not in ('W2','W3','生活','个人') else None
    if label in ('需求','W1') and (not x or x.get('phase')=='未开始'):
        issue(day+' 需唯一匹配已开启的需求');return
    if x and x.get('phase')!='未开始':
        stage=bits[2].replace('阶段','').strip() if len(bits)>2 else ''
        if stage and stage not in GROUPS['W1']:issue(day+' 需求子阶段待核对');return
        phase=x.get('phase','')
        if not stage:stage=next((d.split('·')[1] for d,w in hits if d.startswith('W1·')),'')
        group=GROUPS['W1'].index(stage) if stage else (3 if phase in ('测试中','已上线') else 2 if phase in ('技术方案待评','开发中','待排期') else 1 if phase=='设计稿待评' else 0)
        r['reason']='当月需求匹配 · '+(stage or phase)
        return dict(area='work',module='W1',parent=x['id'],group=group)
    if not r['label'] and label in ('','生活','个人') and not name:
        found=[x for x in items.values() if x['kind']=='project' and len(norm(x['title']))>=2 and norm(x['title']) in norm(t)]
        if len(found)>1:issue(day+' 多个生活项目命中，请标明项目');return
        if found:
            r['reason']='生活项目名称'
            return dict(area='life',parent=found[0]['id'])
    if label in ('生活','个人'):
        project=''
        if name:
            options=[x['id'] for x in items.values() if x['kind']=='project' and norm(x['title'])==norm(name)]
            if len(options)!=1:issue(day+' 生活项目待核对');return
            project=options[0]
        return dict(area='life',parent=project)
    if not name:
        for dest,word in hits:
            if dest=='生活' and not label:
                r['reason']='关键词「'+word+'」'
                return dict(area='life',parent='')
            if dest.startswith(('W2·','W3·')) and (label not in ('W2','W3') or dest.startswith(label)):
                label,name=dest.split('·')
                r['reason']='关键词「'+word+'」'
                break
    mod='W3' if label=='W3' else 'W2'
    names=list(map(norm,GROUPS[mod]))
    if name and norm(name) not in names:issue(day+' 工作分组待核对');return
    if not name:r['reason']='默认分类，建议核对'
    group=names.index(norm(name)) if name else (0 if mod=='W3' else 3)
    return dict(area='work',module=mod,group=group,parent='')


def category_label(v):
    if v['area']=='shop':return '【购物·'+(v.get('recipient') or '个人')+'】'
    parent=items.get(v.get('parent'),{})
    if v['area']=='life':
        name=parent.get('title','')
        if not name:return '【生活】'
        return ('【生活·'+name+'】') if '·' not in name else ''
    mod=v.get('module','')
    if mod not in GROUPS:return '【工作】'
    name=parent.get('number') or parent.get('title','')
    group=GROUPS[mod][v['group']]
    return '【'+('需求·'+name if mod=='W1' else mod)+'·'+group+'】'
def pair_rows(rows):
    grouped=defaultdict(dict); blocked=set(); anchors={key(k):k for k in items}
    for r in rows:
        if not r['marker']:continue
        k,i=r['marker'];id=anchors.get(k)
        if not id or id not in tasks or i in grouped[id]:
            issue(r['day']+' 标记重复或任务已删除');blocked.add(id);continue
        grouped[id][i]=r
    for r in rows:
        if r['marker']:continue
        d,t,slot=r['day'],r['title'],r['slot']
        if len(days[d])!=1:issue(d+' 重复日期');continue
        props=route(r)
        if not props:continue
        exact=[];loose=[]
        for id,v in tasks.items():
            if v.get('date') and v['date']<START:continue
            if norm(v['title'])!=norm(t) or (v.get('status')=='done' and v.get('date')!=d):continue
            if props.get('parent') and props['parent']!=v.get('parent'):continue
            if r['label'] and (props['area']!=v['area'] or props.get('parent','')!=(v.get('parent') or '')):continue
            if props['area']=='shop' and (v['area']!='shop' or props['recipient']!=v.get('recipient')):continue
            if d!=v.get('date') and id in state['base']:continue
            if v.get('date')==d and slot in slots(v):exact.append((id,slots(v).index(slot)))
            elif not slots(v) and v.get('date','') in ('',d) and not v.get('legacy'):loose.append((id,0))
        options=exact or loose
        if len(options)>1:issue(d+' 同名任务待核对');continue
        if options:
            id,i=options[0]
            if i in grouped[id]:
                issue(d+' 重复时间行');continue
        else:
            if any(norm(t)==norm(v['title']) and d==v['day'] and slot in v['slots'] for v in state['base'].values()):
                issue(d+' 原任务缺失，未重建');continue
            id=str(uuid.uuid4());i=0
            patch=dict(title=t,kind='task',date=d,slots=slotdict([slot]),**props)
            if not r['kind'] and not props.get('parent') and props['area']!='shop' and slot!=EMPTY and not r['prefix'].startswith(('-','*')):patch['calendarOnly']=True
            v=dict(id=id)
            apply(v,patch,'create')
            tasks[id]=v;counts['created']+=1
            if not r['label']:state.setdefault('auto',{})[id]=category(v)
        grouped[id][i]=r
    return grouped,blocked

def reconcile(id,v,bindings):
    web=snap(v);old=state['base'].get(id)
    if web['day'] and web['day']<START:return
    if not bindings and not old and (web['day']<START or v.get('legacy')):return
    if id in state.get('detached',{}):return
    if old and not web['day']:
        issue(old['day']+' 已取消排期，日记留存');return
    if old and (not bindings or not set(range(len(old['slots']))).issubset(bindings)):
        issue(old['day']+' 日记关联缺失，保留原任务');return
    if any(c in web['title'] for c in ['\n','\r','<!--']) or len(web['title'])>240:
        issue('标题格式待核对');return
    if old and (not web['slots'] or len(web['slots'])<len(old['slots'])):
        issue(old['day']+' 时段已移除，日记保留');return
    target_row=dict(web,slots=list(web['slots']))
    if bindings:
        if any(i>=len(web['slots']) for i in bindings) and web['slots']:
            issue('时段数量变化待核对');return
        if not web['slots']:target_row['slots']=[bindings[0]['slot']]
        for field in ('day','title'):
            values={r[field] for r in bindings.values() if not old or r[field]!=old[field]}
            if len(values)>1:issue('多个时段的日期或标题不一致');return
            if values:
                val=values.pop()
                if old and web[field]!=old[field] and val!=web[field]:
                    issue(old['day']+' 双方同时修改标题或日期');return
                target_row[field]=val
        for i,r in bindings.items():
            if len(days[r['day']])>1:issue(r['day']+' 重复日期');return
            base=old['slots'][i] if old and i<len(old['slots']) else None
            if not base or r['slot']!=base:
                if base and web['slots'][i]!=base and web['slots'][i]!=r['slot']:
                    issue(old['day']+' 双方同时调整时间');return
                target_row['slots'][i]=r['slot']
    d=target_row['day']
    if d<START or len(days.get(d,[]))>1:
        issue('日期超出范围或有重复');return
    if target_row!=web:
        p=dict(title=target_row['title'],date=d,slots=[dict(**s) for s in (v.get('slots') or [{}])] if target_row['slots']!=[EMPTY] else [])
        for i,s in enumerate(slotdict(target_row['slots'])):p['slots'][i].update(s)
        apply(v,p);counts['updated']+=1
    if bindings:
        first=bindings[min(bindings)]
        if v['area']=='shop' and v['status']=='done' and first.get('done') and 'cents' in first:
            prior=state.get('paid',{}).get(id)
            if prior is not None and len({prior,first['cents'],v.get('cents')})==3:
                issue(d+' 实付金额两边都已修改');return
        auto=state.setdefault('auto',{})
        if id not in auto and v.get('calendarOnly') and not first['label']:auto[id]=category(v)
        if id in auto and (category(v)!=auto[id] or first['label']):auto[id]=None
        inferred=auto.get(id) is not None
        if first['label'] or (inferred and v['status']!='done') or (id not in auto and first['kind'] and v['status']!='done'):
            props=route(first)
            if inferred and first.get('reason')=='默认分类，建议核对' and old:
                props=category(v)
                first['reason']='未命中，保留原分类'
            if props and v['area']!='shop' and props['area']=='shop' and v['status']=='done' and 'cents' not in first:
                issue(d+' 购物缺少实付金额');props=None
            if not props:return
            if v['area']!='shop' or props['area']=='shop':
                if v['area']=='shop' and (not first.get('label') or len(first['parts'])<2):props['recipient']=v['recipient']
                last=state.setdefault('category',{}).get(id)
                if last!=props and any(v.get(k,'')!=value for k,value in props.items()):
                    if last and any(v.get(k,'')!=value for k,value in last.items()):
                        issue(d+' 分类两边都已修改');return
                    if first.get('cents') is not None and props['area']=='shop' and v['status']=='done':props['cents']=first['cents']
                    apply(v,props);counts['updated']+=1
                state['category'][id]=props
                if inferred:auto[id]=category(v)
        if id not in auto and not first['label'] and first['kind']:auto[id]=category(v)
        if v['status']=='done' and not first.get('reason'):first['reason']='保留已完成分类'
        if not first.get('reason') or category(v)!=state.get('category',{}).get(id,category(v)):first['reason']='保留网站分类'
    marks=[r for r in bindings.values() if '[' in r['prefix'] or r['suffix']]
    done=bool(marks) and all(r['done'] for r in marks)
    prev=state['checks'].get(id)
    if marks and done and v['status']!='done' and not prev:
        pay=marks[0].get('cents')
        if v['area']=='shop' and pay is None:
            issue(d+' 请在购物清单补实付金额')
            state['base'][id]=target_row
            return
        else:
            apply(v,dict(cents=pay) if pay is not None else {},'complete');counts['progress']+=1
    elif marks and not done and prev and v['status']=='done':
        apply(v,{},'undo');counts['progress']+=1
    if v['area']=='shop' and marks and v['status']=='done' and 'cents' in marks[0] and marks[0]['cents']!=v.get('cents') and state.setdefault('paid',{}).get(id)!=marks[0]['cents']:
        apply(v,dict(cents=marks[0]['cents']));counts['updated']+=1
    if v['area']=='shop':state.setdefault('paid',{})[id]=v.get('cents')
    state['checks'][id]=v['status']=='done'
    for i,slot in enumerate(target_row['slots']):
        r=bindings.get(i)
        title=target_row['title']
        stamp=('–'.join(slot)+' ') if slot[0] else ''
        check='[x]' if v['status']=='done' else '[ ]'
        # Keep display clean. Never append internal identifiers or inferred fields.
        stamp=stamp or '全天 '
        if not quote('「'+stamp+title+'」'):
            issue(d+' 标题内引号不成对');return
        if not r:
            if not title.strip() or STATUS.search(title) or re.match('^【(?:工作|个人|购物|生活|需求|W[123])',title):
                issue(d+' 网站标题与日记格式冲突，未写入');return
            inserts.append((d,slot,'「'+stamp+title+'」'))
            counts['exported']+=1
            continue
        path,n=r['path'],r['line']
        prefix=r['outer']
        suffix=r['suffix']
        price=r.get('price','')
        if suffix and r['done']!=state['checks'][id]:suffix='（已完成）' if state['checks'][id] else '（待办）'
        if price and v['area']=='shop':
            if v['status']!='done':price=''
            elif v.get('cents')!=r.get('cents'):price=f"（实付 {v['cents']/100:.2f} 元）"
        label=r['label']
        if label and category(v)!=state.get('category',{}).get(id,category(v)):
            label=category_label(v)
            state['category'][id]=category(v)
        if (r['slot'],r['day'],r['title'],suffix,label,price)==(slot,d,title,r['suffix'],r['label'],r.get('price','')):continue
        nl=newline[path]
        header=prefix+'「'+stamp+label+title+price+suffix+'」'
        period=section(int(slot[0][:2])) if slot[0] else '今日未排时间'
        if r['day']!=d or (r['slot'][0]!=slot[0] and (period!=r['period'] or not r['kind'] or r['label'])):
            lines=texts[path];end=n+1
            while end<len(lines) and not (lines[end].startswith(('# ','## ','### ')) or lines[end].strip()=='---' or lines[end].strip() in ('接下来任务','今日任务') or lines[end].startswith('以上') or (path,end) in boundaries):end+=1
            block=header+nl+''.join(lines[n+1:end])
            moves.append((path,n,end,d,slot,block))
        else:texts[path][n]=header+nl
        counts['exported']+=1
    state['base'][id]=target_row

def save_notes():
    changed={p:''.join(lines).encode() for p,lines in texts.items() if ''.join(lines).encode()!=before[p]}
    if not changed:return
    backup=root/'备份'/(dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'-秩序同步')
    manifest=[]
    for p,b in changed.items():
        rel=p.relative_to(root)
        orig=before[p]
        if orig is not None:
            atomic(backup/rel,orig)
            assert (backup/rel).read_bytes()==orig
        manifest.append(dict(source=str(p),backup=str(backup/rel) if orig is not None else None,sha256=sha(orig) if orig is not None else None,after=sha(b)))
    write_json(backup/'变更.json',manifest)
    def validate(p):
        if p.is_symlink() or (p.read_bytes() if p.exists() else None)!=before[p]:
            raise RuntimeError("日记正在编辑")
    for p in changed:validate(p)
    for p,b in sorted(changed.items(),key=lambda t:t[0] in {m[0] for m in moves}):
        validate(p);atomic(p,b)
        if p.read_bytes()!=b:raise RuntimeError("日记回读失败")
    counts['backup']=str(backup)

if __name__=='__main__':
    os.umask(0o077)
    port=sys.argv[1]
    storage,root,ledger=map(Path,sys.argv[2:])
    if not root.is_dir():raise FileNotFoundError("未找到工作日记目录")
    storage.mkdir(parents=True,exist_ok=True)
    cutoff=storage/"start.txt"
    if os.environ.get("ORBITLOOM_FROM"):
        START=os.environ["ORBITLOOM_FROM"]
    else:
        if not cutoff.exists():cutoff.write_text(dt.date.today().isoformat())
        START=cutoff.read_text().strip()
    START=dt.date.fromisoformat(START).isoformat()
    lock=(storage/'lock').open('w')
    fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
    client=build_opener(ProxyHandler({}));url='http://127.0.0.1:'+str(int(port))+'/api'
    today=dt.date.today().isoformat()
    cache=storage/'关联.json'
    state=json.loads(cache.read_bytes()) if cache.exists() else dict(base={},checks={},phases={})
    counts=dict(created=0,updated=0,exported=0,progress=0)
    issues=[];moves=[];inserts=[]
    rules=read_rules(root/'分类关键词.md')
    paths=[root/'今日笔记-工作.md']
    for month in root.iterdir():
        if re.fullmatch(r'\d{1,2}\s*月',month.name) and month.is_dir() and not month.is_symlink():
            paths.extend(sorted(month.glob('第*周*.md')))
    before={p:p.read_bytes() if p.exists() else None for p in paths if not p.is_symlink()}
    texts={p:(b or b'').decode().splitlines(True) for p,b in before.items()}
    newline={p:'\r\n' if b and b'\r\n' in b else '\n' for p,b in before.items()}
    migrate()
    days,rows,phases=scan(texts)
    boundaries={(r['path'],r['line']) for r in rows}
    items={x['id']:x for x in api('/items')['items'] if not x.get('deleted')}
    tasks={k:x for k,x in items.items() if x['kind']=='task' and (not x.get('parent') or x['parent'] in items)}
    reqs=[x for x in items.values() if x['kind']=='req']
    new_parents(phases)
    progress(phases)
    rows=bind(rows)
    groups,blocked=pair_rows(rows)
    for id,v in tasks.items():
        if id not in blocked:reconcile(id,v,groups.get(id,{}))
    for path,n,end,d,slot,block in moves:
        texts[path][n:end]=['']*(end-n)
        inserts.append((d,slot,block))
    for d,slot,block in sorted(inserts,reverse=True):add(d,slot,block)
    # Do not save a stale snapshot over a concurrent website edit.
    after={x['id']:x.get('version') for x in api('/items')['items']}
    if any(after.get(k)!=v['version'] for k,v in items.items() if k in state['base']):
        raise RuntimeError('同步期间任务又有修改，请重试')
    save_notes()
    write_json(cache,state)
    counts.update(issues=issues,time=dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    counts['message']='同步完成 · 日记导入 {created} · 更新 {updated} · 回写 {exported} · 进度 {progress}'.format(**counts)
    if issues:counts['message']+=' · '+str(len(issues))+' 项待核对'
    audit=['# 日记分类核对','','自动生成，仅供查看。修改分类请在日记标题加标签，或在网站编辑任务。','','最近同步 '+counts['time'],'']
    if issues:audit+=['## 待核对','']+['- '+s for s in issues]+['']
    audit+=['## 已关联的任务','','| 日期 | 时间 | 事项 | 当前分类 | 依据 |','| --- | --- | --- | --- | --- |']
    def safe(s):return str(s).replace('|','｜').replace('<','＜').replace('>','＞').replace('[','［').replace(']','］').replace('\n',' ')
    for id,v in sorted(tasks.items(),key=lambda pair:pair[1].get('date') or '',reverse=True):
        if id not in state['base'] or id in state.get('detached',{}):continue
        bindings=groups.get(id,{})
        reason=bindings.get(0,{}).get('reason','网站分类')
        period='、'.join('–'.join(s) for s in slots(v)) or '全天'
        audit.append('| '+' | '.join(map(safe,[v.get('date',''),period,v['title'],category_label(v).strip('【】') or '生活',reason]))+' |')
    atomic(storage/'分类核对.md',('\n'.join(audit)+'\n').encode())
    write_json(storage/'最近同步.json',counts)
    print(json.dumps(counts,ensure_ascii=False))

