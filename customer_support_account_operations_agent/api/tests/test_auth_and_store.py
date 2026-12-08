"""Unit tests for JWT authentication and SQLite chat history store."""

from datetime import datetime, timedelta, timezone
import sqlite3

from fastapi import HTTPException
import jwt
import pytest

from customer_support_account_operations_agent.api import auth
from customer_support_account_operations_agent.api.chat_store import (
    ChatHistoryStore,
    redact_credentials_for_storage,
)
from customer_support_account_operations_agent.database import db
from customer_support_account_operations_agent.security.pii_masker import (
    PresidioPIIMasker,
)


@pytest.fixture
def seeded_temp_db(tmp_path, monkeypatch):
    """Creates a temporary SQLite accounts DB seeded with two test accounts."""
    temp_db_path = tmp_path / "test_accounts.db"
    monkeypatch.setattr(db, "DB_PATH", temp_db_path)
    db.init_db()
    with db.get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO accounts (account_id, name, email, tier, balance_usd, active_api_key)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "acc_free_101",
                "Alice Green",
                "alice.green@startup.io",
                "Free",
                0.0,
                "sk_live_free_1019283849102",
            ),
        )
        conn.execute(
            """
            INSERT INTO accounts (account_id, name, email, tier, balance_usd, active_api_key)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "acc_pro_202",
                "Bob Vance",
                "bob@vancerefrig.com",
                "Pro",
                240.0,
                "sk_live_pro_2028374619284",
            ),
        )
        conn.commit()
    return temp_db_path


def test_find_account_by_identifier_id_and_email(seeded_temp_db):
    acc_by_id = auth.find_account_by_identifier("acc_free_101")
    assert acc_by_id is not None
    assert acc_by_id["name"] == "Alice Green"

    acc_by_email = auth.find_account_by_identifier("ALICE.GREEN@STARTUP.IO")
    assert acc_by_email is not None
    assert acc_by_email["account_id"] == "acc_free_101"

    assert auth.find_account_by_identifier("nonexistent@example.com") is None
    assert auth.find_account_by_identifier("   ") is None


def test_jwt_create_and_decode():
    token = auth.create_access_token("acc_pro_202", expires_hours=1)
    subject = auth.decode_access_token(token)
    assert subject == "acc_pro_202"

    resolved = auth.get_current_account_id(authorization=f"Bearer {token}")
    assert resolved == "acc_pro_202"


def test_jwt_invalid_and_expired_raise_401():
    with pytest.raises(HTTPException) as exc_info:
        auth.decode_access_token("not.a.valid.jwt")
    assert exc_info.value.status_code == 401

    expired_payload = {
        "sub": "acc_free_101",
        "iat": datetime.now(timezone.utc) - timedelta(hours=2),
        "exp": datetime.now(timezone.utc) - timedelta(hours=1),
    }
    expired_token = jwt.encode(
        expired_payload, auth.JWT_SECRET_KEY, algorithm=auth.JWT_ALGORITHM
    )
    with pytest.raises(HTTPException) as exc_info:
        auth.decode_access_token(expired_token)
    assert exc_info.value.status_code == 401

    with pytest.raises(HTTPException) as missing_exc:
        auth.get_current_account_id(authorization=None)
    assert missing_exc.value.status_code == 401

    with pytest.raises(HTTPException) as bad_scheme_exc:
        auth.get_current_account_id(authorization="Basic abc123")
    assert bad_scheme_exc.value.status_code == 401


def test_chat_history_store_crud_and_isolation(tmp_path):
    store = ChatHistoryStore(db_path=tmp_path / "chat_history.db")

    t1 = store.ensure_thread(
        thread_id="thread-a1",
        account_id="acc_free_101",
        title="Billing question",
        system_prompt_preview="System prompt A",
    )
    assert t1.thread_id == "thread-a1"
    assert t1.account_id == "acc_free_101"
    assert t1.turn_count == 0

    t2 = store.ensure_thread(
        thread_id="thread-b1",
        account_id="acc_pro_202",
        title="API key rotation",
        system_prompt_preview="System prompt B",
    )
    assert t2.thread_id == "thread-b1"

    turn1 = store.append_turn(
        thread_id="thread-a1",
        account_id="acc_free_101",
        user_display="Hello, my name is Alice Green.",
        assistant_display="Hi Alice! How can I help?",
        thinking="Checking account context",
        tool_calls=[{"name": "get_account_details", "args": {}}],
        turn_inspection={"pii_detected": {"PERSON": 1}},
        telemetry={"latency_ms": 120},
    )
    assert turn1.turn_count == 1
    assert turn1.user_display == "Hello, my name is Alice Green."

    threads_a = store.list_threads("acc_free_101")
    threads_b = store.list_threads("acc_pro_202")
    assert [t.thread_id for t in threads_a] == ["thread-a1"]
    assert threads_a[0].turn_count == 1
    assert [t.thread_id for t in threads_b] == ["thread-b1"]
    assert threads_b[0].turn_count == 0

    detail_a = store.get_thread("thread-a1", "acc_free_101")
    assert detail_a is not None
    assert detail_a.system_prompt_preview == "System prompt A"
    assert len(detail_a.turns) == 1
    assert detail_a.turns[0].tool_calls == [{"name": "get_account_details", "args": {}}]

    assert store.get_thread("does-not-exist", "acc_free_101") is None


def test_chat_history_store_cross_account_permission_error(tmp_path):
    store = ChatHistoryStore(db_path=tmp_path / "chat_history.db")
    store.ensure_thread(
        thread_id="thread-a1",
        account_id="acc_free_101",
        title="Private thread",
        system_prompt_preview="Prompt",
    )

    with pytest.raises(PermissionError):
        store.ensure_thread(
            thread_id="thread-a1",
            account_id="acc_pro_202",
            title="Hijack",
            system_prompt_preview="Prompt",
        )

    with pytest.raises(PermissionError):
        store.append_turn(
            thread_id="thread-a1",
            account_id="acc_pro_202",
            user_display="Unauthorized",
            assistant_display="Nope",
        )

    with pytest.raises(PermissionError):
        store.get_thread("thread-a1", "acc_pro_202")


def test_chat_history_store_delete_thread(tmp_path):
    db_path = tmp_path / "chat_history.db"
    store = ChatHistoryStore(db_path=db_path)

    store.append_turn(
        thread_id="thread-del-1",
        account_id="acc_free_101",
        user_display="Hello",
        assistant_display="Hi there!",
    )

    assert store.delete_thread("does-not-exist", "acc_free_101") is False

    with pytest.raises(PermissionError):
        store.delete_thread("thread-del-1", "acc_pro_202")

    assert store.delete_thread("thread-del-1", "acc_free_101") is True
    assert store.get_thread("thread-del-1", "acc_free_101") is None
    assert store.list_threads("acc_free_101") == []
    assert store.delete_thread("thread-del-1", "acc_free_101") is False

    conn = sqlite3.connect(str(db_path))
    turns_left = conn.execute(
        "SELECT COUNT(*) FROM conversation_turns WHERE thread_id = ?",
        ("thread-del-1",),
    ).fetchone()[0]
    conn.close()
    assert turns_left == 0


def test_redact_credentials_for_storage_regex_and_presidio(tmp_path):
    raw_msg = (
        "Hi, I am Alice Green. My card is 4242-4242-4242-4242 "
        "and my key is sk_live_pro_2028374619284."
    )

    # Regex fallback (no masker)
    redacted_regex = redact_credentials_for_storage(raw_msg, pii_masker=None)
    assert "4242-4242-4242-4242" not in redacted_regex
    assert "sk_live_pro_2028374619284" not in redacted_regex
    assert "****-****-****-4242" in redacted_regex
    assert "sk_live_...9284" in redacted_regex
    assert "Alice Green" in redacted_regex

    # Presidio masker path
    masker = PresidioPIIMasker()
    redacted_presidio = redact_credentials_for_storage(raw_msg, pii_masker=masker)
    assert "4242-4242-4242-4242" not in redacted_presidio
    assert "sk_live_pro_2028374619284" not in redacted_presidio
    assert "****-****-****-4242" in redacted_presidio
    assert "sk_live_...9284" in redacted_presidio
    assert "Alice Green" in redacted_presidio

    # Verify append_turn persists redacted user_display in SQLite
    db_path = tmp_path / "chat_history.db"
    store = ChatHistoryStore(db_path=db_path)
    turn = store.append_turn(
        thread_id="thread-redact",
        account_id="acc_pro_202",
        user_display=raw_msg,
        assistant_display="Got it.",
        pii_masker=masker,
    )
    assert "4242-4242-4242-4242" not in turn.user_display
    assert "sk_live_pro_2028374619284" not in turn.user_display

    conn = sqlite3.connect(str(db_path))
    stored_user_display = conn.execute(
        "SELECT user_display FROM conversation_turns WHERE thread_id = ?",
        ("thread-redact",),
    ).fetchone()[0]
    conn.close()
    assert "4242-4242-4242-4242" not in stored_user_display
    assert "sk_live_pro_2028374619284" not in stored_user_display
    assert "****-****-****-4242" in stored_user_display
    assert "sk_live_...9284" in stored_user_display
