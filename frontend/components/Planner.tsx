import { parseDay, showRange } from "@/lib/format";
import type { Status } from "@/lib/types";

type Row = { key: string | number; name: string; start: string; end: string; tone: Status | "draft" };

const DAY = 86_400_000;
const MAX_WEEKS = 8;

/** A strip of whole weeks with one row per person. It shows at a glance which days are taken,
 *  which are weekends, and where people overlap. The same facts are always written next to it. */
export function Planner({ start, end, rows }: { start: string; end: string; rows: Row[] }) {
  const monday = (day: string) => {
    const date = parseDay(day);
    return date.getTime() - ((date.getUTCDay() + 6) % 7) * DAY;
  };
  const from = monday(start);
  const weeks = Math.round((monday(end) - from) / (7 * DAY)) + 1;
  const shown = Math.min(weeks, MAX_WEEKS);
  const days = Array.from({ length: shown * 7 }, (_, index) => new Date(from + index * DAY));

  return (
    <figure className="planner">
      <div
        className="planner-scroll"
        role="img"
        tabIndex={0}
        aria-label={rows.map((row) => `${row.name}: ${showRange(row.start, row.end)}`).join(". ")}
      >
        <table>
          <thead>
            <tr>
              <td />
              {Array.from({ length: shown }, (_, week) => (
                <th key={week} colSpan={7}>
                  {new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" }).format(days[week * 7])}
                </th>
              ))}
            </tr>
            <tr className="letters">
              <td />
              {days.map((day) => (
                <td key={day.getTime()}>{"SMTWTFS"[day.getUTCDay()]}</td>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.key}>
                <th scope="row">{row.name}</th>
                {days.map((day) => {
                  const weekend = day.getUTCDay() % 6 === 0;
                  const taken = day >= parseDay(row.start) && day <= parseDay(row.end);
                  const tone = weekend ? "weekend" : taken ? row.tone : "";
                  return (
                    <td key={day.getTime()} className={`cell ${tone}`}>{day.getUTCDate()}</td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {weeks > shown && <figcaption>Showing the first {shown} of {weeks} weeks.</figcaption>}
    </figure>
  );
}
