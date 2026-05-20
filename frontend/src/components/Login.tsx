import { useState } from "react";
import { api } from "../api";

export function Login({ onLoggedIn }: { onLoggedIn: () => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [stage, setStage] = useState<"creds" | "mfa">("creds");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submitCreds(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api.login(email || undefined, password || undefined);
      if (r.status === "needs_mfa") {
        setStage("mfa");
      } else {
        onLoggedIn();
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function submitMfa(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.loginMfa(code);
      onLoggedIn();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card full" style={{ maxWidth: 480 }}>
      <h2>Sign in to Garmin Connect</h2>
      {stage === "creds" && (
        <form onSubmit={submitCreds} style={{ display: "grid", gap: 10, marginTop: 8 }}>
          <label style={{ display: "grid", gap: 4 }}>
            <span style={{ color: "#8a93b8", fontSize: 12 }}>
              Email <span style={{ opacity: 0.6 }}>(leave blank to use env)</span>
            </span>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              autoComplete="username"
              style={{
                background: "#182144",
                color: "#e6ebff",
                border: "1px solid #1f2a55",
                borderRadius: 6,
                padding: "8px 10px",
              }}
            />
          </label>
          <label style={{ display: "grid", gap: 4 }}>
            <span style={{ color: "#8a93b8", fontSize: 12 }}>Password</span>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              style={{
                background: "#182144",
                color: "#e6ebff",
                border: "1px solid #1f2a55",
                borderRadius: 6,
                padding: "8px 10px",
              }}
            />
          </label>
          <button type="submit" disabled={busy}>
            {busy ? "Signing in…" : "Continue"}
          </button>
        </form>
      )}

      {stage === "mfa" && (
        <form onSubmit={submitMfa} style={{ display: "grid", gap: 10, marginTop: 8 }}>
          <div style={{ color: "#8a93b8", fontSize: 13 }}>
            Garmin sent a verification code to your email. Enter it below.
          </div>
          <input
            value={code}
            onChange={(e) => setCode(e.target.value)}
            placeholder="6-digit code"
            inputMode="numeric"
            autoFocus
            style={{
              background: "#182144",
              color: "#e6ebff",
              border: "1px solid #1f2a55",
              borderRadius: 6,
              padding: "8px 10px",
              letterSpacing: 4,
              fontSize: 18,
            }}
          />
          <div style={{ display: "flex", gap: 8 }}>
            <button type="submit" disabled={busy || code.length < 4}>
              {busy ? "Verifying…" : "Verify"}
            </button>
            <button
              type="button"
              onClick={() => {
                setStage("creds");
                setCode("");
              }}
              disabled={busy}
            >
              Back
            </button>
          </div>
        </form>
      )}

      {error && (
        <div style={{ color: "#ff6b8a", marginTop: 10, fontSize: 13 }}>{error}</div>
      )}
    </div>
  );
}
