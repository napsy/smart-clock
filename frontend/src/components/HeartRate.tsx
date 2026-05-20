import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export function RestingHr({ data }: { data: any[] }) {
  const chart = data.map((d) => ({
    date: d.calendarDate?.slice(5),
    resting: d.restingHeartRate ?? d.restingHeartRateInBeatsPerMinute ?? null,
  }));

  return (
    <div className="card">
      <h2>Resting heart rate</h2>
      <div style={{ flex: 1, minHeight: 220 }}>
        <ResponsiveContainer>
          <LineChart data={chart}>
            <CartesianGrid stroke="#1f2a55" strokeDasharray="3 3" />
            <XAxis dataKey="date" stroke="#8a93b8" />
            <YAxis stroke="#8a93b8" domain={["dataMin - 3", "dataMax + 3"]} />
            <Tooltip
              contentStyle={{
                background: "#111935",
                border: "1px solid #1f2a55",
                borderRadius: 6,
              }}
            />
            <Line
              type="monotone"
              dataKey="resting"
              stroke="#ff6b8a"
              strokeWidth={2}
              dot={{ r: 3 }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
