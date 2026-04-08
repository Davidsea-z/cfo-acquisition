"""
数据库模块 - SQLite
"""
import sqlite3
import os
from datetime import datetime
from typing import Optional, List, Dict

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "cfo_acquisition.db")


def get_db():
    """获取数据库连接"""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """初始化数据库表"""
    conn = get_db()
    cursor = conn.cursor()

    # 对话记录表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            merchant_name TEXT,
            location TEXT,
            category TEXT,
            user_message TEXT NOT NULL,
            ai_response TEXT NOT NULL,
            source TEXT DEFAULT 'openclaw',
            worker_id TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 线索表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            merchant_id TEXT,
            merchant_name TEXT NOT NULL,
            financing_needs REAL,
            financing_purpose TEXT,
            revenue_3m_avg TEXT,
            revenue_trend TEXT,
            notes TEXT,
            status TEXT DEFAULT 'new',
            assigned_to TEXT,
            source TEXT DEFAULT 'ai_chat',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT
        )
    """)

    # 方案记录表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS assessments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER,
            merchant_name TEXT,
            assessment_content TEXT,
            funding_amount TEXT,
            dcr_rate TEXT,
            term TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (lead_id) REFERENCES leads(id)
        )
    """)

    conn.commit()
    conn.close()
    print("✅ 数据库初始化完成")


# 对话记录
def save_conversation(session_id: str, merchant_name: str, location: str, category: str,
                      user_message: str, ai_response: str, source: str = "openclaw", worker_id: str = None):
    """保存对话记录"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO conversations (session_id, merchant_name, location, category, user_message, ai_response, source, worker_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (session_id, merchant_name, location, category, user_message, ai_response, source, worker_id))
    conn.commit()
    conn.close()


def get_conversations(session_id: str = None, limit: int = 100) -> List[Dict]:
    """获取对话记录"""
    conn = get_db()
    cursor = conn.cursor()
    if session_id:
        cursor.execute("""
            SELECT * FROM conversations WHERE session_id = ? ORDER BY created_at DESC LIMIT ?
        """, (session_id, limit))
    else:
        cursor.execute("SELECT * FROM conversations ORDER BY created_at DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


# 线索管理
def create_lead(merchant_name: str, financing_needs: float = None, financing_purpose: str = None,
                revenue_3m_avg: str = None, revenue_trend: str = None, notes: str = None,
                merchant_id: str = None, source: str = "ai_chat") -> int:
    """创建线索"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO leads (merchant_id, merchant_name, financing_needs, financing_purpose,
                          revenue_3m_avg, revenue_trend, notes, source)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (merchant_id, merchant_name, financing_needs, financing_purpose,
          revenue_3m_avg, revenue_trend, notes, source))
    lead_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return lead_id


def get_leads(status: str = None, assigned_to: str = None, limit: int = 100) -> List[Dict]:
    """获取线索列表"""
    conn = get_db()
    cursor = conn.cursor()
    query = "SELECT * FROM leads WHERE 1=1"
    params = []
    if status:
        query += " AND status = ?"
        params.append(status)
    if assigned_to:
        query += " AND assigned_to = ?"
        params.append(assigned_to)
    query += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def update_lead(lead_id: int, **kwargs) -> bool:
    """更新线索"""
    if not kwargs:
        return False
    conn = get_db()
    cursor = conn.cursor()
    kwargs['updated_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    set_clause = ", ".join([f"{k} = ?" for k in kwargs.keys()])
    values = list(kwargs.values()) + [lead_id]
    cursor.execute(f"UPDATE leads SET {set_clause} WHERE id = ?", values)
    conn.commit()
    conn.close()
    return cursor.rowcount > 0


# 方案记录
def save_assessment(lead_id: int, merchant_name: str, assessment_content: str,
                    funding_amount: str = None, dcr_rate: str = None, term: str = None) -> int:
    """保存投资方案"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO assessments (lead_id, merchant_name, assessment_content, funding_amount, dcr_rate, term)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (lead_id, merchant_name, assessment_content, funding_amount, dcr_rate, term))
    assessment_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return assessment_id


def get_assessments(lead_id: int = None, limit: int = 50) -> List[Dict]:
    """获取方案记录"""
    conn = get_db()
    cursor = conn.cursor()
    if lead_id:
        cursor.execute("SELECT * FROM assessments WHERE lead_id = ? ORDER BY created_at DESC", (lead_id,))
    else:
        cursor.execute("SELECT * FROM assessments ORDER BY created_at DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


# 初始化
init_db()