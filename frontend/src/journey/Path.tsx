import { Localized, translate } from "../locale";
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
        <h2><Localized>{"Your first step towards understanding investing."}</Localized></h2>
        <p><Localized>{"Learn how different ways of saving and investing work, explore risks, and practise with virtual money. "}</Localized></p>
        <div className="actions">
          <Link className="pathPrimary" to="/learn-investing"><Localized>{"Start learning "}</Localized><ArrowRight size={17} />
          </Link>
          <Link className="pathSecondary" to="/compare-options"><Localized>{"Compare FD, gold and mutual funds "}</Localized></Link>
        </div>
        <Link className="deepLink" to="/shadow-investment">
          <Coins size={17} /><Localized>{"Try with virtual money "}</Localized><ArrowUpRight size={15} />
        </Link>
      </div>
      <ol aria-label={translate("Your learning journey")}>
        {steps.map(([Icon, label, to], i) => (
          <li key={label}>
            <Link to={to}>
              <span className="icon blue">
                <Icon size={19} />
              </span>
              <span>
                <small><Localized>{"Step "}</Localized><Localized>{i + 1}</Localized></small>
                <Localized>{label}</Localized>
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
        <h2><Localized>{"Choose your next step"}</Localized></h2>
        <p><Localized>{"It’s fine to keep saving or take more time. No investment is required. "}</Localized></p>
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
              <b><Localized>{label}</Localized></b>
              <small><Localized>{desc}</Localized></small>
            </span>
            <ArrowUpRight size={16} />
          </Link>
        ))}
      </div>
      <p><Localized>{"For guidance about your own investments, you can speak with a"}</Localized><Localized>{" "}</Localized>
        <a
          href="https://investor.sebi.gov.in/investment_advisor.html"
          target="_blank"
          rel="noreferrer"
        ><Localized>{"SEBI-registered investment adviser "}</Localized></a>
        .
      </p>
    </section>
  );
}
export function Continue({ to, label }: { to: string; label: string }) {
  return (
    <div className="actions pathContinue">
      <Link className="pathPrimary" to={to}>
        <Localized>{label}</Localized>
        <ArrowRight size={16} />
      </Link>
      <Link className="deepLink" to="/financial-readiness#next-steps"><Localized>{"Choose another next step "}</Localized><ArrowUpRight size={16} />
      </Link>
    </div>
  );
}
