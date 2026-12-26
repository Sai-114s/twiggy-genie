import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { ApiError, CartResponse, fetchCart, fetchMe, fetchProfile, sendChatStream, ToolCallTrace, UserProfile } from "./api";
import { AuthView } from "./components/AuthView";
import { CartPanel } from "./components/CartPanel";
import { GroupOrderPanel } from "./components/GroupOrderPanel";
import { ProfileModal } from "./components/ProfileModal";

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

function renderInlineBold(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) =>
    part.startsWith("**") && part.endsWith("**") ? (
      <strong key={idx}>{part.slice(2, -2)}</strong>
    ) : (
      <span key={idx}>{part}</span>
    )
  );
}

function renderFormattedText(text: string) {
  return text.split("\n").map((line, idx) => {
    const trimmed = line.trimStart();
    if (trimmed.startsWith("* ") || trimmed.startsWith("- ")) {
      return (
        <div key={idx} style={{ paddingLeft: 12 }}>
          • {renderInlineBold(trimmed.slice(2))}
        </div>
      );
    }
    return <div key={idx}>{line ? renderInlineBold(line) : "\u00A0"}</div>;
  });
}

export function App() {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem("tg_token"));
  const [userEmail, setUserEmail] = useState<string>(() => localStorage.getItem("tg_email") || "");
  const [sessions, setSessions] = useState<ChatSession[]>(() => {
    const email = localStorage.getItem("tg_email") || "";
    if (!email) return [];
    try {
      return JSON.parse(localStorage.getItem(`tg_sessions_${email}`) || "[]");
    } catch {
      return [];
    }
  });
  const [activeSessionId, setActiveSessionId] = useState<string | null>(() => {
    const email = localStorage.getItem("tg_email") || "";
    return email ? localStorage.getItem(`tg_active_${email}`) : null;
  });
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cart, setCart] = useState<CartResponse>({ cart: [], total_price: 0 });
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [showProfile, setShowProfile] = useState(false);
  const [groupShareToken, setGroupShareToken] = useState<string | null>(() =>
    new URLSearchParams(window.location.search).get("group")
  );
  const [showGroupOrder, setShowGroupOrder] = useState<boolean>(() =>
    Boolean(new URLSearchParams(window.location.search).get("group"))
  );
  const [ordersRefreshKey, setOrdersRefreshKey] = useState(0);
  const [listening, setListening] = useState(false);
  const [speechLang, setSpeechLang] = useState<"en-IN" | "hi-IN">("en-IN");
  const [speakingIdx, setSpeakingIdx] = useState<number | null>(null);
  const recognitionRef = useRef<any>(null);
  const silenceTimerRef = useRef<number | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!sending && token) {
      inputRef.current?.focus();
    }
  }, [sending, token]);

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
        fetchProfile(token).then(setProfile).catch(() => {});
      })
      .catch(() => {
        handleLogout();
      });
  }, [token, refreshCart]);

  useEffect(() => {
    if (!userEmail) return;
    try {
      localStorage.setItem(`tg_sessions_${userEmail}`, JSON.stringify(sessions));
      if (activeSessionId) {
        localStorage.setItem(`tg_active_${userEmail}`, activeSessionId);
      } else {
        localStorage.removeItem(`tg_active_${userEmail}`);
      }
    } catch {
      // ignore storage quota errors
    }
  }, [sessions, activeSessionId, userEmail]);

  function handleAuthenticated(newToken: string, email: string) {
    localStorage.setItem("tg_token", newToken);
    localStorage.setItem("tg_email", email);
    setToken(newToken);
    setUserEmail(email);
    try {
      setSessions(JSON.parse(localStorage.getItem(`tg_sessions_${email}`) || "[]"));
      setActiveSessionId(localStorage.getItem(`tg_active_${email}`));
    } catch {
      setSessions([]);
      setActiveSessionId(null);
    }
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

  function toggleListening() {
    if (listening) {
      recognitionRef.current?.stop();
      setListening(false);
      return;
    }
    const SpeechRec =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      setError("Speech recognition is not supported in this browser. You can type your message.");
      return;
    }
    const rec = new SpeechRec();
    rec.lang = speechLang;
    rec.continuous = true;
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    const resetSilenceTimer = () => {
      if (silenceTimerRef.current) window.clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = window.setTimeout(() => {
        rec.stop();
      }, 5000);
    };
    rec.onresult = (event: any) => {
      resetSilenceTimer();
      const idx = event.resultIndex ?? event.results.length - 1;
      const transcript = event.results?.[idx]?.[0]?.transcript || "";
      if (transcript) {
        setInput((prev) => (prev ? `${prev} ${transcript}` : transcript));
      }
    };
    rec.onerror = (event: any) => {
      if (silenceTimerRef.current) window.clearTimeout(silenceTimerRef.current);
      setListening(false);
      setError(
        event.error === "not-allowed"
          ? "Microphone permission denied. You can still type your message."
          : `Speech recognition error: ${event.error}`
      );
    };
    rec.onend = () => {
      if (silenceTimerRef.current) window.clearTimeout(silenceTimerRef.current);
      setListening(false);
      inputRef.current?.focus();
    };
    recognitionRef.current = rec;
    setError(null);
    setListening(true);
    resetSilenceTimer();
    rec.start();
  }

  function toggleSpeak(idx: number, rawText: string) {
    if (!("speechSynthesis" in window)) return;
    if (speakingIdx === idx) {
      window.speechSynthesis.cancel();
      setSpeakingIdx(null);
      return;
    }
    window.speechSynthesis.cancel();
    const cleanText = rawText.replace(/[*_`#]/g, "").trim();
    const utter = new SpeechSynthesisUtterance(cleanText);
    const isHinglish = /\b(hain|mein|aapka|karo|dikhao|kya|nahi|hai|yeh|aur)\b/i.test(cleanText);
    const targetLang = isHinglish ? "hi-IN" : speechLang;
    utter.lang = targetLang;
    const voices = window.speechSynthesis.getVoices();
    const preferredVoice =
      voices.find((v) => v.lang.toLowerCase() === targetLang.toLowerCase()) ||
      voices.find((v) => v.lang.toLowerCase().endsWith("-in"));
    if (preferredVoice) {
      utter.voice = preferredVoice;
    }
    utter.onend = () => setSpeakingIdx(null);
    utter.onerror = () => setSpeakingIdx(null);
    setSpeakingIdx(idx);
    window.speechSynthesis.speak(utter);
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
      let streamedText = "";
      const streamedTools: ToolCallTrace[] = [];
      const newSessionId = await sendChatStream(
        token,
        text,
        activeSessionId,
        (tc) => {
          streamedTools.push(tc);
        },
        (delta) => {
          streamedText += delta;
          setSessions((prev) =>
            prev.map((s) => {
              if (s.id !== tempId) return s;
              const msgs = [...s.messages];
              const last = msgs[msgs.length - 1];
              if (last && last.role === "assistant") {
                msgs[msgs.length - 1] = { role: "assistant", text: streamedText, toolCalls: [...streamedTools] };
              } else {
                msgs.push({ role: "assistant", text: streamedText, toolCalls: [...streamedTools] });
              }
              return { ...s, messages: msgs };
            })
          );
        }
      );
      setSessions((prev) =>
        prev.map((s) => (s.id === tempId ? { ...s, id: newSessionId } : s))
      );
      setActiveSessionId(newSessionId);
      await refreshCart();
      setOrdersRefreshKey((k) => k + 1);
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
        <button type="button" className="btn-secondary" onClick={() => setShowGroupOrder(true)}>
          Group Order
        </button>
        <button type="button" className="btn-secondary" onClick={() => setShowProfile(true)}>
          Profile &amp; Diet
        </button>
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
              {m.role === "assistant" ? renderFormattedText(m.text) : m.text}
              {m.role === "assistant" && m.text && (
                <div style={{ marginTop: 6 }}>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => toggleSpeak(i, m.text)}
                    style={{ padding: "2px 8px", fontSize: "0.75rem" }}
                  >
                    {speakingIdx === i ? "Stop" : "Listen"}
                  </button>
                </div>
              )}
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
          <select
            aria-label="Voice language"
            value={speechLang}
            onChange={(e) => setSpeechLang(e.target.value as "en-IN" | "hi-IN")}
            disabled={sending || listening}
            style={{ padding: "8px", border: "1px solid var(--border)", borderRadius: 8, background: "var(--bg-surface)" }}
          >
            <option value="en-IN">EN</option>
            <option value="hi-IN">HI</option>
          </select>
          <button
            type="button"
            className="btn-secondary"
            onClick={toggleListening}
            disabled={sending}
            aria-label={listening ? "Stop listening" : "Start voice input"}
          >
            {listening ? "Stop Mic" : "Mic"}
          </button>
          <input
            ref={inputRef}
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

      <CartPanel
        token={token}
        cart={cart}
        onRefreshCart={refreshCart}
        onOpenProfile={() => setShowProfile(true)}
        ordersRefreshKey={ordersRefreshKey}
      />
      {showProfile && profile && (
        <ProfileModal
          token={token}
          profile={profile}
          onUpdated={setProfile}
          onClose={() => setShowProfile(false)}
        />
      )}
      {showGroupOrder && (
        <GroupOrderPanel
          token={token}
          initialShareToken={groupShareToken}
          onOrderPlaced={() => setOrdersRefreshKey((k) => k + 1)}
          onClose={() => {
            setShowGroupOrder(false);
            setGroupShareToken(null);
          }}
        />
      )}
    </div>
  );
}
