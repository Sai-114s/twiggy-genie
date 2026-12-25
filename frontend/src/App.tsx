import { FormEvent, useCallback, useEffect, useState } from "react";
import { ApiError, CartResponse, fetchCart, fetchMe, sendChat, ToolCallTrace } from "./api";
import { AuthView } from "./components/AuthView";
import { CartPanel } from "./components/CartPanel";

interface Message {
  role: "user" | "assistant";
  text: string;
  toolCalls?: ToolCallTrace[];
}

interface ChatSession {
  id: string;
  title: string;
  messages: Message[];
}

export function App() {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem("tg_token"));
  const [userEmail, setUserEmail] = useState<string>(() => localStorage.getItem("tg_email") || "");
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cart, setCart] = useState<CartResponse>({ cart: [], total_price: 0 });

  const refreshCart = useCallback(async () => {
    if (!token) return;
    try {
      const c = await fetchCart(token);
      setCart(c);
    } catch {
      // ignore transient cart refresh errors
    }
  }, [token]);

  useEffect(() => {
    if (!token) return;
    fetchMe(token)
      .then((me) => {
        setUserEmail(me.email);
        refreshCart();
      })
      .catch(() => {
        handleLogout();
      });
  }, [token, refreshCart]);

  function handleAuthenticated(newToken: string, email: string) {
    localStorage.setItem("tg_token", newToken);
    localStorage.setItem("tg_email", email);
    setToken(newToken);
    setUserEmail(email);
    setSessions([]);
    setActiveSessionId(null);
  }

  function handleLogout() {
    localStorage.removeItem("tg_token");
    localStorage.removeItem("tg_email");
    setToken(null);
    setUserEmail("");
    setSessions([]);
    setActiveSessionId(null);
    setCart({ cart: [], total_price: 0 });
  }

  function handleNewConversation() {
    setActiveSessionId(null);
    setError(null);
  }

  const activeSession = sessions.find((s) => s.id === activeSessionId) || null;

  async function handleSend(e: FormEvent) {
    e.preventDefault();
    if (!token || !input.trim() || sending) return;

    const text = input.trim();
    setInput("");
    setError(null);
    setSending(true);

    const tempId = activeSessionId || `temp-${Date.now()}`;
    setSessions((prev) => {
      const existing = prev.find((s) => s.id === tempId);
      if (existing) {
        return prev.map((s) =>
          s.id === tempId ? { ...s, messages: [...s.messages, { role: "user", text }] } : s
        );
      }
      return [{ id: tempId, title: text.slice(0, 32), messages: [{ role: "user", text }] }, ...prev];
    });
    setActiveSessionId(tempId);

    try {
      const res = await sendChat(token, text, activeSessionId);
      setSessions((prev) =>
        prev.map((s) =>
          s.id === tempId
            ? {
                ...s,
                id: res.session_id,
                messages: [
                  ...s.messages,
                  { role: "assistant", text: res.reply, toolCalls: res.tool_calls },
                ],
              }
            : s
        )
      );
      setActiveSessionId(res.session_id);
      await refreshCart();
    } catch (err) {
      if (err instanceof ApiError && err.status === 429) {
        setError("Genie is temporarily rate-limited. Please wait a moment and try again.");
      } else {
        setError(err instanceof ApiError ? err.message : "Failed to reach Genie");
      }
    } finally {
      setSending(false);
    }
  }

  if (!token) {
    return <AuthView onAuthenticated={handleAuthenticated} />;
  }

  return (
    <div className="app-layout">
      <aside className="sidebar" aria-label="Conversations">
        <div>
          <strong style={{ fontSize: "1.1rem" }}>Twiggy Genie</strong>
          <div style={{ fontSize: "0.8rem", color: "var(--text-secondary)" }}>{userEmail}</div>
        </div>
        <button type="button" className="btn-primary" onClick={handleNewConversation}>
          + New Conversation
        </button>
        <div className="session-list">
          {sessions.map((s) => (
            <button
              key={s.id}
              type="button"
              className={`session-item ${s.id === activeSessionId ? "active" : ""}`}
              onClick={() => setActiveSessionId(s.id)}
            >
              {s.title}
            </button>
          ))}
        </div>
        <button type="button" className="btn-secondary" onClick={handleLogout}>
          Sign Out
        </button>
      </aside>

      <main className="chat-main">
        <header className="chat-header">
          <strong>{activeSession ? activeSession.title : "New Order Chat"}</strong>
          <span style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>
            Powered by MCP
          </span>
        </header>

        <div className="chat-messages">
          {!activeSession && (
            <div style={{ color: "var(--text-secondary)", fontSize: "0.95rem" }}>
              Try: &ldquo;Find vegetarian restaurants in Bengaluru&rdquo;
            </div>
          )}
          {activeSession?.messages.map((m, i) => (
            <div key={i} className={`msg ${m.role === "user" ? "msg-user" : "msg-assistant"}`}>
              {m.toolCalls && m.toolCalls.length > 0 && (
                <div className="tool-pills">
                  {m.toolCalls.map((tc, j) => (
                    <span key={j} className="tool-pill">
                      {tc.name}
                    </span>
                  ))}
                </div>
              )}
              {m.text}
            </div>
          ))}
          {sending && (
            <div className="msg msg-assistant" aria-live="polite">
              Genie is thinking...
            </div>
          )}
        </div>

        {error && (
          <div className="error-banner" style={{ margin: "0 20px 10px" }} role="alert">
            {error}
          </div>
        )}

        <form className="composer" onSubmit={handleSend}>
          <input
            aria-label="Message Genie"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask Genie to find restaurants, view menus, or order..."
            disabled={sending}
          />
          <button type="submit" className="btn-primary" disabled={sending || !input.trim()}>
            {sending ? "Sending..." : "Send"}
          </button>
        </form>
      </main>

      <CartPanel token={token} cart={cart} onRefreshCart={refreshCart} />
    </div>
  );
}
