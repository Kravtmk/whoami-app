import { LANG_NAMES, LANGS, useI18n, type Lang } from "./i18n";

export default function LangPicker({ onPick }: { onPick: (l: Lang) => void }) {
  const { lang, t } = useI18n();
  return (
    <select className="lang" value={lang} onChange={(e) => onPick(e.target.value as Lang)} aria-label={t.language}>
      {LANGS.map((l) => (
        <option key={l} value={l} aria-label={LANG_NAMES[l]}>
          {l.toUpperCase()}
        </option>
      ))}
    </select>
  );
}
