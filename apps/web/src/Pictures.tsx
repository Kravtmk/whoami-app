// Картинки детского вида: чтобы понял и тот, кто ещё не читает. Все нарисованы для этого приложения.

import type { ReactNode } from "react";

const PICTURES = {
  sleep: (
    <>
      <path d="M7 14v40M57 34v20" stroke="#8a5a3c" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round"/>
      <rect x="7" y="32" width="50" height="14" rx="4" fill="#7fb8f0"/>
      <rect x="11" y="23" width="17" height="11" rx="5" fill="#fff" stroke="#b9cfe6" strokeWidth="2"/>
      <path d="M30 32h27v8c-9 4-18 4-27 0z" fill="#4f8fd6"/>
      <path d="M50 4a10 10 0 1 0 8 15A9 9 0 0 1 50 4z" fill="#f5b82e"/>
    </>
  ),
  school: (
    <>
      <path d="M23 14c0-11 18-11 18 0" stroke="#8a3d2a" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round"/>
      <path d="M12 30c0-11 8-17 20-17s20 6 20 17v23a5 5 0 0 1-5 5H17a5 5 0 0 1-5-5z" fill="#e8663f"/>
      <path d="M12 34h40" stroke="#b9472a" strokeWidth="3"/>
      <rect x="19" y="38" width="26" height="15" rx="4" fill="#ffd27a" stroke="#c98a08" strokeWidth="2"/>
      <path d="M32 38v6" stroke="#c98a08" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"/>
      <circle cx="32" cy="24" r="4" fill="#ffd27a"/>
    </>
  ),
  games: (
    <>
      <path d="M20 18h24c10 0 15 11 16 23 1 11-9 14-14 6l-4-6H22l-4 6c-5 8-15 5-14-6 1-12 6-23 16-23z" fill="#8f5fe0"/>
      <path d="M20 24v12M14 30h12" stroke="#fff" strokeWidth="4.5" strokeLinecap="round" strokeLinejoin="round"/>
      <circle cx="42" cy="34" r="3.5" fill="#ffd27a"/>
      <circle cx="49" cy="27" r="3.5" fill="#ff9fc6"/>
    </>
  ),
  sport: (
    <>
      <circle cx="32" cy="32" r="25" fill="#fff" stroke="#3d4a63" strokeWidth="4"/>
      <path d="M32 21l11 8-4 13H25l-4-13z" fill="#3d4a63"/>
      <path d="M32 21V8M43 29l12-4M39 42l7 11M25 42l-7 11M21 29L9 25" stroke="#3d4a63" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round"/>
    </>
  ),
  family: (
    <>
      <circle cx="19" cy="26" r="9" fill="#f3b58c"/>
      <path d="M10 25c0-13 18-13 18 0-5-4-12-4-18 0z" fill="#6b3f2a"/>
      <path d="M5 57c0-13 5-19 14-19s14 6 14 19z" fill="#4f8fd6"/>
      <circle cx="46" cy="33" r="8" fill="#f3b58c"/>
      <path d="M38 34c-1-14 17-14 16 0-5-5-11-5-16 0z" fill="#c98a08"/>
      <path d="M34 57c0-10 4-15 12-15s12 5 12 15z" fill="#e0559a"/>
      <path d="M35 18c-8-5-7-13-2-13 2 0 3 2 3 3 0-1 2-3 4-3 5 0 5 8-5 13z" fill="#d64a4a"/>
    </>
  ),
  help: (
    <>
      <circle cx="28" cy="35" r="21" fill="#fff" stroke="#6aa9dd" strokeWidth="4"/>
      <circle cx="28" cy="35" r="11" fill="#dceefb"/>
      <path d="M55 12v42M50 12v11c0 6 10 6 10 0V12" stroke="#7c8a9c" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round"/>
      <circle cx="42" cy="13" r="5" fill="#bfe6fa" stroke="#6aa9dd" strokeWidth="2"/>
      <circle cx="32" cy="7" r="3" fill="#bfe6fa" stroke="#6aa9dd" strokeWidth="2"/>
    </>
  ),
  cup: (
    <>
      <path d="M18 8h28v16c0 11-6 17-14 17s-14-6-14-17z" fill="#f5b82e"/>
      <path d="M18 13H8c0 11 4 16 11 17M46 13h10c0 11-4 16-11 17" stroke="#c98a08" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round"/>
      <path d="M32 41v9" stroke="#c98a08" strokeWidth="6"/>
      <rect x="19" y="49" width="26" height="8" rx="3" fill="#8a5a3c"/>
    </>
  ),
  star: (
    <>
      <path d="M32 6l8 17 18 2-13 13 3 19-16-9-16 9 3-19L6 25l18-2z" fill="#f5b82e" stroke="#c98a08" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"/>
    </>
  ),
} satisfies Record<string, ReactNode>;

export type PictureName = keyof typeof PICTURES;

/** x, y нужны только внутри другого svg: там картинка встаёт на своё место. */
export function Picture({ name, size, x, y }: { name: PictureName; size: number; x?: number; y?: number }) {
  return (
    <svg aria-hidden="true" x={x} y={y} width={size} height={size} viewBox="0 0 64 64" fill="none">
      {PICTURES[name]}
    </svg>
  );
}
