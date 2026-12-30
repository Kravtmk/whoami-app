import { useId, type CSSProperties, type ReactNode } from "react";
import { percent } from "./format";
import { RING, ringLabels } from "./ringLabels";
import { arcs, type WheelItem } from "./wheel";

interface Props {
  items: WheelItem[];
  /** сколько минут в полном круге */
  full: number;
  label: string;
  /** середина кольца в координатах круга 320×320, внутренний радиус — RING.inner */
  children: ReactNode;
}

/** Широкое кольцо профиля и колеса: имена, эмодзи и проценты по дуге. Полный список страницы рисуют сами. */
export default function RoleRing({ items, full, label, children }: Props) {
  const id = useId();
  const ring = arcs(
    items.map((i) => ({ key: i.key, value: i.minutes, color: i.color })),
    160, 160, RING.outer, RING.inner, full,
  );
  const labels = ringLabels(items, full);
  const spoken = [label, ...items.filter((i) => i.minutes > 0).map((i) => `${i.name} ${percent(i.share)}`)].join(", ");
  // цвет сектора нужен тексту: по нему styles.css выбирает тёмные или белые буквы
  const slice = (i: WheelItem) => ({ "--slice": i.color }) as CSSProperties;
  return (
    <svg className="role-ring" viewBox="-18 -18 356 356" role="img" aria-label={spoken}>
      <circle
        cx="160" cy="160" r={(RING.outer + RING.inner) / 2}
        fill="none" stroke="var(--line)" strokeWidth={RING.outer - RING.inner}
      />
      {ring.map((a) => (
        <path key={a.key} d={a.path} style={{ fill: a.color }} className="arc" />
      ))}
      {children}
      {labels.map(({ item, kind, lines, x, y }) => (
        <g key={item.key} style={slice(item)} className={item.key === "rest" ? "ring-text rest" : "ring-text"}>
          {lines.map((l, n) => (
            <g key={n}>
              <path id={`${id}${item.key}-${n}`} d={l.path} fill="none" />
              <text fontSize={l.size}>
                <textPath href={`#${id}${item.key}-${n}`} startOffset="50%">{l.text}</textPath>
              </text>
            </g>
          ))}
          {kind === "short" && (
            <>
              {item.emoji && <text x={x} y={y - 2} fontSize="18">{item.emoji}</text>}
              <text x={x} y={item.emoji ? y + 14 : y + 5} fontSize="13">{percent(item.share)}</text>
            </>
          )}
          {kind === "mark" && (
            <>
              <circle cx={x} cy={y} r="12.5" className="ring-mark" />
              <text x={x} y={y + 5} fontSize="14">{item.emoji}</text>
            </>
          )}
        </g>
      ))}
    </svg>
  );
}
