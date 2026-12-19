import { useState, type FormEvent, type ReactNode } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { MailCheck } from "lucide-react";
import { api } from "../../lib/api";
import { homePath, useAuth } from "../../lib/auth";
import type { AuthResponse } from "../../lib/types";
import { Button, Field, Input, Notice } from "../../components/ui";
import { Logo } from "../../components/Logo";
import { DemoButtons } from "./Landing";

function AuthShell({ title, subtitle, children, footer }: { title: string; subtitle?: ReactNode; children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="min-h-dvh grid lg:grid-cols-2">
      <div className="hidden lg:flex flex-col justify-between bg-pine-700 text-white p-12">
        <Logo light />
        <div>
          <p className="font-display text-[34px] leading-tight font-semibold max-w-md">Разом жити простіше.</p>
          <p className="mt-4 text-white/75 max-w-md text-lg">
            Оголошення, ремонти, посилки, пральня і укриття - в одному місці для всього гуртожитку.
          </p>
        </div>
        <p className="text-sm text-white/60">Екстрені служби: 112</p>
      </div>
      <div className="flex flex-col px-5 sm:px-10 py-8">
        <div className="lg:hidden mb-10">
          <Logo />
        </div>
        <div className="w-full max-w-sm mx-auto my-auto">
          <h1 className="font-display text-[26px] font-semibold">{title}</h1>
          {subtitle && <p className="mt-2 text-ink-soft">{subtitle}</p>}
          <div className="mt-7">{children}</div>
          {footer && <div className="mt-6 text-sm text-ink-soft">{footer}</div>}
        </div>
      </div>
    </div>
  );
}

function useNext() {
  const [params] = useSearchParams();
  const next = params.get("next");
  return next && next.startsWith("/") && !next.startsWith("//") ? next : null;
}

export function LoginPage() {
  const { me, signIn } = useAuth();
  const navigate = useNavigate();
  const next = useNext();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const config = useQuery({ queryKey: ["config"], queryFn: () => api.get<{ demo_mode: boolean }>("/api/auth/config") });

  if (me) return <Navigate to={next ?? homePath(me)} replace />;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const response = await api.post<AuthResponse>("/api/auth/login", { email: email.trim(), password });
      signIn(response);
      navigate(next ?? homePath(response.me), { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не вдалося увійти");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell
      title="Вхід"
      subtitle="Раді бачити вас знову."
      footer={
        <>
          Ще немає акаунта?{" "}
          <Link to={`/register${next ? `?next=${encodeURIComponent(next)}` : ""}`} className="text-pine-700 font-medium hover:underline">
            Зареєструватися
          </Link>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-4">
        {error && <Notice tone="danger">{error}</Notice>}
        <Field label="Електронна пошта">
          {(id) => <Input id={id} type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />}
        </Field>
        <Field label="Пароль">
          {(id) => <Input id={id} type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />}
        </Field>
        <div className="flex justify-end -mt-1">
          <Link to="/forgot-password" className="text-sm text-pine-700 hover:underline">
            Забули пароль?
          </Link>
        </div>
        <Button type="submit" size="lg" className="w-full" loading={busy}>
          Увійти
        </Button>
      </form>
      {config.data?.demo_mode && (
        <div className="mt-8 pt-6 border-t border-line">
          <p className="text-sm font-medium mb-3">Або увійдіть у демо як:</p>
          <DemoButtons compact />
        </div>
      )}
    </AuthShell>
  );
}

export function RegisterPage() {
  const { me, signIn } = useAuth();
  const navigate = useNavigate();
  const next = useNext();
  const [form, setForm] = useState({ first_name: "", last_name: "", email: "", phone: "", password: "" });
  const [agree, setAgree] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [key]: e.target.value });

  if (me) return <Navigate to={next ?? homePath(me)} replace />;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!agree) {
      setError("Потрібна згода на обробку персональних даних");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const response = await api.post<AuthResponse>("/api/auth/register", {
        ...form,
        email: form.email.trim(),
        phone: form.phone.trim() || null,
      });
      signIn(response);
      navigate(next ?? "/home", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не вдалося зареєструватися");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell
      title="Створити акаунт"
      subtitle="Для заявки на поселення або щоб приєднатися до свого гуртожитку."
      footer={
        <>
          Вже маєте акаунт?{" "}
          <Link to={`/login${next ? `?next=${encodeURIComponent(next)}` : ""}`} className="text-pine-700 font-medium hover:underline">
            Увійти
          </Link>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-4">
        {error && <Notice tone="danger">{error}</Notice>}
        <div className="grid grid-cols-2 gap-3">
          <Field label="Ім'я">{(id) => <Input id={id} required autoComplete="given-name" value={form.first_name} onChange={set("first_name")} />}</Field>
          <Field label="Прізвище">{(id) => <Input id={id} required autoComplete="family-name" value={form.last_name} onChange={set("last_name")} />}</Field>
        </div>
        <Field label="Електронна пошта">{(id) => <Input id={id} type="email" required autoComplete="email" value={form.email} onChange={set("email")} />}</Field>
        <Field label="Телефон" hint="Необов'язково. Бачить лише персонал гуртожитку.">
          {(id) => <Input id={id} type="tel" autoComplete="tel" placeholder="+380" value={form.phone} onChange={set("phone")} />}
        </Field>
        <Field label="Пароль" hint="Щонайменше 8 символів, літери й цифри.">
          {(id) => <Input id={id} type="password" required minLength={8} autoComplete="new-password" value={form.password} onChange={set("password")} />}
        </Field>
        <label className="flex items-start gap-3 text-sm text-ink-soft">
          <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} className="mt-0.5 size-4 accent-pine-600" />
          <span>Погоджуюся на обробку персональних даних для поселення та проживання відповідно до Закону України «Про захист персональних даних».</span>
        </label>
        <Button type="submit" size="lg" className="w-full" loading={busy}>
          Зареєструватися
        </Button>
      </form>
    </AuthShell>
  );
}

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.post("/api/auth/forgot-password", { email: email.trim() });
      setSent(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Помилка");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell title="Відновлення пароля" subtitle="Надішлемо посилання для встановлення нового пароля." footer={<Link to="/login" className="text-pine-700 hover:underline">Повернутися до входу</Link>}>
      {sent ? (
        <Notice tone="ok" icon={<MailCheck className="size-5" />} title="Перевірте пошту">
          Якщо акаунт з адресою {email} існує, ми надіслали посилання. Воно дійсне 1 годину.
        </Notice>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          {error && <Notice tone="danger">{error}</Notice>}
          <Field label="Електронна пошта">{(id) => <Input id={id} type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />}</Field>
          <Button type="submit" size="lg" className="w-full" loading={busy}>
            Надіслати посилання
          </Button>
        </form>
      )}
    </AuthShell>
  );
}

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const navigate = useNavigate();
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.post("/api/auth/reset-password", { token, password });
      setDone(true);
      setTimeout(() => navigate("/login"), 1500);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Помилка");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell title="Новий пароль">
      {done ? (
        <Notice tone="ok" title="Пароль змінено">Тепер увійдіть з новим паролем.</Notice>
      ) : !token ? (
        <Notice tone="danger">Посилання неповне. Запросіть нове на сторінці відновлення.</Notice>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          {error && <Notice tone="danger">{error}</Notice>}
          <Field label="Новий пароль" hint="Щонайменше 8 символів, літери й цифри.">
            {(id) => <Input id={id} type="password" required minLength={8} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />}
          </Field>
          <Button type="submit" size="lg" className="w-full" loading={busy}>
            Зберегти пароль
          </Button>
        </form>
      )}
    </AuthShell>
  );
}
