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
import {
  prompts,
  groups,
  shortcuts,
  respond,
  remember,
  history,
} from "./companion";
import type { Message } from "./demo";
import Simulator from "./crisis/Simulator";
import robot from "./companion.svg";

function Answer({ message: m }: { message: Message }) {
  const [state, change] = useState("Copy response");
  return (
    <div className="answer">
      <img src={robot} alt="" />
      <div>
        <div className="statLabel">
          NiveshSetu AI <small>{"backend" in m && m.backend ? "Team backend" : "Prepared example"}</small>
        </div>
        <p className={m.unsupported ? "warning" : ""}>{m.text}</p>
        {m.result && <div className="calcResult">{m.result}</div>}
        {m.quiz && <Quiz />}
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
    [messages, add] = useState(history),
    [confirm, request] = useState(false),
    [saved, store] = useState(true),
    [older, setOlder] = useState(false);
  const list = useRef<HTMLDivElement>(null),
    timer = useRef(0),
    follow = useRef(true);
  useEffect(() => () => clearTimeout(timer.current), []);
  useEffect(() => {
    if (follow.current && list.current)
      list.current.scrollTop = list.current.scrollHeight;
  }, [messages, busy]);
  async function ask(question: string) {
    const q = question.trim();
    if (busy) return;
    if (!q) {
      fail("Enter a question or choose a prompt.");
      return;
    }
    const next = [...messages, { user: true, text: q }];
    follow.current = true;
    setOlder(false);
    fail("");
    set("");
    wait(true);
    add(next);
    if (connected) {
      try {
        const res = await fetch("/agent-api/chat",{method:"POST",headers:{"Content-Type":"application/json",Authorization:"Bearer "+session.current},body:JSON.stringify({message:q,language:({English:"en",Hindi:"hi",Hinglish:"hinglish",Marathi:"mr"} as Record<string,string>)[lang],conversation_id:thread.current,client_message_id:crypto.randomUUID()}),signal:AbortSignal.timeout(60000)});
        if(!res.ok) throw Error();
        const data=await res.json();
        const text=data.assistant_message?.content;
        if(typeof text!=="string") throw Error();
        thread.current=data.conversation_id ?? data.assistant_message.conversation_id;
        const conversation=[...next,{user:false,text,backend:true}];
        add(conversation); store(remember(conversation));
      } catch { fail("The team service could not answer. Check the connection and retry."); set(q); add(messages); }
      finally {wait(false);}
      return;
    }
    timer.current = window.setTimeout(() => {
      const conversation = [...next, respond(p, q)];
      add(conversation);
      store(remember(conversation));
      wait(false);
    }, 500);
  }
  const session=useRef(""), thread=useRef<string|undefined>(undefined);
  const [connected,connect]=useState(false);
  async function connectDemo() {
    wait(true);
    try {
      const r=await fetch("/agent-api/auth/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email:"practice@example.com",password:"local-demo-session"}),signal:AbortSignal.timeout(8000)});
      if(!r.ok) throw Error();
      const d=await r.json();
      if(d.mode!=="demo_offline" || !d.access_token) throw Error();
      session.current=d.access_token; connect(true); fail("");
    } catch {fail("Local practice service unavailable. Prepared examples are available.");}
    finally {wait(false);}
  }
  function clear() {
    thread.current=undefined;
    clearTimeout(timer.current);
    add([]);
    wait(false);
    request(false);
    set("");
    fail("");
    setOlder(false);
    store(remember([]));
    follow.current = true;
  }
  return (
    <>
      <section className="chatShell card" aria-label="Companion chat">
        <div className="chatHead row">
          <div className="statLabel">
            <img src={robot} alt="" />
            <div>
              <h2>NiveshSetu AI</h2>
              <span className="connection">
                Demo responses · AI not connected
              </span>
            </div>
          </div>
          <div className="actions">
            {!connected && <button disabled={busy} onClick={connectDemo}>Connect local practice service</button>}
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
                    {l !== "English" ? " (preview)" : ""}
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
        {!connected && lang !== "English" && (
          <p className="warning" role="status">
            {lang} responses aren’t available yet. Samples remain in English.
          </p>
        )}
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
              prepared example.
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
                  <Answer key={i} message={m} />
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
              {saved
                ? "English examples · New chat clears this tab’s conversation."
                : "Tab storage unavailable. History changes may not persist."}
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
            This clears the conversation and draft in this tab. Your demo
            profile and transactions stay as they are.
          </p>
          <div className="actions mt-5">
            <button onClick={() => request(false)}>Cancel</button>
            <button className="primary" onClick={clear}>
              Clear conversation
            </button>
          </div>
        </Modal>
      )}
      <Simulator />
      {show && (
        <Modal title="12 planned capabilities" close={() => open(false)}>
          <p>
            Choose a topic to run a related English example. These features are
            previews.
          </p>
          {groups.map(([title, ...items], g) => (
            <section key={title}>
              <h3 className="my-3">{title}</h3>
              <div className="actions">
                {items.map((item, i) => (
                  <button
                    key={item}
                    onClick={() => {
                      open(false);
                      ask(prompts[shortcuts[g * 4 + i]]);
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
