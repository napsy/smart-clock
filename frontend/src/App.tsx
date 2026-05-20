import { useEffect, useState } from "react";
import { api } from "./api";
import { Activities } from "./components/Activities";
import { Chat } from "./components/Chat";
import { DailyActivity } from "./components/DailyActivity";
import { DateRange, defaultRange, type Range } from "./components/DateRange";
import { RestingHr } from "./components/HeartRate";
import { Kpis } from "./components/Kpis";
import { Login } from "./components/Login";
import { Sleep } from "./components/Sleep";

export default function App() {
  const [range, setRange] = useState<Range>(defaultRange(7));
  const [daily, setDaily] = useState<any[]>([]);
  const [sleep, setSleep] = useState<any[]>([]);
  const [activities, setActivities] = useState<any[]>([]);
  const [status, setStatus] = useState<{ connected: boolean; error?: string } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function refreshStatus() {
    return api
      .status()
      .then(setStatus)
      .catch((e) => setStatus({ connected: false, error: e.message }));
  }

  useEffect(() => {
    refreshStatus();
  }, []);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [d, s, a] = await Promise.all([
        api.daily(range.start, range.end),
        api.sleep(range.start, range.end),
        api.activities(15),
      ]);
      setDaily(d);
      setSleep(s);
      setActivities(a);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (status?.connected) load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status?.connected, range.start, range.end]);

  async function refresh() {
    await api.clearCache();
    await load();
  }

  return (
    <div className="app">
      <header className="topbar">
        <h1>
          <span
            className={`status-dot ${status?.connected ? "ok" : status === null ? "" : "err"}`}
          />
          Smart Clock — Garmin
        </h1>
        <div className="controls">
          <DateRange range={range} onChange={setRange} />
          <button onClick={refresh} disabled={loading}>
            {loading ? "Loading…" : "Refresh"}
          </button>
        </div>
      </header>

      <main>
        {status && !status.connected && (
          <Login onLoggedIn={refreshStatus} />
        )}
        {error && (
          <div className="card full" style={{ borderColor: "#ff6b8a" }}>
            <h2>Error</h2>
            <div className="empty">{error}</div>
          </div>
        )}

        <Kpis daily={daily} sleep={sleep} />

        <div className="grid" style={{ marginTop: 16 }}>
          <DailyActivity data={daily} />
          <Sleep data={sleep} />
          <RestingHr data={daily} />
          <Activities data={activities} />
        </div>
      </main>

      <Chat />
    </div>
  );
}
