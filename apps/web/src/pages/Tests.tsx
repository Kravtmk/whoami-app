import { useState, type ReactNode } from "react";
import { api } from "../api";
import { useI18n } from "../i18n";
import { byGroup, canShare, groupSummary, itemShare, resultLines } from "../skills";
import { CATEGORY_COLOR, type SkillItem, type SkillStatus, type SkillTest } from "../types";
import { errorText, useAsync } from "../useAsync";

function buttons(kind: SkillTest["kind"], i: SkillItem): SkillStatus[] {
  // выбор другой группы сам снимает прежний; «ни разу» проверять незачем
  if (i.pick) return i.reach === null ? ["claimed"] : ["claimed", "proven"];
  return kind === "ladder" ? ["no", "claimed", "proven"] : ["no", "claimed"];
}

/** В длинном тесте подгруппы свёрнуты, иначе до нужной долго листать. */
const EXPANDED_UP_TO = 20;

export default function Tests() {
  const { t } = useI18n();
  const { data: tests, setData, error } = useAsync(() => api.tests(), []);
  const [openId, setOpenId] = useState<string | null>(null);
  const [msg, setMsg] = useState("");
  const open = tests?.find((x) => x.id === openId);

  async function answer(test: SkillTest, item: SkillItem, status: SkillStatus) {
    setMsg("");
    try {
      // повторное нажатие убирает ответ
      const upd = await api.answerTest(test.id, item.id, item.status === status ? null : status);
      setData((prev) => (prev ?? []).map((x) => (x.id === upd.id ? upd : x)));
    } catch (e) {
      setMsg(errorText(t, e));
    }
  }

  function show(id: string | null) {
    setOpenId(id);
    setMsg("");
  }

  const claimedText = { ladder: t.tests.can, checklist: t.tests.yes, choice: t.tests.mine };

  if (open)
    return (
      <section className="stack">
        <button className="link back" onClick={() => show(null)}>
          ← {t.tests.all}
        </button>
        <h2>{open.title}</h2>
        {open.about && <p className="muted small">{open.about}</p>}
        <div className="card">
          <Result test={open} />
          {byGroup(open.items).map((g, n) => (
            <Group key={n} name={g.name} items={g.items} kind={open.kind} expanded={open.items.length <= EXPANDED_UP_TO}>
              <ul className="list skills">
                {g.items.map((i) => (
                  <li key={i.id}>
                    <div className="grow">
                      <div className="row between">
                        <span>{i.title}</span>
                        <span className="share">{itemShare(t, i)}</span>
                      </div>
                      {i.share !== null && (
                        <div className="share-bar">
                          <span style={{ width: `${i.share}%`, background: CATEGORY_COLOR[open.category] }} />
                        </div>
                      )}
                      <span className="hint">
                        {i.source ? (
                          <a href={i.source.url} target="_blank" rel="noreferrer">
                            {i.source.label}
                          </a>
                        ) : i.share === null ? (
                          t.tests.unknownShare
                        ) : (
                          t.tests.estimate
                        )}
                        {i.note && `. ${i.note}`}
                        {i.reach !== null && `. ${t.tests.atLeast(canShare(t, i) ?? "")}`}
                      </span>
                    </div>
                    <div className="seg small" role="group" aria-label={i.title}>
                      {buttons(open.kind, i).map((s) => (
                        <button
                          key={s}
                          className={i.status === s ? "active" : ""}
                          aria-pressed={i.status === s}
                          onClick={() => void answer(open, i, s)}
                        >
                          {s === "no" ? t.tests.no : s === "proven" ? t.tests.proven : claimedText[i.pick ? "choice" : open.kind]}
                        </button>
                      ))}
                    </div>
                  </li>
                ))}
              </ul>
            </Group>
          ))}
          {msg && <div className="error">{msg}</div>}
        </div>
      </section>
    );

  return (
    <section className="stack">
      <h2>{t.tabs.tests}</h2>
      <p className="muted small">
        {t.tests.about}
      </p>
      {error && <div className="error">{error}</div>}
      {(tests ?? []).map((test) => (
        <button key={test.id} className="card test-card" onClick={() => show(test.id)}>
          <span className="row between">
            <strong>{test.title}</strong>
            <span className="badge">{t.category[test.category]}</span>
          </span>
          <Result test={test} />
        </button>
      ))}
    </section>
  );
}

function Result({ test }: { test: SkillTest }) {
  const { t } = useI18n();
  const lines = resultLines(t, test);
  if (!lines.length) return <span className="muted small">{t.tests.noAnswers}</span>;
  return (
    <span className="stack-tight">
      {lines.map((l) => (
        <span key={l.label} className="result">
          <span className="muted small">{l.label}: </span>
          {l.text}
          {l.share !== null && <b> · {test.kind === "choice" ? t.tests.haveIt(l.share) : t.tests.canDo(l.share)}</b>}
        </span>
      ))}
    </span>
  );
}

interface GroupProps {
  name: string;
  items: SkillItem[];
  kind: SkillTest["kind"];
  expanded: boolean;
  children: ReactNode;
}

function Group({ name, items, kind, expanded, children }: GroupProps) {
  const { t } = useI18n();
  if (!name) return <>{children}</>;
  const { text, share } = groupSummary(t, kind, items);
  return (
    <details className="skill-group" open={expanded}>
      <summary>
        <span className="grow">
          <strong>{name}</strong>
          <span className="hint">{text}</span>
        </span>
        <span className="share">{share}</span>
      </summary>
      {children}
    </details>
  );
}
