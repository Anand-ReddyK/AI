const TOKEN_KEY = "support_ops_jwt";
const ACCOUNT_KEY = "support_ops_account";

export function getStoredAuth() {
  try {
    const token = localStorage.getItem(TOKEN_KEY);
    const rawAccount = localStorage.getItem(ACCOUNT_KEY);
    const account = rawAccount ? JSON.parse(rawAccount) : null;
    if (!token || !account) return null;
    return { token, account };
  } catch {
    return null;
  }
}

export function setStoredAuth(token, account) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(ACCOUNT_KEY, JSON.stringify(account));
}

export function clearStoredAuth() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(ACCOUNT_KEY);
}

async function parseError(res) {
  let detail = `Request failed (${res.status})`;
  try {
    const body = await res.json();
    if (body && typeof body.detail === "string") {
      detail = body.detail;
    }
  } catch {
    // ignore non-JSON error body
  }
  const err = new Error(detail);
  err.status = res.status;
  return err;
}

export async function fetchAccounts() {
  const res = await fetch("/api/accounts");
  if (!res.ok) throw await parseError(res);
  return res.json();
}

export async function login(accountIdentifier) {
  const res = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ account_identifier: accountIdentifier }),
  });
  if (!res.ok) throw await parseError(res);
  return res.json();
}

export async function fetchThreads(token) {
  const res = await fetch("/api/threads", {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw await parseError(res);
  return res.json();
}

export async function fetchThreadDetail(token, threadId) {
  const res = await fetch(`/api/threads/${encodeURIComponent(threadId)}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw await parseError(res);
  return res.json();
}

export async function deleteThread(token, threadId) {
  const res = await fetch(`/api/threads/${encodeURIComponent(threadId)}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw await parseError(res);
  return res.json();
}

function parseSseFrame(rawFrame) {
  const lines = rawFrame.split(/\r?\n/);
  let eventName = "message";
  const dataLines = [];

  for (const line of lines) {
    if (!line || line.startsWith(":")) continue;
    if (line.startsWith("event:")) {
      eventName = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trimStart());
    }
  }

  if (dataLines.length === 0) return null;
  const rawData = dataLines.join("\n");
  try {
    return { event: eventName, data: JSON.parse(rawData) };
  } catch {
    return { event: eventName, data: { raw: rawData } };
  }
}

export async function streamChat({ token, threadId, message, signal, onEvent }) {
  const res = await fetch("/api/chat/stream", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      thread_id: threadId || null,
      message,
    }),
    signal,
  });

  if (!res.ok) throw await parseError(res);
  if (!res.body) throw new Error("Streaming response body is unavailable.");

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const frames = buffer.split(/\r?\n\r?\n/);
      buffer = frames.pop() ?? "";

      for (const frame of frames) {
        const parsed = parseSseFrame(frame);
        if (parsed && onEvent) {
          onEvent(parsed.event, parsed.data);
        }
      }
    }

    const tail = buffer + decoder.decode();
    if (tail.trim()) {
      const parsed = parseSseFrame(tail);
      if (parsed && onEvent) {
        onEvent(parsed.event, parsed.data);
      }
    }
  } finally {
    reader.releaseLock();
  }
}
