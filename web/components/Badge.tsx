import type { ReactNode } from "react";

const STYLES: Record<string, string> = {
  green: "bg-emerald-500/10 text-emerald-300 ring-emerald-500/40",
  amber: "bg-amber-500/10 text-amber-300 ring-amber-500/40",
  red: "bg-rose-500/10 text-rose-300 ring-rose-500/40",
};

export function Badge({
  level,
  children,
}: {
  level: string;
  children?: ReactNode;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ${STYLES[level] ?? STYLES.red}`}
    >
      {children ?? level}
    </span>
  );
}
