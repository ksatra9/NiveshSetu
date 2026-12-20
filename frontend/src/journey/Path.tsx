import { Link } from "react-router-dom";
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Scale,
  Layers,
  Compass,
  Coins,
  LifeBuoy,
  GraduationCap,
  MessageCircleQuestion,
} from "lucide-react";

const steps = [
  [BookOpen, "Learn the basics", "/learn-investing"],
  [Scale, "Compare your options", "/compare-options"],
  [Layers, "Try a scenario", "/digital-twin"],
  [Compass, "Choose your next step", "/financial-readiness#next-steps"],
] as const;

export function Welcome() {
  return (
    <section className="startPanel">
      <div className="pathHero">
        <h2>Your first step towards understanding investing.</h2>
        <p>
          Learn how different ways of saving and investing work, explore risks,
          and practise with virtual money.
        </p>
        <div className="actions">
          <Link className="pathPrimary" to="/learn-investing">
            Start learning <ArrowRight size={17} />
          </Link>
          <Link className="pathSecondary" to="/compare-options">
            Compare FD, gold and mutual funds
          </Link>
        </div>
        <Link className="deepLink" to="/shadow-investment">
          <Coins size={17} />
          Try with virtual money <ArrowUpRight size={15} />
        </Link>
      </div>
      <ol aria-label="Your learning journey">
        {steps.map(([Icon, label, to], i) => (
          <li key={label}>
            <Link to={to}>
              <span className="icon blue">
                <Icon size={19} />
              </span>
              <span>
                <small>Step {i + 1}</small>
                {label}
              </span>
            </Link>
          </li>
        ))}
      </ol>
    </section>
  );
}
export function NextSteps() {
  return (
    <section id="next-steps" className="stack">
      <div>
        <h2>Choose your next step</h2>
        <p>
          It’s fine to keep saving or take more time. No investment is required.
        </p>
      </div>
      <div className="quickGrid">
        {(
          [
            [
              GraduationCap,
              "Keep learning",
              "Review the basics or try the quiz.",
              "/learn-investing",
            ],
            [
              LifeBuoy,
              "Plan for an emergency",
              "See how long your cash could last.",
              "/digital-twin",
            ],
            [
              MessageCircleQuestion,
              "Ask a question",
              "Explore prepared answers at your pace.",
              "/ai-companion",
            ],
          ] as const
        ).map(([Icon, label, desc, to]) => (
          <Link className="card stepLink" to={to} key={label}>
            <Icon size={20} />
            <span>
              <b>{label}</b>
              <small>{desc}</small>
            </span>
            <ArrowUpRight size={16} />
          </Link>
        ))}
      </div>
      <p>
        For guidance about your own investments, you can speak with a{" "}
        <a
          href="https://investor.sebi.gov.in/investment_advisor.html"
          target="_blank"
          rel="noreferrer"
        >
          SEBI-registered investment adviser
        </a>
        .
      </p>
    </section>
  );
}
export function Continue({ to, label }: { to: string; label: string }) {
  return (
    <div className="actions pathContinue">
      <Link className="pathPrimary" to={to}>
        {label}
        <ArrowRight size={16} />
      </Link>
      <Link className="deepLink" to="/financial-readiness#next-steps">
        Choose another next step <ArrowUpRight size={16} />
      </Link>
    </div>
  );
}
