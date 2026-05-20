import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { api, type ChatEvent } from "../api";

type Msg =
  | { role: "user"; content: string }
  | { role: "assistant"; content: string; tools?: { name: string; args: any }[] };

export function Chat() {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [liveTools, setLiveTools] = useState<{ name: string; args: any }[]>([]);
  const [liveStage, setLiveStage] = useState<string | null>(null);
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight });
  }, [messages, busy, liveTools.length, liveStage]);

  async function send(e: React.FormEvent) {
    e.preventDefault();
    const text = input.trim();
    if (!text || busy) return;
    const next: Msg[] = [...messages, { role: "user", content: text }];
    setMessages(next);
    setInput("");
    setBusy(true);
    setLiveTools([]);
    setLiveStage("thinking");

    const tools: { name: string; args: any }[] = [];
    let replyText = "";
    let errored: string | null = null;

    try {
      await api.chatStream(
        next.map(({ role, content }) => ({ role, content })),
        (ev: ChatEvent) => {
          if (ev.type === "status") {
            if (ev.stage !== "heartbeat") setLiveStage(ev.stage);
          } else if (ev.type === "tool_call") {
            tools.push({ name: ev.name, args: ev.args });
            setLiveTools([...tools]);
          } else if (ev.type === "reply") {
            replyText = ev.content;
          } else if (ev.type === "error") {
            errored = ev.message;
          }
        }
      );
    } catch (err: any) {
      errored = err.message;
    }

    setMessages([
      ...next,
      {
        role: "assistant",
        content: errored ? `Error: ${errored}` : replyText,
        tools: tools.length ? tools : undefined,
      },
    ]);
    setLiveTools([]);
    setLiveStage(null);
    setBusy(false);
  }

  return (
    <aside className="chat">
      <h2>AI Analyst</h2>
      <div className="messages" ref={scroller}>
        {messages.length === 0 && (
          <div className="empty">
            Ask things like:
            <ul style={{ marginTop: 8 }}>
              <li>"How did I sleep this week?"</li>
              <li>"What's my resting HR trend over 30 days?"</li>
              <li>"Summarize my last run."</li>
            </ul>
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i}>
            {m.role === "assistant" && m.tools && m.tools.length > 0 && (
              <div className="msg tool">
                used: {m.tools.map((t) => t.name).join(", ")}
              </div>
            )}
            <div className={`msg ${m.role === "user" ? "user" : "bot"}`}>
              {m.role === "assistant" ? (
                <div className="md">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>
                    {m.content}
                  </ReactMarkdown>
                </div>
              ) : (
                m.content
              )}
            </div>
          </div>
        ))}
        {busy && (
          <>
            {liveTools.map((t, i) => (
              <div key={i} className="msg tool">
                → {t.name}({Object.entries(t.args)
                  .map(([k, v]) => `${k}=${v}`)
                  .join(", ")})
              </div>
            ))}
            <div className="msg tool">
              {liveStage === "thinking" ? "thinking…" : "working…"}
            </div>
          </>
        )}
      </div>
      <form onSubmit={send}>
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) send(e as any);
          }}
          placeholder="Ask the analyst…"
          disabled={busy}
        />
        <button type="submit" disabled={busy}>
          Send
        </button>
      </form>
    </aside>
  );
}
