import os
os.environ["ORBITLOOM_BOOKS_FROM"]="2024-12-13"
import sqlite3,json,runpy
from pathlib import Path
dispatch=runpy.run_path(str(Path(__file__).resolve().parents[1]/'src/books.py'))['dispatch']
db=sqlite3.connect(':memory:')
db.executescript("create table purchases(id primary key,state,receipt);create table items(id primary key,data);")
def seed(i,cents,t):
    db.execute("insert into items values(?,?)",(i,json.dumps(dict(area='shop',status='done',title='绘图铅笔',cents=cents,done=t,bookAccount='测试账户',bookCategory='零食'))))
    db.execute("insert into purchases values(?,'pending','')",(i,))
def state(i):return db.execute('select state from purchases where id=?',(i,)).fetchone()[0]
rows=[]
fail=False
def call(method,args):
    if method=='query_transactions':return dict(transactions=rows,total_count=len(rows))
    assert method=='add_transaction'
    if args.get('dry_run'):return dict(dry_run=True,success=True)
    rows.append(dict(id=str(len(rows)+1),currency='CNY',**args))
    if fail:raise TimeoutError()
    return dict(success=True)
t="2024-12-13 09:22:15"
seed('past',3500,'2024-12-12 23:59:59')
dispatch(db,call);assert state('past')=='cancelled' and not rows
seed('A',1299,t)
dispatch(db,call);dispatch(db,call)
assert len(rows)==1 and state('A')=='booked' and rows[0]['time'].endswith('09:22:15+08:00')
seed('B',1299,'2024-12-13 09:22:14')
dispatch(db,call);assert state('B')=='review' and len(rows)==1
seed('C',0,t);dispatch(db,call);assert state('C')=='free'
seed('D',3200,t)
fail=True
try:dispatch(db,call)
except TimeoutError:pass
assert state('D')=='checking'
dispatch(db,call)
assert len(rows)==2 and state('D')=='booked'
print('PASS')
