import { useState } from "react";
import { api } from "../api";
import FigureView from "../Figure";
import { DAY_MINUTES, isoDate, percent } from "../format";
import { useI18n } from "../i18n";
import RoleRing from "../RoleRing";
import { byTest, itemShare } from "../skills";
import { CATEGORY_COLOR, FIGURES, type Figure, type Period, type Profile as ProfileData, type ProfileSkill, type User } from "../types";
import { errorText, useAsync } from "../useAsync";
import { byRoles, noRoleItems, restItem } from "../wheel";
import AvatarEditor from "./AvatarEditor";
import ClearCard from "./ClearCard";

// один день для вопроса «кто я» слишком мало
const PERIODS: Period[] = ["week", "month", "year"];

interface Props {
  person: User;
  userId?: number;
  /** своя аватарка изменилась */
  onPerson: (user: User) => void;
  onOpenTests: () => void;
}

export default function Profile({ person, userId, onPerson, onOpenTests }: Props) {
  const { t } = useI18n();
  const own = userId === undefined;
  const [period, setPeriod] = useState<Period>("month");
  const { data: p, setData, error, reload } = useAsync(() => api.profile(userId), [userId]);
  const { data: w, error: wheelError, reload: reloadWheel } = useAsync(
    () => api.wheel(period, isoDate(new Date()), userId),
    [period, userId],
  );
  const [msg, setMsg] = useState("");
  const [saving, setSaving] = useState(false);

  async function save(body: { figure?: Figure; skills_shared?: boolean }) {
    setMsg("");
    setSaving(true);
    try {
      setData(await api.patchProfile(body));
    } catch (e) {
      setMsg(errorText(t, e));
    } finally {
      setSaving(false);
    }
  }

  const items = w ? [...byRoles(w.roles).filter((i) => !i.sleeping), ...noRoleItems(t, w)] : [];
  const rest = w && items.length ? restItem(t, w) : null;
  if (rest) items.push(rest);

  if (!p) return error ? <div className="error">{error}</div> : <div className="muted">{t.loading}</div>;

  return (
    <section className="stack">
      <AvatarEditor person={person} onSaved={own ? onPerson : undefined} />
      <div className="row between">
        <div className="seg">
          {PERIODS.map((x) => (
            <button key={x} className={x === period ? "active" : ""} onClick={() => setPeriod(x)}>
              {t.wheel.period[x]}
            </button>
          ))}
        </div>
      </div>
      {(error || wheelError) && <div className="error">{error || wheelError}</div>}

      <div className="profile">
        <div className="card person">
          <RoleRing
            items={items}
            full={(w?.counted_days ?? 0) * DAY_MINUTES}
            label={t.profile.label(p.name)}
          >
            <g transform="translate(160 160) scale(0.77) translate(-160 -160)">
              <FigureView figure={p.figure} clarity={p.clarity} />
            </g>
          </RoleRing>
          {items.length > 0 && (
            <details className="ring-more">
              <summary>{t.profile.all(items.length)}</summary>
              <ul>
                {items.map((i) => (
                  <li key={i.key}>
                    <span className="dot" style={{ background: i.color }} />
                    <span className="ring-emoji" aria-hidden="true">{i.emoji}</span>
                    <span className="grow">{i.name}</span>
                    <b>{percent(i.share)}</b>
                  </li>
                ))}
              </ul>
            </details>
          )}
          {w && items.length === 0 && <p className="muted small">{t.profile.noTime}</p>}
          {own && p.clarity < 1 && <p className="muted small">{t.profile.haze}</p>}
        </div>

        <div className="card">
          <h3>{t.profile.skills}</h3>
          <Skills profile={p} own={own} onOpenTests={onOpenTests} />
        </div>
      </div>

      {own && (
        <div className="card stack">
          <h3>{t.profile.figure}</h3>
          <div className="figures" role="group" aria-label={t.profile.figure}>
            {FIGURES.map((f) => (
              <button
                key={f}
                className={f === p.figure ? "figure-pick active" : "figure-pick"}
                aria-pressed={f === p.figure}
                disabled={saving}
                onClick={() => void save({ figure: f })}
              >
                <svg viewBox="32 32 256 256" aria-hidden="true">
                  <FigureView figure={f} clarity={1} />
                </svg>
                {t.profile.figures[f]}
              </button>
            ))}
          </div>
          <label className="row">
            <input
              type="checkbox"
              checked={p.skills_shared}
              disabled={saving}
              onChange={(e) => void save({ skills_shared: e.target.checked })}
            />
            <span>
              {t.profile.share}
              <span className="hint">{t.profile.shareHint}</span>
            </span>
          </label>
          {msg && <div className="error">{msg}</div>}
        </div>
      )}
      {own && <ClearCard onCleared={() => void Promise.all([reload(), reloadWheel()])} />}
    </section>
  );
}

function Skills({ profile, own, onOpenTests }: { profile: ProfileData; own: boolean; onOpenTests: () => void }) {
  const { t } = useI18n();
  if (!profile.skills) return <p className="muted small">{t.profile.closed(profile.name)}</p>;
  if (!profile.skills.length)
    return (
      <>
        <p className="muted small">{own ? t.profile.noSkills : t.profile.noSkillsOther}</p>
        {own && (
          <button className="link" onClick={onOpenTests}>
            {t.profile.toTests}
          </button>
        )}
      </>
    );
  return (
    <>
      {byTest(profile.skills).map((skills) => (
        <TestSkills key={skills[0].test_id} skills={skills} />
      ))}
      <p className="hint">{t.profile.best}</p>
    </>
  );
}

/** Сколько результатов теста видно сразу. */
const SHORT = 5;

function TestSkills({ skills }: { skills: ProfileSkill[] }) {
  const { t } = useI18n();
  const [all, setAll] = useState(false);
  const { test_title: title, category } = skills[0];
  return (
    <div className="test-skills">
      <span className="skill-mark" style={{ background: CATEGORY_COLOR[category] }} />
      <div className="grow">
        <h4>{title}</h4>
        <ul>
          {(all ? skills : skills.slice(0, SHORT)).map((s) => {
            const hint = [s.group, s.status === "proven" ? "" : t.tests.claimed].filter(Boolean).join(" · ");
            return (
              <li key={s.item_id} className={s.status === "proven" ? "skill" : "skill pale"}>
                <span className="grow">
                  {s.title}
                  {hint && <span className="hint">{hint}</span>}
                </span>
                <span className="share">{itemShare(t, s)}</span>
              </li>
            );
          })}
        </ul>
        {skills.length > SHORT && (
          <button className="link small" aria-expanded={all} onClick={() => setAll(!all)}>
            {all ? t.profile.showLess : t.profile.showAll(skills.length)}
          </button>
        )}
      </div>
    </div>
  );
}
