import { useState } from 'react';
import { Brand, Icon } from './ui.tsx';

const sources = [
  ['SEBI Investor Survey 2025, chapter 6, p. 40', 'https://www.sebi.gov.in/sebi_data/commondocs/jan-2026/Investor%20Survey%202025%20Main%20Report.pdf#page=40'],
  ['Paytm operating metrics, September 2026', 'https://paytm.com/document/ir/financial-results/fy2026-27/Paytm_Q2-FY-27--INR.pdf#page=1'],
  ['Paytm Money terms, BSE StAR MF', 'https://www.paytmmoney.com/stocks/policies/terms'],
  ['SEBI Investor, investment advisers', 'https://investor.sebi.gov.in/investment_advisor.html'],
] as const;

export function Pitch() {
  const [team, setTeam] = useState('');
  const [members, setMembers] = useState('');
  return <main className="pitch-page">
    <nav className="pitch-toolbar"><a className="quiet" href="/"><Icon name="back" />Back to practice</a><button className="button primary" onClick={() => window.print()}>Print / Save PDF</button></nav>
    <article className="pitch-paper">
      <header className="pitch-header"><Brand /><p>Theme 5 · Investments and Wealth</p></header>
      <h1>Rehearse a first investment with ₹100 of practice money</h1>
      <div className="pitch-sections">
        <section><h2>1. Team and theme</h2><p><strong>Theme 5 · Investments and Wealth.</strong> Pehla Kadam is a multilingual practice flow for first-time savers.</p>
          <div className="team-fields"><label>Team name<input maxLength={64} placeholder="Team name" value={team} onChange={(event) => setTeam(event.target.value)} /><span>{team.trim() || '[Team name]'}</span></label><label>Members<input maxLength={180} placeholder="Member names" value={members} onChange={(event) => setMembers(event.target.value)} /><span>{members.trim() || '[Members]'}</span></label></div>
        </section>
        <section><h2>2. Customer and problem</h2><p>Indian adults who save in fixed deposits or gold and have never invested in securities may worry about losing money. A list of funds gives them options but leaves them guessing what a loss would look like.</p></section>
        <section><h2>3. Product and AI</h2><p>A saver watches their fictional ₹100 fall to ₹90 and rewinds to see that all ten units stayed. A question in English, Hindi or Hinglish selects a visual lesson through a local classifier. Two checks test understanding before the saver chooses to practise again, leave or preview setup.</p></section>
        <section><h2>4. Market and capture</h2><p><strong>Reported.</strong> SEBI found 53.5% of Indian households were aware of securities products and did not invest [1]. Paytm reported 8.5 crore average monthly transacting users for the quarter ended September 2026 [2]. The figures describe different populations.</p><p><strong>18-month assumptions and targets.</strong> Assume 10% of Paytm users fit the segment (85 lakh). Target 2% of that segment completing and passing the lesson (1.7 lakh). If 10% of completers later fund a first investment through an approved route, that is 17,000 people (0.2% of the assumed segment). Count funded investments after execution. Preview clicks are measured separately.</p></section>
        <section><h2>5. Why Paytm</h2><p>An optional learning tile in a familiar payments app could reach savers before they search for a broker. Paytm Money describes a BSE StAR MF execution route [3]. This independent prototype has no live integration.</p></section>
        <section><h2>6. Regulatory and partner route</h2><p>Keep the prototype educational. Propose Paytm Money for future KYC and execution, subject to legal, privacy, content and partner review before a live pilot. Do the examples, content and handoff require further approvals? Would personal advice require a SEBI-registered adviser [4]?</p></section>
        <section><h2>7. First pilot</h2><p><strong>Proposed 45-day randomised test.</strong> Assign 2,000 consenting first-time users equally to AI-led and fixed lessons. Enrol by day 38 for seven days of follow-up. Both arms share the visual experiment, quiz and exit options.</p><p><strong>Primary metric.</strong> Users who answer both questions correctly on the first try and voluntarily open the setup preview within seven days, divided by all assigned to that arm. Proceed only if AI improves this metric by at least 5 percentage points and the first-try pass rate across all assigned users holds or rises. Otherwise stop and revise. Report counts and uncertainty.</p></section>
        <section><h2>8. What we need</h2><p>Proposed ₹5 lakh pilot budget, two engineers, one designer, part-time language, analytics and compliance reviewers, an opt-in Paytm placement, anonymised event counts, reviewed learning content and a Paytm Money sandbox.</p></section>
      </div>
      <footer className="pitch-sources"><h3>Sources</h3><ol>{sources.map(([label, url]) => <li key={url}><a href={url}>{label}</a></li>)}</ol></footer>
    </article>
  </main>;
}
