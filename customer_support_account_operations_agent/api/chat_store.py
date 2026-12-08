"""SQLite-backed UI conversation history store with credential redaction."""

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
from typing import Optional

from customer_support_account_operations_agent.api.schemas import (
    ConversationTurnRecord,
    ThreadDetailResponse,
    ThreadSummary,
)
from customer_support_account_operations_agent.security.pii_masker import PresidioPIIMasker

DEFAULT_CHAT_DB_PATH = (
    Path(__file__).resolve().parent.parent / "database" / "chat_history.db"
)

_API_KEY_RE = re.compile(r"\bsk_(?:live|test)_[a-zA-Z0-9_]{8,48}\b")
_CARD_RE = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")


def _utc_now_iso() -> str:
    """Returns the current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def _redact_api_key_match(match: re.Match[str]) -> str:
    val = match.group(0)
    return f"{val[:8]}...{val[-4:]}" if len(val) > 12 else "****"


def _redact_card_match(match: re.Match[str]) -> str:
    digits = re.sub(r"\D", "", match.group(0))
    if 13 <= len(digits) <= 19:
        return f"****-****-****-{digits[-4:]}"
    return match.group(0)


def redact_credentials_for_storage(
    text: str, pii_masker: Optional[PresidioPIIMasker] = None
) -> str:
    """Redacts raw credit card numbers and API keys before persisting to SQLite."""
    result = text
    if pii_masker is not None:
        masked_text, _ = pii_masker.mask(result)
        result = pii_masker.restore(masked_text, redact_credentials=True)

    result = _API_KEY_RE.sub(_redact_api_key_match, result)
    result = _CARD_RE.sub(_redact_card_match, result)
    return result


class ChatHistoryStore:
    """Persists per-account conversation threads and turn telemetry in SQLite."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path) if db_path is not None else DEFAULT_CHAT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    thread_id TEXT PRIMARY KEY,
                    account_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    system_prompt_preview TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS conversation_turns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    thread_id TEXT NOT NULL,
                    turn_count INTEGER NOT NULL,
                    user_display TEXT NOT NULL,
                    assistant_display TEXT NOT NULL,
                    thinking TEXT NOT NULL DEFAULT '',
                    tool_calls_json TEXT NOT NULL DEFAULT '[]',
                    turn_inspection_json TEXT NOT NULL DEFAULT '{}',
                    telemetry_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                )
                """
            )
            cursor.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_conversations_account_updated
                ON conversations (account_id, updated_at DESC)
                """
            )
            cursor.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_turns_thread
                ON conversation_turns (thread_id, turn_count ASC, id ASC)
                """
            )
            conn.commit()

    def ensure_thread(
        self,
        thread_id: str,
        account_id: str,
        title: str,
        system_prompt_preview: str,
    ) -> ThreadSummary:
        """Creates a thread if missing, or returns it if owned by account_id."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM conversations WHERE thread_id = ?",
                (thread_id,),
            )
            row = cursor.fetchone()
            if row is not None:
                if row["account_id"] != account_id:
                    raise PermissionError(
                        f"Thread '{thread_id}' belongs to a different account."
                    )
                cursor.execute(
                    "SELECT COUNT(*) AS cnt FROM conversation_turns WHERE thread_id = ?",
                    (thread_id,),
                )
                turn_count = int(cursor.fetchone()["cnt"])
                return ThreadSummary(
                    thread_id=row["thread_id"],
                    account_id=row["account_id"],
                    title=row["title"],
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                    turn_count=turn_count,
                )

            now = _utc_now_iso()
            cursor.execute(
                """
                INSERT INTO conversations (
                    thread_id, account_id, title, system_prompt_preview, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (thread_id, account_id, title, system_prompt_preview, now, now),
            )
            conn.commit()
            return ThreadSummary(
                thread_id=thread_id,
                account_id=account_id,
                title=title,
                created_at=now,
                updated_at=now,
                turn_count=0,
            )

    def append_turn(
        self,
        thread_id: str,
        account_id: str,
        user_display: str,
        assistant_display: str,
        thinking: str = "",
        tool_calls: Optional[list[dict]] = None,
        turn_inspection: Optional[dict] = None,
        telemetry: Optional[dict] = None,
        title: Optional[str] = None,
        system_prompt_preview: str = "",
        pii_masker: Optional[PresidioPIIMasker] = None,
    ) -> ConversationTurnRecord:
        """Appends a turn to an owned thread after redacting raw credentials."""
        thread_title = title if title is not None else (user_display[:60] or "New Chat")
        self.ensure_thread(
            thread_id=thread_id,
            account_id=account_id,
            title=thread_title,
            system_prompt_preview=system_prompt_preview,
        )

        safe_user_display = redact_credentials_for_storage(
            user_display, pii_masker=pii_masker
        )
        now = _utc_now_iso()
        tool_calls_list = tool_calls or []
        inspection_dict = turn_inspection or {}
        telemetry_dict = telemetry or {}

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT COALESCE(MAX(turn_count), 0) AS max_turn FROM conversation_turns WHERE thread_id = ?",
                (thread_id,),
            )
            next_turn = int(cursor.fetchone()["max_turn"]) + 1

            cursor.execute(
                """
                INSERT INTO conversation_turns (
                    thread_id, turn_count, user_display, assistant_display,
                    thinking, tool_calls_json, turn_inspection_json, telemetry_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    thread_id,
                    next_turn,
                    safe_user_display,
                    assistant_display,
                    thinking,
                    json.dumps(tool_calls_list),
                    json.dumps(inspection_dict),
                    json.dumps(telemetry_dict),
                    now,
                ),
            )
            cursor.execute(
                "UPDATE conversations SET updated_at = ? WHERE thread_id = ?",
                (now, thread_id),
            )
            conn.commit()

        return ConversationTurnRecord(
            turn_count=next_turn,
            user_display=safe_user_display,
            assistant_display=assistant_display,
            thinking=thinking,
            tool_calls=tool_calls_list,
            turn_inspection=inspection_dict,
            telemetry=telemetry_dict,
            created_at=now,
        )

    def list_threads(self, account_id: str) -> list[ThreadSummary]:
        """Lists all conversation threads owned by account_id, newest first."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT
                    c.thread_id,
                    c.account_id,
                    c.title,
                    c.created_at,
                    c.updated_at,
                    COUNT(t.id) AS turn_count
                FROM conversations c
                LEFT JOIN conversation_turns t ON c.thread_id = t.thread_id
                WHERE c.account_id = ?
                GROUP BY c.thread_id
                ORDER BY c.updated_at DESC
                """,
                (account_id,),
            )
            return [
                ThreadSummary(
                    thread_id=row["thread_id"],
                    account_id=row["account_id"],
                    title=row["title"],
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                    turn_count=int(row["turn_count"]),
                )
                for row in cursor.fetchall()
            ]

    def get_thread(
        self, thread_id: str, account_id: str
    ) -> Optional[ThreadDetailResponse]:
        """Returns full thread details if owned by account_id, or None if missing."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM conversations WHERE thread_id = ?",
                (thread_id,),
            )
            conv_row = cursor.fetchone()
            if conv_row is None:
                return None

            if conv_row["account_id"] != account_id:
                raise PermissionError(
                    f"Thread '{thread_id}' belongs to a different account."
                )

            cursor.execute(
                """
                SELECT * FROM conversation_turns
                WHERE thread_id = ?
                ORDER BY turn_count ASC, id ASC
                """,
                (thread_id,),
            )
            turn_rows = cursor.fetchall()

        turns = [
            ConversationTurnRecord(
                turn_count=int(r["turn_count"]),
                user_display=r["user_display"],
                assistant_display=r["assistant_display"],
                thinking=r["thinking"],
                tool_calls=json.loads(r["tool_calls_json"]),
                turn_inspection=json.loads(r["turn_inspection_json"]),
                telemetry=json.loads(r["telemetry_json"]),
                created_at=r["created_at"],
            )
            for r in turn_rows
        ]

        summary = ThreadSummary(
            thread_id=conv_row["thread_id"],
            account_id=conv_row["account_id"],
            title=conv_row["title"],
            created_at=conv_row["created_at"],
            updated_at=conv_row["updated_at"],
            turn_count=len(turns),
        )
        return ThreadDetailResponse(
            thread=summary,
            system_prompt_preview=conv_row["system_prompt_preview"],
            turns=turns,
        )

    def delete_thread(self, thread_id: str, account_id: str) -> bool:
        """Deletes a thread and its turns if owned by account_id, or returns False if missing."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT account_id FROM conversations WHERE thread_id = ?",
                (thread_id,),
            )
            row = cursor.fetchone()
            if row is None:
                return False

            if row["account_id"] != account_id:
                raise PermissionError(
                    f"Thread '{thread_id}' belongs to a different account."
                )

            cursor.execute(
                "DELETE FROM conversation_turns WHERE thread_id = ?",
                (thread_id,),
            )
            cursor.execute(
                "DELETE FROM conversations WHERE thread_id = ?",
                (thread_id,),
            )
            conn.commit()
            return True
