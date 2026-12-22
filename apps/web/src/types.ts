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
  sort: number;
}

export interface Segment {
  id: number;
  role_id: number;
  role_name: string;
  minutes: number;
  note: string | null;
  source: "web" | "bot" | "api";
}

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
  minutes: number;
  /** доля от 24 часов учтённых дней */
  share: number;
  share_of_tracked: number;
  share_of_period: number;
  sleeping: boolean;
}

export interface Wheel {
  user_id: number;
  period: Period;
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
  status: SkillStatus | null;
  updated_at: string | null;
}

export interface SkillTest {
  id: string;
  title: string;
  category: RoleCategory;
  /** scale — уровень без проверки, например доход */
  kind: "ladder" | "checklist" | "scale";
  about: string;
  items: SkillItem[];
  best_proven: string | null;
  best_claimed: string | null;
}

export type Figure = "shadow" | "samurai";
export const FIGURES: Figure[] = ["shadow", "samurai"];

export interface ProfileSkill extends Pick<SkillItem, "title" | "share" | "source"> {
  test_id: string;
  test_title: string;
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
