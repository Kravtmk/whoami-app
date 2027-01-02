// Типы ответов API (см. apps/api/app/schemas.py).

import type { Lang } from "./i18n";

export type RoleStatus = "on" | "paused" | "off";
export type RoleCategory = "work" | "growth" | "life" | "body" | "sleep" | "leisure" | "home" | "other";
export type Period = "day" | "week" | "month" | "year";

export interface User {
  id: number;
  name: string;
  login: string;
  timezone: string;
  language: Lang;
  is_admin: boolean;
  household_id: number;
  telegram_linked: boolean;
  /** детский вид; в сессиях, сохранённых до 0.12, поля нет */
  kids_view?: boolean;
  /** когда поставили аватарку; null — её нет */
  avatar_at: string | null;
}

export interface Household {
  id: number;
  name: string;
  members: User[];
}

export interface Role {
  id: number;
  name: string;
  category: RoleCategory;
  status: RoleStatus;
  color: string | null;
  /** null — эмодзи подбирает emoji.ts; в копиях, сохранённых до 0.14, поля нет */
  emoji?: string | null;
  sort: number;
  /** желаемая доля суток в %, видна только себе */
  ideal: number | null;
}

export interface Segment {
  id: number;
  role_id: number | null;
  role_name: string | null;
  /** только у записей без роли; в копиях, сохранённых до 0.11, поля нет */
  category?: RoleCategory | null;
  minutes: number;
  /** во сколько начал, в минутах от полуночи; null — неизвестно, в копиях до 0.17 поля нет */
  start_min?: number | null;
  note: string | null;
  source: "web" | "bot" | "api";
  client_id?: string | null;
}

/** На что записать время: на роль или, если подходящей нет, просто на категорию. note — что именно делал. */
export type Target = ({ roleId: number } | { category: RoleCategory }) & { note?: string };

/** Событие календаря: план. Фактом его делает ответ человека. */
export interface PlanEvent {
  id: number;
  day: string;
  title: string;
  start_min: number;
  /** до 1440 включительно */
  end_min: number;
  /** роль отрезка, а пока его нет — догадка по названию */
  role_id: number | null;
  category: RoleCategory | null;
  /** ответ «не было» */
  skipped: boolean;
  /** отрезок, если было */
  segment_id: number | null;
}

export interface OneCalendar {
  id: number;
  /** название в Google */
  name: string | null;
  /** куда отнести событие, если по названию непонятно */
  role_id: number | null;
  category: RoleCategory | null;
  fetched_at: string | null;
  problem: string | null;
}

export interface Calendar {
  connected: boolean;
  /** пора спросить Google */
  stale: boolean;
  /** нет в копии, сохранённой до 0.18 */
  calendars?: OneCalendar[];
  fetched_at: string | null;
  /** почему не прочитали в последний раз, на языке человека */
  problem: string | null;
  events: PlanEvent[];
  topics: { word: string; role_id: number | null; category: RoleCategory | null }[];
}

/** Как прошло событие: во сколько и в какой роли на самом деле. */
export type Done = { start: number; minutes: number } & ({ roleId: number } | { category: RoleCategory });
/** skip — не было, reset — забрать ответ. */
export type Answer = Done | "skip" | "reset";

export interface Highlight {
  id: number;
  text: string;
  role_id: number | null;
}

export interface Day {
  user_id: number;
  day: string;
  tracked_minutes: number;
  unaccounted_minutes: number;
  segments: Segment[];
  highlights: Highlight[];
}

export interface WheelRole {
  role_id: number;
  name: string;
  category: RoleCategory;
  color: string | null;
  emoji?: string | null;
  minutes: number;
  /** доля от 24 часов учтённых дней */
  share: number;
  share_of_tracked: number;
  share_of_period: number;
  sleeping: boolean;
}

export interface WheelCategory {
  category: RoleCategory;
  minutes: number;
  share: number;
}

export interface Wheel {
  user_id: number;
  period: Period | SheetPeriod;
  start: string;
  end: string;
  days: number;
  period_minutes: number;
  tracked_minutes: number;
  unaccounted_minutes: number;
  /** дни с записями; для period=day всегда 1 */
  counted_days: number;
  /** «Остальное»: 24 ч учтённых дней минус внесённое */
  rest_minutes: number;
  rest_share: number;
  outside_wheel_minutes: number;
  roles: WheelRole[];
  /** время без роли; в ответах, сохранённых до 0.11, поля нет */
  no_role?: WheelCategory[];
}

export type SkillStatus = "no" | "claimed" | "proven";

export interface SkillItem {
  id: string;
  title: string;
  /** % взрослых; null — доля неизвестна */
  share: number | null;
  /** null — оценка, а не данные */
  source: { label: string; url: string } | null;
  note: string;
  /** подгруппа, пусто — без неё */
  group: string;
  /** в этой подгруппе выбирают одну группу людей: «<1», «1–4», «>100» */
  pick: boolean;
  /** для pick в лестнице: % людей, которые могут столько или больше; у «<1» — null */
  reach: number | null;
  status: SkillStatus | null;
  updated_at: string | null;
}

export interface SkillTest {
  id: string;
  title: string;
  category: RoleCategory;
  /** choice — группы людей, например по доходу: в каждой подгруппе выбирают одну */
  kind: "ladder" | "checklist" | "choice";
  about: string;
  items: SkillItem[];
  best_proven: string | null;
  best_claimed: string | null;
}

export type Figure = "shadow" | "samurai";
export const FIGURES: Figure[] = ["shadow", "samurai"];

export interface ProfileSkill extends Pick<SkillItem, "title" | "share" | "source"> {
  item_id: string;
  test_id: string;
  test_title: string;
  /** подгруппа; пусто, если она уже в title */
  group: string;
  category: RoleCategory;
  status: SkillStatus;
}

export interface Profile {
  user_id: number;
  name: string;
  figure: Figure;
  /** 0 — почти ничего не известно, 1 — ясно */
  clarity: number;
  skills_shared: boolean;
  /** null — человек не открыл навыки семье */
  skills: ProfileSkill[] | null;
}

export type SheetPeriod = "month" | "12weeks" | "year";

export interface SheetDay {
  day: string;
  time: { role_id: number | null; category: RoleCategory | null; minutes: number }[];
  highlights: string[];
}

/** Лист А4: колесо за период, 12 недель, идеал и навыки. Только свой, дохода в нём нет. */
export interface Sheet {
  name: string;
  wheel: Wheel;
  roles: Role[];
  start: string;
  end: string;
  /** только дни, где что-то записано */
  days: SheetDay[];
  skills: ProfileSkill[];
}

export interface AchievementFields {
  title: string;
  note: string;
  year: number | null;
  month: number | null;
}

export interface Achievement extends AchievementFields {
  id: number;
  /** когда загрузили фото; null — фото нет */
  photo_at: string | null;
}

export interface Cleared {
  days: number;
  answers: number;
  achievements: number;
}

export interface LinkCode {
  code: string;
  expires_at: string;
}

// у каждой категории свой цвет темы, чтобы колесо по категориям было стабильным
export const CATEGORY_COLOR: Record<RoleCategory, string> = {
  work: "var(--c1)",
  growth: "var(--c5)",
  life: "var(--c4)",
  body: "var(--c2)",
  sleep: "var(--c7)",
  leisure: "var(--c8)",
  home: "var(--c3)",
  other: "var(--c6)",
};

// порядок ключей = порядок в списках и в колесе по категориям; названия в словарях i18n
export const CATEGORIES = Object.keys(CATEGORY_COLOR) as RoleCategory[];
