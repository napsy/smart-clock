import { format, subDays } from "date-fns";

export type Range = { start: string; end: string };

export function defaultRange(days = 7): Range {
  const today = new Date();
  return {
    start: format(subDays(today, days - 1), "yyyy-MM-dd"),
    end: format(today, "yyyy-MM-dd"),
  };
}

export function DateRange({
  range,
  onChange,
}: {
  range: Range;
  onChange: (r: Range) => void;
}) {
  return (
    <>
      <label>
        From{" "}
        <input
          type="date"
          value={range.start}
          onChange={(e) => onChange({ ...range, start: e.target.value })}
        />
      </label>
      <label>
        To{" "}
        <input
          type="date"
          value={range.end}
          onChange={(e) => onChange({ ...range, end: e.target.value })}
        />
      </label>
    </>
  );
}
