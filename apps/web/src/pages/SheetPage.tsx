import { useState } from "react";
import { api } from "../api";
import { DAY_MINUTES, fmtMinutes, isoDate, percent } from "../format";
import { useI18n } from "../i18n";
import { idealRows, idealTotal, roleColors, weeks, type IdealRow, type Week } from "../sheet";
import { itemShare } from "../skills";
import { inTelegram } from "../telegram";
import { CATEGORY_COLOR, type ProfileSkill, type Sheet, type SheetPeriod } from "../types";
import { useAsync } from "../useAsync";
import { arcs, noRoleColor } from "../wheel";

const PERIODS: SheetPeriod[] = ["month", "12weeks", "year"];

/** Лист А4 «с высоты птичьего полёта». В PDF его сохраняет сам браузер из окна печати. */
export default function SheetPage({ onBack, onOpenRoles }: { onBack: () => void; onOpenRoles: () => void }) {
  const { t } = useI18n();
  const [period, setPeriod] = useState<SheetPeriod>("12weeks");
  const { data: s, error } = useAsync(() => api.sheet(period, isoDate(new Date())), [period]);

  function print() {
    // имя файла PDF браузер берёт из заголовка страницы
    const title = document.title;
    document.title = `${t.appName} ${s?.name ?? ""} ${isoDate(new Date())}`;
    window.addEventListener("afterprint", () => (document.title = title), { once: true });
    window.print();
  }

  return (
    <section className="stack">
      <div className="row between no-print">
        <button className="link" onClick={onBack}>
          ← {t.tabs.wheel}
        </button>
        <div className="seg">
          {PERIODS.map((p) => (
            <button key={p} className={p === period ? "active" : ""} onClick={() => setPeriod(p)}>
              {t.sheet.period[p]}
            </button>
          ))}
        </div>
        {!inTelegram && (
          <button className="primary" onClick={print} disabled={!s}>
            {t.sheet.print}
          </button>
        )}
      </div>
      {/* внутри Telegram окна печати нет */}
      {inTelegram && <p className="muted small">{t.sheet.printInBrowser(location.host)}</p>}
      {error && <div className="error">{error}</div>}
      {s && <Page sheet={s} onOpenRoles={onOpenRoles} />}
    </section>
  );
}

function useDates() {
  const { t } = useI18n();
  const at = (iso: string) => new Date(`${iso}T12:00:00`);
  return {
    full: (iso: string) => at(iso).toLocaleDateString(t.locale, { day: "numeric", month: "short", year: "numeric" }),
    short: (iso: string) => at(iso).toLocaleDateString(t.locale, { day: "numeric", month: "short" }),
    weekday: (iso: string) => at(iso).toLocaleDateString(t.locale, { weekday: "short" }),
    day: (iso: string) => String(at(iso).getDate()),
  };
}

function Page({ sheet: s, onOpenRoles }: { sheet: Sheet; onOpenRoles: () => void }) {
  const { t } = useI18n();
  const date = useDates();
  const rows = idealRows(t, s);
  const grid = weeks(s, isoDate(new Date()));
  const ring = arcs(
    rows.map((r) => ({ key: r.key, value: r.minutes, color: r.color })),
    100, 100, 96, 60, s.wheel.counted_days * DAY_MINUTES,
  );
  return (
    <article className="card sheet">
      <header>
        <h2>{s.name}</h2>
        <span className="muted small">
          {date.full(s.wheel.start)} – {date.full(s.wheel.end)}
        </span>
      </header>

      <div className="sheet-top">
        <svg viewBox="0 0 200 200" role="img" aria-label={t.wheel.label}>
          <circle cx="100" cy="100" r="78" fill="none" stroke="var(--line)" strokeWidth="36" />
          {ring.map((a) => (
            <path key={a.key} d={a.path} style={{ fill: a.color }} className="arc" />
          ))}
          <text x="100" y="98" textAnchor="middle" className="svg-big">
            {Math.round(s.wheel.tracked_minutes / 60)} {t.hours}
          </text>
          <text x="100" y="116" textAnchor="middle" className="svg-small">
            {t.sheet.days(s.wheel.counted_days)}
          </text>
        </svg>
        <Ideal rows={rows} total={idealTotal(s.roles)} onOpenRoles={onOpenRoles} />
      </div>

      <Weeks grid={grid} sheet={s} />

      <section>
        <h3>{t.profile.skills}</h3>
        {s.skills.length ? <Skills skills={s.skills} /> : <p className="muted small">{t.profile.noSkills}</p>}
      </section>
    </article>
  );
}

function Ideal({ rows, total, onOpenRoles }: { rows: IdealRow[]; total: number; onOpenRoles: () => void }) {
  const { t } = useI18n();
  const set = rows.some((r) => r.ideal !== null);
  // самая длинная полоса занимает всю ширину
  const max = Math.max(0.01, ...rows.map((r) => Math.max(r.share, r.ideal ?? 0)));
  return (
    <div className="ideal">
      <div className="ideal-row muted small">
        <span className="grow" />
        <span>{t.sheet.fact}</span>
        <span>{t.sheet.ideal}</span>
      </div>
      {rows.map((r) => (
        <div key={r.key} className="ideal-row">
          <span className="dot" style={{ background: r.color }} />
          <span className="grow">{r.name}</span>
          <b>{percent(r.share)}</b>
          <span className="muted">{r.ideal === null ? "–" : percent(r.ideal)}</span>
          <div className="ideal-bar">
            <span style={{ width: `${(r.share / max) * 100}%`, background: r.color }} />
            {r.ideal !== null && <i style={{ left: `${(r.ideal / max) * 100}%` }} />}
          </div>
        </div>
      ))}
      {set ? (
        <p className="hint">{total > 100 ? t.roles.idealOver(String(total)) : t.sheet.mark}</p>
      ) : (
        <button className="link no-print" onClick={onOpenRoles}>
          {t.sheet.setIdeal}
        </button>
      )}
    </div>
  );
}

function Weeks({ grid, sheet: s }: { grid: Week[]; sheet: Sheet }) {
  const { t } = useI18n();
  const date = useDates();
  const colors = roleColors(s.roles);
  const names = new Map(s.roles.map((r) => [r.id, r.name]));
  type Time = Sheet["days"][number]["time"][number];
  const name = (x: Time) => (x.category ? t.wheel.withoutRole(t.category[x.category]) : names.get(x.role_id!));
  const color = (x: Time) => (x.category ? noRoleColor(x.category) : colors.get(x.role_id!));
  return (
    <section>
      <h3>{t.sheet.weeks}</h3>
      <div className="week week-head muted" aria-hidden="true">
        <span />
        <div className="week-days">
          {grid[0].days.map((d) => (
            <span key={d.day}>{date.weekday(d.day)}</span>
          ))}
        </div>
        <span>{t.day.highlights}</span>
      </div>
      {grid.map((w) => (
        <div key={w.start} className="week">
          <span className="muted week-start">{date.short(w.start)}</span>
          <div className="week-days">
            {w.days.map((d) => {
              const text = d.time.map((x) => `${name(x)}: ${fmtMinutes(t, x.minutes)}`);
              const label = [date.short(d.day), ...text].join(", ");
              return (
                <div key={d.day} className={d.future ? "strip future" : "strip"} role="img" aria-label={label} title={label}>
                  {d.time.map((x) => (
                    <span
                      key={x.role_id ?? x.category}
                      style={{ width: `${(x.minutes / DAY_MINUTES) * 100}%`, background: color(x) }}
                    />
                  ))}
                </div>
              );
            })}
          </div>
          <span className="events">
            {w.days.flatMap((d) =>
              d.highlights.map((h, n) => (
                <span key={`${d.day}-${n}`}>
                  <b>{date.day(d.day)}</b> {h}{" "}
                </span>
              )),
            )}
          </span>
        </div>
      ))}
    </section>
  );
}

function Skills({ skills }: { skills: ProfileSkill[] }) {
  const { t } = useI18n();
  return (
    <ul className="sheet-skills">
      {skills.map((k) => (
        <li key={k.test_id}>
          <span className="skill-mark" style={{ background: CATEGORY_COLOR[k.category] }} />
          <span className="grow">
            {k.title}
            <span className="hint">
              {k.test_title} · {k.status === "proven" ? t.tests.proven : t.tests.claimed}
            </span>
          </span>
          <span className="share">{itemShare(t, k)}</span>
        </li>
      ))}
    </ul>
  );
}
