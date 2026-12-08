import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  clearStoredAuth,
  fetchAccounts,
  fetchThreadDetail,
  fetchThreads,
  getStoredAuth,
  login,
  setStoredAuth,
  streamChat,
} from "./api.js";
import ChatMessages from "./components/ChatMessages.jsx";
import LoginScreen from "./components/LoginScreen.jsx";
import Sidebar from "./components/Sidebar.jsx";
import SystemPromptDrawer from "./components/SystemPromptDrawer.jsx";

export default function App() {
  const [auth, setAuth] = useState(() => getStoredAuth());
  const [accounts, setAccounts] = useState([]);
  const [accountsLoading, setAccountsLoading] = useState(true);
  const [authLoading, setAuthLoading] = useState(false);
  const [authError, setAuthError] = useState("");

  const [threads, setThreads] = useState([]);
  const [activeThreadId, setActiveThreadId] = useState(null);
  const [systemPromptPreview, setSystemPromptPreview] = useState("");
  const [turns, setTurns] = useState([]);

  const [inputText, setInputText] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [chatError, setChatError] = useState("");
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);

  const abortRef = useRef(null);
  const chatScrollRef = useRef(null);

  useEffect(() => {
    let active = true;
    setAccountsLoading(true);
    fetchAccounts()
      .then((list) => {
        if (active) setAccounts(list);
      })
      .catch((err) => {
        if (active) setAuthError(err.message || "Failed to load demo accounts.");
      })
      .finally(() => {
        if (active) setAccountsLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleLogout = useCallback(() => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    clearStoredAuth();
    setAuth(null);
    setThreads([]);
    setActiveThreadId(null);
    setSystemPromptPreview("");
    setTurns([]);
    setIsStreaming(false);
    setChatError("");
  }, []);

  const refreshThreads = useCallback(
    async (token) => {
      try {
        const list = await fetchThreads(token);
        setThreads(list);
      } catch (err) {
        if (err.status === 401) {
          handleLogout();
        } else {
          setChatError(err.message || "Failed to load conversations.");
        }
      }
    },
    [handleLogout]
  );

  useEffect(() => {
    if (auth?.token) {
      refreshThreads(auth.token);
    }
  }, [auth?.token, refreshThreads]);

  useEffect(() => {
    const el = chatScrollRef.current;
    if (el) {
      el.scrollTop = el.scrollHeight;
    }
  }, [turns]);

  const handleLogin = async (identifier) => {
    setAuthError("");
    setAuthLoading(true);
    try {
      const res = await login(identifier);
      setStoredAuth(res.access_token, res.account);
      setAuth({ token: res.access_token, account: res.account });
      setActiveThreadId(null);
      setSystemPromptPreview("");
      setTurns([]);
      setChatError("");
    } catch (err) {
      setAuthError(err.message || "Sign-in failed.");
    } finally {
      setAuthLoading(false);
    }
  };

  const handleNewChat = () => {
    if (isStreaming) return;
    setActiveThreadId(null);
    setSystemPromptPreview("");
    setTurns([]);
    setChatError("");
  };

  const handleSelectThread = async (threadId) => {
    if (!auth?.token || isStreaming) return;
    setChatError("");
    try {
      const detail = await fetchThreadDetail(auth.token, threadId);
      setActiveThreadId(detail.thread.thread_id);
      setSystemPromptPreview(detail.system_prompt_preview || "");
      setTurns(detail.turns || []);
    } catch (err) {
      if (err.status === 401) {
        handleLogout();
      } else {
        setChatError(err.message || "Failed to load conversation.");
      }
    }
  };

  const handleStopStreaming = () => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    setIsStreaming(false);
    setTurns((prev) =>
      prev.map((t, idx) => (idx === prev.length - 1 ? { ...t, streaming: false } : t))
    );
  };

  const sendMessage = async (rawMessage) => {
    const message = rawMessage.trim();
    if (!message || !auth?.token || isStreaming) return;

    setChatError("");
    setInputText("");
    setIsStreaming(true);

    const turnId = `live-${Date.now()}`;
    const initialTurn = {
      id: turnId,
      user_display: message,
      assistant_display: "",
      thinking: "",
      tool_calls: [],
      turn_inspection: {},
      telemetry: {},
      streaming: true,
    };

    setTurns((prev) => [...prev, initialTurn]);

    const controller = new AbortController();
    abortRef.current = controller;

    const updateLiveTurn = (updater) => {
      setTurns((prev) =>
        prev.map((t) => (t.id === turnId ? updater(t) : t))
      );
    };

    try {
      await streamChat({
        token: auth.token,
        threadId: activeThreadId,
        message,
        signal: controller.signal,
        onEvent: (eventName, data) => {
          if (eventName === "session:init") {
            if (data.thread_id) setActiveThreadId(data.thread_id);
            if (data.system_prompt_preview) {
              setSystemPromptPreview(data.system_prompt_preview);
            }
          } else if (
            eventName === "stage:security" ||
            eventName === "stage:cache" ||
            eventName === "stage:routing"
          ) {
            updateLiveTurn((t) => ({
              ...t,
              turn_inspection: { ...t.turn_inspection, ...data },
            }));
          } else if (eventName === "thinking") {
            updateLiveTurn((t) => ({
              ...t,
              thinking: t.thinking + (data.text || ""),
            }));
          } else if (eventName === "tool:start") {
            updateLiveTurn((t) => ({
              ...t,
              tool_calls: [
                ...t.tool_calls,
                {
                  run_id: data.run_id || "",
                  tool: data.tool || "tool",
                  args: data.args || {},
                  status: "running",
                },
              ],
            }));
          } else if (eventName === "tool:end") {
            updateLiveTurn((t) => {
              const existingIdx = t.tool_calls.findIndex(
                (tc) =>
                  (data.run_id && tc.run_id === data.run_id) ||
                  (tc.status === "running" && tc.tool === data.tool)
              );
              const updatedRecord = {
                run_id: data.run_id || "",
                tool: data.tool || "tool",
                args: data.args || {},
                output: data.output,
                masked_for_llm: Boolean(data.masked_for_llm),
                status: "done",
              };
              if (existingIdx >= 0) {
                const next = [...t.tool_calls];
                next[existingIdx] = updatedRecord;
                return { ...t, tool_calls: next };
              }
              return { ...t, tool_calls: [...t.tool_calls, updatedRecord] };
            });
          } else if (eventName === "token") {
            updateLiveTurn((t) => ({
              ...t,
              assistant_display: t.assistant_display + (data.text || ""),
            }));
          } else if (eventName === "message:final") {
            updateLiveTurn((t) => ({
              ...t,
              assistant_display: data.display_response ?? t.assistant_display,
              thinking: data.thinking ?? t.thinking,
              tool_calls: Array.isArray(data.tool_calls) ? data.tool_calls : t.tool_calls,
              turn_inspection: data.turn_inspection || t.turn_inspection,
              telemetry: data.telemetry || t.telemetry,
              streaming: false,
            }));
          } else if (eventName === "done") {
            updateLiveTurn((t) => ({ ...t, streaming: false }));
          } else if (eventName === "error") {
            setChatError(data.message || "Streaming error occurred.");
            updateLiveTurn((t) => ({ ...t, streaming: false }));
          }
        },
      });
      await refreshThreads(auth.token);
    } catch (err) {
      if (err.name === "AbortError") {
        // User stopped streaming
      } else if (err.status === 401) {
        handleLogout();
      } else {
        setChatError(err.message || "Failed to stream response.");
        updateLiveTurn((t) => ({ ...t, streaming: false }));
      }
    } finally {
      abortRef.current = null;
      setIsStreaming(false);
    }
  };

  const handleFormSubmit = (e) => {
    e.preventDefault();
    sendMessage(inputText);
  };

  const handleTextareaKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage(inputText);
    }
  };

  if (!auth?.token || !auth?.account) {
    return (
      <LoginScreen
        accounts={accounts}
        accountsLoading={accountsLoading}
        authLoading={authLoading}
        error={authError}
        onLogin={handleLogin}
      />
    );
  }

  return (
    <div className="app-shell">
      <Sidebar
        account={auth.account}
        accounts={accounts}
        threads={threads}
        activeThreadId={activeThreadId}
        isStreaming={isStreaming}
        isOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
        onNewChat={handleNewChat}
        onSelectThread={handleSelectThread}
        onSelectScenario={(prompt) => sendMessage(prompt)}
        onLogout={handleLogout}
      />

      <main className="main-pane">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="mobile-menu-btn"
              onClick={() => setMobileSidebarOpen((v) => !v)}
            >
              Menu
            </button>
            <span className="topbar-title">Security-Transparent Support Console</span>
          </div>
          {activeThreadId && (
            <span className="topbar-thread-id">{activeThreadId}</span>
          )}
        </header>

        <SystemPromptDrawer systemPromptPreview={systemPromptPreview} />

        <div className="chat-scroll" ref={chatScrollRef}>
          {chatError && (
            <div className="chat-container" style={{ marginBottom: 14 }}>
              <div className="error-banner" style={{ marginBottom: 0 }}>
                {chatError}
              </div>
            </div>
          )}
          <ChatMessages turns={turns} isStreaming={isStreaming} />
        </div>

        <div className="composer-wrap">
          <form className="composer-form" onSubmit={handleFormSubmit}>
            <textarea
              className="composer-textarea"
              rows={1}
              placeholder="Ask about policies, your account, or test a security scenario..."
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={handleTextareaKeyDown}
              disabled={isStreaming}
            />
            {isStreaming ? (
              <button
                type="button"
                className="btn-danger"
                onClick={handleStopStreaming}
              >
                Stop
              </button>
            ) : (
              <button
                type="submit"
                className="btn-primary"
                disabled={!inputText.trim()}
              >
                Send
              </button>
            )}
          </form>
        </div>
      </main>
    </div>
  );
}
