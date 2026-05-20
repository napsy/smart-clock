import { format, parseISO } from "date-fns";

function dur(seconds?: number) {
  if (!seconds) return "—";
  const m = Math.floor(seconds / 60);
  const h = Math.floor(m / 60);
  return h > 0 ? `${h}h ${m % 60}m` : `${m}m`;
}

function dist(meters?: number) {
  if (!meters) return "";
  return `${(meters / 1000).toFixed(2)} km`;
}

export function Activities({ data }: { data: any[] }) {
  return (
    <div className="card">
      <h2>Recent activities</h2>
      <div className="activities">
        {data.length === 0 && <div className="empty">No activities found.</div>}
        {data.map((a) => {
          const start = a.startTimeLocal ?? a.startTimeGMT;
          const when = start ? format(parseISO(start.replace(" ", "T")), "MMM d, HH:mm") : "";
          return (
            <div className="activity" key={a.activityId}>
              <div>
                <div className="type">{a.activityType?.typeKey ?? a.activityName}</div>
                <div className="when">{when}</div>
              </div>
              <div style={{ textAlign: "right", color: "#8a93b8", fontSize: 12 }}>
                <div>{dur(a.duration)}</div>
                <div>{dist(a.distance)}</div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
