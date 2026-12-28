// Детский вид: три вкладки и большие картинки. Включает админ во вкладке «Семья».

import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { api } from "../api";
import Avatar from "../Avatar";
import FigureView from "../Figure";
import { DAY_MINUTES, fmtMinutes, isoDate } from "../format";
import { useI18n, type Lang } from "../i18n";
import "../kids.css";
import { byThing, minutesOf, targetOf, THINGS, timeInWords, type ThingId } from "../kids";
import LangPicker from "../LangPicker";
import { Picture } from "../Pictures";
import { data, refresh, useSync } from "../store";
import SyncBar from "../SyncBar";
import { ask, inTelegram } from "../telegram";
import ThemePicker from "../ThemePicker";
import { savedTheme, setTheme } from "../themes";
import { FIGURES, type User } from "../types";
import { errorText, useAsync } from "../useAsync";
import { arcs } from "../wheel";

type Tab = "day" | "wheel" | "me";
type Screen = Tab | "time" | "best" | "win";

const ICONS: Record<Tab | "back" | "go" | "check" | "plus", string> = {
  day: "M8 12a4 4 0 1 0 8 0 4 4 0 1 0-8 0M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6 7 7M17 17l1.4 1.4M5.6 18.4 7 17M17 7l1.4-1.4",
  wheel: "M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M8.5 12a3.5 3.5 0 1 0 7 0 3.5 3.5 0 1 0-7 0M12 3v5.5M4.5 17 9 14M19.5 17 15 14",
  me: "M8 8a4 4 0 1 0 8 0 4 4 0 1 0-8 0M4.5 21c0-5 3-7.5 7.5-7.5s7.5 2.5 7.5 7.5",
  back: "M15 5l-7 7 7 7",
  go: "M9 5l7 7-7 7",
  check: "M5 12.5l4.5 4.5L19 7.5",
  plus: "M12 5v14M5 12h14",
};

function Line({ icon, size = 26 }: { icon: keyof typeof ICONS; size?: number }) {
  return (
    <svg className="k-line" aria-hidden="true" width={size} height={size} viewBox="0 0 24 24">
      <path d={ICONS[icon]} />
    </svg>
  );
}

const OTHER_COLOR = "#a99bb5";

interface Props {
  me: User;
  /** не вышло сменить язык */
  problem: string;
  onPickLang: (l: Lang) => void;
  onSignOut: () => void;
}

export default function Kids({ me, problem, onPickLang, onSignOut }: Props) {
  const { t } = useI18n();
  const [screen, setScreen] = useState<Screen>("day");
  const [picked, setPicked] = useState<ThingId>("sleep");
  const [text, setText] = useState("");
  const [msg, setMsg] = useState("");
  const busy = useRef(false); // дети нажимают по два раза

  const date = isoDate(new Date());
  const { rev } = useSync();
  const day = useAsync(() => data.day(date), [date, rev]);
  const roles = useAsync(() => data.roles(), [rev]);
  const profile = useAsync(() => data.profile(), [screen === "me"]);
  const wins = useAsync(() => data.achievements(), [screen === "me"]);

  // пока тему не выбрали, показываем розовую; на общем телефоне взрослым она не остаётся
  useEffect(() => {
    if (savedTheme() === "auto") setTheme("unicorn");
    return () => setTheme(savedTheme());
  }, []);

  function open(next: Screen) {
    setMsg("");
    setText("");
    setScreen(next);
    refresh(); // время могло прийти из Челленджей или от бота
    window.scrollTo(0, 0);
  }

  /** then — куда перейти, если всё получилось. */
  async function run(action: () => Promise<unknown>, then?: Screen) {
    if (busy.current) return;
    busy.current = true;
    setMsg("");
    try {
      await action();
      if (then) open(then);
    } catch (e) {
      setMsg(errorText(t, e));
    } finally {
      busy.current = false;
    }
  }

  const words = (minutes: number) => timeInWords(t.locale, minutes);
  const ready = day.data !== null && roles.data !== null;
  const done = byThing(day.data?.segments ?? [], roles.data ?? []);
  const tracked = day.data?.tracked_minutes ?? 0;
  const highlights = day.data?.highlights ?? [];
  // день по цветам: и для полоски на «Моём дне», и для колеса
  const slices = [
    ...THINGS.map((x) => ({ key: x.id as ThingId | "other", value: minutesOf(done.get(x.id)), color: x.color })),
    { key: "other" as const, value: minutesOf(done.get("other")), color: OTHER_COLOR },
  ];

  const addBest = (value: string) =>
    run(async () => {
      await data.addHighlight(date, value);
      await day.reload();
    }, "day");

  function screenOf(): ReactNode {
    switch (screen) {
      case "day":
        return (
          <>
            <Head me={me} title={t.kids.hello(me.name)} hint={t.kids.pick} />
            {tracked > 0 && (
              <div className="k-today">
                <b>{t.kids.today(words(tracked))}</b>
                <div aria-hidden="true">
                  {slices.filter((s) => s.value > 0).map((s) => (
                    <i key={s.key} style={{ flexGrow: s.value, background: s.color }} />
                  ))}
                  <i style={{ flexGrow: Math.max(0, DAY_MINUTES - tracked) }} />
                </div>
              </div>
            )}
            <div className="k-tiles">
              {THINGS.map((x) => {
                const mine = done.get(x.id) ?? [];
                const minutes = minutesOf(mine);
                return (
                  <button
                    key={x.id}
                    className={minutes ? "k-tile done" : "k-tile"}
                    style={{ "--thing": x.color } as React.CSSProperties}
                    disabled={!ready}
                    onClick={() => {
                      setPicked(x.id);
                      open("time");
                    }}
                  >
                    <Picture name={x.id} size={72} />
                    <b>{t.kids.things[x.id]}</b>
                    {minutes > 0 && (
                      <>
                        <span className="k-sum">{words(minutes)}</span>
                        {/* из чего сложилось: 3 ч + 1 ч */}
                        {mine.length > 1 && (
                          <span className="k-time">{mine.map((s) => fmtMinutes(t, s.minutes).replaceAll(" ", "\u00a0")).join(" + ")}</span>
                        )}
                        <span className="k-check">
                          <Line icon="check" size={18} />
                        </span>
                      </>
                    )}
                  </button>
                );
              })}
            </div>
            <button className="k-best" onClick={() => open("best")} disabled={!ready}>
              <Picture name="star" size={46} />
              <span className="grow">
                <b>{t.kids.best}</b>
                <span className="k-cut">{highlights.map((h) => h.text).join(", ") || t.kids.bestLater}</span>
              </span>
              <Line icon="go" size={24} />
            </button>
          </>
        );

      case "time": {
        const thing = THINGS.find((x) => x.id === picked)!;
        const mine = done.get(picked) ?? [];
        const name = t.kids.things[picked];
        return (
          <>
            <Back onClick={() => open("day")} />
            <div className="k-title">
              <Picture name={picked} size={120} />
              <h1>{name}</h1>
              <p>{mine.length ? t.kids.already(words(minutesOf(mine))) : t.kids.howLong}</p>
            </div>
            {thing.amounts.map(([word, minutes], i) => (
              <button
                key={word}
                className="k-amount"
                onClick={() => {
                  if (tracked + minutes > DAY_MINUTES) setMsg(t.kids.noRoom);
                  else
                    void run(async () => {
                      day.setData(await data.addSegment(date, targetOf(thing, roles.data ?? [], name), minutes));
                    }, "day");
                }}
              >
                <svg aria-hidden="true" width="70" height="70" viewBox="0 0 64 64">
                  <circle className="k-ring" cx="32" cy="32" r="27" />
                  <circle className="k-fill" cx="32" cy="32" r={[7, 14, 22][i]} />
                </svg>
                <span>
                  <b>{t.kids.amounts[word]}</b>
                  <span className="k-time">{words(minutes)}</span>
                </span>
              </button>
            ))}
            {mine.length > 0 && (
              // убираем последнюю запись, а не всё: остальное могли внести не здесь
              <button
                className="k-plain"
                onClick={() =>
                  void run(async () => {
                    await data.deleteSegment(date, mine[mine.length - 1].id);
                    await day.reload();
                  }, mine.length === 1 ? "day" : undefined)
                }
              >
                {t.kids.undo}
              </button>
            )}
          </>
        );
      }

      case "wheel": {
        const rings = arcs(slices, 160, 160, 154, 90, DAY_MINUTES);
        const count = THINGS.filter((x) => done.has(x.id)).length;
        const form = new Intl.PluralRules(t.locale).select(count) as keyof typeof t.kids.colors;
        const full = Math.max(DAY_MINUTES, tracked);
        let before = 0;
        const marks = slices.flatMap(({ key, value }) => {
          const angle = ((before + value / 2) / full) * 2 * Math.PI;
          before += value;
          // в дольке меньше часа картинка не помещается, она есть ниже в списке
          return key === "other" || value < 60 ? [] : [{ key, x: 160 + 122 * Math.sin(angle), y: 160 - 122 * Math.cos(angle) }];
        });
        return (
          <>
            <Head me={me} title={t.kids.tabs.wheel} hint={t.kids.fill} />
            <svg className="k-wheel" role="img" aria-label={t.kids.wheelLabel} viewBox="0 0 320 320">
              <circle className="k-rim" cx="160" cy="160" r="122" />
              <circle className="k-empty" cx="160" cy="160" r="122" />
              {rings.map((a) => (
                <path key={a.key} d={a.path} fill={a.color} />
              ))}
              {marks.map((m) => (
                <g key={m.key}>
                  <circle cx={m.x} cy={m.y} r="17" fill="#fff" />
                  <Picture name={m.key} size={25} x={m.x - 12.5} y={m.y - 12.5} />
                </g>
              ))}
              <text x="160" y="166" className="k-count">{count}</text>
              <text x="160" y="192" className="k-colors">{t.kids.colors[form]}</text>
            </svg>
            {ready && tracked === 0 && <p className="k-center">{t.kids.grey}</p>}
            <div className="k-legend">
              {slices.filter((s) => s.value > 0).map((s) => (
                <div key={s.key} style={{ borderColor: s.color }}>
                  {s.key !== "other" && <Picture name={s.key} size={36} />}
                  <span>
                    <b>{s.key === "other" ? t.category.other : t.kids.things[s.key]}</b>
                    <span className="k-time">{words(s.value)}</span>
                  </span>
                </div>
              ))}
            </div>
          </>
        );
      }

      case "best":
        return (
          <>
            <Back onClick={() => open("day")} />
            <div className="k-title">
              <Picture name="star" size={96} />
              <h1>{t.kids.bestAsk}</h1>
              <p>{t.kids.bestHow}</p>
            </div>
            {highlights.map((h) => (
              <Row key={h.id} picture="star" text={h.text} onRemove={() => void run(async () => {
                await data.deleteHighlight(date, h.id);
                await day.reload();
              })} />
            ))}
            <div className="k-tiles three">
              {THINGS.map((x) => (
                <button key={x.id} className="k-tile small" onClick={() => void addBest(t.kids.things[x.id])}>
                  <Picture name={x.id} size={56} />
                  <b>{t.kids.things[x.id]}</b>
                </button>
              ))}
            </div>
            <Write label={t.kids.ownWords} example={t.kids.bestExample} text={text} onText={setText} onDone={(v) => void addBest(v)} />
          </>
        );

      case "win":
        return (
          <>
            <Back onClick={() => open("me")} />
            <div className="k-title">
              <Picture name="cup" size={120} />
              <h1>{t.kids.newWin}</h1>
              <p>{t.kids.winAsk}</p>
            </div>
            <Write
              label={t.kids.myWin} example={t.kids.winExample} text={text} onText={setText}
              onDone={(title) => {
                const now = new Date();
                void run(
                  () => api.addAchievement({ title, note: "", year: now.getFullYear(), month: now.getMonth() + 1 }),
                  "me",
                );
              }}
            />
          </>
        );

      case "me": {
        const figure = profile.data?.figure ?? "shadow";
        return (
          <>
            <Head me={me} title={t.kids.itsMe} hint={t.kids.fog} />
            {profile.data && (
              <>
                <svg className="k-figure" role="img" aria-label={t.kids.figure} viewBox="28 28 264 264">
                  <FigureView figure={figure} clarity={profile.data.clarity} bright />
                  <circle cx="160" cy="160" r="128" fill="none" stroke="#fff" strokeWidth="7" />
                </svg>
                <button
                  className="k-ghost k-mid"
                  onClick={() =>
                    void run(async () => {
                      const next = FIGURES[(FIGURES.indexOf(figure) + 1) % FIGURES.length];
                      profile.setData(await api.patchProfile({ figure: next }));
                    })
                  }
                >
                  {t.kids.otherFigure}
                </button>
              </>
            )}
            <h2>{t.kids.wins}</h2>
            {(profile.error || wins.error) && <p role="status">{profile.error || wins.error}</p>}
            {(wins.data ?? []).map((a) => (
              <Row key={a.id} picture="cup" text={a.title} onRemove={() => void run(async () => {
                if (!(await ask(t.achievements.confirmDelete(a.title)))) return;
                await api.deleteAchievement(a.id);
                await wins.reload();
              })} />
            ))}
            <button className="k-ghost" onClick={() => open("win")}>
              <Line icon="plus" size={24} />
              {t.kids.newWin}
            </button>
            <div className="k-settings">
              <ThemePicker />
              <LangPicker onPick={onPickLang} />
              {/* в Telegram вход происходит сам */}
              {!inTelegram && (
                <button className="link" onClick={onSignOut}>
                  {t.signOut}
                </button>
              )}
            </div>
          </>
        );
      }
    }
  }

  const tabs: Tab[] = ["day", "wheel", "me"];
  const error = msg || problem || day.error;
  return (
    <div className="kids">
      <main>
        <SyncBar family={false} />
        {screenOf()}
        {error && <p className="k-error" role="alert">{error}</p>}
      </main>
      {tabs.includes(screen as Tab) && (
        <nav>
          {tabs.map((id) => (
            <button key={id} aria-current={id === screen ? "page" : undefined} onClick={() => open(id)}>
              <Line icon={id} size={28} />
              {t.kids.tabs[id]}
            </button>
          ))}
        </nav>
      )}
    </div>
  );
}

function Head({ me, title, hint }: { me: User; title: string; hint: string }) {
  return (
    <header>
      <div className="grow">
        <h1>{title}</h1>
        <p>{hint}</p>
      </div>
      <Avatar person={me} />
    </header>
  );
}

function Back({ onClick }: { onClick: () => void }) {
  const { t } = useI18n();
  return (
    <button className="k-back" onClick={onClick} aria-label={t.kids.back}>
      <Line icon="back" size={34} />
    </button>
  );
}

function Row({ picture, text, onRemove }: { picture: "star" | "cup"; text: string; onRemove: () => void }) {
  const { t } = useI18n();
  return (
    <div className="k-row">
      <Picture name={picture} size={42} />
      <b className="grow">{text}</b>
      <button className="k-x" onClick={onRemove} aria-label={`${t.remove}: ${text}`}>
        ✕
      </button>
    </div>
  );
}

interface WriteProps {
  label: string;
  example: string;
  text: string;
  onText: (text: string) => void;
  onDone: (text: string) => void;
}

function Write({ label, example, text, onText, onDone }: WriteProps) {
  const { t } = useI18n();
  function submit(e: FormEvent) {
    e.preventDefault();
    if (text.trim()) onDone(text.trim());
  }
  return (
    <form className="k-write" onSubmit={submit}>
      <label>
        {label}
        <input value={text} onChange={(e) => onText(e.target.value)} placeholder={example} maxLength={200} />
      </label>
      <button className="k-strong" disabled={!text.trim()}>
        <Line icon="check" size={28} />
        {t.kids.done}
      </button>
    </form>
  );
}
