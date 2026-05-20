import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

type Day = Record<string, any>;

export function DailyActivity({ data }: { data: Day[] }) {
  const chart = data.map((d) => ({
    date: d.calendarDate?.slice(5) ?? "",
    steps: d.totalSteps ?? d.steps ?? 0,
    calories: d.totalKilocalories ?? d.activeKilocalories ?? 0,
    floors: d.floorsAscended ?? 0,
  }));

  return (
    <div className="card full">
      <h2>Daily activity</h2>
      <div style={{ flex: 1, minHeight: 240 }}>
        <ResponsiveContainer>
          <BarChart data={chart}>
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
            <Bar dataKey="steps" fill="#6ea8ff" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
