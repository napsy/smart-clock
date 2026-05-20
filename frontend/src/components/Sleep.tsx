import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

function hours(s?: number): number {
  return s ? +(s / 3600).toFixed(2) : 0;
}

export function Sleep({ data }: { data: any[] }) {
  const chart = data.map((d) => {
    const dto = d?.dailySleepDTO ?? d ?? {};
    return {
      date: (d.calendarDate ?? dto.calendarDate ?? "").slice(5),
      deep: hours(dto.deepSleepSeconds),
      light: hours(dto.lightSleepSeconds),
      rem: hours(dto.remSleepSeconds),
      awake: hours(dto.awakeSleepSeconds),
      score: dto.sleepScores?.overall?.value,
    };
  });

  return (
    <div className="card">
      <h2>Sleep (hours)</h2>
      <div style={{ flex: 1, minHeight: 220 }}>
        <ResponsiveContainer>
          <AreaChart data={chart}>
            <CartesianGrid stroke="#1f2a55" strokeDasharray="3 3" />
            <XAxis dataKey="date" stroke="#8a93b8" />
            <YAxis stroke="#8a93b8" />
            <Tooltip
              contentStyle={{
                background: "#111935",
                border: "1px solid #1f2a55",
                borderRadius: 6,
              }}
            />
            <Area type="monotone" dataKey="deep" stackId="1" stroke="#5a6fff" fill="#5a6fff" />
            <Area type="monotone" dataKey="light" stackId="1" stroke="#6ea8ff" fill="#6ea8ff" />
            <Area type="monotone" dataKey="rem" stackId="1" stroke="#7cf0c5" fill="#7cf0c5" />
            <Area type="monotone" dataKey="awake" stackId="1" stroke="#ff6b8a" fill="#ff6b8a" />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
