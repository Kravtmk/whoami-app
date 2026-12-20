// Геометрия кольцевой диаграммы без библиотек.

// Цвета ролей берутся из темы: переменные --c1..--c8 в styles.css.
export const PALETTE = Array.from({ length: 8 }, (_, i) => `var(--c${i + 1})`);

export interface Slice {
  key: number;
  value: number;
  color: string;
}

export interface Arc extends Slice {
  path: string;
}

function point(cx: number, cy: number, r: number, angle: number): [number, number] {
  return [cx + r * Math.sin(angle), cy - r * Math.cos(angle)];
}

/** Дуги кольца от 12 часов по часовой стрелке. Нулевые доли пропускаются. */
export function arcs(slices: Slice[], cx: number, cy: number, r: number, inner: number): Arc[] {
  const total = slices.reduce((s, x) => s + x.value, 0);
  if (total <= 0) return [];
  const out: Arc[] = [];
  let a0 = 0;
  for (const s of slices) {
    if (s.value <= 0) continue;
    // полный круг одной дугой не рисуется: чуть меньше 2π
    const sweep = Math.min((s.value / total) * 2 * Math.PI, 2 * Math.PI - 1e-4);
    const a1 = a0 + sweep;
    const large = sweep > Math.PI ? 1 : 0;
    const [x0, y0] = point(cx, cy, r, a0);
    const [x1, y1] = point(cx, cy, r, a1);
    const [x2, y2] = point(cx, cy, inner, a1);
    const [x3, y3] = point(cx, cy, inner, a0);
    const f = (n: number) => n.toFixed(3);
    const path =
      `M${f(x0)} ${f(y0)} A${r} ${r} 0 ${large} 1 ${f(x1)} ${f(y1)} ` +
      `L${f(x2)} ${f(y2)} A${inner} ${inner} 0 ${large} 0 ${f(x3)} ${f(y3)} Z`;
    out.push({ ...s, path });
    a0 = a1;
  }
  return out;
}

export function colorFor(color: string | null, index: number): string {
  return color ?? PALETTE[index % PALETTE.length];
}
