import { SafetyWarning } from "../src/lib/api-client";

interface Props {
  warnings?: SafetyWarning[] | null;
}

export function SafetyWarnings({ warnings }: Props) {
  if (!warnings || warnings.length === 0) {
    return null;
  }

  return (
    <ul className="mt-3 space-y-2" aria-label="Safety warnings">
      {warnings.map((warning, idx) => (
        <li
          key={`${warning.code || "unknown"}-${idx}`}
          className="flex items-start gap-2 rounded-md bg-red-50 p-3 text-sm text-red-900 border border-red-200 shadow-sm"
        >
          <span className="shrink-0 text-red-600 text-base" aria-hidden="true">
            ⚠️
          </span>
          <span className="font-medium leading-snug">
            {warning.message || `An unknown issue occurred (Code: ${warning.code})`}
          </span>
        </li>
      ))}
    </ul>
  );
}
