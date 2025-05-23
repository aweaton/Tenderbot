import os
import sqlite3
from typing import List, Dict, Optional
from datetime import datetime

class Database:
    def __init__(self, path: str):
        # Ensure directory exists if path includes subdirectories
        db_dir = os.path.dirname(path)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir, exist_ok=True)
        self.conn = sqlite3.connect(path, detect_types=sqlite3.PARSE_DECLTYPES)
        self._migrate_schema()

    def _migrate_schema(self):
        """
        Create the emails table if missing and add any new columns.
        """
        if self.conn is None:
            raise RuntimeError("Database connection is closed.")
        if self.conn is None:
            raise RuntimeError("Database connection is closed.")
        if self.conn is None:
            raise RuntimeError("Database connection is closed.")
        if self.conn is None:
            raise RuntimeError("Database connection is closed.")
        if self.conn is None:
            raise RuntimeError("Database connection is closed.")
        if self.conn is None:
            raise RuntimeError("Database connection is closed.")
        c = self.conn.cursor()

        # 1) Create table if it doesn't exist
        c.execute("""
        CREATE TABLE IF NOT EXISTS emails (
            message_id   TEXT PRIMARY KEY,
            filename     TEXT,
            from_addr    TEXT,
            subject      TEXT,
            date_sent    TEXT, -- Expected to be ISO8601 format
            body_text    TEXT,
            decision     TEXT,
            reasons      TEXT,
            confidence   REAL,
            processed_at TEXT
        )
        """)

        # 2) Inspect existing columns
        c.execute("PRAGMA table_info(emails)")
        existing = {row[1] for row in c.fetchall()}

        # 3) Desired columns with types
        desired = {
            "message_id":   "TEXT PRIMARY KEY",
            "filename":     "TEXT",
            "from_addr":    "TEXT",
            "subject":      "TEXT",
            "date_sent":    "TEXT",
            "body_text":    "TEXT",
            "decision":     "TEXT",
            "reasons":      "TEXT",
            "confidence":   "REAL",
            "processed_at": "TEXT",
        }

        # 4) Add any missing columns
        for col, coltype in desired.items():
            if col not in existing:
                c.execute(f"ALTER TABLE emails ADD COLUMN {col} {coltype}")

        self.conn.commit()

    def insert_email(self, rec: Dict) -> bool:
        """
        Insert a new email record. Returns True if inserted, False if it already existed.
        Expects rec to have keys:
          message_id, filename, from_addr, subject, date_sent, body_text
        """
        if self.conn is None:
            raise RuntimeError("Database connection is closed.")
        c = self.conn.cursor()
        try:
            c.execute("""
            INSERT INTO emails
              (message_id, filename, from_addr, subject, date_sent, body_text)
            VALUES (?, ?, ?, ?, ?, ?)
            """, (
                rec["message_id"],
                rec["filename"],      # now the absolute path
                rec["from_addr"],
                rec["subject"],
                rec["date_sent"],
                rec["body_text"],
            ))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            # Primary key conflict: already exists
            return False

    def update_classification(
        self,
        message_id: str,
        decision: str,
        reasons: List[str],
        confidence: float
    ) -> None:
        """
        Persist LLM classification results.
        """
        if self.conn is None:
            raise RuntimeError("Database connection is closed.")
        now = datetime.utcnow().isoformat()
        c = self.conn.cursor()
        c.execute("""
            UPDATE emails
               SET decision     = ?,
                   reasons      = ?,
                   confidence   = ?,
                   processed_at = ?
             WHERE message_id = ?
        """, (
            decision,
            "\n".join(reasons),
            confidence,
            now,
            message_id
        ))
        self.conn.commit()

    def get_email_by_message_id(self, message_id: str) -> Optional[Dict]:
        """
        Retrieve a single email record.
        """
        if self.conn is None:
            raise RuntimeError("Database connection is closed.")
        c = self.conn.cursor()
        c.execute("""
            SELECT message_id, filename, from_addr, subject, date_sent,
                   body_text, decision, reasons, confidence, processed_at
              FROM emails
             WHERE message_id = ?
        """, (message_id,))
        row = c.fetchone()
        if not row:
            return None
        return {
            "message_id":  row[0],
            "filename":    row[1] or "",
            "from_addr":   row[2] or "",
            "subject":     row[3] or "",
            "date_sent":   row[4] or "",
            "body_text":   row[5] or "",
            "decision":    row[6] or "",
            "reasons":     row[7].split("\n") if row[7] else [],
            "confidence":  row[8] if row[8] is not None else 0.0, # Handle NULL confidence
            "processed_at": row[9] or ""
        }

    def list_emails(self,
                    limit: int = 1000,
                    min_confidence: Optional[float] = None,
                    date_from_str: Optional[str] = None, # "YYYY-MM-DD"
                    date_to_str: Optional[str] = None    # "YYYY-MM-DD"
                   ) -> List[Dict]:
        """
        List emails for display, applying filters and up to `limit` most recent by date_sent descending.
        """
        if self.conn is None:
            raise RuntimeError("Database connection is closed.")
        c = self.conn.cursor()
        
        base_query = """
            SELECT message_id, filename, from_addr, subject, date_sent,
                   body_text, decision, reasons, confidence, processed_at
              FROM emails
        """
        
        where_clauses = []
        sql_params = []

        if min_confidence is not None:
            # Ensure that records with NULL confidence are treated as 0 for this comparison
            # or explicitly filter them if that's desired.
            # Assuming confidence is always set post-classification or defaults to 0.
            # If confidence can be NULL and should be excluded by '>=0.5', this is fine.
            # If NULL confidence should be included in 'Any', then this needs care.
            # For ">= X", NULLs won't match.
            where_clauses.append("confidence >= ?")
            sql_params.append(min_confidence)

        # date_sent is stored as ISO8601 text. SQLite's DATE() function can parse this.
        if date_from_str: # Expected format "YYYY-MM-DD"
            where_clauses.append("DATE(date_sent) >= DATE(?)")
            sql_params.append(date_from_str)

        if date_to_str: # Expected format "YYYY-MM-DD"
            where_clauses.append("DATE(date_sent) <= DATE(?)")
            sql_params.append(date_to_str)
            
        if where_clauses:
            base_query += " WHERE " + " AND ".join(where_clauses)

        base_query += " ORDER BY date_sent DESC LIMIT ?"
        sql_params.append(limit)
        
        c.execute(base_query, tuple(sql_params))
        
        rows_data = []
        for r in c.fetchall():
            rows_data.append({
                "message_id":  r[0],
                "filename":    r[1] or "",
                "from_addr":   r[2] or "",
                "subject":     r[3] or "",
                "date_sent":   r[4] or "",
                "body_text":   r[5] or "",
                "decision":    r[6] or "",
                "reasons":     r[7].split("\n") if r[7] else [],
                "confidence":  r[8] if r[8] is not None else 0.0, # Handle NULL confidence
                "processed_at": r[9] or ""
            })
        return rows_data

    def close(self):
        """
        Close the underlying SQLite connection.
        """
        if self.conn:
            self.conn.close()
            self.conn = None # Indicate connection is closed