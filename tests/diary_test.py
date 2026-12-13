import json, os, socket, subprocess, time, tempfile, uuid, urllib.request as http
from pathlib import Path
from urllib.error import HTTPError

def api(path='items', body=None):
    req=http.Request(url+path, json.dumps(body).encode() if body is not None else None,
                     {'Content-Type':'application/json','X-Zhixu-Sync':'1'})
    return json.load(client.open(req,timeout=8))
def rows():return {x['id']:x for x in api()['items'] if not x.get('legacy')}
def sync():
    v=api('diary',{})
    print(v['message'],v['issues'])
    return v
def change(k,action,**kw):
    data=dict(source="MausBot",id=k,eventId=str(uuid.uuid4()),action=action,item=kw)
    if action!='create':data['version']=rows()[k]['version']
    return api('items',data)
def slot(a,b):return dict(startTime=a,endTime=b)
def check():
    note=root/'今日笔记-工作.md'
    root.mkdir(parents=True,exist_ok=True)
    detail='感想：下次还要买猫粮。\n> 「15:00 这是想法」\n普通的文字。\n'
    inert='''09:00 买猫粮
- [ ] 15:00 新计划
【购物·家人】梨子
接下来任务
### 工作
这行也不导入
需求：颜色优化｜已上线
新建项目：不能导入
看了「星河之旅」
「星河之旅」
「10:00 不完整
「10:30 两个」「11:00 一行」
```
「18:00 代码」
```
'''
    prior='# 2024-12-12\n「23:59 买梨子」\n「新建项目：旧项目」\n'
    note.write_text(prior+'# 2024年12月13日 周五\n## 下午\n'+inert+'「1：00～2：00 吃饭，看「星河之旅」 」\n'+detail+'「2：00～3：30：整理书桌和书架」\n')
    raw=note.read_bytes()
    change('A','create',kind='task',area='shop',title='绘图铅笔',recipient='对象',date='2024-12-13',slots=[slot('14:30','15:00')])
    change('A','complete',cents=1299)
    change('B','create',kind='task',area='work',module='W2',group=1,title='两段安排',date='2024-12-14',slots=[slot('09:00','10:00'),slot('15:00','16:00')],notes='私有')
    a=sync();assert not a['issues'] and a['created']==2 and a['exported']==3
    assert (Path(a['backup'])/note.name).read_bytes()==raw
    text=note.read_text()
    assert '「14:30–15:00 绘图铅笔」' in text and '私有' not in text and '<!--' not in text
    assert text.startswith(prior) and detail in text and inert in text and len(rows())==4
    assert '想法' not in str(rows()) and '猫粮' not in str(rows())
    def by(name):return next(v for v in rows().values() if v['title']==name)
    k=by('吃饭，看「星河之旅」')['id']
    assert rows()[k]['area']=='life' and rows()[k]['slots']==[slot('13:00','14:00')]
    assert not sync()['issues'] and note.read_text()==text
    note.write_text(text.replace('吃饭，看','聚餐，看'))
    assert sync()['updated']==1 and rows()[k]['title'].startswith('聚餐')
    note.write_text(note.read_text().replace('1：00～2：00','1：05～2：15'))
    assert sync()['updated']==1 and rows()[k]['slots']==[slot('13:05','14:15')]
    change(k,'edit',title='新的标题',date='2024-12-14',slots=[slot('18:00','19:00')])
    assert not sync()['issues']
    assert '「18:00–19:00 新的标题」\n'+detail in note.read_text().split('## 晚上')[-1]
    assert not sync()['issues'] and len(rows())==4
    change('A','undo')
    assert not sync()['issues'] and rows()['A']['area']=='shop' and rows()['A']['recipient']=='对象'
    note.write_text(note.read_text().replace('15:00–16:00 两段安排','15:15–16:30 两段安排'))
    assert not sync()['issues'] and rows()['B']['slots'][1]==slot('15:15','16:30')
    change('R','create',kind='req',area='work',title='颜色优化',month='2024-12',number='12-4-1',phase='PRD 中')
    assert not sync()['issues'] and rows()['R']['phase']=='PRD 中'
    note.write_text(note.read_text()+'''
# 2024-12-15
## 上午
「09:00 12-4-1 核对原型」
「10:00 给妈妈买水果」
「11:00 购买流程评测」
「11:30 Codex 自动化」
「全天 【生活】整理书桌」
## 思考
「13:00 不导入」
''')
    a=sync();assert not a['issues'] and a['created']==5
    assert by('12-4-1 核对原型')['parent']=='R' and by('12-4-1 核对原型')['group']==1
    assert by('给妈妈买水果')['recipient']=='家人' and by('购买流程评测')['area']=='work'
    assert by('Codex 自动化')['module']=='W3' and by('整理书桌')['area']=='life'
    assert not sync()['issues'] and '<!--zx' not in note.read_text()
    note.write_text(note.read_text().replace('新的标题','日记改动'))
    change(k,'edit',title='网页改动')
    assert sync()['issues'] and rows()[k]['title']=='网页改动' and '日记改动' in note.read_text()
    note.write_text(note.read_text().replace('日记改动','网页改动'))
    assert not sync()['issues']
    assert not any(sync()[k] for k in ['created','updated','exported','progress'])
    change('history','create',kind='task',area='work',title='旧日程不回写',date='2024-12-12',module='W2',group=2,slots=[])
    assert not sync()['issues'] and '旧日程不回写' not in note.read_text()
    print('PASS')
if __name__=='__main__':
    os.chdir(Path(__file__).resolve().parents[1])
    client=http.build_opener(http.ProxyHandler({}))
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)/'日记同步'/'测试日记'
        with socket.socket() as s:
            s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        url=f'http://127.0.0.1:{port}/api/'
        process=subprocess.Popen(['target/release/zhixu'],env=dict(os.environ,ORBITLOOM_FROM='2024-12-13',PORT=str(port),ZH_DB=tmp+'/test.db'))
        try:
            for _ in range(50):
                try:api('rev');break
                except OSError:time.sleep(.1)
            check()
        finally:
            process.terminate();process.wait()

