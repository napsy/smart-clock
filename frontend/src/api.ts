const BASE = import.meta.env.VITE_API_BASE ?? "";

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(BASE + path, init);
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
  return r.json();
}

export const api = {
  status: () => json<{ connected: boolean; error?: string }>("/api/garmin/status"),
  login: (email?: string, password?: string) =>
    json<{ status: "ok" | "needs_mfa" }>("/api/garmin/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    }),
  loginMfa: (code: string) =>
    json<{ status: "ok" }>("/api/garmin/login/mfa", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code }),
    }),
  logout: () =>
    json<{ status: "ok" }>("/api/garmin/logout", { method: "POST" }),
  daily: (start: string, end: string) =>
    json<any[]>(`/api/garmin/daily?start=${start}&end=${end}`),
  heartRate: (day: string) => json<any>(`/api/garmin/heart-rate?day=${day}`),
  hrv: (day: string) => json<any>(`/api/garmin/hrv?day=${day}`),
  sleep: (start: string, end: string) =>
    json<any[]>(`/api/garmin/sleep?start=${start}&end=${end}`),
  activities: (limit = 25) =>
    json<any[]>(`/api/garmin/activities?limit=${limit}`),
  clearCache: () =>
    json<{ deleted: number }>("/api/cache/clear", { method: "POST" }),
  chatStream: async (
    messages: { role: string; content: string }[],
    onEvent: (e: ChatEvent) => void,
    model?: string
  ) => {
    const r = await fetch(BASE + "/api/ai/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages, model }),
    });
    if (!r.ok || !r.body) {
      throw new Error(`${r.status} ${await r.text()}`);
    }
    const reader = r.body.getReader();
    const decoder = new TextDecoder();
    let buf = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      let nl: number;
      while ((nl = buf.indexOf("\n")) >= 0) {
        const line = buf.slice(0, nl).trim();
        buf = buf.slice(nl + 1);
        if (!line) continue;
        try {
          onEvent(JSON.parse(line));
        } catch {
          // ignore malformed line
        }
      }
    }
  },
};

export type ChatEvent =
  | { type: "status"; stage: string }
  | { type: "tool_call"; name: string; args: Record<string, any> }
  | { type: "reply"; content: string; model?: string }
  | { type: "error"; message: string };
