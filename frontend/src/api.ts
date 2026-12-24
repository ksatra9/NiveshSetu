import { createContext, useContext } from "react";
import type { Demo, Profile } from "./demo";

export const sessionKey = "nivesh-session";
export const refreshKey = "nivesh-refresh";
export const sessionKindKey = "nivesh-session-kind";

function readStored(key: string) {
  const saved = localStorage.getItem(key);
  if (saved) return saved;
  // Migrate sessions created by older releases without logging the user out.
  const legacy = sessionStorage.getItem(key);
  if (legacy) {
    localStorage.setItem(key, legacy);
    sessionStorage.removeItem(key);
  }
  return legacy;
}

export function saveSession(session: {
  access_token?: string | null;
  refresh_token?: string | null;
}) {
  if (session.access_token) localStorage.setItem(sessionKey, session.access_token);
  if (session.refresh_token) localStorage.setItem(refreshKey, session.refresh_token);
  else localStorage.removeItem(refreshKey);
}

export function clearSession() {
  for (const key of [sessionKey, refreshKey, sessionKindKey]) {
    localStorage.removeItem(key);
    sessionStorage.removeItem(key);
  }
}

export async function api<T = any>(
  path: string,
  body?: unknown,
  method = body === undefined ? "GET" : "POST",
  signal?: AbortSignal,
  delta?: (text: string) => void,
): Promise<T> {
  const session = readStored(sessionKey);
  let activeSession = session;
  const refreshToken = readStored(refreshKey);
  const headers = new Headers();
  if (session) headers.set("Authorization", "Bearer " + session);
  if (body !== undefined && !(body instanceof FormData)) headers.set("Content-Type", "application/json");
  const requestBody = body instanceof FormData ? body : JSON.stringify(body);
  const timeout = AbortSignal.timeout(90000);
  const request = (token: string | null) => {
    const requestHeaders = new Headers(headers);
    if (token) requestHeaders.set("Authorization", "Bearer " + token);
    return fetch("/api/" + path, {
      method,
      headers: requestHeaders,
      body: requestBody,
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
  };
  let response = await request(session);
  if (response.status === 401 && session && refreshToken && path !== "auth/refresh") {
    try {
      const refreshed = await fetch("/api/auth/refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
        signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      });
      const tokens = await refreshed.json();
      if (!refreshed.ok || !tokens.access_token) throw new Error("refresh failed");
      saveSession(tokens);
      activeSession = tokens.access_token;
      response = await request(tokens.access_token);
    } catch {
      clearSession();
      activeSession = null;
      window.dispatchEvent(new Event("signed-out"));
    }
  }
  if (
    response.status === 401 &&
    activeSession &&
    activeSession === readStored(sessionKey)
  ) {
    clearSession();
    window.dispatchEvent(new Event("signed-out"));
  }
  if (
    response.ok &&
    response.headers.get("content-type")?.includes("text/event-stream") &&
    response.body
  ) {
    const reader = response.body
      .pipeThrough(new TextDecoderStream())
      .getReader();
    let pending = "",
      partial = "";
    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        pending += value.replace(/\r\n/g, "\n");
        const frames = pending.split("\n\n");
        pending = frames.pop() || "";
        for (const frame of frames) {
          const [event, line] = frame.split("\n");
          if (!line?.startsWith("data: ")) continue;
          const payload = JSON.parse(line.slice(6));
          if (event === "event: error")
            throw Error("Chat failed. Please retry.");
          if (event === "event: text_delta") {
            partial += payload.text;
            delta?.(partial);
          }
          if (event === "event: message_complete") return payload;
        }
      }
      throw Error("Interrupted response. Check your history before retrying.");
    } finally {
      void reader.cancel();
    }
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || !data)
    throw Error(
      typeof data?.detail === "string"
        ? data.detail
        : data?.error_code === "INVALID_INPUT" ? data.message
        : response.status === 422
          ? "Check the submitted values."
          : response.status === 401
            ? "Please sign in again."
            : "Service unavailable. Check your connection and try again.",
    );
  return data;
}
type RecordTx = {
  amount: number;
  category: string;
  merchant_name: string;
  transaction_at: string;
  transaction_type: string;
  virtual_roundup_amount: number;
  source: string;
  payment_method?: string;
};
export type Workspace = {
  reading: { current: number; done: number[] };
  financial: Record<string, any> | null;
  profile: { full_name: string; financial_data_consent: boolean; preferred_language?: string | null; theme_preference?: "light" | "dark" | null } | null;
  goals: {
    current_savings: number;
    goal_name: string;
    target_amount: number;
    target_date: string;
  }[];
  transactions: RecordTx[];
  anomalies: {date:string;category:string;amount:number}[];
  readiness: {
    latest: {
      readiness_score: number;
      emergency_coverage_months: number;
      savings_ratio: number;
      income_stability_score: number;
    };
    history: { created_at: string; readiness_score: number }[];
  } | null;
  wallet: {
    wallet: { virtual_cash_balance: number };
    portfolio_total_value: number;
    ledger: { entry_type: string; amount: number; balance_after: number }[];
    holdings: {
      asset_type?: string;
      asset_name: string;
      invested_amount: number;
      current_value: number;
    }[];
  };
  sip: {
    plan: { target_monthly_amount: number } | null;
    history: {
      adaptive_sip_amount: number;
      contribution_month: string;
      pause_reason: string;
    }[];
  };
  simulations: {
    title: string;
    created_at: string;
    input_parameters: unknown;
    simulation_results: unknown;
  }[];
};
export const WorkspaceContext = createContext<{
  data: Workspace;
  demo: boolean;
  busy: boolean;
  refresh: () => Promise<void>;
  run: (fn: () => Promise<unknown>, msg: string) => Promise<boolean>;
  updateGuest: (update: (current: Workspace) => Workspace, message: string) => boolean;
}>(null!);
export const useWorkspace = () => useContext(WorkspaceContext);
export function mapData(data: Workspace, rate: number): Demo {
  const fp = data.financial,
    goal = data.goals[0],
    date = new Date(),
    target = new Date(goal?.target_date + "T00:00:00");
  return {
    rate,
    p: {
      consent: data.profile?.financial_data_consent ?? false,
      name: data.profile?.full_name || "Learner",
      income: fp?.monthly_income ?? 0,
      essential: fp?.monthly_essential_expenses ?? 0,
      extra: fp?.monthly_discretionary_expenses ?? 0,
      debt: fp?.monthly_emi ?? 0,
      savings: fp?.emergency_fund ?? 0,
      stability:
        fp?.income_type === "irregular"
          ? "Uncertain"
          : !fp || fp.income_type === "salaried"
            ? "Stable"
            : "Variable",
      goal: goal?.goal_name || "",
      target: goal?.target_amount ?? 0,
      months: goal
        ? Math.max(
            1,
            (target.getFullYear() - date.getFullYear()) * 12 +
              target.getMonth() -
              date.getMonth(),
          )
        : 12,
    },
    tx: data.transactions
      .filter((t) => t.transaction_type === "debit")
      .reverse()
      .map((t) => ({
        paise: Math.round(t.amount * 100),
        merchant: t.merchant_name || t.category,
        category: t.category,
        date: t.transaction_at.slice(0, 10),
        roundup: Math.round(t.virtual_roundup_amount * 100),
        source: t.source,
        paymentMethod: t.payment_method,
      })),
  };
}
export function saveProfile(p: Profile, previous: Workspace) {
  const old = previous.financial;
  return api(
    "workspace",
    {
      transaction_consent: p.consent,
      name: p.name,
      goal: p.goal,
      target: p.target,
      months: p.months,
      financial: {
        ...old,
        monthly_income: p.income,
        monthly_essential_expenses: p.essential,
        monthly_discretionary_expenses: p.extra,
        monthly_emi: p.debt,
        emergency_fund: p.savings,
        income_type:
          p.stability === mapData(previous, 0).p.stability && old
            ? old.income_type
            : p.stability === "Stable"
              ? "salaried"
              : p.stability === "Variable"
                ? "freelancer"
                : "irregular",
      },
    },
    "PUT",
  );
}
export function monthly(records: RecordTx[], count: number) {
  const months = new Map<
    string,
    { label: string; Income: number; Expenses: number; Savings: number }
  >();
  for (const t of records) {
    const label = t.transaction_at.slice(0, 7);
    const row = months.get(label) ?? {
      label,
      Income: 0,
      Expenses: 0,
      Savings: 0,
    };
    row[t.transaction_type === "credit" ? "Income" : "Expenses"] += t.amount;
    row.Savings = row.Income - row.Expenses;
    months.set(label, row);
  }
  const history = [...months.values()]
    .sort((a, b) => a.label.localeCompare(b.label))
    .slice(-count);
  return {
    history,
    alerts: history.filter((r) => r.Expenses > r.Income * 0.8),
  };
}
