import { fmtMinutes } from "./format";
import { useI18n, type Dict } from "./i18n";
import type { Op } from "./offline";
import { dropRejected, retryRejected, useSync } from "./store";

function describe(t: Dict, op: Op): string {
  const day = "day" in op ? `${new Date(`${op.day}T00:00:00`).toLocaleDateString(t.locale, { day: "numeric", month: "short" })}: ` : "";
  switch (op.kind) {
    case "segment.add":
      return `${day}${"roleId" in op ? op.roleName : t.category[op.category]}, ${fmtMinutes(t, op.minutes)}`;
    case "segment.note":
      return `${day}${t.sync.noteChange}`;
    case "event.done":
      return `${day}${op.title || t.plan.untitled}, ${fmtMinutes(t, op.minutes)}`;
    case "event.skip":
    case "event.reset":
      return `${day}${t.plan.ask}`;
    case "highlight.add":
      return `${day}${op.text}`;
    case "role.add":
      return `${t.sync.role}: ${op.name}`;
    case "role.patch":
    case "role.delete":
      return t.sync.roleChange;
    default:
      return `${day}${t.sync.removal}`;
  }
}

/** Видна, только когда есть что сказать: нет связи или сервер что-то не принял. */
export default function SyncBar({ family }: { family: boolean }) {
  const { t } = useI18n();
  const { offline, pending, rejected } = useSync();
  if (!offline && rejected.length === 0) return null;
  return (
    <div className="card sync" role="status">
      {offline && (
        <p className="small">
          <b>{t.sync.offline}</b> {family ? t.sync.family : t.sync.saved}
          {pending > 0 && ` ${t.sync.pending(String(pending))}`}
        </p>
      )}
      {rejected.length > 0 && (
        <>
          <p className="small">{t.sync.rejected}</p>
          <ul className="list">
            {rejected.map((op) => (
              <li key={op.id}>
                <span className="grow">
                  {describe(t, op)}
                  <span className="hint">{op.error}</span>
                </span>
                <button className="link" onClick={() => dropRejected(op.id)} aria-label={t.remove}>
                  ✕
                </button>
              </li>
            ))}
          </ul>
          <button className="link" onClick={retryRejected}>
            {t.sync.retry}
          </button>
        </>
      )}
    </div>
  );
}
