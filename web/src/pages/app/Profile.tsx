import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, CheckCheck, LogOut } from "lucide-react";
import { api } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { fmtAgo } from "../../lib/format";
import { useAction } from "../../lib/hooks";
import type { Notification } from "../../lib/types";
import { Avatar, Button, Card, Empty, ErrorState, Field, Input, Loading, PageHeader, cx, useToast } from "../../components/ui";

export function ProfilePage() {
  const { me, signOut, refresh } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const user = me!.user;
  const [form, setForm] = useState({
    first_name: user.first_name,
    last_name: user.last_name,
    phone: user.phone ?? "",
    university: user.university ?? "",
    faculty: user.faculty ?? "",
    study_year: user.study_year ? String(user.study_year) : "",
    home_city: user.home_city ?? "",
    emergency_contact_name: user.emergency_contact_name ?? "",
    emergency_contact_phone: user.emergency_contact_phone ?? "",
  });
  const [avatarBusy, setAvatarBusy] = useState(false);
  const [pw, setPw] = useState({ current_password: "", new_password: "" });
  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [key]: e.target.value });
  const nullable = (v: string) => v.trim() || null;

  const save = useAction(
    (extra: { avatar_media_id?: number | null } = {}) =>
      api.patch("/api/me", {
        first_name: form.first_name.trim(),
        last_name: form.last_name.trim(),
        phone: nullable(form.phone),
        university: nullable(form.university),
        faculty: nullable(form.faculty),
        study_year: form.study_year ? Number(form.study_year) : null,
        home_city: nullable(form.home_city),
        emergency_contact_name: nullable(form.emergency_contact_name),
        emergency_contact_phone: nullable(form.emergency_contact_phone),
        ...extra,
      }),
    { success: "Профіль збережено", invalidate: [["me"]] },
  );
  const changePassword = useAction(() => api.post("/api/me/password", pw), {
    success: "Пароль змінено. Інші пристрої вийшли з акаунта.",
    onSuccess: () => setPw({ current_password: "", new_password: "" }),
  });
  const logoutAll = useAction(() => api.post("/api/auth/logout-all"), {
    onSuccess: async () => {
      await signOut();
      navigate("/login");
    },
  });

  async function uploadAvatar(file: File | undefined) {
    if (!file) return;
    setAvatarBusy(true);
    try {
      const media = await api.upload(file);
      await save.mutateAsync({ avatar_media_id: media.media_id });
      await refresh();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Не вдалося завантажити фото");
    } finally {
      setAvatarBusy(false);
    }
  }

  const name = `${user.first_name} ${user.last_name}`;
  return (
    <div className="max-w-2xl">
      <PageHeader title="Профіль" />
      <Card className="p-5 flex items-center gap-4">
        <Avatar name={name} url={user.avatar_url} size={64} />
        <div className="flex-1 min-w-0">
          <p className="font-semibold text-lg">{name}</p>
          <p className="text-sm text-muted truncate">{user.email}</p>
        </div>
        <label className={cx("text-sm text-pine-700 font-medium cursor-pointer hover:underline", avatarBusy && "opacity-50")}>
          {avatarBusy ? "Завантаження…" : "Змінити фото"}
          <input type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={(e) => uploadAvatar(e.target.files?.[0])} />
        </label>
      </Card>

      <Card className="p-5 mt-5">
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate({});
          }}
        >
          <div className="grid sm:grid-cols-2 gap-3">
            <Field label="Ім'я">{(id) => <Input id={id} required value={form.first_name} onChange={set("first_name")} />}</Field>
            <Field label="Прізвище">{(id) => <Input id={id} required value={form.last_name} onChange={set("last_name")} />}</Field>
          </div>
          <Field label="Телефон" hint="Бачить лише персонал гуртожитку.">{(id) => <Input id={id} type="tel" value={form.phone} onChange={set("phone")} />}</Field>
          <div className="grid sm:grid-cols-[1fr_1fr_110px] gap-3">
            <Field label="Заклад освіти">{(id) => <Input id={id} value={form.university} onChange={set("university")} />}</Field>
            <Field label="Факультет">{(id) => <Input id={id} value={form.faculty} onChange={set("faculty")} />}</Field>
            <Field label="Курс">{(id) => <Input id={id} type="number" min={1} max={8} value={form.study_year} onChange={set("study_year")} />}</Field>
          </div>
          <Field label="Рідне місто">{(id) => <Input id={id} value={form.home_city} onChange={set("home_city")} />}</Field>
          <div className="grid sm:grid-cols-2 gap-3">
            <Field label="Контакт на випадок надзвичайної ситуації">{(id) => <Input id={id} placeholder="Ім'я, ким є" value={form.emergency_contact_name} onChange={set("emergency_contact_name")} />}</Field>
            <Field label="Його телефон">{(id) => <Input id={id} type="tel" value={form.emergency_contact_phone} onChange={set("emergency_contact_phone")} />}</Field>
          </div>
          <Button type="submit" loading={save.isPending}>Зберегти</Button>
        </form>
      </Card>

      <Card className="p-5 mt-5">
        <h2 className="font-semibold mb-4">Пароль</h2>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            changePassword.mutate();
          }}
        >
          <Field label="Поточний пароль">{(id) => <Input id={id} type="password" autoComplete="current-password" value={pw.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} />}</Field>
          <Field label="Новий пароль" hint="Щонайменше 8 символів, літери й цифри.">{(id) => <Input id={id} type="password" autoComplete="new-password" value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} />}</Field>
          <Button type="submit" variant="secondary" loading={changePassword.isPending} disabled={!pw.current_password || pw.new_password.length < 8}>Змінити пароль</Button>
        </form>
      </Card>

      <div className="mt-5 flex flex-wrap gap-2">
        <Button variant="secondary" icon={<LogOut className="size-4" />} onClick={async () => { await signOut(); navigate("/"); }}>Вийти</Button>
        <Button variant="ghost" onClick={() => logoutAll.mutate()} loading={logoutAll.isPending}>Вийти на всіх пристроях</Button>
      </div>
    </div>
  );
}

export function NotificationsPage() {
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: ["notifications"],
    queryFn: () => api.get<{ items: Notification[]; unread: number }>("/api/me/notifications", { limit: 30 }),
  });
  const readAll = useAction(() => api.post("/api/me/notifications/read"), { invalidate: [["notifications"]] });
  const readOne = (id: number) => api.post("/api/me/notifications/read", undefined, { notification_id: id }).then(() => queryClient.invalidateQueries({ queryKey: ["notifications"] }));
  const { me } = useAuth();
  const target = (link: string | null) => {
    if (!link) return null;
    if (link.startsWith("/staff") && !me?.staff_properties.length) return null;
    return link;
  };

  return (
    <div className="max-w-2xl">
      <PageHeader
        title="Сповіщення"
        actions={query.data && query.data.unread > 0 && <Button variant="secondary" size="sm" icon={<CheckCheck className="size-4" />} onClick={() => readAll.mutate()}>Прочитати всі</Button>}
      />
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => query.refetch()} />
      ) : query.data.items.length === 0 ? (
        <Empty icon={<Bell />} title="Сповіщень немає" />
      ) : (
        <Card>
          <ul className="divide-y divide-line">
            {query.data.items.map((n) => {
              const link = target(n.link);
              const content = (
                <div className="flex gap-3 px-4 py-3.5">
                  <span className={cx("mt-2 size-2 rounded-full shrink-0", n.read_at ? "bg-transparent" : "bg-amber-500")} />
                  <div className="min-w-0 flex-1">
                    <p className={cx(!n.read_at && "font-semibold")}>{n.title}</p>
                    {n.body && <p className="text-sm text-ink-soft mt-0.5">{n.body}</p>}
                    <p className="text-xs text-muted mt-1">{fmtAgo(n.created_at)}</p>
                  </div>
                </div>
              );
              return (
                <li key={n.notification_id} className="hover:bg-paper">
                  {link ? (
                    <Link to={link} onClick={() => !n.read_at && readOne(n.notification_id)}>{content}</Link>
                  ) : (
                    <button className="w-full text-left" onClick={() => !n.read_at && readOne(n.notification_id)}>{content}</button>
                  )}
                </li>
              );
            })}
          </ul>
        </Card>
      )}
    </div>
  );
}
