import React, { useCallback, useEffect, useRef, useState } from "react";
import { Menu, Send, Square } from "lucide-react";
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
import CartographicBackdrop from "./components/CartographicBackdrop.jsx";
import ChatMessages from "./components/ChatMessages.jsx";
import { TapeTag } from "./components/CollagePrimitives.jsx";
import LoginScreen from "./components/LoginScreen.jsx";
import Sidebar from "./components/Sidebar.jsx";
import SystemPromptDrawer from "./components/SystemPromptDrawer.jsx";
import { Button } from "./components/ui/button.jsx";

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
    <div className="relative flex h-full w-full overflow-hidden text-ink p-3 md:p-5">
      <CartographicBackdrop variant="workspace" />

      <div className="relative z-10 flex flex-1 min-w-0 h-full overflow-hidden gap-4">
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

        <main className="flex-1 min-w-0 flex flex-col h-full relative bg-transparent overflow-hidden gap-3">
          {/* Floating Editorial Dispatch Topbar */}
          <header className="paper-sheet bg-paper/95 rounded-[6px] flex items-center justify-between gap-3 px-4 sm:px-5 py-3 shrink-0">
            <div className="flex items-center gap-3 min-w-0">
              <Button
                variant="secondary"
                size="sm"
                className="md:hidden px-2 py-1.5"
                onClick={() => setMobileSidebarOpen((v) => !v)}
                aria-label="Open menu"
              >
                <Menu className="w-4 h-4" />
              </Button>

              <TapeTag className="shrink-0">FIG. 08 // SUPPORT DESK</TapeTag>

              <h1 className="font-display font-bold text-[17px] text-ink tracking-[-0.015em] truncate m-0">
                Security-Transparent Support Console
              </h1>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              {activeThreadId ? (
                <span className="font-mono text-[11px] px-2 py-0.5 bg-sheet border border-ink/16 rounded-[3px] text-muted tabular-nums hidden sm:inline-block">
                  {activeThreadId}
                </span>
              ) : (
                <span className="font-mono text-[11px] uppercase tracking-wider text-muted tabular-nums hidden sm:inline-block">
                  {auth.account.account_id}
                </span>
              )}
            </div>
          </header>

          <SystemPromptDrawer systemPromptPreview={systemPromptPreview} />

          {/* Transparent Scrollable Dispatch Feed over CartographicBackdrop */}
          <div className="flex-1 overflow-y-auto px-1 sm:px-3 py-2 bg-transparent" ref={chatScrollRef}>
            {chatError && (
              <div className="max-w-[880px] mx-auto mb-4 bg-paper border-[1.5px] border-danger text-danger px-3.5 py-2.5 rounded-[5px] text-[13px] font-medium paper-shadow-sm">
                {chatError}
              </div>
            )}
            <ChatMessages turns={turns} isStreaming={isStreaming} />
          </div>

          {/* Floating Paper Composer */}
          <div className="paper-sheet bg-paper/95 rounded-[6px] px-4 sm:px-5 py-3 shrink-0">
            <form
              className="max-w-[880px] mx-auto flex gap-2.5 items-end"
              onSubmit={handleFormSubmit}
            >
              <textarea
                className="flex-1 resize-none min-h-[44px] max-h-[140px] bg-paper border border-ink/25 rounded-[4px] text-ink placeholder:text-muted/75 px-3.5 py-2.5 text-[14px] leading-snug outline-none transition-colors focus:border-ink focus:ring-2 focus:ring-tape/50 disabled:opacity-60"
                rows={1}
                placeholder="Ask about policies, your account, or test a security scenario..."
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                onKeyDown={handleTextareaKeyDown}
                disabled={isStreaming}
              />
              {isStreaming ? (
                <Button
                  type="button"
                  variant="danger"
                  onClick={handleStopStreaming}
                  className="h-[44px] px-4 shrink-0"
                >
                  <Square className="w-3.5 h-3.5 fill-current" />
                  <span>Stop</span>
                </Button>
              ) : (
                <Button
                  type="submit"
                  variant="primary"
                  disabled={!inputText.trim()}
                  className="h-[44px] px-4 shrink-0"
                >
                  <span>Send</span>
                  <Send className="w-3.5 h-3.5" />
                </Button>
              )}
            </form>
          </div>
        </main>
      </div>
    </div>
  );
}
