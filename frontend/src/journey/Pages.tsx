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
      {name}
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
          <GraduationCap />
          Check your understanding
        </h2>
        <span className="sample">
          {complete
            ? "Quiz complete"
            : "Question " + (step + 1) + " of " + quiz.length}{" "}
          · Score {score}/{quiz.length}
        </span>
      </div>
      <p>
        A short learning quiz. Your answers do not assess your suitability for
        an investment.
      </p>
      <div key={step} className="stack">
        <h3>{item.question}</h3>
        <div className="quizOptions">
          {item.answers.map((a, i) => (
            <button
              key={a}
              aria-pressed={answer === i}
              disabled={answer !== undefined}
              onClick={() => set([...answers, i])}
            >
              {a}
            </button>
          ))}
        </div>
        <div role="status">
          {answer !== undefined && (
            <Note>
              {answer === item.correct
                ? "Correct. "
                : "The answer is “" + item.answers[item.correct] + "”. "}
              {item.why}{" "}
              {complete &&
                "Final score " + score + " out of " + quiz.length + "."}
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
          {complete ? "Retry quiz" : "Next question"}
          <ArrowRight size={16} />
        </button>
      )}
    </section>
  );
}

import { api, useWorkspace } from "../api";
export function Learn() {
  const { data, refresh } = useWorkspace();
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
          <span>Learning progress</span>
          <h2>
            {done.length} of {lessons.length} lessons completed
          </h2>
          <progress
            aria-label="Lessons completed"
            value={done.length}
            max={lessons.length}
          />
        </div>
        <div className="actions">
          {full ? (
            <a className="pathSecondary" href="#quiz">
              Try the quiz
            </a>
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
              {done.length ? "Resume learning" : "Start learning"}
              <ArrowRight size={16} />
            </button>
          )}
          <button className="resetPath" onClick={() => confirm(true)}>
            <RotateCcw size={15} />
            Reset progress
          </button>
        </div>
      </section>
      {!saved && (
        <p role="alert">
          Saving failed. Progress changes may not survive a refresh.
        </p>
      )}
      <section className="concerns">
        <h2>What worries you about investing?</h2>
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
              {label}
            </button>
          ))}
        </div>
        {concern !== null && (
          <p role="status">
            {concerns[concern][2]}{" "}
            <button
              className="deepLink"
              onClick={() => read(concerns[concern][1])}
            >
              Explore this lesson <ArrowRight size={14} />
            </button>
          </p>
        )}
      </section>
      <div className="lessonLayout">
        <section className="card lessonIndex">
          <h2>Lessons</h2>
          <select
            aria-label="Choose a lesson"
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
                      <Check aria-label="Completed" size={14} />
                    ) : (
                      i + 1
                    )}
                  </span>
                  {label}
                </button>
              </li>
            ))}
          </ol>
        </section>
        <article
          ref={reader}
          tabIndex={-1}
          className="card lessonBody stack"
          aria-label="Lesson"
        >
          <div className="row">
            <span className="sample">
              <BookOpen size={15} />
              Lesson {current + 1} of {lessons.length}
            </span>
            <a className="deepLink" href="#quiz">
              Go to quiz <ArrowRight size={15} />
            </a>
          </div>
          <div aria-live="polite">
            <h2>{title}</h2>
            <p>{description}</p>
          </div>
          <div className="example">
            <h3>
              <Lightbulb size={19} />
              Imagine this
            </h3>
            <p>{example}</p>
          </div>
          <div>
            <h3>Why this matters</h3>
            <p>{reason}</p>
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
                <Check size={17} />
                Mark as complete
              </button>
            ) : (
              <span className="positive">Lesson completed ✓</span>
            )}
            {current < lessons.length - 1 && (
              <button onClick={() => read(current + 1)}>
                Next lesson <ArrowRight size={16} />
              </button>
            )}
          </div>
          <Link className="deepLink" to="/ai-companion#crisis">
            Explore a real market decline from 2020 <ArrowUpRight size={15} />
          </Link>
        </article>
      </div>
      <Quiz />
      <Continue
        to="/compare-options"
        label="Compare FD, gold and mutual funds"
      />
      {reset && (
        <Modal title="Reset learning progress?" close={() => confirm(false)}>
          <p>
            This clears lesson completion and your place in this reading path.
            Your profile, purchases and chat stay unchanged.
          </p>
          <div className="actions mt-4">
            <button onClick={() => confirm(false)}>Cancel</button>
            <button
              className="primary"
              onClick={() => {
                save(empty);
                select(null);
                confirm(false);
              }}
            >
              Clear lessons
            </button>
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
        <h2>Which differences matter to you?</h2>
        <p>
          There’s no single best option. Start with how soon you need cash or
          how a loss would affect your plans.
        </p>
        <div role="group" aria-label="Comparison focus" className="actions">
          {modes.map(([label], i) => (
            <button
              key={label}
              aria-pressed={filter === i}
              onClick={() => pick(i)}
            >
              {label}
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
                <h2>{name}</h2>
                <p>{intro}</p>
              </div>
              {modes[filter][1].map((n) => (
                <section key={n}>
                  <h3>{topics[n]}</h3>
                  <p>{facts[n]}</p>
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
      <Note>
        Tax, fees, terms, risk and access to cash (liquidity) vary. A SIP is a
        way to invest regularly in a mutual fund. It does not guarantee a
        return.
      </Note>
      <Card title="Things to think about">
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
                {question}
                <ChevronDown size={15} />
              </summary>
              <p>{answer}</p>
            </details>
          ))}
        </div>
      </Card>
      <div className="row">
        <Continue to="/digital-twin" label="Try a scenario" />
        <Link className="deepLink" to="/shadow-investment">
          Practise with virtual money <ArrowRight size={16} />
        </Link>
      </div>
    </>
  );
}
