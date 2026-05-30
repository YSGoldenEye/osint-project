"""
SQLite 데이터베이스 관리 모듈
"""

import sqlite3
import json
from pathlib import Path
from datetime import datetime

DB_PATH = "osint_research.db"

def init_db(db_path: str = DB_PATH):
    con = sqlite3.connect(db_path)
    cur = con.cursor()

    cur.executescript("""
    CREATE TABLE IF NOT EXISTS posts (
        post_id      TEXT PRIMARY KEY,
        timestamp    TEXT,
        channel_id   TEXT,
        account_hash TEXT,
        text_clean   TEXT,
        label        INTEGER DEFAULT 0,
        rule_score   REAL DEFAULT 0,
        ai_score     REAL,
        final_score  REAL DEFAULT 0,
        risk_level   TEXT DEFAULT 'low',
        contacts     TEXT,
        keywords     TEXT,
        created_at   TEXT DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS contacts (
        contact_id   TEXT PRIMARY KEY,
        first_seen   TEXT,
        last_seen    TEXT,
        post_count   INTEGER DEFAULT 0,
        channel_count INTEGER DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS post_contacts (
        post_id    TEXT,
        contact_id TEXT,
        PRIMARY KEY (post_id, contact_id)
    );

    CREATE INDEX IF NOT EXISTS idx_risk  ON posts(risk_level);
    CREATE INDEX IF NOT EXISTS idx_score ON posts(final_score DESC);
    CREATE INDEX IF NOT EXISTS idx_chan  ON posts(channel_id);
    """)
    con.commit()
    con.close()
    print(f"DB 초기화 완료: {db_path}")

def insert_posts(results: list, db_path: str = DB_PATH):
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    for r in results:
        cur.execute("""
            INSERT OR REPLACE INTO posts
            (post_id, timestamp, channel_id, account_hash, text_clean,
             label, rule_score, ai_score, final_score, risk_level, contacts, keywords)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            r.get("post_id"), r.get("timestamp"), r.get("channel_id"),
            r.get("account_hash"), r.get("text_clean"),
            r.get("label", 0), r.get("rule_score", 0),
            r.get("ai_score"), r.get("final_score", 0),
            r.get("risk_level", "low"),
            json.dumps(r.get("contacts_found", []), ensure_ascii=False),
            json.dumps(r.get("matched_slang", []), ensure_ascii=False),
        ))
        for c in r.get("contacts_found", []):
            cur.execute("""
                INSERT OR IGNORE INTO contacts (contact_id, first_seen, last_seen)
                VALUES (?, ?, ?)
            """, (c, r.get("timestamp"), r.get("timestamp")))
            cur.execute("""
                UPDATE contacts SET post_count = post_count + 1,
                last_seen = ? WHERE contact_id = ?
            """, (r.get("timestamp"), c))
            cur.execute("""
                INSERT OR IGNORE INTO post_contacts VALUES (?,?)
            """, (r.get("post_id"), c))
    con.commit()
    con.close()

def get_summary(db_path: str = DB_PATH) -> dict:
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM posts")
    total = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM posts WHERE risk_level='high'")
    high = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM posts WHERE risk_level='medium'")
    med = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM contacts WHERE post_count >= 2")
    rep_contacts = cur.fetchone()[0]
    con.close()
    return {"total": total, "high": high, "medium": med,
            "low": total - high - med, "repeated_contacts": rep_contacts}

def get_top_contacts(n: int = 10, db_path: str = DB_PATH) -> list:
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    cur.execute("""
        SELECT contact_id, post_count, channel_count
        FROM contacts ORDER BY post_count DESC LIMIT ?
    """, (n,))
    rows = cur.fetchall()
    con.close()
    return [{"contact": r[0], "post_count": r[1], "channel_count": r[2]} for r in rows]

def export_csv(db_path: str = DB_PATH, out_path: str = "output/results.csv"):
    import csv
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    cur.execute("""
        SELECT post_id, timestamp, channel_id, risk_level,
               final_score, text_clean, contacts
        FROM posts ORDER BY final_score DESC
    """)
    rows = cur.fetchall()
    con.close()
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["post_id","timestamp","channel_id","risk_level","score","text","contacts"])
        writer.writerows(rows)
    print(f"CSV 저장: {out_path}  ({len(rows)}건)")

if __name__ == "__main__":
    init_db()
    print("요약:", get_summary())
