import { Localized, translate } from "./locale";
﻿import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";
export type Action = (
  label: string,
  action_type: string,
  action_payload: Record<string, unknown>,
) => void;
type Card = { type: string; data: Record<string, any> };
const text = (value: unknown) =>
  typeof value === "string" || typeof value === "number" ? String(value) : "";
const items = (values: unknown): any[] =>
  Array.isArray(values) ? values.filter((v) => v != null).slice(0, 120) : [];
export function Results({
  cards,
  act,
  locked,
}: {
  cards: Card[];
  act: Action;
  locked: boolean;
}) {
  return (
    <>
      {items(cards).map(({ type, data: d }, i) => {
        if (!d || typeof d !== "object") return null;
        const series = items(d.series).slice(0, 8);
        const rows = items(d.labels).map((label, j) =>
          Object.fromEntries([
            ["label", text(label)],
            ...series.map((s, k) => [k, s.values?.[j]]),
          ]),
        );
        const bars = type === "bar_chart",
          Plot = bars ? BarChart : LineChart;
        const columns = items(d.columns).map(text);
        const answer = (value: string) =>
          act(value, "submit_quiz_answer", {
            question_id: d.question_id,
            session_id: d.session_id,
            user_answer: value,
          });
        return (
          <section className="resultBlock" key={i}>
            <b><Localized>{text(d.title) || text(d.question) || "Result"}</Localized></b>
            {["value", "description", "subtitle", "progress"].map(
              (k) => text(d[k]) && <p key={k}>{text(d[k])}</p>,
            )}
            {items(d.metrics).map((m, j) => (
              <div key={j}>
                {text(m.label)} · <Localized>{text(m.value) || "Unavailable"}</Localized>
              </div>
            ))}
            {items(d.messages ?? d.highlights).map((v, j) => (
              <p key={j}>{text(v)}</p>
            ))}
            {type === "progress_card" && (
              <p>
                {text(d.completion_percentage)}<Localized>{"% complete ·"}</Localized><Localized>{" "}</Localized>
                {text(d.next_lesson?.title)}
              </p>
            )}
            {type === "comparison_table" && (
              <div className="scroll">
                <table>
                  <thead>
                    <tr>
                      {columns.map((k) => (
                        <th key={k}>{k.replaceAll("_", " ")}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {items(d.rows).map((row, j) => (
                      <tr key={j}>
                        {columns.map((k) => (
                          <td key={k}><Localized>{text(row[k]) || "—"}</Localized></td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {rows.length > 0 && series.length > 0 && (
              <ResponsiveContainer width="100%" height={220}>
                <Plot data={rows}>
                  <XAxis dataKey="label" />
                  <YAxis width={67} />
                  <Tooltip />
                  {series.map((s, k) => {
                    const color = [
                      "#0762dd",
                      "#099780",
                      "#de7744",
                      "#8258bf",
                      "#657fa0",
                    ][k % 5];
                    return bars ? (
                      <Bar
                        key={k}
                        name={text(s.name)}
                        dataKey={String(k)}
                        fill={color}
                      />
                    ) : (
                      <Line
                        key={k}
                        name={text(s.name)}
                        dataKey={String(k)}
                        stroke={color}
                        dot={false}
                      />
                    );
                  })}
                </Plot>
              </ResponsiveContainer>
            )}
            <div className="actions">
              {type === "quiz_card" &&
                items(d.options).map((option, j) => (
                  <button
                    key={j}
                    disabled={locked}
                    onClick={() => answer(text(option))}
                  >
                    {text(option)}
                  </button>
                ))}
              {type === "quiz_card" && !items(d.options).length && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    answer(String(new FormData(e.currentTarget).get("answer")));
                  }}
                >
                  <input name="answer" required />
                  <button disabled={locked}><Localized>{"Answer"}</Localized></button>
                </form>
              )}
              {type === "action_buttons" &&
                items(d.buttons).map((button, j) => (
                  <button
                    key={j}
                    disabled={locked}
                    onClick={() =>
                      act(
                        text(button.label),
                        text(button.action_type),
                        button.payload || {},
                      )
                    }
                  >
                    {text(button.label)}
                  </button>
                ))}
            </div>
            {type === "financial_input_form" && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  act("Calculate", "submit_form", {
                    form_id: d.form_id,
                    values: Object.fromEntries(new FormData(e.currentTarget)),
                  });
                }}
              >
                {items(d.fields).map((f) => (
                  <label key={text(f.name)}>
                    {text(f.label)}
                    <input
                      type="number"
                      step="any"
                      min="0"
                      required
                      name={text(f.name)}
                      defaultValue={text(f.default)}
                    />
                  </label>
                ))}
                <button disabled={locked}><Localized>{"Calculate"}</Localized></button>
              </form>
            )}
          </section>
        );
      })}
    </>
  );
}
