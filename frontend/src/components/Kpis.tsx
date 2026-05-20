function sumOr(arr: any[], path: (d: any) => number | undefined | null) {
  const vals = arr.map(path).filter((n): n is number => typeof n === "number");
  return vals.reduce((a, b) => a + b, 0);
}

function avgOr(arr: any[], path: (d: any) => number | undefined | null) {
  const vals = arr.map(path).filter((n): n is number => typeof n === "number" && n > 0);
  return vals.length ? Math.round(vals.reduce((a, b) => a + b, 0) / vals.length) : 0;
}

export function Kpis({ daily, sleep }: { daily: any[]; sleep: any[] }) {
  const totalSteps = sumOr(daily, (d) => d.totalSteps ?? d.steps);
  const avgRhr = avgOr(daily, (d) => d.restingHeartRate);
  const avgSleepHrs = avgOr(
    sleep,
    (d) => (d?.dailySleepDTO?.sleepTimeSeconds ?? d?.sleepTimeSeconds ?? 0) / 3600
  );
  const avgScore = avgOr(
    sleep,
    (d) => d?.dailySleepDTO?.sleepScores?.overall?.value
  );

  return (
    <div className="kpi-row">
      <div className="kpi">
        <div className="label">Total steps</div>
        <div className="value">{totalSteps.toLocaleString()}</div>
        <div className="sub">across range</div>
      </div>
      <div className="kpi">
        <div className="label">Avg resting HR</div>
        <div className="value">{avgRhr || "—"} <span style={{ fontSize: 13, color: "#8a93b8" }}>bpm</span></div>
      </div>
      <div className="kpi">
        <div className="label">Avg sleep</div>
        <div className="value">{avgSleepHrs ? `${(avgSleepHrs).toFixed(1)}h` : "—"}</div>
      </div>
      <div className="kpi">
        <div className="label">Avg sleep score</div>
        <div className="value">{avgScore || "—"}</div>
      </div>
    </div>
  );
}
