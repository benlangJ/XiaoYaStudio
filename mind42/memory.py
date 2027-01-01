import sqlite3,json
from datetime import datetime

class Store:
    def __init__(self,path,clock):
        self.clock=clock
        self.db=sqlite3.connect(path)
        self.db.row_factory=sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS approved(skin TEXT,question TEXT,answer TEXT,ts REAL,PRIMARY KEY(skin,question));
        CREATE TABLE IF NOT EXISTS networks(id INTEGER PRIMARY KEY AUTOINCREMENT,skin TEXT,ts REAL,parent INTEGER,weights BLOB,report TEXT);
        CREATE TABLE IF NOT EXISTS memory(id INTEGER PRIMARY KEY AUTOINCREMENT, skin TEXT, kind TEXT, topic TEXT, content TEXT, source TEXT,
           created REAL, updated REAL, accessed REAL, due TEXT, status TEXT, importance REAL, confidence REAL, outcome TEXT, UNIQUE(skin,kind,topic));
        CREATE TABLE IF NOT EXISTS states(skin TEXT, key TEXT, value TEXT, PRIMARY KEY(skin,key));
        CREATE TABLE IF NOT EXISTS samples(id INTEGER PRIMARY KEY AUTOINCREMENT,skin TEXT,question TEXT,answer TEXT,source TEXT,ts REAL,status TEXT,UNIQUE(skin,question));
        CREATE TABLE IF NOT EXISTS versions(id INTEGER PRIMARY KEY AUTOINCREMENT,skin TEXT,ts REAL,model TEXT,metric TEXT);
        INSERT OR IGNORE INTO approved(skin,question,answer,ts)
            SELECT skin,question,answer,ts FROM samples WHERE status='已审核' AND length(trim(answer))>0;
        """)
    def get(self,k,key,default=None):
        r=self.db.execute("SELECT value FROM states WHERE skin=? AND key=?",(k,key)).fetchone()
        return json.loads(r[0]) if r else default
    def set(self,k,key,value):
        self.db.execute("INSERT OR REPLACE INTO states VALUES(?,?,?)",(k,key,json.dumps(value,ensure_ascii=False)))
    def store(self,k,kind,topic,content,source="用户明确表达",due=None,status="有效",importance=.8,confidence=.95,outcome=""):
        now=self.clock()
        self.db.execute("""INSERT INTO memory(skin,kind,topic,content,source,created,updated,due,status,importance,confidence,outcome)
           VALUES(?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(skin,kind,topic) DO UPDATE SET content=excluded.content,
           source=excluded.source, updated=excluded.updated,due=excluded.due,status=excluded.status,importance=excluded.importance,
           confidence=excluded.confidence,outcome=excluded.outcome""",(k,kind,topic,content[:256],source,now,now,due,status,importance,confidence,outcome))
    def rows(self,k,kind=None):
        args=(k,) if not kind else (k,kind)
        return [dict(r) for r in self.db.execute("SELECT * FROM memory WHERE skin=?"+(" AND kind=?" if kind else "")+" ORDER BY updated DESC,id DESC",args)]
    def retrieve(self,k,text):
        rows=[r for r in self.rows(k) if r["status"] not in ("取消","过期") and r["topic"] in text]
        if not rows:return
        r=max(rows,key=lambda x:(len(x["topic"]),x["importance"],x["updated"]))
        self.db.execute("UPDATE memory SET accessed=? WHERE id=?",(self.clock(),r["id"]))
        return r
    def prune(self,k):
        now=self.clock()
        self.db.execute("DELETE FROM memory WHERE skin=? AND ((importance<.5 AND updated<?) OR (status IN ('取消','过期') AND updated<?))",(k,now-14*86400,now-30*86400))
        self.db.execute("DELETE FROM samples WHERE skin=? AND status='待审核' AND ts<?",(k,now-30*86400))
    def forget(self,k,ident=None):
        with self.db:
            if ident is None:
                for table in ("memory","states","samples","versions","approved","networks"):
                    self.db.execute("DELETE FROM "+table+" WHERE skin=?",(k,))
            else:
                self.db.execute("DELETE FROM memory WHERE id=? AND skin=?",(ident,k))
                self.db.execute("DELETE FROM states WHERE skin=? AND key IN ('context','pending','last_question','stress','history')",(k,))
