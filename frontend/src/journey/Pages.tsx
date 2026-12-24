import { Localized, translate } from "../locale";
import { useState, useRef } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  ArrowUpRight,
  Check,
  RotateCcw,
  Lightbulb,
  BookOpen,
  GraduationCap,
  Landmark,
  Gem,
  ChartPie,
  ChevronDown,
  ShieldQuestion,
} from "lucide-react";
import { Card, Modal, Note } from "../ui";
import {
  lessons,
  quiz,
  concerns,
  references,
  topics,
  options,
  type Source,
} from "./content";
import { empty, finish, type Progress } from "./progress";
import { Continue } from "./Path";

function Reference({ id }: { id: Source }) {
  const [name, href] = references[id];
  return (
    <a className="deepLink" href={href} target="_blank" rel="noreferrer">
      <Localized>{name}</Localized>
      <ArrowUpRight size={14} />
    </a>
  );
}

function Quiz() {
  const [answers, set] = useState<number[]>([]),
    [step, move] = useState(0);
  const item = quiz[step],
    answer = answers[step],
    complete = answers.length === quiz.length;
  const score = answers.filter((a, i) => a === quiz[i].correct).length;
  return (
    <section id="quiz" className="card stack">
      <div className="row">
        <h2 className="statLabel">
          <GraduationCap /><Localized>{"Check your understanding "}</Localized></h2>
        <span className="sample">
          <Localized>{complete
            ? "Quiz complete"
            : "Question " + (step + 1) + " of " + quiz.length}</Localized><Localized>{" "}</Localized><Localized>{"· Score "}</Localized><Localized>{score}</Localized>/<Localized>{quiz.length}</Localized>
        </span>
      </div>
      <p><Localized>{"A short learning quiz. Your answers do not assess your suitability for an investment. "}</Localized></p>
      <div key={step} className="stack">
        <h3><Localized>{item.question}</Localized></h3>
        <div className="quizOptions">
          {item.answers.map((a, i) => (
            <button
              key={a}
              aria-pressed={answer === i}
              disabled={answer !== undefined}
              onClick={() => set([...answers, i])}
            >
              <Localized>{a}</Localized>
            </button>
          ))}
        </div>
        <div role="status">
          {answer !== undefined && (
            <Note>
              <Localized>{answer === item.correct
                ? "Correct. "
                : "The answer is “" + item.answers[item.correct] + "”. "}</Localized>
              <Localized>{item.why}</Localized><Localized>{" "}</Localized>
              <Localized>{complete &&
                "Final score " + score + " out of " + quiz.length + "."}</Localized>
            </Note>
          )}
        </div>
      </div>
      {answer !== undefined && (
        <button
          className="primary w-fit"
          onClick={() => {
            if (complete) {
              set([]);
              move(0);
            } else move(step + 1);
          }}
        >
          <Localized>{complete ? "Retry quiz" : "Next question"}</Localized>
          <ArrowRight size={16} />
        </button>
      )}
    </section>
  );
}

import { api, useWorkspace } from "../api";
export function Learn() {
  const { data, refresh, demo } = useWorkspace();
  const queue = useRef(Promise.resolve());
  const [state, set] = useState(data.reading),
    [saved, store] = useState(true),
    [reset, confirm] = useState(false),
    [concern, select] = useState<number | null>(null);
  const reader = useRef<HTMLElement>(null);
  const { current, done } = state,
    full = done.length === lessons.length;
  const [title, description, example, reason, source] = lessons[current];
  function save(next: Progress) {
    set(next);
    if (demo) {
      store(true);
      return;
    }
    queue.current = queue.current
      .then(async () => {
        await api("workspace/reading", next, "PUT");
        await refresh();
        store(true);
      })
      .catch(() => store(false));
  }
  function read(i: number) {
    save({ ...state, current: i });
    reader.current?.focus({ preventScroll: true });
    reader.current?.scrollIntoView({ block: "nearest" });
  }
  return (
    <>
      <section className="learnBand">
        <div>
          <span><Localized>{"Learning progress"}</Localized></span>
          <h2>
            <Localized>{done.length}</Localized><Localized>{" of "}</Localized><Localized>{lessons.length}</Localized><Localized>{" lessons completed "}</Localized></h2>
          <progress
            aria-label={translate("Lessons completed")}
            value={done.length}
            max={lessons.length}
          />
        </div>
        <div className="actions">
          {full ? (
            <a className="pathSecondary" href="#quiz"><Localized>{"Try the quiz "}</Localized></a>
          ) : (
            <button
              onClick={() =>
                read(
                  done.includes(current)
                    ? lessons.findIndex((_, i) => !done.includes(i))
                    : current,
                )
              }
            >
              <Localized>{done.length ? "Resume learning" : "Start learning"}</Localized>
              <ArrowRight size={16} />
            </button>
          )}
          <button className="resetPath" onClick={() => confirm(true)}>
            <RotateCcw size={15} /><Localized>{"Reset progress "}</Localized></button>
        </div>
      </section>
      {!saved && (
        <p role="alert"><Localized>{"Saving failed. Progress changes may not survive a refresh. "}</Localized></p>
      )}
      <section className="concerns">
        <h2><Localized>{"What worries you about investing?"}</Localized></h2>
        <div className="actions">
          {concerns.map(([label, i], index) => (
            <button
              key={label}
              aria-pressed={concern === index}
              onClick={() => {
                select(index);
                save({ ...state, current: i });
              }}
            >
              <Localized>{label}</Localized>
            </button>
          ))}
        </div>
        {concern !== null && (
          <p role="status">
            <Localized>{concerns[concern][2]}</Localized><Localized>{" "}</Localized>
            <button
              className="deepLink"
              onClick={() => read(concerns[concern][1])}
            ><Localized>{"Explore this lesson "}</Localized><ArrowRight size={14} />
            </button>
          </p>
        )}
      </section>
      <div className="lessonLayout">
        <section className="card lessonIndex">
          <h2><Localized>{"Lessons"}</Localized></h2>
          <select
            aria-label={translate("Choose a lesson")}
            value={current}
            onChange={(e) => read(Number(e.target.value))}
          >
            {lessons.map(([label], i) => (
              <option key={label} value={i}>
                {i + 1}. {label}
                {done.includes(i) ? " ✓" : ""}
              </option>
            ))}
          </select>
          <ol>
            {lessons.map(([label], i) => (
              <li key={label}>
                <button
                  aria-current={current === i ? "step" : undefined}
                  onClick={() => read(i)}
                >
                  <span className={done.includes(i) ? "finished" : ""}>
                    {done.includes(i) ? (
                      <Check aria-label={translate("Completed")} size={14} />
                    ) : (
                      i + 1
                    )}
                  </span>
                  <Localized>{label}</Localized>
                </button>
              </li>
            ))}
          </ol>
        </section>
        <article
          ref={reader}
          tabIndex={-1}
          className="card lessonBody stack"
          aria-label={translate("Lesson")}
        >
          <div className="row">
            <span className="sample">
              <BookOpen size={15} /><Localized>{"Lesson "}</Localized><Localized>{current + 1}</Localized><Localized>{" of "}</Localized><Localized>{lessons.length}</Localized>
            </span>
            <a className="deepLink" href="#quiz"><Localized>{"Go to quiz "}</Localized><ArrowRight size={15} />
            </a>
          </div>
          <div aria-live="polite">
            <h2><Localized>{title}</Localized></h2>
            <p><Localized>{description}</Localized></p>
          </div>
          <div className="example">
            <h3>
              <Lightbulb size={19} /><Localized>{"Imagine this "}</Localized></h3>
            <p><Localized>{example}</Localized></p>
          </div>
          <div>
            <h3><Localized>{"Why this matters"}</Localized></h3>
            <p><Localized>{reason}</Localized></p>
          </div>
          <Reference id={source} />
          <div className="actions">
            {!done.includes(current) ? (
              <button
                className="primary"
                onClick={() => {
                  save(finish(state));
                  reader.current?.focus();
                }}
              >
                <Check size={17} /><Localized>{"Mark as complete "}</Localized></button>
            ) : (
              <span className="positive"><Localized>{"Lesson completed ✓"}</Localized></span>
            )}
            {current < lessons.length - 1 && (
              <button onClick={() => read(current + 1)}><Localized>{"Next lesson "}</Localized><ArrowRight size={16} />
              </button>
            )}
          </div>
          <Link className="deepLink" to="/ai-companion#crisis"><Localized>{"Explore a real market decline from 2020 "}</Localized><ArrowUpRight size={15} />
          </Link>
        </article>
      </div>
      <Quiz />
      <Continue
        to="/compare-options"
        label="Compare FD, gold and mutual funds"
      />
      {reset && (
        <Modal title={translate("Reset learning progress?")} close={() => confirm(false)}>
          <p><Localized>{"This clears lesson completion and your place in this reading path. Your profile, purchases and chat stay unchanged. "}</Localized></p>
          <div className="actions mt-4">
            <button onClick={() => confirm(false)}><Localized>{"Cancel"}</Localized></button>
            <button
              className="primary"
              onClick={() => {
                save(empty);
                select(null);
                confirm(false);
              }}
            ><Localized>{"Clear lessons "}</Localized></button>
          </div>
        </Modal>
      )}
    </>
  );
}

export function Compare() {
  const [filter, pick] = useState(0);
  const modes = [
    ["All details", [0, 1, 2, 3, 4, 5, 6]],
    ["Risk and returns", [1, 2, 4]],
    ["Access to money", [3, 5]],
    ["Examples", [6]],
  ] as const;
  return (
    <>
      <section className="compareIntro">
        <h2><Localized>{"Which differences matter to you?"}</Localized></h2>
        <p><Localized>{"There’s no single best option. Start with how soon you need cash or how a loss would affect your plans. "}</Localized></p>
        <div role="group" aria-label={translate("Comparison focus")} className="actions">
          {modes.map(([label], i) => (
            <button
              key={label}
              aria-pressed={filter === i}
              onClick={() => pick(i)}
            >
              <Localized>{label}</Localized>
            </button>
          ))}
        </div>
      </section>
      <div className="compareGrid" aria-live="polite">
        {options.map(({ name, intro, source, facts }, i) => {
          const Icon = [Landmark, Gem, ChartPie][i];
          return (
            <article
              key={name}
              className={"card product product" + i}
              style={{ gridRow: "span " + (modes[filter][1].length + 2) }}
            >
              <div className="productTop">
                <span className={"icon " + ["blue", "orange", "violet"][i]}>
                  <Icon />
                </span>
                <h2><Localized>{name}</Localized></h2>
                <p><Localized>{intro}</Localized></p>
              </div>
              {modes[filter][1].map((n) => (
                <section key={n}>
                  <h3><Localized>{topics[n]}</Localized></h3>
                  <p><Localized>{facts[n]}</Localized></p>
                </section>
              ))}
              <div className="refs">
                {source.map((id) => (
                  <Reference key={id} id={id} />
                ))}
              </div>
            </article>
          );
        })}
      </div>
      <Note><Localized>{"Tax, fees, terms, risk and access to cash (liquidity) vary. A SIP is a way to invest regularly in a mutual fund. It does not guarantee a return. "}</Localized></Note>
      <Card title={translate("Things to think about")}>
        <div className="thinking">
          {[
            [
              "When will I need the money?",
              "Compare your deadline with the time it takes to withdraw or sell.",
            ],
            [
              "Can I manage a loss?",
              "Think about both temporary falls and losses that may never reverse.",
            ],
            [
              "Do I have emergency savings?",
              "A sudden expense could arrive before a deposit ends or while prices are down.",
            ],
            [
              "Do I understand the product?",
              "Check what you would own, how you could lose money and what it costs to leave.",
            ],
          ].map(([question, answer]) => (
            <details key={question}>
              <summary>
                <ShieldQuestion size={17} />
                <Localized>{question}</Localized>
                <ChevronDown size={15} />
              </summary>
              <p><Localized>{answer}</Localized></p>
            </details>
          ))}
        </div>
      </Card>
      <div className="row">
        <Continue to="/digital-twin" label="Try a scenario" />
        <Link className="deepLink" to="/shadow-investment"><Localized>{"Practise with virtual money "}</Localized><ArrowRight size={16} />
        </Link>
      </div>
    </>
  );
}
