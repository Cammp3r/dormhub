import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Bell, Copy, Flag, Megaphone, PartyPopper, Plus, RefreshCw, Siren, Trash2 } from "lucide-react";
import { api } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { AMENITIES, BUILDING_LABELS, ORG_KINDS, fmtAgo, fmtWhen, localInputToIso, plural, toLocalInput } from "../../lib/format";
import { useAction } from "../../lib/hooks";
import type { Announcement, BuildingStatus, EmergencyContact, EventItem, Photo, Safety, Shelter } from "../../lib/types";
import {
  Badge,
  Button,
  Card,
  Checkbox,
  Confirm,
  Empty,
  ErrorState,
  Field,
  Input,
  Loading,
  MediaPicker,
  Modal,
  PageHeader,
  SectionTitle,
  Segmented,
  Select,
  Textarea,
  cx,
  useToast,
} from "../../components/ui";
import { useStaffProperty } from "../../components/layouts";
import { PriorityBadge } from "../app/Announcements";
import { EventCard } from "../app/Community";
import { ShelterCard } from "../public/PropertyPage";

/* ---------- Оголошення ---------- */

function NewAnnouncement({ onClose }: { onClose: () => void }) {
  const property = useStaffProperty();
  const [form, setForm] = useState({ title: "", body: "", priority: "normal", requires_ack: false, pinned: false, floor: "" });
  const create = useAction(
    () => api.post(`/api/staff/${property.property_id}/announcements`, { ...form, floor: form.floor === "" ? null : Number(form.floor) }),
    { success: "Оголошення опубліковано, мешканці отримали сповіщення", invalidate: [["staff", property.property_id, "announcements"]], onSuccess: onClose },
  );
  return (
    <Modal open onClose={onClose} title="Нове оголошення" footer={<Button onClick={() => create.mutate()} loading={create.isPending} disabled={form.title.trim().length < 3 || form.body.trim().length < 3}>Опублікувати</Button>}>
      <div className="space-y-4">
        <Field label="Заголовок">{(id) => <Input id={id} maxLength={150} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />}</Field>
        <Field label="Текст">{(id) => <Textarea id={id} rows={6} value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} />}</Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Важливість">
            {(id) => (
              <Select id={id} value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>
                <option value="normal">Звичайне</option>
                <option value="important">Важливе</option>
                <option value="urgent">Термінове</option>
              </Select>
            )}
          </Field>
          <Field label="Для кого" hint="Порожньо - для всього будинку.">{(id) => <Input id={id} type="number" placeholder="Номер поверху" value={form.floor} onChange={(e) => setForm({ ...form, floor: e.target.value })} />}</Field>
        </div>
        <Checkbox checked={form.requires_ack} onChange={(v) => setForm({ ...form, requires_ack: v })} label="Потрібне підтвердження ознайомлення" hint="Ви бачитимете, хто ще не підтвердив, і зможете нагадати." />
        <Checkbox checked={form.pinned} onChange={(v) => setForm({ ...form, pinned: v })} label="Закріпити вгорі" />
      </div>
    </Modal>
  );
}

function PendingList({ announcement, onClose }: { announcement: Announcement; onClose: () => void }) {
  const property = useStaffProperty();
  const base = `/api/staff/${property.property_id}/announcements/${announcement.announcement_id}`;
  const query = useQuery({ queryKey: ["staff", property.property_id, "pending", announcement.announcement_id], queryFn: () => api.get<{ user_id: number; first_name: string; last_name: string; room_number: string }[]>(`${base}/pending`) });
  const remind = useAction(() => api.post<{ reminded: number } | undefined>(`${base}/remind`), { success: "Нагадування надіслано", onSuccess: onClose });
  return (
    <Modal open onClose={onClose} title="Ще не підтвердили" footer={<Button icon={<Bell className="size-4" />} onClick={() => remind.mutate()} loading={remind.isPending} disabled={!query.data?.length}>Нагадати всім</Button>}>
      {query.isPending ? <Loading /> : query.isError ? <ErrorState error={query.error} /> : query.data.length === 0 ? <p>Усі підтвердили.</p> : (
        <ul className="divide-y divide-line max-h-80 overflow-y-auto">
          {query.data.map((u) => (
            <li key={u.user_id} className="py-2 flex justify-between"><span>{u.first_name} {u.last_name}</span><span className="text-muted">кімн. {u.room_number}</span></li>
          ))}
        </ul>
      )}
    </Modal>
  );
}

export function StaffAnnouncements() {
  const property = useStaffProperty();
  const pid = property.property_id;
  const [creating, setCreating] = useState(false);
  const [pending, setPending] = useState<Announcement | null>(null);
  const [remove, setRemove] = useState<Announcement | null>(null);
  const query = useQuery({ queryKey: ["staff", pid, "announcements"], queryFn: () => api.get<Announcement[]>("/api/announcements", { property_id: pid, limit: 50 }) });
  const del = useAction(() => api.delete(`/api/staff/${pid}/announcements/${remove?.announcement_id}`), { success: "Оголошення видалено", invalidate: [["staff", pid, "announcements"]], onSuccess: () => setRemove(null) });

  return (
    <div>
      <PageHeader title="Оголошення" description="Публікуйте новини для всього будинку або окремого поверху. Мешканці отримують сповіщення." actions={<Button icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>Нове оголошення</Button>} />
      {query.isPending ? <Loading /> : query.isError ? <ErrorState error={query.error} /> : query.data.length === 0 ? <Empty icon={<Megaphone />} title="Оголошень ще немає" /> : (
        <div className="space-y-3">
          {query.data.map((a) => {
            const s = a.stats;
            const pct = s && s.audience ? Math.round(((a.requires_ack ? s.acks : s.reads) / s.audience) * 100) : 0;
            return (
              <Card key={a.announcement_id} className="p-4 sm:p-5">
                <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
                  <PriorityBadge priority={a.priority} />
                  {a.pinned && <Badge tone="pine">закріплено</Badge>}
                  {a.floor !== null && <Badge tone="pine">{a.floor} поверх</Badge>}
                  <span>{fmtWhen(a.created_at)} · {a.author_name}</span>
                </div>
                <h2 className="mt-1.5 font-semibold text-[17px]">{a.title}</h2>
                <p className="mt-1 text-sm text-ink-soft line-clamp-2 whitespace-pre-line">{a.body}</p>
                {s && (
                  <div className="mt-3">
                    <div className="flex justify-between text-sm mb-1">
                      <span className="text-ink-soft">{a.requires_ack ? "Підтвердили" : "Прочитали"}</span>
                      <span className="tabular-nums">{a.requires_ack ? s.acks : s.reads} з {s.audience} · {pct}%</span>
                    </div>
                    <div className="h-2 rounded-[4px] bg-line/60 overflow-hidden"><div className="h-full rounded-[4px] bg-pine-500" style={{ width: `${pct}%` }} /></div>
                  </div>
                )}
                <div className="mt-3 flex gap-2">
                  {a.requires_ack && <Button size="sm" variant="secondary" onClick={() => setPending(a)}>Хто не підтвердив</Button>}
                  <Button size="sm" variant="ghost" icon={<Trash2 className="size-4" />} onClick={() => setRemove(a)}>Видалити</Button>
                </div>
              </Card>
            );
          })}
        </div>
      )}
      {creating && <NewAnnouncement onClose={() => setCreating(false)} />}
      {pending && <PendingList announcement={pending} onClose={() => setPending(null)} />}
      <Confirm open={Boolean(remove)} onClose={() => setRemove(null)} onConfirm={() => del.mutate()} loading={del.isPending} title="Видалити оголошення?" confirmLabel="Видалити" danger>
        Мешканці більше не бачитимуть «{remove?.title}».
      </Confirm>
    </div>
  );
}

/* ---------- Події ---------- */

export function StaffEvents() {
  const property = useStaffProperty();
  const pid = property.property_id;
  const [open, setOpen] = useState(false);
  const start = new Date(Date.now() + 2 * 86400_000);
  start.setHours(18, 0, 0, 0);
  const [form, setForm] = useState({ title: "", description: "", location: "", starts_at: toLocalInput(start), ends_at: "", capacity: "" });
  const query = useQuery({ queryKey: ["staff", pid, "events"], queryFn: () => api.get<EventItem[]>("/api/events", { property_id: pid }) });
  const create = useAction(
    () => api.post(`/api/staff/${pid}/events`, { ...form, starts_at: localInputToIso(form.starts_at), ends_at: form.ends_at ? localInputToIso(form.ends_at) : null, capacity: form.capacity ? Number(form.capacity) : null }),
    { success: "Подію опубліковано", invalidate: [["staff", pid, "events"]], onSuccess: () => setOpen(false) },
  );
  const cancel = useAction((id: number) => api.post(`/api/staff/${pid}/events/${id}/cancel`), { success: "Подію скасовано, учасників повідомлено", invalidate: [["staff", pid, "events"]] });

  return (
    <div>
      <PageHeader title="Події" description="Толоки, кіновечори, зустрічі - з реєстрацією учасників." actions={<Button icon={<Plus className="size-4" />} onClick={() => setOpen(true)}>Нова подія</Button>} />
      {query.isPending ? <Loading /> : query.isError ? <ErrorState error={query.error} /> : query.data.length === 0 ? <Empty icon={<PartyPopper />} title="Подій немає" /> : (
        <div className="space-y-3">
          {query.data.map((e) => (
            <div key={e.event_id} className="relative">
              <EventCard event={e} />
              {!e.cancelled_at && (
                <Button size="sm" variant="ghost" className="absolute top-3 right-3" onClick={() => cancel.mutate(e.event_id)}>Скасувати</Button>
              )}
            </div>
          ))}
        </div>
      )}
      <Modal open={open} onClose={() => setOpen(false)} title="Нова подія" footer={<Button onClick={() => create.mutate()} loading={create.isPending} disabled={form.title.trim().length < 3}>Опублікувати</Button>}>
        <div className="space-y-4">
          <Field label="Назва">{(id) => <Input id={id} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />}</Field>
          <Field label="Опис">{(id) => <Textarea id={id} rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />}</Field>
          <Field label="Місце">{(id) => <Input id={id} value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} placeholder="Навчальна кімната, 1 поверх" />}</Field>
          <div className="grid sm:grid-cols-2 gap-3">
            <Field label="Початок">{(id) => <Input id={id} type="datetime-local" value={form.starts_at} onChange={(e) => setForm({ ...form, starts_at: e.target.value })} />}</Field>
            <Field label="Кінець (необов'язково)">{(id) => <Input id={id} type="datetime-local" value={form.ends_at} onChange={(e) => setForm({ ...form, ends_at: e.target.value })} />}</Field>
          </div>
          <Field label="Максимум учасників" hint="Порожньо - без обмежень.">{(id) => <Input id={id} type="number" min={1} value={form.capacity} onChange={(e) => setForm({ ...form, capacity: e.target.value })} />}</Field>
        </div>
      </Modal>
    </div>
  );
}

/* ---------- Модерація ---------- */

type Report = { report_id: number; reason: string; status: string; created_at: string; message_id: number; body: string; deleted_at: string | null; message_at: string; channel_name: string; author_name: string; reporter_name: string };

export function StaffModeration() {
  const property = useStaffProperty();
  const pid = property.property_id;
  const [status, setStatus] = useState("open");
  const query = useQuery({ queryKey: ["staff", pid, "reports", status], queryFn: () => api.get<Report[]>(`/api/staff/${pid}/reports`, { status }) });
  const resolve = useAction((p: { id: number; del: boolean }) => api.post(`/api/staff/${pid}/reports/${p.id}/resolve`, { delete_message: p.del }), { success: "Скаргу розглянуто", invalidate: [["staff", pid, "reports"]] });
  return (
    <div>
      <PageHeader title="Модерація чатів" description="Скарги мешканців на повідомлення. Видалене повідомлення замінюється позначкою для всіх." />
      <Segmented className="mb-4" value={status} onChange={setStatus} options={[{ value: "open", label: "Нові" }, { value: "resolved", label: "Розглянуті" }]} />
      {query.isPending ? <Loading /> : query.isError ? <ErrorState error={query.error} /> : query.data.length === 0 ? <Empty icon={<Flag />} title="Скарг немає" /> : (
        <div className="space-y-3">
          {query.data.map((r) => (
            <Card key={r.report_id} className="p-4">
              <p className="text-sm text-muted">{r.channel_name} · {fmtWhen(r.message_at)} · автор: {r.author_name}</p>
              <p className={cx("mt-2 border-l-2 border-line-strong pl-3", r.deleted_at && "italic text-muted")}>{r.deleted_at ? "Повідомлення видалено" : r.body}</p>
              <p className="mt-2 text-sm"><span className="text-ink-soft">Скарга від {r.reporter_name}:</span> {r.reason}</p>
              {status === "open" && (
                <div className="mt-3 flex gap-2">
                  <Button size="sm" variant="danger" onClick={() => resolve.mutate({ id: r.report_id, del: true })} disabled={Boolean(r.deleted_at)}>Видалити повідомлення</Button>
                  <Button size="sm" variant="secondary" onClick={() => resolve.mutate({ id: r.report_id, del: false })}>Залишити</Button>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

/* ---------- Безпека ---------- */

function ShelterForm({ shelter, onClose }: { shelter: Shelter | null; onClose: () => void }) {
  const property = useStaffProperty();
  const pid = property.property_id;
  const [form, setForm] = useState({
    name: shelter?.name ?? "",
    address: shelter?.address ?? "",
    description: shelter?.description ?? "",
    capacity: shelter?.capacity ? String(shelter.capacity) : "",
    walk_minutes: shelter?.walk_minutes !== null && shelter?.walk_minutes !== undefined ? String(shelter.walk_minutes) : "",
    has_power: shelter?.has_power ?? false,
    has_water: shelter?.has_water ?? false,
    has_internet: shelter?.has_internet ?? false,
    is_accessible: shelter?.is_accessible ?? false,
  });
  const body = () => ({ ...form, capacity: form.capacity ? Number(form.capacity) : null, walk_minutes: form.walk_minutes ? Number(form.walk_minutes) : null, lat: shelter?.lat ?? null, lng: shelter?.lng ?? null });
  const save = useAction(() => (shelter ? api.put(`/api/staff/${pid}/shelters/${shelter.shelter_id}`, body()) : api.post(`/api/staff/${pid}/shelters`, body())), { success: "Збережено", invalidate: [["safety"]], onSuccess: onClose });
  const del = useAction(() => api.delete(`/api/staff/${pid}/shelters/${shelter?.shelter_id}`), { success: "Укриття видалено", invalidate: [["safety"]], onSuccess: onClose });
  return (
    <Modal open onClose={onClose} title={shelter ? shelter.name : "Нове укриття"} footer={<>{shelter && <Button variant="ghost" onClick={() => del.mutate()} loading={del.isPending}>Видалити</Button>}<Button onClick={() => save.mutate()} loading={save.isPending} disabled={!form.name.trim() || !form.address.trim()}>Зберегти</Button></>}>
      <div className="space-y-4">
        <Field label="Назва">{(id) => <Input id={id} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />}</Field>
        <Field label="Адреса">{(id) => <Input id={id} value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />}</Field>
        <Field label="Як знайти вхід">{(id) => <Textarea id={id} rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />}</Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Хвилин пішки">{(id) => <Input id={id} type="number" min={0} value={form.walk_minutes} onChange={(e) => setForm({ ...form, walk_minutes: e.target.value })} />}</Field>
          <Field label="Місткість">{(id) => <Input id={id} type="number" min={1} value={form.capacity} onChange={(e) => setForm({ ...form, capacity: e.target.value })} />}</Field>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <Checkbox checked={form.has_power} onChange={(v) => setForm({ ...form, has_power: v })} label="Живлення" />
          <Checkbox checked={form.has_water} onChange={(v) => setForm({ ...form, has_water: v })} label="Вода" />
          <Checkbox checked={form.has_internet} onChange={(v) => setForm({ ...form, has_internet: v })} label="Інтернет" />
          <Checkbox checked={form.is_accessible} onChange={(v) => setForm({ ...form, is_accessible: v })} label="Безбар'єрне" />
        </div>
      </div>
    </Modal>
  );
}

export function StaffSafety() {
  const property = useStaffProperty();
  const pid = property.property_id;
  const query = useQuery({ queryKey: ["safety", pid], queryFn: () => api.get<Safety>("/api/safety", { property_id: pid }) });
  const [status, setStatus] = useState<(Omit<BuildingStatus, "updated_at" | "updated_by_name"> & { notify_residents: boolean }) | null>(null);
  const [shelter, setShelter] = useState<Shelter | null | undefined>(undefined);
  const [contact, setContact] = useState({ kind: "support", title: "", phone: "", description: "" });

  useEffect(() => {
    if (query.data && !status) {
      const { power, water, heating, internet, alert_active, note } = query.data.building;
      setStatus({ power, water, heating, internet, alert_active, note, notify_residents: true });
    }
  }, [query.data, status]);

  const save = useAction(() => api.put(`/api/staff/${pid}/building-status`, status), { success: "Стан будинку оновлено", invalidate: [["safety"], ["staff", pid, "dashboard"]] });
  const addContact = useAction(() => api.post(`/api/staff/${pid}/contacts`, contact), { success: "Контакт додано", invalidate: [["safety"]], onSuccess: () => setContact({ kind: "support", title: "", phone: "", description: "" }) });
  const delContact = useAction((id: number) => api.delete(`/api/staff/${pid}/contacts/${id}`), { invalidate: [["safety"]] });

  if (query.isPending || !status) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} />;
  const ownContacts = query.data.contacts.filter((c: EmergencyContact) => c.property_id === pid);

  const choice = <K extends "power" | "water" | "heating" | "internet">(key: K, label: string) => (
    <Field label={label}>
      {(id) => (
        <Select id={id} value={status[key]} onChange={(e) => setStatus({ ...status, [key]: e.target.value })}>
          {Object.entries(BUILDING_LABELS[key]).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </Select>
      )}
    </Field>
  );

  return (
    <div className="space-y-8">
      <PageHeader title="Безпека" description="Стан будинку бачать усі мешканці. Зміни можна розіслати сповіщенням." />
      <Card className="p-5">
        <SectionTitle>Стан будинку</SectionTitle>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          {choice("power", "Світло")}
          {choice("water", "Вода")}
          {choice("heating", "Опалення")}
          {choice("internet", "Інтернет")}
        </div>
        <Field label="Примітка для мешканців" className="mt-4">{(id) => <Input id={id} value={status.note} onChange={(e) => setStatus({ ...status, note: e.target.value })} placeholder="Генератор живить коридори та кухні до 22:00" />}</Field>
        <div className={cx("mt-4 rounded-xl p-3", status.alert_active ? "bg-danger-50" : "bg-paper")}>
          <Checkbox checked={status.alert_active} onChange={(v) => setStatus({ ...status, alert_active: v })} label={<span className="inline-flex items-center gap-1.5 font-medium"><Siren className="size-4 text-danger" />Оголосити тривогу вручну</span>} hint={`Автоматичні дані: ${query.data.alert.source === "manual" ? "не підключено (потрібен ALERTS_API_TOKEN)" : `alerts.in.ua, ${query.data.alert.region ?? ""}`}`} />
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-4">
          <Checkbox checked={status.notify_residents} onChange={(v) => setStatus({ ...status, notify_residents: v })} label="Надіслати сповіщення мешканцям" />
          <Button onClick={() => save.mutate()} loading={save.isPending}>Оновити</Button>
        </div>
        {query.data.building.updated_at && <p className="mt-2 text-xs text-muted">Останнє оновлення {fmtAgo(query.data.building.updated_at)} · {query.data.building.updated_by_name}</p>}
      </Card>

      <section>
        <SectionTitle action={<Button size="sm" icon={<Plus className="size-4" />} onClick={() => setShelter(null)}>Укриття</Button>}>Укриття</SectionTitle>
        <div className="grid sm:grid-cols-2 gap-3">
          {query.data.shelters.map((s) => (
            <button key={s.shelter_id} className="text-left" onClick={() => setShelter(s)}><ShelterCard shelter={s} /></button>
          ))}
        </div>
      </section>

      <section>
        <SectionTitle>Контакти гуртожитку</SectionTitle>
        <Card>
          <ul className="divide-y divide-line">
            {ownContacts.map((c) => (
              <li key={c.contact_id} className="px-4 py-3 flex items-center gap-3">
                <span className="flex-1"><span className="font-medium">{c.title}</span> <span className="text-muted">· {c.phone}</span>{c.description && <span className="block text-sm text-ink-soft">{c.description}</span>}</span>
                <button onClick={() => delContact.mutate(c.contact_id)} className="p-2 text-muted hover:text-danger" aria-label="Видалити"><Trash2 className="size-4" /></button>
              </li>
            ))}
          </ul>
          <div className="p-4 border-t border-line grid sm:grid-cols-[140px_1fr_160px_auto] gap-2 items-end">
            <Select value={contact.kind} onChange={(e) => setContact({ ...contact, kind: e.target.value })} aria-label="Тип">
              <option value="staff">Персонал</option>
              <option value="support">Підтримка</option>
              <option value="emergency">Екстрений</option>
            </Select>
            <Input placeholder="Назва (напр. Черговий)" value={contact.title} onChange={(e) => setContact({ ...contact, title: e.target.value })} />
            <Input placeholder="Телефон" value={contact.phone} onChange={(e) => setContact({ ...contact, phone: e.target.value })} />
            <Button onClick={() => addContact.mutate()} disabled={!contact.title.trim() || !contact.phone.trim()} loading={addContact.isPending}>Додати</Button>
          </div>
        </Card>
        <p className="mt-2 text-xs text-muted">Загальнодержавні номери (112, 101-104, 7333) показуються всім автоматично.</p>
      </section>

      {shelter !== undefined && <ShelterForm shelter={shelter} onClose={() => setShelter(undefined)} />}
    </div>
  );
}

/* ---------- Налаштування резиденції ---------- */

type Settings = {
  name: string; city: string; address: string; description: string; amenities: string[]; nearby_universities: string[];
  rules: string; check_in_info: string; floors: number | null; contact_phone: string | null; contact_email: string | null;
  lat: number | null; lng: number | null; guest_hours_from: string; guest_hours_to: string; overnight_guest_limit: number;
  is_published: boolean; cover_media_id: number | null; alert_region: string | null; alert_region_uid: number | null;
  join_code: string; cover_url: string | null; photos: Photo[];
};

export function StaffSettings() {
  const property = useStaffProperty();
  const pid = property.property_id;
  const toast = useToast();
  const query = useQuery({ queryKey: ["staff", pid, "settings"], queryFn: () => api.get<Settings>(`/api/staff/${pid}/settings`) });
  const [form, setForm] = useState<Settings | null>(null);
  useEffect(() => { if (query.data) setForm(query.data); }, [query.data]);

  const save = useAction(
    () => {
      const f = form!;
      return api.put(`/api/staff/${pid}/settings`, {
        name: f.name, city: f.city, address: f.address, description: f.description, amenities: f.amenities,
        nearby_universities: f.nearby_universities, rules: f.rules, check_in_info: f.check_in_info, floors: f.floors,
        contact_phone: f.contact_phone || null, contact_email: f.contact_email || null, lat: f.lat, lng: f.lng,
        guest_hours_from: f.guest_hours_from.slice(0, 5), guest_hours_to: f.guest_hours_to.slice(0, 5),
        overnight_guest_limit: f.overnight_guest_limit, is_published: f.is_published, cover_media_id: f.cover_media_id,
        alert_region: f.alert_region || null, alert_region_uid: f.alert_region_uid,
      });
    },
    { success: "Налаштування збережено", invalidate: [["staff", pid, "settings"], ["catalog"]] },
  );
  const regen = useAction(() => api.post<{ join_code: string }>(`/api/staff/${pid}/join-code`), { success: "Створено новий код. Старий більше не діє.", invalidate: [["staff", pid, "settings"]] });
  const addPhotos = async (photos: Photo[]) => {
    const fresh = photos.filter((p) => !form?.photos.some((q) => q.media_id === p.media_id));
    const removed = (form?.photos ?? []).filter((p) => !photos.some((q) => q.media_id === p.media_id));
    try {
      for (const p of fresh) await api.post(`/api/staff/${pid}/photos`, { media_id: p.media_id });
      for (const p of removed) await api.delete(`/api/staff/${pid}/photos/${p.media_id}`);
      query.refetch();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Помилка");
    }
  };

  if (query.isPending || !form) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} />;
  const set = <K extends keyof Settings>(key: K, value: Settings[K]) => setForm({ ...form, [key]: value });

  return (
    <div className="max-w-3xl space-y-6">
      <PageHeader title="Налаштування резиденції" actions={<Button onClick={() => save.mutate()} loading={save.isPending}>Зберегти</Button>} />

      <Card className="p-5">
        <SectionTitle>Код для мешканців</SectionTitle>
        <div className="flex flex-wrap items-center gap-3">
          <span className="font-mono text-2xl tracking-widest font-semibold bg-paper border border-line rounded-xl px-4 py-2">{form.join_code}</span>
          <Button variant="secondary" size="sm" icon={<Copy className="size-4" />} onClick={() => { navigator.clipboard?.writeText(form.join_code); toast.ok("Скопійовано"); }}>Копіювати</Button>
          <Button variant="ghost" size="sm" icon={<RefreshCw className="size-4" />} onClick={() => regen.mutate()} loading={regen.isPending}>Новий код</Button>
        </div>
        <p className="mt-2 text-sm text-ink-soft">Розмістіть код на дошці в холі: мешканці вводять його з номером кімнати, а ви підтверджуєте запит.</p>
      </Card>

      <Card className="p-5 space-y-4">
        <SectionTitle>Сторінка в каталозі</SectionTitle>
        <Checkbox checked={form.is_published} onChange={(v) => set("is_published", v)} label="Показувати в публічному каталозі" />
        <div className="grid sm:grid-cols-2 gap-3">
          <Field label="Назва">{(id) => <Input id={id} value={form.name} onChange={(e) => set("name", e.target.value)} />}</Field>
          <Field label="Місто">{(id) => <Input id={id} value={form.city} onChange={(e) => set("city", e.target.value)} />}</Field>
        </div>
        <Field label="Адреса">{(id) => <Input id={id} value={form.address} onChange={(e) => set("address", e.target.value)} />}</Field>
        <Field label="Опис">{(id) => <Textarea id={id} rows={4} value={form.description} onChange={(e) => set("description", e.target.value)} />}</Field>
        <Field label="Фото">{() => <MediaPicker value={form.photos} onChange={addPhotos} max={12} />}</Field>
        <div>
          <p className="text-sm font-medium mb-2">Зручності</p>
          <div className="flex flex-wrap gap-1.5">
            {["wifi", "laundry", "kitchen", "study_room", "shelter", "generator", "starlink", "security", "cctv", "gym", "elevator", "cleaning", "bedding", "bike_parking", "accessible"].map((a) => {
              const on = form.amenities.includes(a);
              return (
                <button key={a} type="button" onClick={() => set("amenities", on ? form.amenities.filter((x) => x !== a) : [...form.amenities, a])} className={cx("h-8 px-3 rounded-lg text-sm border", on ? "bg-pine-600 border-pine-600 text-white" : "border-line-strong hover:bg-paper")}>
                  {AMENITIES[a]}
                </button>
              );
            })}
          </div>
        </div>
        <Field label="Поруч заклади освіти" hint="Через кому.">{(id) => <Input id={id} value={form.nearby_universities.join(", ")} onChange={(e) => set("nearby_universities", e.target.value.split(",").map((s) => s.trim()).filter(Boolean))} />}</Field>
        <div className="grid grid-cols-3 gap-3">
          <Field label="Поверхів">{(id) => <Input id={id} type="number" value={form.floors ?? ""} onChange={(e) => set("floors", e.target.value ? Number(e.target.value) : null)} />}</Field>
          <Field label="Широта">{(id) => <Input id={id} type="number" step="0.0001" value={form.lat ?? ""} onChange={(e) => set("lat", e.target.value ? Number(e.target.value) : null)} />}</Field>
          <Field label="Довгота">{(id) => <Input id={id} type="number" step="0.0001" value={form.lng ?? ""} onChange={(e) => set("lng", e.target.value ? Number(e.target.value) : null)} />}</Field>
        </div>
      </Card>

      <Card className="p-5 space-y-4">
        <SectionTitle>Правила та заселення</SectionTitle>
        <Field label="Правила проживання">{(id) => <Textarea id={id} rows={6} value={form.rules} onChange={(e) => set("rules", e.target.value)} />}</Field>
        <Field label="Інформація для заселення">{(id) => <Textarea id={id} rows={3} value={form.check_in_info} onChange={(e) => set("check_in_info", e.target.value)} />}</Field>
        <div className="grid grid-cols-3 gap-3">
          <Field label="Гості з">{(id) => <Input id={id} type="time" value={form.guest_hours_from.slice(0, 5)} onChange={(e) => set("guest_hours_from", e.target.value)} />}</Field>
          <Field label="Гості до">{(id) => <Input id={id} type="time" value={form.guest_hours_to.slice(0, 5)} onChange={(e) => set("guest_hours_to", e.target.value)} />}</Field>
          <Field label="Ночівель на місяць">{(id) => <Input id={id} type="number" min={0} value={form.overnight_guest_limit} onChange={(e) => set("overnight_guest_limit", Number(e.target.value))} />}</Field>
        </div>
      </Card>

      <Card className="p-5 space-y-4">
        <SectionTitle>Контакти та тривоги</SectionTitle>
        <div className="grid sm:grid-cols-2 gap-3">
          <Field label="Телефон">{(id) => <Input id={id} value={form.contact_phone ?? ""} onChange={(e) => set("contact_phone", e.target.value)} />}</Field>
          <Field label="Пошта">{(id) => <Input id={id} type="email" value={form.contact_email ?? ""} onChange={(e) => set("contact_email", e.target.value)} />}</Field>
          <Field label="Регіон тривог">{(id) => <Input id={id} value={form.alert_region ?? ""} onChange={(e) => set("alert_region", e.target.value)} placeholder="м. Київ" />}</Field>
          <Field label="UID регіону alerts.in.ua" hint="Київ - 31, Львівська обл. - 27.">{(id) => <Input id={id} type="number" value={form.alert_region_uid ?? ""} onChange={(e) => set("alert_region_uid", e.target.value ? Number(e.target.value) : null)} />}</Field>
        </div>
      </Card>
      <Button onClick={() => save.mutate()} loading={save.isPending}>Зберегти</Button>
    </div>
  );
}

/* ---------- Адміністрування ---------- */

type Org = { organization_id: number; kind: string; name: string; short_name: string | null; city: string; properties: number };
type AdminProperty = { property_id: number; name: string; city: string; address: string; is_published: boolean; join_code: string; organization_name: string; rooms: number; residents: number };
type StaffMember = { assignment_id: number; role: string; user_id: number; first_name: string; last_name: string; email: string };
type AuditEntry = { audit_id: number; action: string; entity_type: string; entity_id: number | null; details: Record<string, unknown>; created_at: string; actor_name: string | null };

export function StaffAdmin() {
  const { me, refresh } = useAuth();
  const property = useStaffProperty();
  const pid = property.property_id;
  const [tab, setTab] = useState<"team" | "audit" | "properties">("team");
  const staff = useQuery({ queryKey: ["admin", pid, "staff"], queryFn: () => api.get<StaffMember[]>(`/api/admin/properties/${pid}/staff`), enabled: tab === "team" });
  const audit = useQuery({ queryKey: ["admin", pid, "audit"], queryFn: () => api.get<AuditEntry[]>(`/api/admin/properties/${pid}/audit`, { limit: 100 }), enabled: tab === "audit" });
  const orgs = useQuery({ queryKey: ["admin", "orgs"], queryFn: () => api.get<Org[]>("/api/admin/organizations"), enabled: tab === "properties" });
  const props = useQuery({ queryKey: ["admin", "properties"], queryFn: () => api.get<AdminProperty[]>("/api/admin/properties"), enabled: tab === "properties" });
  const [member, setMember] = useState({ email: "", role: "technician" });
  const [newProp, setNewProp] = useState({ organization_id: "", name: "", city: "", address: "" });
  const [newOrg, setNewOrg] = useState({ kind: "university", name: "", city: "" });

  const addMember = useAction(() => api.post(`/api/admin/properties/${pid}/staff`, member), { success: "Працівника додано", invalidate: [["admin", pid, "staff"]], onSuccess: () => setMember({ email: "", role: "technician" }) });
  const removeMember = useAction((id: number) => api.delete(`/api/admin/properties/${pid}/staff/${id}`), { success: "Доступ відкликано", invalidate: [["admin", pid, "staff"]] });
  const createProp = useAction(() => api.post(`/api/admin/properties`, { ...newProp, organization_id: Number(newProp.organization_id) }), {
    success: "Резиденцію створено",
    invalidate: [["admin", "properties"], ["admin", "orgs"]],
    onSuccess: () => { setNewProp({ organization_id: "", name: "", city: "", address: "" }); refresh(); },
  });
  const createOrg = useAction(() => api.post(`/api/admin/organizations`, newOrg), { success: "Організацію створено", invalidate: [["admin", "orgs"]], onSuccess: () => setNewOrg({ kind: "university", name: "", city: "" }) });

  return (
    <div>
      <PageHeader title="Адміністрування" description={`${property.name}: команда, журнал дій${me?.is_superadmin ? ", резиденції платформи" : ""}.`} />
      <Segmented className="mb-5" value={tab} onChange={setTab} options={[{ value: "team", label: "Команда" }, { value: "audit", label: "Журнал дій" }, ...(me?.is_superadmin ? [{ value: "properties" as const, label: "Резиденції" }] : [])]} />

      {tab === "team" && (staff.isPending ? <Loading /> : staff.isError ? <ErrorState error={staff.error} /> : (
        <Card>
          <ul className="divide-y divide-line">
            {staff.data.map((s) => (
              <li key={s.assignment_id} className="px-4 py-3 flex items-center gap-3">
                <span className="flex-1"><span className="font-medium">{s.first_name} {s.last_name}</span> <span className="text-sm text-muted">· {s.email}</span></span>
                <Badge tone={s.role === "staff" ? "pine" : "info"}>{s.role === "staff" ? "комендант" : "технік"}</Badge>
                {s.user_id !== me?.user.user_id && <button onClick={() => removeMember.mutate(s.assignment_id)} className="p-2 text-muted hover:text-danger" aria-label="Відкликати доступ"><Trash2 className="size-4" /></button>}
              </li>
            ))}
          </ul>
          <div className="p-4 border-t border-line grid sm:grid-cols-[1fr_160px_auto] gap-2">
            <Input type="email" placeholder="Пошта зареєстрованого користувача" value={member.email} onChange={(e) => setMember({ ...member, email: e.target.value })} />
            <Select value={member.role} onChange={(e) => setMember({ ...member, role: e.target.value })}>
              <option value="technician">Технік</option>
              {me?.is_superadmin && <option value="staff">Комендант</option>}
            </Select>
            <Button onClick={() => addMember.mutate()} loading={addMember.isPending} disabled={!member.email.includes("@")}>Додати</Button>
          </div>
        </Card>
      ))}

      {tab === "audit" && (audit.isPending ? <Loading /> : audit.isError ? <ErrorState error={audit.error} /> : audit.data.length === 0 ? <Empty title="Записів немає" /> : (
        <Card>
          <ul className="divide-y divide-line text-sm">
            {audit.data.map((a) => (
              <li key={a.audit_id} className="px-4 py-2.5 flex flex-wrap gap-x-3">
                <span className="text-muted w-36 shrink-0">{fmtWhen(a.created_at)}</span>
                <span className="font-medium">{a.actor_name ?? "система"}</span>
                <span className="text-ink-soft">{a.action} · {a.entity_type}{a.entity_id ? ` #${a.entity_id}` : ""}</span>
                {Object.keys(a.details ?? {}).length > 0 && <span className="text-muted truncate max-w-full">{JSON.stringify(a.details)}</span>}
              </li>
            ))}
          </ul>
        </Card>
      ))}

      {tab === "properties" && (
        <div className="space-y-6">
          {props.isPending ? <Loading /> : props.isError ? <ErrorState error={props.error} /> : (
            <Card>
              <ul className="divide-y divide-line">
                {props.data.map((p) => (
                  <li key={p.property_id} className="px-4 py-3 flex flex-wrap items-center gap-3">
                    <span className="flex-1 min-w-[200px]"><span className="font-medium">{p.name}</span><span className="block text-sm text-muted">{p.organization_name} · {p.city}, {p.address}</span></span>
                    <span className="text-sm text-ink-soft">{plural(p.rooms, "кімната", "кімнати", "кімнат")} · {plural(p.residents, "мешканець", "мешканці", "мешканців")}</span>
                    <span className="font-mono text-sm">{p.join_code}</span>
                    {!p.is_published && <Badge tone="muted">приховано</Badge>}
                  </li>
                ))}
              </ul>
            </Card>
          )}
          <Card className="p-5">
            <SectionTitle>Нова резиденція</SectionTitle>
            <div className="grid sm:grid-cols-2 gap-3">
              <Select value={newProp.organization_id} onChange={(e) => setNewProp({ ...newProp, organization_id: e.target.value })} aria-label="Організація">
                <option value="">Організація</option>
                {orgs.data?.map((o) => <option key={o.organization_id} value={o.organization_id}>{o.name}</option>)}
              </Select>
              <Input placeholder="Назва" value={newProp.name} onChange={(e) => setNewProp({ ...newProp, name: e.target.value })} />
              <Input placeholder="Місто" value={newProp.city} onChange={(e) => setNewProp({ ...newProp, city: e.target.value })} />
              <Input placeholder="Адреса" value={newProp.address} onChange={(e) => setNewProp({ ...newProp, address: e.target.value })} />
            </div>
            <Button className="mt-3" onClick={() => createProp.mutate()} loading={createProp.isPending} disabled={!newProp.organization_id || !newProp.name || !newProp.city || newProp.address.length < 3}>Створити</Button>
            <p className="mt-2 text-xs text-muted">Резиденція з'явиться у списку зліва: налаштуйте кімнати й додайте коменданта на вкладці «Команда».</p>
          </Card>
          {me?.is_superadmin && (
            <Card className="p-5">
              <SectionTitle>Нова організація</SectionTitle>
              <div className="grid sm:grid-cols-[180px_1fr_160px] gap-3">
                <Select value={newOrg.kind} onChange={(e) => setNewOrg({ ...newOrg, kind: e.target.value })}>
                  {Object.entries(ORG_KINDS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </Select>
                <Input placeholder="Повна назва" value={newOrg.name} onChange={(e) => setNewOrg({ ...newOrg, name: e.target.value })} />
                <Input placeholder="Місто" value={newOrg.city} onChange={(e) => setNewOrg({ ...newOrg, city: e.target.value })} />
              </div>
              <Button className="mt-3" onClick={() => createOrg.mutate()} loading={createOrg.isPending} disabled={newOrg.name.length < 2}>Створити</Button>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
