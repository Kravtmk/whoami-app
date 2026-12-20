// Типы ответов API (см. apps/api/app/schemas.py).

export type RoleStatus = "on" | "paused" | "off";
export type RoleCategory = "work" | "growth" | "life" | "body" | "home" | "other";
export type Period = "day" | "week" | "month" | "year";

export interface User {
  id: number;
  name: string;
  login: string;
  timezone: string;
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
  outside_wheel_minutes: number;
  roles: WheelRole[];
}

export interface LinkCode {
  code: string;
  expires_at: string;
}

// порядок ключей = порядок в списках и в колесе по категориям
export const CATEGORY_LABEL: Record<RoleCategory, string> = {
  work: "Работа",
  growth: "Развитие",
  life: "Семья и близкие",
  body: "Тело",
  home: "Дом",
  other: "Другое",
};

// у каждой категории свой цвет темы, чтобы колесо по категориям было стабильным
export const CATEGORY_COLOR: Record<RoleCategory, string> = {
  work: "var(--c1)",
  growth: "var(--c5)",
  life: "var(--c4)",
  body: "var(--c2)",
  home: "var(--c3)",
  other: "var(--c6)",
};

export const STATUS_LABEL: Record<RoleStatus, string> = {
  on: "Вкл",
  paused: "Пауза",
  off: "Выкл",
};
