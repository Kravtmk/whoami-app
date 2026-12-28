// Фигуры профиля. Рисунки собственные, в координатах круга 320×320 с центром 160,160.
// Краски не зависят от темы: у фигуры свой фон-окошко, поэтому она читается на любой теме.

import { useId } from "react";
import type { Figure as FigureId } from "./types";

/** Насколько плотная дымка: 0 — нет, 1 — самая густая. Немного остаётся всегда, фигура не исчезает никогда. */
export function haze(clarity: number): number {
  return 0.1 + 0.9 * (1 - Math.min(Math.max(clarity, 0), 1));
}

const R = 128;

/** Клубы дымки: [cx, cy, rx, ry, вес]. Внизу гуще. */
const PUFFS = [
  [95, 262, 105, 34, 1],
  [225, 268, 110, 36, 1],
  [160, 232, 120, 34, 0.85],
  [105, 192, 92, 32, 0.8],
  [218, 170, 92, 32, 0.8],
  [140, 130, 96, 32, 0.75],
  [190, 88, 92, 34, 0.7],
];

interface Props {
  figure: FigureId;
  clarity: number;
  /** розово-сиреневые краски детского вида вместо чёрно-белых */
  bright?: boolean;
}

/** Содержимое окошка внутри колеса: фон, фигура и дымка. Рисовать внутри <svg viewBox="0 0 320 320">. */
export default function Figure({ figure, clarity, bright = false }: Props) {
  const id = useId();
  const h = haze(clarity);
  const ref = (name: string) => `url(#${id}${name})`;
  return (
    <g>
      <defs>
        <clipPath id={`${id}clip`}>
          <circle cx="160" cy="160" r={R} />
        </clipPath>
        <radialGradient id={`${id}bg`} cx="0.5" cy="0.36" r="0.72">
          <stop offset="0" stopColor={bright ? "#fff6fb" : "#f3f3f5"} />
          <stop offset="0.55" stopColor={bright ? "#ffd3ea" : "#c6c8ce"} />
          <stop offset="1" stopColor={bright ? "#b9a0e8" : "#868a94"} />
        </radialGradient>
        <linearGradient id={`${id}ink`} x1="0" y1="50" x2="0" y2="282" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor={bright ? "#2a1836" : "#15161a"} />
          <stop offset="0.6" stopColor={bright ? "#45275c" : "#2b2d34"} />
          <stop offset="1" stopColor={bright ? "#6a4a86" : "#5b5f69"} />
        </linearGradient>
        <radialGradient id={`${id}puff`}>
          <stop offset="0" stopColor="#f6f6f8" stopOpacity="0.95" />
          <stop offset="0.5" stopColor="#eeeef1" stopOpacity="0.6" />
          <stop offset="1" stopColor="#eeeef1" stopOpacity="0" />
        </radialGradient>
      </defs>
      <g clipPath={ref("clip")}>
        <rect x="32" y="32" width="256" height="256" fill={ref("bg")} />
        {figure === "samurai" ? <Samurai ink={ref("ink")} /> : <Shadow ink={ref("ink")} />}
        <rect className="haze" x="32" y="32" width="256" height="256" fill="#e4e5e9" opacity={h * 0.55} />
        {PUFFS.map(([cx, cy, rx, ry, weight], i) => (
          <ellipse
            key={i}
            className={i % 2 ? "haze puff back" : "haze puff"}
            cx={cx}
            cy={cy}
            rx={rx}
            ry={ry}
            fill={ref("puff")}
            opacity={Math.min(h * weight * 1.1, 1)}
          />
        ))}
      </g>
    </g>
  );
}

function Shadow({ ink }: { ink: string }) {
  return (
    <g>
      <circle cx="160" cy="112" r="62" fill="#fff" opacity="0.45" />
      {/* сапоги */}
      <path fill={ink} d="M146 256 L144 280 L156 280 L157 256 Z M165 256 L167 280 L180 280 L176 256 Z" />
      {/* пальто в пол, рукава чуть отведены */}
      <path
        fill={ink}
        d="M153 96 C153 104 152 107 146 110 C136 113 130 118 128 130 C125 148 122 166 119 184
           C118 190 120 194 123 194 C126 194 127 190 128 186 C131 172 135 158 139 146
           C141 158 140 168 137 180 C130 208 123 236 118 262 C134 270 150 266 160 267
           C176 269 200 270 214 256 C202 236 190 210 184 182 C181 168 180 158 181 146
           C185 158 190 172 193 186 C194 190 196 194 199 193 C202 192 203 189 202 184
           C198 166 195 148 192 130 C190 118 184 113 174 110 C168 107 167 104 167 96 Z"
      />
      {/* голова и волосы по ветру */}
      <path fill={ink} d="M148 80 C148 68 153 62 160 62 C168 62 173 69 172 81 C171 92 166 100 160 100 C154 100 148 92 148 80 Z" />
      <path
        fill={ink}
        d="M146 88 C141 66 150 55 162 55 C175 55 180 65 181 78 C182 92 188 102 200 106 C208 109 216 107 222 102
           C219 114 208 120 197 118 C203 125 212 128 219 127 C208 136 192 133 184 124 C178 122 173 120 168 116 C163 104 168 92 166 78 C160 82 152 82 149 78 C148 82 148 86 146 88 Z"
      />
      {/* свет по краю */}
      <g fill="none" stroke="#fff" strokeLinecap="round" opacity="0.35">
        <path d="M130 130 C127 148 124 166 121 183" strokeWidth="1.4" />
        <path d="M139 150 C140 176 129 216 121 256" strokeWidth="1.2" />
        <path d="M160 112 C161 150 159 210 160 262" strokeWidth="0.9" />
        <path d="M172 62 C180 74 180 98 200 110" strokeWidth="1" />
      </g>
    </g>
  );
}

function Samurai({ ink }: { ink: string }) {
  return (
    <g>
      <circle cx="196" cy="104" r="48" fill="#c8323f" opacity="0.8" />
      {/* меч в ножнах за поясом */}
      <g strokeLinecap="round" fill="none">
        <path d="M118 166 Q170 184 226 222" stroke="#15161a" strokeWidth="6" />
        <path d="M118 166 L136 173" stroke="#e8e4dc" strokeWidth="4" strokeDasharray="2.5 3" />
        <path d="M137 167 L134 180" stroke="#b8963e" strokeWidth="3.5" />
      </g>
      {/* хвост волос */}
      <path fill="#15161a" d="M166 58 C174 46 188 46 200 54 C192 54 188 58 188 64 C182 60 174 62 169 67 Z" />
      {/* хакама */}
      <path fill={ink} d="M137 176 L183 176 C190 206 199 236 207 264 L166 268 L160 214 L154 268 L113 264 C121 236 130 206 137 176 Z" />
      <g stroke="#8d919b" strokeWidth="1.1" opacity="0.7">
        <path d="M144 184 L130 262 M151 184 L143 264 M169 184 L177 264 M176 184 L190 262" />
      </g>
      <path fill="#15161a" d="M132 266 h20 v10 h-26 q0 -6 6 -10 Z M168 266 h20 q6 4 6 10 h-26 Z" />
      {/* кимоно и рукава */}
      <path fill="#e9e6df" d="M147 104 L173 104 L186 112 L184 180 L136 180 L134 112 Z" />
      <path
        fill={ink}
        d="M146 104 L160 146 L161 180 L135 180 L136 146 C132 156 128 166 125 176 L103 168 C108 146 118 120 132 109 Z
           M174 104 L160 146 L160 180 L185 180 L184 146 C188 158 192 168 195 180 L217 172 C212 148 202 120 188 109 Z"
      />
      <path d="M150 106 L160 134 L170 106" fill="none" stroke="#9a9da6" strokeWidth="1.6" />
      <rect x="135" y="170" width="50" height="10" rx="2" fill="#c8323f" />
      {/* руки */}
      <circle cx="120" cy="173" r="5.5" fill="#e3cdb8" />
      <circle cx="204" cy="178" r="5.5" fill="#e3cdb8" />
      {/* голова */}
      <path fill="#d5bda6" d="M154 92 h12 v14 l-6 6 -6 -6 Z" />
      <path fill="#e3cdb8" d="M145 74 C145 62 175 62 175 74 C176 88 170 99 160 101 C150 99 144 88 145 74 Z" />
      <path
        fill="#15161a"
        d="M142 82 C138 64 146 53 161 53 C176 53 182 64 178 82 L174 73 L171 78 L166 69 L162 77 L157 68 L152 78 L147 72 Z"
      />
      <g stroke="#15161a" strokeLinecap="round" fill="none">
        <path d="M150.5 82.5 h5.5 M164 82.5 h5.5" strokeWidth="2.2" />
        <path d="M157.5 93 h5" strokeWidth="1.2" />
      </g>
      {/* шарф по ветру */}
      <path fill="#c8323f" d="M146 98 C152 106 168 106 174 98 L177 106 C168 114 152 114 143 106 Z" />
      <path fill="#a82432" d="M172 103 C188 100 198 110 212 106 C222 103 230 108 238 104 C232 116 220 116 210 117 C196 119 186 112 172 111 Z" />
    </g>
  );
}
