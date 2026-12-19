import {
  createContext,
  forwardRef,
  useCallback,
  useContext,
  useEffect,
  useId,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, CheckCircle2, ImagePlus, Loader2, X } from "lucide-react";
import { api } from "../lib/api";
import { initials, type Tone } from "../lib/format";
import type { Photo } from "../lib/types";

export function cx(...parts: (string | false | null | undefined)[]) {
  return parts.filter(Boolean).join(" ");
}

/* ---------- Кнопки ---------- */

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "amber";
type ButtonSize = "sm" | "md" | "lg";

const buttonBase =
  "inline-flex items-center justify-center gap-2 rounded-xl font-medium transition-colors disabled:opacity-50 disabled:pointer-events-none select-none whitespace-nowrap";
const buttonVariants: Record<ButtonVariant, string> = {
  primary: "bg-pine-600 text-white hover:bg-pine-700 active:bg-pine-800",
  secondary: "bg-card text-ink border border-line-strong hover:bg-paper",
  ghost: "text-ink-soft hover:bg-pine-50 hover:text-ink",
  danger: "bg-danger text-white hover:brightness-95",
  amber: "bg-amber-500 text-ink hover:bg-amber-400",
};
const buttonSizes: Record<ButtonSize, string> = {
  sm: "h-8 px-3 text-sm",
  md: "h-10 px-4 text-[15px]",
  lg: "h-12 px-5 text-base",
};

export function buttonClass(variant: ButtonVariant = "primary", size: ButtonSize = "md", extra?: string) {
  return cx(buttonBase, buttonVariants[variant], buttonSizes[size], extra);
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  icon?: ReactNode;
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "primary", size = "md", loading, icon, className, children, disabled, type = "button", ...rest },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      disabled={disabled || loading}
      className={buttonClass(variant, size, className)}
      {...rest}
    >
      {loading ? <Loader2 className="size-4 animate-spin" /> : icon}
      {children}
    </button>
  );
});

export function LinkButton({
  to,
  variant = "primary",
  size = "md",
  className,
  children,
  icon,
}: {
  to: string;
  variant?: ButtonVariant;
  size?: ButtonSize;
  className?: string;
  children: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <Link to={to} className={buttonClass(variant, size, className)}>
      {icon}
      {children}
    </Link>
  );
}

/* ---------- Поверхні ---------- */

export function Card({
  className,
  children,
  as: Tag = "div",
}: {
  className?: string;
  children: ReactNode;
  as?: "div" | "section" | "article" | "li";
}) {
  return <Tag className={cx("bg-card rounded-[var(--radius-card)] border border-line", className)}>{children}</Tag>;
}

export function SectionTitle({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3 mb-3">
      <h2 className="text-[17px] font-semibold">{children}</h2>
      {action}
    </div>
  );
}

export function PageHeader({
  title,
  description,
  actions,
  back,
}: {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  back?: ReactNode;
}) {
  return (
    <header className="mb-6">
      {back}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0">
          <h1 className="font-display text-[26px] leading-tight sm:text-[30px] font-semibold">{title}</h1>
          {description && <p className="mt-1.5 text-ink-soft max-w-2xl">{description}</p>}
        </div>
        {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
      </div>
    </header>
  );
}

const toneClasses: Record<Tone, string> = {
  ok: "bg-ok-50 text-ok",
  amber: "bg-amber-50 text-amber-700",
  danger: "bg-danger-50 text-danger",
  info: "bg-info-50 text-info",
  muted: "bg-paper text-muted border border-line",
  pine: "bg-pine-50 text-pine-700",
};

export function Badge({ tone = "muted", children, className }: { tone?: Tone; children: ReactNode; className?: string }) {
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
        toneClasses[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

export function Notice({
  tone = "info",
  title,
  children,
  icon,
  action,
}: {
  tone?: Tone;
  title?: ReactNode;
  children?: ReactNode;
  icon?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className={cx("rounded-xl px-4 py-3 flex gap-3 items-start", toneClasses[tone])}>
      {icon && <div className="mt-0.5 shrink-0">{icon}</div>}
      <div className="min-w-0 flex-1 text-[15px]">
        {title && <p className="font-semibold">{title}</p>}
        {children && <div className={cx(Boolean(title) && "mt-0.5", "opacity-90")}>{children}</div>}
      </div>
      {action}
    </div>
  );
}

export function Empty({ icon, title, children, action }: { icon?: ReactNode; title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center text-center px-6 py-12">
      {icon && <div className="mb-3 text-pine-500 [&_svg]:size-8">{icon}</div>}
      <p className="font-semibold">{title}</p>
      {children && <p className="mt-1 text-ink-soft text-sm max-w-sm">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={cx("animate-spin text-pine-500", className ?? "size-5")} />;
}

export function Loading({ label = "Завантаження…" }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-16 text-muted">
      <Spinner />
      <span>{label}</span>
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <Empty
      icon={<AlertTriangle />}
      title="Не вдалося завантажити"
      action={onRetry && <Button variant="secondary" onClick={onRetry}>Спробувати ще раз</Button>}
    >
      {error instanceof Error ? error.message : "Невідома помилка"}
    </Empty>
  );
}

export function Avatar({ name, url, size = 36 }: { name: string; url?: string | null; size?: number }) {
  const palette = ["bg-pine-100 text-pine-700", "bg-amber-100 text-amber-700", "bg-info-50 text-info", "bg-ok-50 text-ok"];
  const hash = [...name].reduce((sum, ch) => sum + ch.charCodeAt(0), 0);
  if (url) {
    return <img src={url} alt="" className="rounded-full object-cover shrink-0" style={{ width: size, height: size }} />;
  }
  return (
    <span
      className={cx("inline-flex items-center justify-center rounded-full font-semibold shrink-0", palette[hash % palette.length])}
      style={{ width: size, height: size, fontSize: size * 0.38 }}
      aria-hidden
    >
      {initials(name)}
    </span>
  );
}

export function Stat({ label, value, hint, tone }: { label: string; value: ReactNode; hint?: ReactNode; tone?: "danger" | "amber" }) {
  return (
    <Card className="p-4">
      <p className="text-sm text-ink-soft">{label}</p>
      <p className={cx("mt-1 text-[26px] font-semibold tabular-nums", tone === "danger" && "text-danger", tone === "amber" && "text-amber-700")}>
        {value}
      </p>
      {hint && <p className="mt-0.5 text-xs text-muted">{hint}</p>}
    </Card>
  );
}

/* ---------- Форми ---------- */

const control =
  "w-full rounded-xl border border-line-strong bg-card px-3.5 text-[15px] text-ink placeholder:text-muted transition-colors focus:border-pine-500 focus:outline-none focus:ring-3 focus:ring-pine-100 disabled:bg-paper";

export function Field({
  label,
  hint,
  error,
  children,
  className,
}: {
  label?: ReactNode;
  hint?: ReactNode;
  error?: string | null;
  children: (id: string) => ReactNode;
  className?: string;
}) {
  const id = useId();
  return (
    <div className={className}>
      {label && (
        <label htmlFor={id} className="block text-sm font-medium mb-1.5">
          {label}
        </label>
      )}
      {children(id)}
      {error ? <p className="mt-1 text-sm text-danger">{error}</p> : hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
    </div>
  );
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input(
  { className, ...rest },
  ref,
) {
  return <input ref={ref} className={cx(control, "h-11", className)} {...rest} />;
});

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea(
  { className, rows = 4, ...rest },
  ref,
) {
  return <textarea ref={ref} rows={rows} className={cx(control, "py-2.5 resize-y", className)} {...rest} />;
});

export function Select({ className, children, ...rest }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select className={cx(control, "h-11 pr-8", className)} {...rest}>
      {children}
    </select>
  );
}

export function Checkbox({
  checked,
  onChange,
  label,
  hint,
}: {
  checked: boolean;
  onChange: (value: boolean) => void;
  label: ReactNode;
  hint?: ReactNode;
}) {
  return (
    <label className="flex items-start gap-3 cursor-pointer">
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="mt-0.5 size-5 rounded-md accent-pine-600 shrink-0"
      />
      <span className="text-[15px]">
        {label}
        {hint && <span className="block text-xs text-muted mt-0.5">{hint}</span>}
      </span>
    </label>
  );
}

export function Segmented<T extends string>({
  value,
  onChange,
  options,
  className,
}: {
  value: T;
  onChange: (value: T) => void;
  options: { value: T; label: ReactNode; count?: number }[];
  className?: string;
}) {
  return (
    <div className={cx("inline-flex rounded-xl bg-line/60 p-1 gap-1 overflow-x-auto max-w-full scrollbar-thin", className)} role="tablist">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          role="tab"
          aria-selected={value === option.value}
          onClick={() => onChange(option.value)}
          className={cx(
            "h-8 px-3 rounded-lg text-sm font-medium whitespace-nowrap transition-colors",
            value === option.value ? "bg-card text-ink shadow-[var(--shadow-card)]" : "text-ink-soft hover:text-ink",
          )}
        >
          {option.label}
          {option.count !== undefined && option.count > 0 && (
            <span className="ml-1.5 text-xs tabular-nums text-muted">{option.count}</span>
          )}
        </button>
      ))}
    </div>
  );
}

/** Завантаження фото/документів через /api/media. */
export function MediaPicker({
  value,
  onChange,
  accept = "image/jpeg,image/png,image/webp",
  max = 5,
  label = "Додати фото",
}: {
  value: Photo[];
  onChange: (value: Photo[]) => void;
  accept?: string;
  max?: number;
  label?: string;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const toast = useToast();

  async function handleFiles(files: FileList | null) {
    if (!files?.length) return;
    setBusy(true);
    setError(null);
    const added: Photo[] = [];
    try {
      for (const file of Array.from(files).slice(0, max - value.length)) {
        const media = await api.upload(file);
        added.push({ media_id: media.media_id, url: media.url, mime: media.mime, original_name: media.original_name });
      }
      onChange([...value, ...added]);
    } catch (e) {
      const message = e instanceof Error ? e.message : "Не вдалося завантажити файл";
      setError(message);
      toast.error(message);
      if (added.length) onChange([...value, ...added]);
    } finally {
      setBusy(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  return (
    <div>
      <div className="flex flex-wrap gap-2">
        {value.map((photo) => (
          <div key={photo.media_id} className="relative size-20 rounded-lg overflow-hidden border border-line bg-paper">
            {photo.mime === "application/pdf" ? (
              <div className="size-full flex items-center justify-center text-xs text-ink-soft p-1 text-center break-all">
                PDF
              </div>
            ) : (
              <img src={photo.url} alt="" className="size-full object-cover" />
            )}
            <button
              type="button"
              onClick={() => onChange(value.filter((p) => p.media_id !== photo.media_id))}
              className="absolute top-1 right-1 size-6 rounded-full bg-ink/70 text-white flex items-center justify-center"
              aria-label="Прибрати"
            >
              <X className="size-3.5" />
            </button>
          </div>
        ))}
        {value.length < max && (
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            className="size-20 rounded-lg border border-dashed border-line-strong text-ink-soft hover:border-pine-500 hover:text-pine-600 flex flex-col items-center justify-center gap-1 text-xs"
          >
            {busy ? <Spinner /> : <ImagePlus className="size-5" />}
            {label}
          </button>
        )}
      </div>
      <input ref={inputRef} type="file" accept={accept} multiple hidden onChange={(e) => handleFiles(e.target.files)} />
      {error && <p className="mt-1 text-sm text-danger">{error}</p>}
    </div>
  );
}

export function PhotoStrip({ photos }: { photos: Photo[] }) {
  if (!photos.length) return null;
  return (
    <div className="flex gap-2 flex-wrap">
      {photos.map((photo) => (
        <a key={photo.media_id} href={photo.url} target="_blank" rel="noreferrer" className="block size-16 rounded-lg overflow-hidden border border-line">
          {photo.mime === "application/pdf" ? (
            <span className="size-full flex items-center justify-center text-xs bg-paper">PDF</span>
          ) : (
            <img src={photo.url} alt="" className="size-full object-cover" />
          )}
        </a>
      ))}
    </div>
  );
}

/* ---------- Модальне вікно ---------- */

export function Modal({
  open,
  onClose,
  title,
  children,
  footer,
  wide,
}: {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  wide?: boolean;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = overflow;
    };
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center" role="dialog" aria-modal="true">
      <div className="absolute inset-0 bg-ink/40" onClick={onClose} />
      <div
        className={cx(
          "relative bg-card w-full sm:rounded-2xl rounded-t-2xl shadow-[var(--shadow-pop)] max-h-[92vh] flex flex-col",
          wide ? "sm:max-w-3xl" : "sm:max-w-lg",
        )}
      >
        <div className="flex items-center justify-between gap-4 px-5 pt-4 pb-3 border-b border-line">
          <h2 className="text-lg font-semibold">{title}</h2>
          <button type="button" onClick={onClose} className="size-9 -mr-2 rounded-lg hover:bg-paper flex items-center justify-center" aria-label="Закрити">
            <X className="size-5" />
          </button>
        </div>
        <div className="px-5 py-4 overflow-y-auto scrollbar-thin">{children}</div>
        {footer && <div className="px-5 py-3 border-t border-line flex justify-end gap-2 pb-safe">{footer}</div>}
      </div>
    </div>
  );
}

/* ---------- Тости ---------- */

type ToastItem = { id: number; tone: "ok" | "error"; text: string };
const ToastContext = createContext<{ ok: (text: string) => void; error: (text: string) => void } | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const push = useCallback((tone: ToastItem["tone"], text: string) => {
    const id = Date.now() + Math.random();
    setItems((list) => [...list.slice(-2), { id, tone, text }]);
    setTimeout(() => setItems((list) => list.filter((t) => t.id !== id)), 4500);
  }, []);
  const value = useRef({ ok: (t: string) => push("ok", t), error: (t: string) => push("error", t) });
  value.current.ok = (t: string) => push("ok", t);
  value.current.error = (t: string) => push("error", t);

  return (
    <ToastContext.Provider value={value.current}>
      {children}
      <div className="fixed z-[60] bottom-20 lg:bottom-6 left-1/2 -translate-x-1/2 flex flex-col gap-2 w-[min(92vw,420px)]" aria-live="polite">
        {items.map((item) => (
          <div
            key={item.id}
            className={cx(
              "rounded-xl px-4 py-3 shadow-[var(--shadow-pop)] flex items-start gap-2.5 text-[15px]",
              item.tone === "ok" ? "bg-ink text-white" : "bg-danger text-white",
            )}
          >
            {item.tone === "ok" ? <CheckCircle2 className="size-5 shrink-0 text-amber-400" /> : <AlertTriangle className="size-5 shrink-0" />}
            <span>{item.text}</span>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast outside ToastProvider");
  return ctx;
}

/* ---------- Інше ---------- */

export function KeyValue({ items }: { items: [ReactNode, ReactNode][] }) {
  return (
    <dl className="divide-y divide-line">
      {items.map(([key, value], i) => (
        <div key={i} className="flex justify-between gap-4 py-2.5 text-[15px]">
          <dt className="text-ink-soft">{key}</dt>
          <dd className="text-right font-medium min-w-0">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Confirm({
  open,
  onClose,
  onConfirm,
  title,
  children,
  confirmLabel = "Підтвердити",
  danger,
  loading,
}: {
  open: boolean;
  onClose: () => void;
  onConfirm: () => void;
  title: string;
  children?: ReactNode;
  confirmLabel?: string;
  danger?: boolean;
  loading?: boolean;
}) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={title}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Скасувати</Button>
          <Button variant={danger ? "danger" : "primary"} onClick={onConfirm} loading={loading}>
            {confirmLabel}
          </Button>
        </>
      }
    >
      <div className="text-ink-soft">{children}</div>
    </Modal>
  );
}
