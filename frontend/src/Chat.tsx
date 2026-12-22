import { useState, useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import {
  Send,
  Grid2X2,
  Plus,
  ArrowUpRight,
  BookOpen,
  ShieldQuestion,
  ShieldAlert,
  Layers,
  Copy,
  Check,
  Languages,
  ArrowDown,
  Sparkles,
} from "lucide-react";
import { Modal, useDemo } from "./ui";
import { prompts, groups } from "./companion";
import { api, useWorkspace } from "./api";
import { Results, type Action } from "./Results";
import { Voice, Playback } from "./Voice";
import { FormattedText } from "./FormattedText";
const questions = [
  "I am afraid of losing money",
  "Explain SIP and mutual funds",
  "Create my learning roadmap",
  "Test my financial knowledge with five questions",
  "Simulate three months of job loss",
  "Simulate a 30% market crash on 10000",
  "Compare parallel lives in cash, FD, gold and mutual funds",
  "Start my virtual financial life",
  "Is 5% daily return a scam?",
  "I want to save 2 lakh in three years. How much every month?",
  "Where am I spending most of my money?",
  "मुझे म्यूचुअल फंड और एफडी के बीच का अंतर समझाओ।",
];
type Reply = Message & {
  components?: any[];
  warnings?: string[];
  suggested_questions?: string[];
  language?: string;
  id?: string;
};
type Thread = { id: string; title: string };
import type { Message } from "./demo";
import Simulator from "./crisis/Simulator";
import robot from "./companion.svg";

function Answer({
  message: m,
  act,
  locked,
  ask,
}: {
  message: Reply;
  act: Action;
  locked: boolean;
  ask: (s: string) => void;
}) {
  const [state, change] = useState("Copy response");
  return (
    <div className="answer">
      <img src={robot} alt="" />
      <div>
        <div className="statLabel">
          NiveshSetu AI <small>{m.language}</small>
        </div>
        <FormattedText
          text={m.text}
          className={m.unsupported ? "warning" : ""}
        />
        {m.result && <div className="calcResult">{m.result}</div>}
        <Results cards={m.components || []} act={act} locked={locked} />
        {m.warnings?.map((w) => (
          <small key={w} style={{ display: "block" }}>
            {w}
          </small>
        ))}
        {!locked && (
          <div className="actions">
            {m.suggested_questions?.map((q) => (
              <button key={q} onClick={() => ask(q)}>
                {q}
              </button>
            ))}
          </div>
        )}
        <Playback text={m.text} language={m.language || "en"} />
        <div className="actions">
          {m.link && (
            <Link className="deepLink" to={"/" + m.link}>
              {{
                "adaptive-sip": "Monthly Investment Planner",
                "digital-twin": "Try a Scenario",
                "financial-readiness": "My Money Overview",
                "compare-options": "Compare Options",
                "learn-investing": "Learn Investing",
                "learn-investing#quiz": "Take the learning quiz",
              }[m.link] ?? "Explore"}{" "}
              <ArrowUpRight size={15} />
            </Link>
          )}
          <button
            className="copyAction"
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(m.text);
                change("Copied");
              } catch {
                change("Select text to copy");
              }
            }}
          >
            {state === "Copied" ? <Check size={14} /> : <Copy size={14} />}
            <span aria-live="polite">{state}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
export default function Chat() {
  const { p } = useDemo();
  const [lang, select] = useState("English"),
    [show, open] = useState(false),
    [input, set] = useState(""),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [messages, add] = useState<Reply[]>([]),
    [confirm, request] = useState(false),
    [threads, store] = useState<Thread[]>([]),
    [older, setOlder] = useState(false);
  const list = useRef<HTMLDivElement>(null),
    timer = useRef(0),
    follow = useRef(true);
  useEffect(() => () => clearTimeout(timer.current), []);
  useEffect(() => {
    if (follow.current && list.current)
      list.current.scrollTop = list.current.scrollHeight;
  }, [messages, busy]);
  const { refresh, run } = useWorkspace();
  const [thread, choose] = useState(""),
    [query, search] = useState(""),
    [cursor, page] = useState<number>(),
    [mode, describe] = useState("Connecting…");
  const controller = useRef<AbortController | null>(null);
  const retry = useRef<{ text: string; id: string } | null>(null);
  const language = (
    {
      English: "en",
      Hindi: "hi",
      Hinglish: "hinglish",
      Marathi: "mr",
    } as Record<string, string>
  )[lang];
  async function listThreads() {
    const result = await api("conversations?limit=100");
    store(result.conversations);
    return result.conversations as Thread[];
  }
  async function loadThread(id: string, before?: number) {
    wait(true);
    try {
      const result = await api(
        "conversations/" +
          id +
          "/messages?limit=40" +
          (before ? "&cursor_seq=" + before : ""),
      );
      const rows = result.messages.map((m: any) => ({
        ...m,
        user: m.role === "user",
        text: m.content,
      }));
      add((prev) => (before ? [...rows, ...prev] : rows));
      page(result.next_cursor);
      choose(id);
      sessionStorage.setItem("active-chat", id);
      retry.current = null;
      fail("");
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  useEffect(() => {
    wait(true);
    void (async () => {
      const h = await api("health");
      describe(
        h.gemini_mode === "live"
          ? "Gemini enabled · check reply warnings"
          : "Local tools · Gemini disabled",
      );
      const rows = await listThreads();
      const last = sessionStorage.getItem("active-chat");
      if (rows.length && last !== "")
        await loadThread(rows.find((r) => r.id === last)?.id || rows[0].id);
    })()
      .catch((e) => fail(e.message))
      .finally(() => wait(false));
    return () => controller.current?.abort();
  }, []);
  async function ask(
    question: string,
    action_type?: string,
    action_payload?: Record<string, unknown>,
  ) {
    const q = question.trim();
    if (busy || !q || controller.current) return;
    if (action_type === "review_goal") {
      const goal_name = window.prompt(
        "Goal name (confirm to save this target)",
        String(action_payload?.goal_name || "Personal goal"),
      );
      if (!goal_name) return;
      const date = new Date();
      date.setDate(1);
      date.setMonth(date.getMonth() + Number(action_payload?.months || 12));
      await run(
        () =>
          api("goals", {
            goal_name,
            target_amount: Number(action_payload?.target_amount),
            target_date:
              action_payload?.target_date || date.toISOString().slice(0, 10),
          }),
        "Goal saved",
      );
      return;
    }
    const abort = new AbortController();
    controller.current = abort;
    wait(true);
    fail("");
    set("");
    follow.current = true;
    add([...messages, { user: true, text: q }]);
    const id =
      retry.current?.text === q ? retry.current.id : crypto.randomUUID();
    retry.current = { text: q, id };
    try {
      let conversation_id = thread;
      if (!conversation_id) {
        const created = await api("conversations", {
          title: q.slice(0, 48),
          language,
        });
        conversation_id = created.conversation.id;
        choose(conversation_id);
        sessionStorage.setItem("active-chat", conversation_id);
      }
      const args = { conversation_id, client_message_id: id };
      const d = await api(
        action_type ? "chat/action" : "chat/stream",
        action_type
          ? { ...args, action_type, action_payload }
          : { ...args, message: q, language },
        "POST",
        abort.signal,
        (text) =>
          add([...messages, { user: true, text: q }, { user: false, text }]),
      );
      retry.current = null;
      add([
        ...messages,
        { user: true, text: q },
        { ...d, id: d.message_id, text: d.message, user: false },
      ]);
      void Promise.all([listThreads(), refresh()]).catch((e) =>
        fail(e.message),
      );
    } catch (e) {
      fail(
        abort.signal.aborted
          ? "Stopped waiting. Check history before retrying."
          : (e as Error).message,
      );
      if (!action_type) set(q);
      add(messages);
    } finally {
      wait(false);
      controller.current = null;
    }
  }
  function clear() {
    request(false);
    choose("");
    sessionStorage.setItem("active-chat", "");
    add([]);
    set("");
    fail("");
    page(undefined);
    retry.current = null;
  }
  async function manage(remove: boolean) {
    const title = remove ? "" : window.prompt("Conversation title")?.trim();
    if (remove ? !window.confirm("Delete this conversation?") : !title) return;
    try {
      await api(
        "conversations/" + thread,
        remove ? undefined : { title },
        remove ? "DELETE" : "PATCH",
      );
      if (remove) clear();
      await listThreads();
    } catch (e) {
      fail((e as Error).message);
    }
  }
  return (
    <>
      <details className="card">
        <summary>Conversation history</summary>
        <div className="actions">
          <input
            aria-label="Search conversations"
            placeholder="Search conversations"
            value={query}
            onChange={(e) => search(e.target.value)}
          />
          <select
            aria-label="Saved chats"
            disabled={busy}
            value={thread}
            onChange={(e) =>
              e.target.value ? loadThread(e.target.value) : clear()
            }
          >
            <option value="">New chat</option>
            {threads
              .filter((t) =>
                t.title.toLowerCase().includes(query.toLowerCase()),
              )
              .map((t) => (
                <option key={t.id} value={t.id}>
                  {t.title}
                </option>
              ))}
          </select>
          <button disabled={busy || !thread} onClick={() => manage(false)}>
            Rename
          </button>
          <button disabled={busy || !thread} onClick={() => manage(true)}>
            Delete
          </button>
          {cursor && (
            <button disabled={busy} onClick={() => loadThread(thread, cursor)}>
              Earlier messages
            </button>
          )}
        </div>
      </details>
      <section className="chatShell card" aria-label="Companion chat">
        <div className="chatHead row">
          <div className="statLabel">
            <img src={robot} alt="" />
            <div>
              <h2>NiveshSetu AI</h2>
              <span className="connection">{mode}</span>
            </div>
          </div>
          <div className="actions">
            <span className="language">
              <Languages size={16} />
              <select
                aria-label="Language"
                value={lang}
                onChange={(e) => select(e.target.value)}
              >
                {["English", "Hindi", "Hinglish", "Marathi"].map((l) => (
                  <option value={l} key={l}>
                    {l}
                  </option>
                ))}
              </select>
            </span>
            <button
              disabled={busy || (!messages.length && !input)}
              onClick={() => request(true)}
            >
              <Plus size={16} />
              New chat
            </button>
          </div>
        </div>
        {!messages.length ? (
          <div className="welcome">
            <div className="mascot">
              <img src={robot} alt="" />
              <Sparkles />
              <Sparkles />
            </div>
            <h2>Your money questions deserve simple answers.</h2>
            <p>
              Hi {p.name.trim().split(" ")[0]}! Choose a topic to explore a
              guided example.
            </p>
            <div className="promptGrid">
              {[7, 8, 11, 3].map((n, i) => {
                const Icon = [BookOpen, ShieldQuestion, Layers, ShieldAlert][i];
                return (
                  <button
                    key={n}
                    aria-label={prompts[n]}
                    onClick={() => ask(prompts[n])}
                  >
                    <span
                      className={
                        "icon " + ["blue", "violet", "cyan", "orange"][i]
                      }
                    >
                      <Icon size={21} />
                    </span>
                    <ArrowUpRight size={17} />
                    <b>
                      {
                        [
                          "Compare options",
                          "Understand risk",
                          "Explore a scenario",
                          "Spot a scam",
                        ][i]
                      }
                    </b>
                    <span>{prompts[n]}</span>
                  </button>
                );
              })}
            </div>
          </div>
        ) : (
          <>
            <div
              className="chatLog"
              role="log"
              aria-label="Conversation"
              tabIndex={0}
              ref={list}
              onScroll={(e) => {
                const el = e.currentTarget;
                follow.current =
                  el.scrollHeight - el.scrollTop - el.clientHeight < 50;
                setOlder(!follow.current);
              }}
            >
              {messages.map((m, i) =>
                m.user ? (
                  <div key={i} className="userLine">
                    {m.text}
                  </div>
                ) : (
                  <Answer
                    key={m.id || i}
                    message={m}
                    ask={ask}
                    act={ask}
                    locked={busy || i !== messages.length - 1}
                  />
                ),
              )}
              {busy && (
                <div role="status" className="typing">
                  Preparing an example <span />
                  <span />
                  <span />
                </div>
              )}
            </div>
            {older && (
              <button
                className="jump"
                onClick={() => {
                  if (list.current)
                    list.current.scrollTop = list.current.scrollHeight;
                }}
              >
                <ArrowDown size={14} />
                Latest response
              </button>
            )}
          </>
        )}
        <div className="chatBase">
          <div className="actions suggestions">
            <button disabled={busy} onClick={() => open(true)}>
              <Grid2X2 size={15} />
              Capabilities
            </button>
            {(messages.length ? [0, 7, 8, 6] : [0, 12, 6]).map((i) => (
              <button key={i} disabled={busy} onClick={() => ask(prompts[i])}>
                {prompts[i]}
              </button>
            ))}
          </div>
          <details className="moreQuestions">
            <summary>More questions</summary>
            <div className="actions mt-3">
              {(messages.length
                ? [1, 2, 3, 4, 5, 9, 10, 11, 12]
                : [1, 2, 4, 5, 9, 10]
              ).map((i) => (
                <button
                  key={i}
                  disabled={busy}
                  onClick={(e) => {
                    e.currentTarget.closest("details")?.removeAttribute("open");
                    ask(prompts[i]);
                  }}
                >
                  {prompts[i]}
                </button>
              ))}
            </div>
          </details>
          <div className="actions">
            {busy ? (
              <button onClick={() => controller.current?.abort()}>Stop</button>
            ) : (
              <Voice language={language} preview={set} fail={fail} />
            )}
            {error && input && (
              <button onClick={() => ask(input)}>Retry</button>
            )}
          </div>
          <form
            className="composer"
            onSubmit={(e) => {
              e.preventDefault();
              ask(input);
            }}
          >
            <textarea
              rows={1}
              aria-label="Message"
              maxLength={500}
              placeholder="Ask a money question…"
              value={input}
              onChange={(e) => {
                set(e.target.value);
                fail("");
              }}
              onKeyDown={(e) => {
                if (
                  e.key === "Enter" &&
                  !e.shiftKey &&
                  !e.nativeEvent.isComposing
                ) {
                  e.preventDefault();
                  ask(input);
                }
              }}
            />
            <button
              className="primary"
              aria-label="Send"
              disabled={busy || !input.trim()}
            >
              <Send size={19} />
            </button>
          </form>
          {error && <p role="alert">{error}</p>}
          <div className="row historyLine">
            <small>
              Virtual learning only · Review voice text before sending.
            </small>
            <a className="deepLink" href="#crisis">
              Explore crisis simulator <ArrowDown size={15} />
            </a>
          </div>
        </div>
      </section>
      {confirm && (
        <Modal title="Start a new chat?" close={() => request(false)}>
          <p>
            Previous chats remain in history. Your profile and transactions stay
            as they are.
          </p>
          <div className="actions mt-5">
            <button onClick={() => request(false)}>Cancel</button>
            <button className="primary" onClick={clear}>
              Start new chat
            </button>
          </div>
        </Modal>
      )}
      <Simulator ask={ask} />
      {show && (
        <Modal title="12 capabilities" close={() => open(false)}>
          <p>Choose a topic to start a guided exercise.</p>
          {groups.map(([title, ...items], g) => (
            <section key={title}>
              <h3 className="my-3">{title}</h3>
              <div className="actions">
                {items.map((item, i) => (
                  <button
                    key={item}
                    onClick={() => {
                      open(false);
                      ask(questions[g * 4 + i]);
                    }}
                  >
                    {item}
                  </button>
                ))}
              </div>
            </section>
          ))}
        </Modal>
      )}
    </>
  );
}
function Quiz() {
  const [answer, set] = useState("");
  return (
    <div className="mt-3">
      <div className="actions">
        <button onClick={() => set("Correct. Market prices can fall.")}>
          Market-linked portfolio
        </button>
        <button
          onClick={() =>
            set(
              "Try again. A price drop does not change separate cash in this example.",
            )
          }
        >
          Separate cash
        </button>
      </div>
      <div role="status">{answer}</div>
    </div>
  );
}
