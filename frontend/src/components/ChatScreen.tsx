import { FormEvent, useEffect, useState } from "react";
import { UnauthorizedError, sendChat } from "../api/client";
import { EmployeeProfile, ErrorDetail, HistoryTurn, Widget } from "../types/api";
import { WidgetRenderer } from "./widgets/WidgetRenderer";

const MAX_INPUT_LENGTH = 500;
const QUICK_ACTIONS = [
  "My leave balance",
  "My leave history",
  "My profile",
  "Leave policy",
];

interface ChatMessageItem {
  id: string;
  role: "user" | "model";
  text: string;
  widget: Widget | null;
  widgetInvalid?: boolean;
  error?: ErrorDetail | null;
  isRateLimited?: boolean;
}

interface Props {
  token: string;
  profile: EmployeeProfile | null;
  onLogout: () => void;
  onUnauthorized: () => void;
}

export function ChatScreen({ token, profile, onLogout, onUnauthorized }: Props) {
  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [input, setInput] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);
  const [lastUserMessage, setLastUserMessage] = useState<string | null>(null);
  const [rateLimitCountdown, setRateLimitCountdown] = useState<number>(0);

  useEffect(() => {
    if (rateLimitCountdown <= 0) return;
    const timer = window.setTimeout(() => {
      setRateLimitCountdown((prev) => Math.max(0, prev - 1));
    }, 1000);
    return () => window.clearTimeout(timer);
  }, [rateLimitCountdown]);

  async function submitMessage(rawText: string, isRetry = false) {
    const trimmed = rawText.trim();
    if (!trimmed || loading) return;

    const historyTurns: HistoryTurn[] = messages
      .filter((m) => !m.error)
      .slice(-6)
      .map((m) => ({ role: m.role, text: m.text }));

    setLastUserMessage(trimmed);
    if (!isRetry) {
      setMessages((prev) => [
        ...prev,
        {
          id: `user-${Date.now()}-${Math.random()}`,
          role: "user",
          text: trimmed,
          widget: null,
        },
      ]);
      setInput("");
    }

    setLoading(true);
    try {
      const result = await sendChat(token, trimmed, historyTurns);
      if (result.status === 429 && result.retryAfterSeconds) {
        setRateLimitCountdown(result.retryAfterSeconds);
      }

      setMessages((prev) => [
        ...prev,
        {
          id: result.response.request_id || `bot-${Date.now()}`,
          role: "model",
          text: result.response.message,
          widget: result.response.widget,
          widgetInvalid: result.widgetInvalid,
          error: result.response.error,
          isRateLimited: result.status === 429,
        },
      ]);
    } catch (err) {
      if (err instanceof UnauthorizedError) {
        onUnauthorized();
        return;
      }
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: "model",
          text: "Something went wrong. Please try again.",
          widget: null,
          error: {
            code: "CLIENT_ERROR",
            message: "Request failed.",
            retryable: true,
          },
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function handleFormSubmit(e: FormEvent) {
    e.preventDefault();
    void submitMessage(input, false);
  }

  function handleRetry() {
    if (!lastUserMessage || loading) return;
    void submitMessage(lastUserMessage, true);
  }

  return (
    <div className="app-backdrop">
      <div className="chat-shell">
        <header className="chat-header">
          <div className="header-brand">
            <div className="brand-badge brand-badge-sm" aria-hidden="true">AS</div>
            <div>
              <h1>Acme Software HR Assistant</h1>
              {profile && (
                <p className="user-meta">
                  Signed in as {profile.name} ({profile.designation})
                </p>
              )}
            </div>
          </div>
          <button type="button" className="secondary-btn" onClick={onLogout}>
            Logout
          </button>
        </header>

      <div className="quick-actions" aria-label="Quick actions">
        {QUICK_ACTIONS.map((label) => (
          <button
            key={label}
            type="button"
            className="chip-btn"
            disabled={loading}
            onClick={() => void submitMessage(label, false)}
          >
            {label}
          </button>
        ))}
      </div>

      <main className="message-list" aria-live="polite">
        {messages.length === 0 && (
          <div className="empty-chat">
            <div className="empty-icon" aria-hidden="true">💬</div>
            <h2>How can I help today?</h2>
            <p>
              Ask about your profile, leave balances, leave history, or Acme Software leave policy.
            </p>
          </div>
        )}

        {messages.map((msg) => {
          const isError = Boolean(msg.error);
          return (
            <div
              key={msg.id}
              className={`message-row ${msg.role === "user" ? "row-user" : "row-bot"}`}
            >
              <div className={`bubble ${msg.role === "user" ? "bubble-user" : isError ? "bubble-error" : "bubble-bot"}`}>
                <span className="sender-label">
                  {msg.role === "user" ? "You" : "HR Assistant"}
                </span>
                <p className="message-text">{msg.text}</p>
                {msg.isRateLimited && rateLimitCountdown > 0 && (
                  <p className="countdown-note">
                    You can retry in {rateLimitCountdown}s.
                  </p>
                )}
                {msg.error?.retryable && lastUserMessage && (
                  <button
                    type="button"
                    className="retry-btn"
                    disabled={loading}
                    onClick={handleRetry}
                  >
                    Retry
                  </button>
                )}
                <WidgetRenderer
                  widget={msg.widget}
                  widgetInvalid={Boolean(msg.widgetInvalid)}
                />
              </div>
            </div>
          );
        })}

        {loading && (
          <div className="message-row row-bot">
            <div className="bubble bubble-bot loading-bubble" role="status">
              <span className="typing-dots" aria-hidden="true">
                <span />
                <span />
                <span />
              </span>
              <span>Thinking...</span>
            </div>
          </div>
        )}
      </main>

      <form onSubmit={handleFormSubmit} className="chat-composer">
        <div className="input-wrap">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            maxLength={MAX_INPUT_LENGTH}
            placeholder="Ask an HR question..."
            aria-label="Message"
            disabled={loading}
          />
          <span className="char-counter">
            {input.length}/{MAX_INPUT_LENGTH}
          </span>
        </div>
        <button
          type="submit"
          className="primary-btn"
          disabled={loading || input.trim().length === 0}
        >
          Send
        </button>
      </form>
      </div>
    </div>
  );
}
