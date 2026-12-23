import { Localized, translate } from "./locale";
import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { X, Info, type LucideIcon } from "lucide-react";

import { useWorkspace } from "./api";
import type { Demo, Profile } from "./demo";

export const Context = createContext<
  Demo & {
    update: (d: Partial<Demo>, msg?: string) => Promise<boolean>;
    edit: () => void;
  }
>(null!);
export const useDemo = () => useContext(Context);
export function Card({
  title,
  children,
  extra,
}: {
  title?: string;
  children: ReactNode;
  extra?: ReactNode;
}) {
  return (
    <section className="card">
      {title && (
        <div className="row mb-4">
          <h2><Localized>{title}</Localized></h2>
          <Localized>{extra}</Localized>
        </div>
      )}
      <Localized>{children}</Localized>
    </section>
  );
}
export function Note({ children }: { children: ReactNode }) {
  return (
    <div className="note">
      <Info size={17} />
      <span><Localized>{children}</Localized></span>
    </div>
  );
}
export function Modal({
  title,
  close,
  children,
  drawer = false,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
  drawer?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog
      className={drawer ? "drawer" : ""}
      aria-label={title}
      ref={ref}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div className="p-5 sm:p-7">
        <div className="row mb-5">
          <h2><Localized>{title}</Localized></h2>
          <button aria-label={translate("Close")} onClick={close}>
            <X size={19} />
          </button>
        </div>
        <Localized>{children}</Localized>
      </div>
    </dialog>
  );
}
export function Field({
  label,
  value,
  on,
  min = 0,
  max = 99999999,
  step = 1,
}: {
  label: string;
  value: number;
  on: (n: number) => void;
  min?: number;
  max?: number;
  step?: number;
}) {
  return (
    <label>
      <Localized>{label}</Localized>
      <input
        type="number"
        required
        min={min}
        max={max}
        step={step}
        value={Number.isFinite(value) ? value : ""}
        onChange={(e) => on(e.target.valueAsNumber)}
      />
    </label>
  );
}
export const fields = {
  income: "Monthly income",
  essential: "Essential expenses",
  extra: "Discretionary expenses",
  debt: "Monthly debt payments",
  savings: "Emergency savings",
  target: "Goal target",
  months: "Goal horizon (months)",
};
export function ProfileFields({
  p,
  set,
  compact = false,
}: {
  p: Profile;
  set: (p: Profile) => void;
  compact?: boolean;
}) {
  return (
    <>
      {(Object.keys(fields) as (keyof typeof fields)[])
        .filter((k) => !compact || !["target", "months"].includes(k))
        .map((k) => (
          <Field
            key={k}
            label={fields[k] + (k === "months" ? "" : " (₹)")}
            value={p[k]}
            on={(v) => set({ ...p, [k]: v })}
            min={["income", "target", "months"].includes(k) ? 1 : 0}
            max={k === "months" ? 600 : undefined}
          />
        ))}
    </>
  );
}
export function Editor({
  close,
  reset,
  title = "Edit profile",
}: {
  close: () => void;
  reset: () => void;
  title?: string;
}) {
  const { demo, busy } = useWorkspace();
  const { p, update } = useDemo(),
    [draft, set] = useState(p);
  return (
    <Modal title={translate(title)} close={close}>
      <p><Localized>{demo ? "Use sample details only." : ""}</Localized><Localized>{" Expenses are monthly."}</Localized></p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void update({ p: draft }, "Profile saved").then(
            (ok) => ok && close(),
          );
        }}
      >
        <div className="fields my-5">
          {(["name", "goal"] as const).map((k) => (
            <label key={k}>
              <Localized>{k === "name" ? "Full name" : "Financial goal"}</Localized>
              <input
                required
                maxLength={40}
                pattern=".*\S.*"
                value={draft[k]}
                onChange={(e) => set({ ...draft, [k]: e.target.value })}
              />
            </label>
          ))}
          <ProfileFields p={draft} set={set} />
          {!demo && (
            <label className="check">
              <input
                type="checkbox"
                checked={draft.consent}
                onChange={(e) => set({ ...draft, consent: e.target.checked })}
              /><Localized>{"Allow transaction analysis in chat "}</Localized></label>
          )}
          <label><Localized>{"Income stability "}</Localized><select
              value={draft.stability}
              onChange={(e) => set({ ...draft, stability: e.target.value })}
            >
              <option>Stable</option>
              <option>Variable</option>
              <option>Uncertain</option>
            </select>
          </label>
        </div>
        <div className="row">
          <button hidden={!demo} type="button" className="link" onClick={reset}><Localized>{"Reset demo profile "}</Localized></button>
          <button disabled={busy} className="primary"><Localized>{"Save changes "}</Localized></button>
        </div>
      </form>
    </Modal>
  );
}
export function Stats({
  items,
}: {
  items: [string, string, string?, LucideIcon?][];
}) {
  return (
    <div className="stats">
      {items.map(([k, v, h, Icon], i) => (
        <Card key={k}>
          <div className="statLabel">
            {Icon && (
              <span
                className={"icon " + ["blue", "violet", "green", "cyan"][i]}
              >
                <Icon size={18} />
              </span>
            )}
            <Localized>{k}</Localized>
          </div>
          <strong><Localized>{v}</Localized></strong>
          {h && <p><Localized>{h}</Localized></p>}
        </Card>
      ))}
    </div>
  );
}
