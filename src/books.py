"""Run only against the primary local service. Each purchase owns one durable receipt."""
import os, datetime as dt, sqlite3, json, runpy, pathlib, sys
from decimal import Decimal

def dispatch(db,call):
    for key,state in db.execute("select id,state from purchases where state in ('pending','checking')").fetchall():
        def record(status,receipt=''):
            with db:
                db.execute('update purchases set state=?, receipt=? where id=? and state=?',(status,receipt,key,state))
        raw=db.execute('select data from items where id=?',(key,)).fetchone()[0]
        task=json.loads(raw)
        if task.get('deleted') or task['status']!='done' or task['area']!='shop':
            record('review' if state=='checking' else 'cancelled');continue
        if (task.get('done') or '') < os.environ.get('ORBITLOOM_BOOKS_FROM',''):
            record('cancelled');continue
        if not task.get('cents'):
            record('free');continue
        stamp=dt.datetime.fromisoformat(task['done']).replace(tzinfo=dt.timezone(dt.timedelta(hours=8)))
        amount=Decimal(task['cents'])/100
        entry=dict(type='expense',amount=format(amount,'.2f'),account_name=task['bookAccount'],
            category_name=task['bookCategory'],comment=task['title'],time=stamp.isoformat())
        def query():
            d=stamp.replace(hour=0,minute=0,second=0)
            result=call('query_transactions',dict(type='expense',start_time=d.isoformat(),end_time=(d+dt.timedelta(days=1)-dt.timedelta(seconds=1)).isoformat(),count=100,response_fields='id,time,comment,category_name,account_name,currency'))
            if result['total_count']!=len(result['transactions']):raise ValueError('partial')
            same=[r for r in result['transactions'] if Decimal(r['amount'])==amount and r['currency']=='CNY']
            exact=[r for r in same if all(entry[k]==r[k] for k in ('account_name','category_name','comment')) and dt.datetime.fromisoformat(r['time'])==stamp]
            suspect=[r for r in same if r['comment']==entry['comment'] or abs((dt.datetime.fromisoformat(r['time'])-stamp).total_seconds())<60]
            return exact,suspect
        exact,suspect=query()
        if len(exact)==1:
            record('booked',str(exact[0]['id']));continue
        if suspect or state=='checking':
            record('review');continue
        test=call('add_transaction',dict(**entry,dry_run=True))
        if not (test.get('success') and test.get('dry_run')):
            record('review');continue
        with db:
            changed=db.execute("update purchases set state='checking' where id=? and state='pending' and (select data from items where id=?)=?",(key,key,raw))
            if not changed.rowcount:continue
        state='checking'
        if not call('add_transaction',entry).get('success'):raise ValueError('unconfirmed')
        exact,_=query()
        if len(exact)==1:record('booked',str(exact[0]['id']))
        else:record('review')

if __name__=='__main__':
    helper=pathlib.Path(os.environ["ORBITLOOM_BOOKS"])
    if not helper.is_absolute() or not helper.is_file():raise ValueError("Missing local adapter")
    with sqlite3.connect(sys.argv[1],timeout=5) as db:
        dispatch(db,runpy.run_path(str(helper))['call'])
