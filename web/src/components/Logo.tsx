import { Link } from "react-router-dom";
import { APP_NAME } from "../lib/format";
import { cx } from "./ui";

export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={cx("shrink-0", className ?? "size-8")} aria-hidden>
      <rect width="64" height="64" rx="16" fill="#2f5d50" />
      <path d="M14 30 32 16l18 14v18a2 2 0 0 1-2 2H16a2 2 0 0 1-2-2z" fill="#f7f5f0" />
      <rect x="21" y="33" width="7" height="7" rx="1.5" fill="#e9a23b" />
      <rect x="36" y="33" width="7" height="7" rx="1.5" fill="#2f5d50" />
    </svg>
  );
}

export function Logo({ to = "/", light }: { to?: string; light?: boolean }) {
  return (
    <Link to={to} className="inline-flex items-center gap-2.5">
      <LogoMark />
      <span className={cx("font-display text-[19px] font-semibold", light ? "text-white" : "text-ink")}>{APP_NAME}</span>
    </Link>
  );
}
