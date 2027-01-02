"""Durable handoff from confirmed patient ownership to relation analysis."""
import logging
from threading import Event, Thread
from . import relations as rel
from .relation_structure import MODEL

log = logging.getLogger(__name__)


def migrate(c):
    c.execute("""CREATE TABLE relation_pending(
        org TEXT,actor TEXT,pid INTEGER,requested TEXT NOT NULL,error TEXT DEFAULT '',
        updated TEXT DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(org,actor,pid))""")


def request(c, s, pid):
    rows=rel.sources(c,s,pid,ready=False)
    previous=rel.latest(c,s,pid)
    current=rel.snapshot(rows)
    if not rows and not previous:
        return
    if previous and previous['model']==MODEL and previous['snapshot']==current:
        c.execute('DELETE FROM relation_pending WHERE org=? AND actor=? AND pid=?',
                  (s['org'],s['actor'],pid))
        return
    c.execute("""INSERT INTO relation_pending(org,actor,pid,requested) VALUES(?,?,?,?)
        ON CONFLICT(org,actor,pid) DO UPDATE SET requested=excluded.requested,error='',
        updated=CURRENT_TIMESTAMP WHERE requested!=excluded.requested""",
        (s['org'],s['actor'],pid,current))


def request_patients(c, s, ids):
    for pid in set(ids)-{None,0}:
        request(c,s,pid)


def request_material(c,key):
    row=c.execute('SELECT org,actor,patient_id FROM materials WHERE id=?',(key,)).fetchone()
    if row and row['patient_id']:request(c,dict(org=row['org'],actor=row['actor']),row['patient_id'])


def pending(c,s,pid):
    row=c.execute('SELECT error FROM relation_pending WHERE org=? AND actor=? AND pid=?',
                  (s['org'],s['actor'],pid)).fetchone()
    return dict(processing=bool(row and not row['error']),processing_error=row['error'] if row else '')


def install(core):
    stop=Event()
    thread=None
    core.providers['relations.request.v1']=request_patients

    def drain():
        while not stop.wait(1):
            while not stop.is_set():
                with core.connect() as c:
                    row=c.execute("""SELECT * FROM relation_pending WHERE error=''
                        ORDER BY updated,org,actor,pid LIMIT 1""").fetchone()
                if not row:
                    break
                s=dict(org=row['org'],actor=row['actor'])
                try:
                    rel.analyze_patient(core,s,row['pid'],True,allow_empty=True)
                    with core.connect() as c:
                        c.execute("""DELETE FROM relation_pending WHERE org=? AND actor=?
                            AND pid=? AND requested=?""",
                            (row['org'],row['actor'],row['pid'],row['requested']))
                except Exception as error:
                    message=getattr(error,'detail',None) or '关联处理失败，请核对来源资料'
                    with core.connect() as c:
                        c.execute("""UPDATE relation_pending SET error=? WHERE org=? AND actor=?
                            AND pid=? AND requested=?""",
                            (message,row['org'],row['actor'],row['pid'],row['requested']))
                    log.exception('Relation handoff failed for patient %s: %s',row['pid'],message)

    def start():
        nonlocal thread
        if thread and thread.is_alive():
            return
        thread=Thread(target=drain,name='ecfl-relations',daemon=True)
        thread.start()

    def close():
        stop.set()
        if thread:
            thread.join(timeout=3)

    core.startup.append(start)
    core.shutdown.append(close)
