import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  Legend,
  XAxis,
  YAxis,
  CartesianGrid,
} from "recharts";
import { money, portfolio } from "./math";
import { Card, useDemo } from "./ui";
export const colors = ["#1769ef", "#00a9bd", "#8862db", "#f59843"];
export function Chart({
  data,
  keys,
  bars = false,
  area = false,
}: {
  data: Record<string, string | number | null>[];
  keys: string[];
  bars?: boolean;
  area?: boolean;
}) {
  if (!data.length || !data.some((d) => keys.some((k) => d[k])))
    return <p className="py-10">No amounts to chart yet.</p>;
  const Graph = bars ? BarChart : area ? AreaChart : LineChart;
  return (
    <figure aria-label={keys.join(", ") + " in rupees"}>
      <div style={{ height: 240 }}>
        <ResponsiveContainer width="100%" height="100%" minWidth={0}>
          <Graph data={data} margin={{ right: 12, top: 12 }}>
            <defs>
              <linearGradient id="virtualFill" x2="0" y2="1">
                <stop stopColor="#00b5ce" stopOpacity=".28" />
                <stop offset="1" stopColor="#00b5ce" stopOpacity=".01" />
              </linearGradient>
            </defs>
            <CartesianGrid
              vertical={false}
              stroke="#e5edf6"
              strokeDasharray="4 4"
            />
            <XAxis
              dataKey="label"
              tickLine={false}
              axisLine={false}
              minTickGap={10}
            />
            <YAxis
              tickLine={false}
              axisLine={false}
              width={65}
              tickFormatter={(v) =>
                "₹" + v.toLocaleString("en-IN", { notation: "compact" })
              }
            />
            <Tooltip
              contentStyle={{
                borderRadius: 12,
                borderColor: "#dce7fa",
                boxShadow: "0 5px 18px #03255414",
              }}
              formatter={(v) => money(Number(v), 2)}
            />
            <Legend iconType="circle" iconSize={9} />
            {keys.map((k, i) =>
              bars ? (
                <Bar
                  isAnimationActive={false}
                  key={k}
                  dataKey={k}
                  fill={colors[i]}
                  maxBarSize={42}
                  radius={[4, 4, 0, 0]}
                />
              ) : area ? (
                <Area
                  isAnimationActive={false}
                  key={k}
                  dataKey={k}
                  fill={i ? "url(#virtualFill)" : "none"}
                  stroke={colors[i]}
                  strokeWidth={i ? 3 : 2}
                  strokeDasharray={i ? undefined : "5 4"}
                  dot={{ r: 2 }}
                />
              ) : (
                <Line
                  isAnimationActive={false}
                  key={k}
                  dataKey={k}
                  stroke={colors[i]}
                  strokeWidth={3}
                  dot={{ r: 3 }}
                />
              ),
            )}
          </Graph>
        </ResponsiveContainer>
      </div>
      <figcaption className="sr-only">
        {data
          .map(
            (d) =>
              d.label +
              " " +
              keys.map((k) => k + " " + money(Number(d[k]), 2)).join(", "),
          )
          .join(". ")}
      </figcaption>
    </figure>
  );
}
export function Portfolio() {
  const { tx, rate, update } = useDemo();
  return (
    <Card
      title="Round-up journey"
      extra={
        <select
          aria-label="Illustrative change"
          className="small"
          value={rate}
          onChange={(e) => update({ rate: Number(e.target.value) })}
        >
          <option value={5}>Gain +5%</option>
          <option value={0}>No change 0%</option>
          <option value={-5}>Loss −5%</option>
        </select>
      }
    >
      <Chart
        area
        data={portfolio(tx, rate)}
        keys={["Contributed", "Virtual"]}
      />
      <p>
        Each step is one simulated purchase. The {rate}% change applies once to
        the total round-ups. This is an illustration of a{" "}
        {rate > 0 ? "gain" : rate < 0 ? "loss" : "flat scenario"}.
      </p>
    </Card>
  );
}
