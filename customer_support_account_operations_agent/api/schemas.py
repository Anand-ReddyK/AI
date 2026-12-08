"""Pydantic schemas for the Customer Support & Account Operations API."""

from typing import Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Login request accepting either account_id or email."""

    account_identifier: str


class AccountSummary(BaseModel):
    """Authenticated account summary with masked API key."""

    account_id: str
    name: str
    email: str
    tier: str
    balance_usd: float
    masked_api_key: str


class LoginResponse(BaseModel):
    """JWT login response containing bearer token and account summary."""

    access_token: str
    token_type: str = "bearer"
    account: AccountSummary


class ChatStreamRequest(BaseModel):
    """Request payload for streaming a chat turn."""

    thread_id: Optional[str] = None
    message: str


class ThreadSummary(BaseModel):
    """Metadata summary for a conversation thread."""

    thread_id: str
    account_id: str
    title: str
    created_at: str
    updated_at: str
    turn_count: int


class ConversationTurnRecord(BaseModel):
    """Persisted turn record for UI rendering and inspection."""

    turn_count: int
    user_display: str
    assistant_display: str
    thinking: str = ""
    tool_calls: list[dict] = Field(default_factory=list)
    turn_inspection: dict = Field(default_factory=dict)
    telemetry: dict = Field(default_factory=dict)
    created_at: str


class ThreadDetailResponse(BaseModel):
    """Full thread details including system prompt preview and turn history."""

    thread: ThreadSummary
    system_prompt_preview: str
    turns: list[ConversationTurnRecord]


class HealthResponse(BaseModel):
    """Service health status response."""

    status: str
    sqlite_ok: bool
    qdrant_ok: bool
    providers_configured: list[str]
