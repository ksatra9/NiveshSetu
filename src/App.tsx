import { lazy, Suspense, useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { comparisons, copy, defaultGlossary, exampleTypes, fill, glossaryTerms, languages, type Comparison, type Familiar, type Language } from './content.ts';
import { classify, topics, trainingSize, type Topic } from './intents.ts';
import { receipts, rupees, SCENARIOS, START_PRICE, type Scenario } from './finance.ts';
import { correctAnswers, emptyAnswers, recordAnswer, type QuestionIndex } from './quiz.ts';
import { Experiment, initialExperiment, type ExperimentState } from './Experiment.tsx';
import { Readiness } from './Readiness.tsx';
import type { ReadinessInput } from './readiness.ts';
const Intelligence = lazy(() => import('./Intelligence.tsx').then((module) => ({ default: module.Intelligence })));
import { Brand, Icon, Sheet, Ticket, Units } from './ui.tsx';

type Stage = 'invite' | 'ask' | 'lesson' | 'experiment' | 'quiz' | 'decision' | 'preview' | 'exit' | 'readiness' | 'intelligence';
type Source = 'model' | 'direct' | 'fixed';
type Notice = 'advice' | 'unclear' | 'empty' | null;
type Bookmark = { language: Language; lesson: Topic };
type DemoEvent = { name: 'lesson chosen' | 'scenario completed' | 'first answer' | 'exit' | 'preview opened'; detail?: string };
const bookmarkKey = 'rupee-rehearsal-bookmark';
const stages: Partial<Record<Stage, number>> = { ask: 1, lesson: 2, experiment: 3, quiz: 4, decision: 5 };

function loadBookmark(): Bookmark | null {
  try {
    const saved = JSON.parse(localStorage.getItem(bookmarkKey) ?? 'null');
    if (saved && Object.hasOwn(languages, saved.language) && topics.includes(saved.lesson)) return { language: saved.language, lesson: saved.lesson };
  } catch { return null; }
  return null;
}

export function App({ presenter }: { presenter: boolean }) {
  const [stage, setStage] = useState<Stage>('invite');
  const [readinessSeed, setReadinessSeed] = useState<Partial<ReadinessInput> | null>(null);
  const [language, setLanguage] = useState<Language>('en');
  const [bookmark, setBookmark] = useState(loadBookmark);
  const [topic, setTopic] = useState<Topic | null>(null);
  const [source, setSource] = useState<Source>('direct');
  const [familiar, setFamiliar] = useState<Familiar | null>(null);
  const [comparison, setComparison] = useState<Comparison>('fd');
  const [receiptIndex, setReceiptIndex] = useState(0);
  const [receiptAnimated, setReceiptAnimated] = useState(false);
  const [question, setQuestion] = useState('');
  const [notice, setNotice] = useState<Notice>(null);
  const [experiment, setExperiment] = useState<ExperimentState>(initialExperiment);
  const [questionIndex, setQuestionIndex] = useState<QuestionIndex>(0);
  const [answers, setAnswers] = useState(emptyAnswers);
  const [sheet, setSheet] = useState<'how' | 'why' | null>(null);
  const [status, setStatus] = useState('');
  const [mode, setMode] = useState<'ai' | 'fixed'>('ai');
  const [sequence, setSequence] = useState(0);
  const [events, setEvents] = useState<DemoEvent[]>([]);
  const [glossary, setGlossary] = useState(defaultGlossary);
  const content = useRef<HTMLElement>(null);
  const questionInput = useRef<HTMLInputElement>(null);
  const feedbackButton = useRef<HTMLButtonElement>(null);
  const t = copy[language];
  const definitions = glossary[language];
  const activeAnswer = answers[questionIndex].current;
  const isCorrect = activeAnswer === correctAnswers[questionIndex];

  useEffect(() => {
    document.documentElement.lang = language === 'hinglish' ? 'hi-Latn' : language;
  }, [language]);

  useEffect(() => {
    window.scrollTo(0, 0);
    if (stage !== 'invite') {
      const heading = content.current?.querySelector('h1');
      heading?.setAttribute('tabindex', '-1');
      heading?.focus({ preventScroll: true });
    }
  }, [stage, questionIndex]);

  useEffect(() => {
    if (stage === 'quiz' && activeAnswer !== null) feedbackButton.current?.focus();
  }, [stage, activeAnswer]);

  function log(event: DemoEvent) {
    if (presenter) setEvents((previous) => [...previous.slice(-59), event]);
  }

  function go(next: Stage) {
    setStatus('');
    setStage(next);
  }

  function choose(lesson: Topic, reason: Source) {
    setNotice(null);
    setTopic(lesson);
    setSource(reason);
    setComparison(familiar === 'gold' ? 'gold' : 'fd');
    setReceiptIndex(0);
    setReceiptAnimated(false);
    setExperiment(initialExperiment);
    setQuestionIndex(0);
    setAnswers(emptyAnswers());
    log({ name: 'lesson chosen', detail: `${lesson} (${reason})` });
    go(lesson === 'loss' ? 'experiment' : 'lesson');
  }

  function submitQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!question.trim()) {
      setNotice('empty');
      questionInput.current?.focus();
      return;
    }
    const intent = classify(question);
    if (intent === 'advice_request') {
      setNotice('advice');
      return;
    }
    if (presenter && mode === 'fixed') {
      choose(topics[sequence % topics.length], 'fixed');
      setSequence(sequence + 1);
      return;
    }
    if (intent === 'unclear') {
      setNotice('unclear');
      return;
    }
    choose(intent, 'model');
  }

  function back() {
    switch (stage) {
      case 'ask': go('invite'); break;
      case 'lesson': go('ask'); break;
      case 'experiment':
        if (experiment.position !== experiment.settled) updateExperiment({ position: experiment.settled });
        go(topic === 'loss' ? 'ask' : 'lesson');
        break;
      case 'quiz':
        if (questionIndex === 1) setQuestionIndex(0);
        else go('experiment');
        break;
      case 'decision': go('quiz'); break;
      case 'preview': go('decision'); break;
    }
  }

  function clearSession(removeBookmark: boolean) {
    let message = '';
    if (removeBookmark) {
      setBookmark(null);
      try {
        localStorage.removeItem(bookmarkKey);
        message = copy.en.cleared;
      } catch { message = copy.en.clearFailed; }
      setLanguage('en');
      setMode('ai');
      setGlossary(defaultGlossary);
    }
    setStage('invite');
    setTopic(null);
    setSource('direct');
    setQuestion('');
    setNotice(null);
    setFamiliar(null);
    setComparison('fd');
    setReceiptIndex(0);
    setReceiptAnimated(false);
    setExperiment(initialExperiment);
    setQuestionIndex(0);
    setAnswers(emptyAnswers());
    setSheet(null);
    setSequence(0);
    setEvents([]);
    setStatus(message);
  }

  function finish() {
    setQuestion('');
    setNotice(null);
    log({ name: 'exit' });
    go('exit');
  }

  function save() {
    if (!topic) return;
    const value = { language, lesson: topic };
    try {
      localStorage.setItem(bookmarkKey, JSON.stringify(value));
      setBookmark(value);
      setStatus(t.saved);
    } catch { setStatus(t.saveFailed); }
  }

  function updateExperiment(patch: Partial<ExperimentState>) {
    setExperiment((previous) => ({ ...previous, ...patch }));
  }

  const next = (label: string, action: () => void) => <button className="button primary" onClick={action}>{label}<Icon name="arrow" /></button>;
  function topicLine() {
    if (!topic) return null;
    return <div className="topic-line">
      <label><span className="topic-label">{t.interpreted}</span><span className="select-wrap"><select value={topic} onChange={(event) => choose(event.target.value as Topic, 'direct')}>
        {topics.map((key) => <option key={key} value={key}>{t.topic[key]}</option>)}
      </select><Icon name="chevron" /></span></label>
      <div><button className="quiet" onClick={() => setSheet('why')}>{t.why}</button><button className="quiet" onClick={() => go('ask')}>{t.change}</button></div>
    </div>;
  }

  let body: ReactNode;
  switch (stage) {
    case 'invite':
      body = <div className="invitation">
        <div className="practice-label"><span />{t.practice}</div>
        <h1>{t.invited[0]} <span>{t.invited[1]}</span></h1>
        <p className="lede">{t.inviteNote}</p>
        <Ticket language={language} price={START_PRICE} invite />
        <p className="invite-note"><Icon name="shield" />{t.practiceNote}</p>
        {next(t.try, () => go('ask'))}
        <button className="button secondary readiness-entry" lang="en" onClick={() => { setReadinessSeed(null); go('readiness'); }}>Check investment readiness</button>
        <button className="button secondary readiness-entry" lang="en" onClick={() => go('intelligence')}>Explore financial intelligence</button>
        <button className="quiet how" onClick={() => setSheet('how')}><Icon name="info" />{t.how}</button>
        {bookmark && <button className="button secondary" onClick={() => { setLanguage(bookmark.language); choose(bookmark.lesson, 'direct'); }}>{t.resume}</button>}
      </div>;
      break;
    case 'readiness':
      body = <Readiness initial={readinessSeed} onBack={() => go('invite')} />;
      break;
    case 'intelligence':
      body = <Suspense fallback={<p role="status">Loading financial intelligence…</p>}><Intelligence onBack={() => go('invite')} onReadiness={(seed) => { setReadinessSeed(seed); go('readiness'); }} /></Suspense>;
      break;
    case 'ask':
      body = <>
        <h1>{t.ask}</h1><p className="lede">{t.askLead}</p>
        <form className="ask-form" onSubmit={submitQuestion}>
          <label htmlFor="question">{t.questionLabel}</label>
          <input ref={questionInput} id="question" type="text" maxLength={180} enterKeyHint="go" autoComplete="off" spellCheck={false} aria-describedby="privacy" placeholder={t.placeholder} value={question} onChange={(event) => { setQuestion(event.target.value); setNotice(null); }} />
          <p id="privacy" className="fineprint">{t.privacy}</p>
          <button className="button primary" type="submit">{t.find}<Icon name="arrow" /></button>
        </form>
        {notice && <p className="callout" role="status">{t[notice]}</p>}
        <div className="or-label">{t.or}</div>
        <div className="topic-options">{topics.map((lesson, index) => <button className="option" key={lesson} onClick={() => choose(lesson, 'direct')}><Icon name={(['graph', 'coins', 'calendar'] as const)[index]} /><span>{t.examples[index]}</span><Icon name="arrow" /></button>)}</div>
        <fieldset className="familiar"><legend>{t.familiar} <span>({t.optional})</span></legend><div className="chips">{exampleTypes.map((value) => <button key={value} aria-pressed={value === familiar} onClick={() => setFamiliar(value === familiar ? null : value)}>{t.familiarity[value]}</button>)}</div></fieldset>
      </>;
      break;
    case 'lesson': {
      const receipt = receipts[receiptIndex];
      const comparisonPair = comparison === 'fund' ? (familiar === 'gold' ? 'gold' : 'fd') : 'fund';
      const displayed = familiar === 'both' ? comparisons : [comparison, comparisonPair] as const;
      body = <>
        <h1>{topic === 'fixed_return' ? t.fixedTitle : t.recurringTitle}</h1>
        {topicLine()}
        {topic === 'fixed_return' ? <>
          <p className="lede">{t.fixedLead}</p>
          <div className="segments" role="group" aria-label={t.topic.fixed_return}>{comparisons.map((item) => <button key={item} aria-pressed={comparison === item} onClick={() => setComparison(item)}>{t.comparisonNames[item]}</button>)}</div>
          <div className="comparison" data-columns={displayed.length}>{displayed.map((key) => <article key={key} className={key === comparison ? 'comparison-active' : ''}><h2>{t.comparisonNames[key]}</h2><dl><dt>{t.valueSet}</dt><dd>{t.comparisons[key][0]}</dd><dt>{t.exitCheck}</dt><dd>{t.comparisons[key][1]}</dd></dl></article>)}</div>
          <p className="fineprint">{definitions.FD}</p>
          {next(t.experiment, () => go('experiment'))}
        </> : <>
          <p className="lede">{definitions.SIP}</p>
          <div className="segments receipt-tabs" role="group" aria-label={t.monthlyReceipt}>{t.months.map((month, index) => <button key={month} aria-pressed={receiptIndex === index} onClick={() => { if (receiptIndex === 1) setReceiptAnimated(true); setReceiptIndex(index); }}>{month}</button>)}</div>
          <section className={`receipt${receiptIndex === 1 && !receiptAnimated ? ' receipt-enter' : ''}`} onAnimationEnd={() => setReceiptAnimated(true)}>
            <div className="ticket-head"><span><Icon name="calendar" />{t.monthlyReceipt}</span><time>{t.months[receipt.month]}</time></div>
            <div className="receipt-purchase"><strong>{rupees(receipt.paid)}</strong><span>{fill(t.startPrice, { price: rupees(receipt.price) })}</span></div>
            <dl className="receipt-totals" aria-live="polite"><div><dt>{t.bought}</dt><dd>{receipt.bought}</dd></div><div><dt>{t.held}</dt><dd>{receipt.holding}</dd></div><div><dt>{t.paid}</dt><dd>{rupees(receipt.paidToDate)}</dd></div><div><dt>{t.worth}</dt><dd>{rupees(receipt.value)}</dd></div></dl>
          </section>
          <p className="callout">{t.monthlyRisk}</p>
          {next(t.single, () => go('experiment'))}
        </>}
      </>;
      break;
    }
    case 'experiment':
      body = <>
        {topic === 'loss' && <div className="loss-intro">{topicLine()}<p>{t.lossLead}</p></div>}
        <Experiment language={language} state={experiment} update={updateExperiment} unitDefinition={definitions.Unit} fresh={topic === 'recurring'} completed={(scenario: Scenario) => log({ name: 'scenario completed', detail: scenario })} onNext={() => go('quiz')} />
      </>;
      break;
    case 'quiz':
      body = <>
        <p className="eyebrow">{fill(t.quizLabel, { n: questionIndex + 1 })}</p><h1>{t.quiz[questionIndex]}</h1>
        {questionIndex === 1 && <p className="lede">{definitions.SIP}</p>}
        <div className="quiz-options">{t.choices[questionIndex].map((choice, index) => <button key={index} className="option" aria-pressed={activeAnswer === index} disabled={activeAnswer !== null} onClick={() => {
          if (answers[questionIndex].first === null) log({ name: 'first answer', detail: `${questionIndex + 1}: ${index === correctAnswers[questionIndex] ? 'correct' : 'incorrect'}` });
          setAnswers(recordAnswer(answers, questionIndex, index));
        }}><span>{choice}</span>{activeAnswer === index && <Icon name={isCorrect ? 'check' : 'info'} />}</button>)}</div>
        {activeAnswer !== null && <>
          <div className={`callout feedback ${isCorrect ? 'positive' : ''}`} role="status"><strong>{isCorrect ? t.correct : t.retryIntro}</strong> {t.feedback[questionIndex]}
            {!isCorrect && questionIndex === 0 && <div className="feedback-visual"><Units price={SCENARIOS.fall[3]} compact /><b>{rupees(START_PRICE)} → {rupees(SCENARIOS.fall[3])}</b></div>}
            {!isCorrect && questionIndex === 1 && <div className="feedback-visual"><Icon name="calendar" /> <b>{t.paid} {rupees(receipts[1].paidToDate)} → {t.worth} {rupees(receipts[1].value)}</b></div>}
          </div>
          <button ref={feedbackButton} className="button primary" onClick={() => {
            if (!isCorrect) setAnswers((previous) => previous.map((answer, index) => index === questionIndex ? { ...answer, current: null } : answer) as typeof answers);
            else if (questionIndex === 0) setQuestionIndex(1);
            else go('decision');
          }}>{isCorrect ? questionIndex === 0 ? t.nextQuestion : t.recap : t.retry}<Icon name="arrow" /></button>
        </>}
      </>;
      break;
    case 'decision':
    case 'exit':
      body = <>
        <div className="recap-mark"><Units price={START_PRICE} compact /></div>
        <h1>{stage === 'exit' ? t.decided : t.decision}</h1>
        {topic && <div className="recap-copy"><p>{t.summaries[topic]}</p>{answers.some((answer) => answer.first !== null) && <ul>{answers.map((answer, index) => answer.first !== null && <li key={index}>{answer.first === correctAnswers[index] ? t.firstTry[index] : t.revisited[index]}</li>)}</ul>}</div>}
        <div className="decision-actions">{stage === 'decision' ? <>
          <button className="button secondary" onClick={() => {
            setExperiment(initialExperiment);
            setQuestionIndex(0);
            setAnswers(([first, second]) => [{ ...first, current: null }, { ...second, current: null }]);
            go('experiment');
          }}>{t.keep}</button>
          <button className="button secondary" onClick={finish}>{t.finish}</button>
          <button className="button secondary" onClick={() => { log({ name: 'preview opened' }); go('preview'); }}>{t.preview}</button>
        </> : <button className="button primary" onClick={() => clearSession(false)}>{t.home}<Icon name="arrow" /></button>}</div>
        <div className="progress-actions">{topic && <button className="quiet" onClick={save}>{t.save}</button>}<button className="quiet" onClick={() => clearSession(true)}>{t.clear}</button></div>
      </>;
      break;
    case 'preview':
      body = <>
        <p className="eyebrow">{t.previewTag}</p><h1>{t.previewTitle}</h1><p className="callout">{t.previewNote}</p>
        <ol className="preview-list">{t.previewEntries.map(([title, detail], index) => <li key={index}><span className="preview-icon"><Icon name={(['shield', 'document', 'check'] as const)[index]} /></span><div><h2>{title}</h2><p>{index === 0 ? `${detail} ${definitions.KYC}` : detail}</p></div></li>)}</ol>
        <button className="button primary" onClick={() => go('decision')}>{t.closePreview}</button>
      </>;
      break;
  }

  return <div className={`workspace${presenter ? ' presenter-workspace' : ''}${stage === 'intelligence' ? ' intelligence-workspace' : ''}`}>
    <div className="app-shell">
      <header className="app-header"><Brand /><a href="/financial-readiness" style={{fontSize:13,fontWeight:600}}>My money</a><label className="language-select"><Icon name="globe" /><select aria-label={t.language} value={language} onChange={(event) => { setLanguage(event.target.value as Language); setStatus(''); }}>{Object.entries(languages).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select><Icon name="chevron" /></label></header>
      {stage !== 'invite' && stage !== 'exit' && stage !== 'readiness' && stage !== 'intelligence' && <nav className="app-nav" aria-label={t.progress.replace(' {step}', '')}>
        <button className="quiet" onClick={back}><Icon name="back" />{t.back}</button>
        {stages[stage] && <span>{fill(t.progress, { step: stages[stage] })}</span>}
        {stage !== 'decision' && stage !== 'preview' && <button className="quiet" onClick={finish}>{t.finish}</button>}
      </nav>}
      <main className={`screen screen-${stage}`} ref={content}><div className="screen-content" key={`${stage}-${stage === 'quiz' ? questionIndex : ''}`}>{body}</div>{status && <p className="callout" role="status">{status}</p>}</main>
    </div>
    {presenter && <aside className="presenter-panel" lang="en">
      <h2>Presenter controls</h2>
      <p>Use a fresh session for each example. The practice flow uses fictional prices and session-only events.</p>
      <label>Lesson selection<select value={mode} onChange={(event) => { clearSession(false); setMode(event.target.value as 'ai' | 'fixed'); }}><option value="ai">AI-selected</option><option value="fixed">Fixed sequence</option></select></label>
      <p>{mode === 'fixed' ? `Next lesson for a typed question: ${copy.en.topic[topics[sequence % topics.length]]}.` : 'Typed questions select lessons using the local model.'}</p>
      <button className="button secondary" onClick={() => clearSession(false)}>Fresh session</button>
      <details open><summary>Local event inspector</summary>{events.length ? <ol className="event-list">{events.map((event, index) => <li key={index}>{event.name}{event.detail && ` · ${event.detail}`}</li>)}</ol> : <p>No events yet.</p>}</details>
      <details><summary>Technical notes and glossary</summary><p>{trainingSize} bundled examples train a character 2–4 gram TF-IDF nearest-example classifier. Advice patterns run first. Low or closely tied matches offer a topic selector. Prices, labels and quiz outcomes use deterministic code.</p>
        {glossaryTerms.map((term) => <label key={term}>{term}<textarea maxLength={240} value={definitions[term]} onChange={(event) => {
          const value = event.target.value;
          setGlossary((previous) => ({ ...previous, [language]: { ...previous[language], [term]: value } }));
        }} /></label>)}
      </details>
      <a href="/">Open practice without controls</a>
    </aside>}
    {sheet && <Sheet title={sheet === 'how' ? t.how : t.why} close={t.close} onClose={() => setSheet(null)}>
      <p>{sheet === 'how' ? t.howCopy : source === 'model' && topic ? t.whyCopy[topic] : source === 'fixed' ? t.whyFixed : t.whyDirect}</p>
    </Sheet>}
  </div>;
}
