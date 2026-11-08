"""Seed one overdue real course check while stopped; audit its recovery after launch."""
import json,sqlite3,os,sys
from pathlib import Path
from datetime import datetime,timedelta,timezone
from filelock import FileLock

state=Path(os.environ['LOCALAPPDATA'])/'onQ Library'
evidence=Path('evidence/scheduler-startup.json')
cid='d812d7650813483aab535a9cbf2311a9'
if sys.argv[-1]=='seed':
    with FileLock(state/'worker.lock',timeout=0):
        with sqlite3.connect(state/'library.sqlite3') as db:
            course=json.loads(db.execute('SELECT data FROM courses WHERE id=?',(cid,)).fetchone()[0])
            record={'course':cid,'before_next_run':course.get('next_run'),'seeded_at':datetime.now(timezone.utc).isoformat(),
              'note':'Tests an overdue persisted deadline across worker startup. Does not claim a physical laptop sleep/reboot test.'}
            course['next_run']=(datetime.now(timezone.utc)-timedelta(minutes=5)).isoformat()
            db.execute('UPDATE courses SET data=? WHERE id=?',(json.dumps(course),cid))
        evidence.write_text(json.dumps(record,indent=2))
else:
    record=json.loads(evidence.read_text())
    db=sqlite3.connect('file:'+(state/'library.sqlite3').as_posix()+'?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    record['runs']=[dict(r) for r in db.execute("SELECT started,finished,stage,status,message,changed FROM runs WHERE course=? AND stage='sync' AND started>=? ORDER BY started",(cid,record['seeded_at']))]
    record['other_manual_checks']=[dict(r) for r in db.execute("SELECT started,stage,status FROM runs WHERE course=? AND stage!='sync' AND started>=? ORDER BY started",(cid,record['seeded_at']))]
    record['after_next_run']=json.loads(db.execute('SELECT data FROM courses WHERE id=?',(cid,)).fetchone()[0]).get('next_run')
    record['single_catchup_completed']=len(record['runs'])==1 and record['runs'][0]['finished'] is not None
    evidence.write_text(json.dumps(record,indent=2))
    print(json.dumps(record,indent=2))
