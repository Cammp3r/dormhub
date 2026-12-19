import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { CalendarClock, KeyRound, Package, Plus, Search, Wrench } from "lucide-react";
import { api } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { CARRIERS, FACILITY_KINDS, GUEST_STATUS, MAINTENANCE_STATE, PRIORITY, fmtAgo, fmtTime, fmtWhen, isoDay } from "../../lib/format";
import { useAction } from "../../lib/hooks";
import type { Facility, GuestVisit, MaintenanceRequest, MaintenanceState, Parcel } from "../../lib/types";
import { Badge, Button, Card, Checkbox, Empty, ErrorState, Field, Input, KeyValue, Loading, Modal, PageHeader, PhotoStrip, Segmented, Select, Textarea, cx } from "../../components/ui";
import { useStaffProperty } from "../../components/layouts";
import { RequestTimeline } from "../app/Maintenance";

/* ---------- Звернення: канбан ---------- */

const COLUMNS: MaintenanceState[] = ["new", "assigned", "in_progress", "resolved"];

function RequestModal({ request, onClose, isManager }: { request: MaintenanceRequest; onClose: () => void; isManager: boolean }) {
  const property = useStaffProperty();
  const pid = property.property_id;
  const techs = useQuery({ queryKey: ["staff", pid, "technicians"], queryFn: () => api.get<{ user_id: number; name: string; role: string; open_requests: number }[]>(`/api/staff/${pid}/technicians`), enabled: isManager });
  const [comment, setComment] = useState("");
  const update = useAction((body: { state?: MaintenanceState; assigned_to?: number }) => api.post(`/api/staff/${pid}/maintenance/${request.request_id}/update`, { ...body, comment }), {
    success: "Оновлено",
    invalidate: [["staff", pid, "maintenance"]],
    onSuccess: onClose,
  });
  const actions: { state: MaintenanceState; label: string; variant?: "primary" | "secondary" | "danger" }[] = [];
  if (["new", "assigned"].includes(request.state)) actions.push({ state: "in_progress", label: "Взяти в роботу" });
  if (["assigned", "in_progress"].includes(request.state)) actions.push({ state: "resolved", label: "Виконано" });
  if (isManager && request.state === "resolved") actions.push({ state: "closed", label: "Закрити", variant: "secondary" });
  if (isManager && ["new", "assigned"].includes(request.state)) actions.push({ state: "cancelled", label: "Скасувати", variant: "danger" });

  return (
    <Modal open onClose={onClose} title={`№${request.request_id} · ${request.category}`} wide>
      <div className="grid md:grid-cols-2 gap-6">
        <div>
          <div className="flex flex-wrap gap-1.5 mb-3">
            <Badge tone={MAINTENANCE_STATE[request.state].tone}>{MAINTENANCE_STATE[request.state].label}</Badge>
            <Badge tone={PRIORITY[request.priority].tone}>{PRIORITY[request.priority].label}</Badge>
          </div>
          <p className="text-[15px] whitespace-pre-line">{request.description}</p>
          {request.photos.length > 0 && <div className="mt-3"><PhotoStrip photos={request.photos} /></div>}
          <div className="mt-4">
            <KeyValue
              items={[
                ["Мешканець", request.author_name],
                ["Телефон", request.author_phone ? <a className="text-pine-700" href={`tel:${request.author_phone.replace(/\s/g, "")}`}>{request.author_phone}</a> : "-"],
                ["Де", request.location === "room" ? `Кімната ${request.room_number ?? "-"}${request.floor !== null ? `, ${request.floor} пов.` : ""}` : request.location_note || "Спільне приміщення"],
                ["Заходити без мешканця", request.location === "room" ? (request.permission_to_enter ? "можна" : "ні, домовитися") : "-"],
                ["Виконавець", request.assignee_name ?? "не призначено"],
              ]}
            />
          </div>
        </div>
        <div className="space-y-4">
          {isManager && !["closed", "cancelled"].includes(request.state) && (
            <Field label="Призначити техніка">
              {(id) => (
                <Select id={id} value={request.assigned_to ?? ""} onChange={(e) => e.target.value && update.mutate({ assigned_to: Number(e.target.value) })}>
                  <option value="">Оберіть</option>
                  {techs.data?.map((t) => <option key={t.user_id} value={t.user_id}>{t.name} ({t.open_requests} відкритих)</option>)}
                </Select>
              )}
            </Field>
          )}
          {actions.length > 0 && (
            <>
              <Field label="Коментар для мешканця">{(id) => <Textarea id={id} rows={2} value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Прийду завтра до 12:00" />}</Field>
              <div className="flex flex-wrap gap-2">
                {actions.map((a) => (
                  <Button key={a.state} variant={a.variant ?? "primary"} loading={update.isPending && update.variables?.state === a.state} onClick={() => update.mutate({ state: a.state })}>{a.label}</Button>
                ))}
              </div>
            </>
          )}
          <div>
            <p className="font-semibold mb-2">Історія</p>
            <RequestTimeline request={request} />
          </div>
          {request.rating && <p className="text-sm">Оцінка мешканця: {request.rating}/5 {request.rating_comment && `- ${request.rating_comment}`}</p>}
        </div>
      </div>
    </Modal>
  );
}

export function StaffMaintenance() {
  const property = useStaffProperty();
  const { me } = useAuth();
  const pid = property.property_id;
  const isManager = property.role === "staff" || Boolean(me?.is_superadmin);
  const [mine, setMine] = useState(!isManager);
  const [open, setOpen] = useState<MaintenanceRequest | null>(null);
  const query = useQuery({
    queryKey: ["staff", pid, "maintenance", mine],
    queryFn: () => api.get<MaintenanceRequest[]>(`/api/staff/${pid}/maintenance`, { mine: mine || undefined, limit: 200 }),
    refetchInterval: 60_000,
  });
  const current = open && query.data?.find((r) => r.request_id === open.request_id);

  return (
    <div>
      <PageHeader
        title="Звернення на ремонт"
        actions={isManager && <Segmented value={mine ? "mine" : "all"} onChange={(v) => setMine(v === "mine")} options={[{ value: "all", label: "Усі" }, { value: "mine", label: "Мої" }]} />}
      />
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => query.refetch()} />
      ) : (
        <div className="grid md:grid-cols-2 xl:grid-cols-4 gap-4 items-start">
          {COLUMNS.map((state) => {
            const items = query.data.filter((r) => r.state === state);
            return (
              <section key={state} className="bg-line/40 rounded-2xl p-2">
                <h2 className="px-2 py-1.5 font-semibold flex items-center justify-between">
                  {MAINTENANCE_STATE[state].label}
                  <span className="text-sm text-muted tabular-nums">{items.length}</span>
                </h2>
                <div className="space-y-2 mt-1">
                  {items.length === 0 && <p className="px-2 py-4 text-sm text-muted text-center">Порожньо</p>}
                  {items.map((r) => (
                    <button key={r.request_id} onClick={() => setOpen(r)} className="w-full text-left bg-card border border-line rounded-xl p-3 hover:border-pine-200">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium text-[15px]">{r.category}</span>
                        {r.priority !== "normal" && <Badge tone={PRIORITY[r.priority].tone}>{PRIORITY[r.priority].label}</Badge>}
                      </div>
                      <p className="text-sm text-ink-soft line-clamp-2 mt-0.5">{r.description}</p>
                      <p className="text-xs text-muted mt-1.5">
                        {r.location === "room" ? `кімн. ${r.room_number ?? "-"}` : "спільне"} · {fmtAgo(r.created_at)}
                        {r.assignee_name && ` · ${r.assignee_name}`}
                      </p>
                    </button>
                  ))}
                </div>
              </section>
            );
          })}
        </div>
      )}
      {query.data && query.data.length === 0 && <Empty icon={<Wrench />} title="Звернень немає" />}
      {current && <RequestModal request={current} onClose={() => setOpen(null)} isManager={isManager} />}
    </div>
  );
}

/* ---------- Посилки ---------- */

type ResidentLite = { user_id: number; first_name: string; last_name: string; room_number: string };

function RegisterParcel({ onClose }: { onClose: () => void }) {
  const property = useStaffProperty();
  const pid = property.property_id;
  const [q, setQ] = useState("");
  const [recipient, setRecipient] = useState<ResidentLite | null>(null);
  const [form, setForm] = useState({ carrier: "nova_poshta", tracking_number: "", note: "" });
  const search = useQuery({
    queryKey: ["staff", pid, "residents", "lookup", q],
    queryFn: () => api.get<{ items: ResidentLite[] }>(`/api/staff/${pid}/residents`, { q, limit: 8 }),
    enabled: q.trim().length >= 2 && !recipient,
  });
  const create = useAction(() => api.post(`/api/staff/${pid}/parcels`, { recipient_id: recipient?.user_id, ...form }), {
    success: "Посилку зареєстровано, мешканець отримав код",
    invalidate: [["staff", pid, "parcels"]],
    onSuccess: onClose,
  });
  return (
    <Modal open onClose={onClose} title="Прийняти посилку" footer={<Button onClick={() => create.mutate()} loading={create.isPending} disabled={!recipient}>Зареєструвати</Button>}>
      <div className="space-y-4">
        <Field label="Отримувач">
          {(id) =>
            recipient ? (
              <div className="flex items-center justify-between rounded-xl border border-pine-200 bg-pine-50 px-3.5 h-11">
                <span>{recipient.first_name} {recipient.last_name} · кімн. {recipient.room_number}</span>
                <button className="text-sm text-pine-700" onClick={() => setRecipient(null)}>Змінити</button>
              </div>
            ) : (
              <div>
                <Input id={id} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Прізвище або номер кімнати" autoFocus />
                {search.data && (
                  <ul className="mt-1 border border-line rounded-xl divide-y divide-line max-h-56 overflow-y-auto">
                    {search.data.items.length === 0 && <li className="px-3 py-2 text-sm text-muted">Нікого не знайдено</li>}
                    {search.data.items.map((r) => (
                      <li key={r.user_id}>
                        <button className="w-full text-left px-3 py-2 hover:bg-paper" onClick={() => setRecipient(r)}>
                          {r.first_name} {r.last_name} <span className="text-muted">· кімн. {r.room_number}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )
          }
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Служба">
            {(id) => (
              <Select id={id} value={form.carrier} onChange={(e) => setForm({ ...form, carrier: e.target.value })}>
                {Object.entries(CARRIERS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </Select>
            )}
          </Field>
          <Field label="ТТН (необов'язково)">{(id) => <Input id={id} value={form.tracking_number} onChange={(e) => setForm({ ...form, tracking_number: e.target.value })} />}</Field>
        </div>
        <Field label="Примітка">{(id) => <Input id={id} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} placeholder="Велика коробка, на складі" />}</Field>
      </div>
    </Modal>
  );
}

export function StaffParcels() {
  const property = useStaffProperty();
  const pid = property.property_id;
  const [status, setStatus] = useState("awaiting");
  const [q, setQ] = useState("");
  const [creating, setCreating] = useState(false);
  const [handover, setHandover] = useState<Parcel | null>(null);
  const [code, setCode] = useState("");
  const query = useQuery({ queryKey: ["staff", pid, "parcels", status, q], queryFn: () => api.get<Parcel[]>(`/api/staff/${pid}/parcels`, { status, q }) });
  const give = useAction(() => api.post(`/api/staff/${pid}/parcels/${handover?.parcel_id}/handover`, { code }), {
    success: "Посилку видано",
    invalidate: [["staff", pid, "parcels"]],
    onSuccess: () => { setHandover(null); setCode(""); },
  });
  const ret = useAction((id: number) => api.post(`/api/staff/${pid}/parcels/${id}/return`), { success: "Позначено як повернуту", invalidate: [["staff", pid, "parcels"]] });

  return (
    <div>
      <PageHeader title="Посилки" description="Мешканець отримує сповіщення та 4-значний код. Видавайте лише за кодом." actions={<Button icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>Прийняти посилку</Button>} />
      <div className="flex flex-wrap gap-3 mb-4">
        <Segmented value={status} onChange={setStatus} options={[{ value: "awaiting", label: "Чекають" }, { value: "collected", label: "Видані" }, { value: "returned", label: "Повернуті" }]} />
        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 size-4 text-muted" />
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Прізвище, кімната або ТТН" className="pl-10" />
        </div>
      </div>
      {query.isPending ? <Loading /> : query.isError ? <ErrorState error={query.error} /> : query.data.length === 0 ? (
        <Empty icon={<Package />} title="Посилок немає" />
      ) : (
        <Card>
          <ul className="divide-y divide-line">
            {query.data.map((p) => (
              <li key={p.parcel_id} className="px-4 py-3 flex flex-wrap items-center gap-3">
                <div className="flex-1 min-w-[200px]">
                  <p className="font-medium">{p.recipient_name} <span className="text-muted font-normal">· кімн. {p.room_number}</span></p>
                  <p className="text-sm text-ink-soft">{CARRIERS[p.carrier]}{p.tracking_number && ` · ${p.tracking_number}`} · {fmtWhen(p.received_at)}{p.note && ` · ${p.note}`}</p>
                </div>
                {p.status === "awaiting" ? (
                  <>
                    <Button size="sm" onClick={() => setHandover(p)}>Видати</Button>
                    <Button size="sm" variant="ghost" onClick={() => ret.mutate(p.parcel_id)}>Повернути</Button>
                  </>
                ) : (
                  <span className="text-sm text-muted">{p.status === "collected" ? `видано ${fmtWhen(p.collected_at)}` : "повернуто"}</span>
                )}
              </li>
            ))}
          </ul>
        </Card>
      )}
      {creating && <RegisterParcel onClose={() => setCreating(false)} />}
      <Modal open={Boolean(handover)} onClose={() => setHandover(null)} title="Видача посилки" footer={<Button onClick={() => give.mutate()} loading={give.isPending} disabled={!/^\d{4}$/.test(code)}>Підтвердити видачу</Button>}>
        <p className="mb-3">{handover?.recipient_name}, кімната {handover?.room_number}</p>
        <Field label="Код, який назвав мешканець">
          {(id) => <Input id={id} inputMode="numeric" maxLength={4} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} className="font-mono text-2xl tracking-[0.4em] text-center !h-14" autoFocus />}
        </Field>
      </Modal>
    </div>
  );
}

/* ---------- Гості ---------- */

export function StaffGuests() {
  const property = useStaffProperty();
  const pid = property.property_id;
  const [view, setView] = useState<"pending" | "day">("day");
  const [day, setDay] = useState(isoDay(new Date()));
  const query = useQuery({
    queryKey: ["staff", pid, "guests", view, day],
    queryFn: () => api.get<GuestVisit[]>(`/api/staff/${pid}/guests`, view === "pending" ? { pending: true } : { day }),
    refetchInterval: 60_000,
  });
  const act = useAction((p: { id: number; action: string }) => api.post(`/api/staff/${pid}/guests/${p.id}`, { action: p.action, note: "" }), { invalidate: [["staff", pid, "guests"]] });
  const btn = (g: GuestVisit, action: string, label: string, variant: "primary" | "secondary" | "danger" = "primary") => (
    <Button size="sm" variant={variant} loading={act.isPending && act.variables?.id === g.visit_id && act.variables.action === action} onClick={() => act.mutate({ id: g.visit_id, action })}>{label}</Button>
  );

  return (
    <div>
      <PageHeader title="Гості" description="Журнал візитів для вахти: хто прийшов, до кого і до котрої." />
      <div className="flex flex-wrap gap-3 mb-4 items-center">
        <Segmented value={view} onChange={setView} options={[{ value: "day", label: "За день" }, { value: "pending", label: "Ночівлі на погодження" }]} />
        {view === "day" && <Input type="date" value={day} onChange={(e) => setDay(e.target.value)} className="!w-44" />}
      </div>
      {query.isPending ? <Loading /> : query.isError ? <ErrorState error={query.error} /> : query.data.length === 0 ? (
        <Empty icon={<KeyRound />} title="Візитів немає" />
      ) : (
        <Card>
          <ul className="divide-y divide-line">
            {query.data.map((g) => (
              <li key={g.visit_id} className="px-4 py-3 flex flex-wrap items-center gap-3">
                <div className="flex-1 min-w-[220px]">
                  <p className="font-medium">{g.guest_name}{g.overnight && <Badge tone="info" className="ml-2">ночівля</Badge>}</p>
                  <p className="text-sm text-ink-soft">до {g.host_name}, кімн. {g.room_number} · {fmtWhen(g.starts_at)}-{g.overnight ? fmtWhen(g.ends_at) : fmtTime(g.ends_at)}{g.guest_phone && ` · ${g.guest_phone}`}</p>
                </div>
                <Badge tone={GUEST_STATUS[g.status].tone}>{GUEST_STATUS[g.status].label}</Badge>
                {g.status === "pending" && <>{btn(g, "approve", "Погодити")}{btn(g, "reject", "Відхилити", "secondary")}</>}
                {g.status === "approved" && btn(g, "check_in", "Прийшов")}
                {g.status === "checked_in" && btn(g, "check_out", "Пішов", "secondary")}
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}

/* ---------- Приміщення ---------- */

function FacilityForm({ facility, onClose }: { facility: Facility | null; onClose: () => void }) {
  const property = useStaffProperty();
  const pid = property.property_id;
  const [form, setForm] = useState({
    name: facility?.name ?? "",
    kind: facility?.kind ?? "laundry",
    floor: facility?.floor !== null && facility?.floor !== undefined ? String(facility.floor) : "",
    slot_minutes: String(facility?.slot_minutes ?? 60),
    opens_at: facility?.opens_at.slice(0, 5) ?? "08:00",
    closes_at: facility?.closes_at.slice(0, 5) ?? "23:00",
    max_active_per_user: String(facility?.max_active_per_user ?? 2),
    is_active: facility?.is_active ?? true,
  });
  const save = useAction(
    () => {
      const body = { ...form, floor: form.floor === "" ? null : Number(form.floor), slot_minutes: Number(form.slot_minutes), max_active_per_user: Number(form.max_active_per_user) };
      return facility ? api.put(`/api/staff/${pid}/facilities/${facility.facility_id}`, body) : api.post(`/api/staff/${pid}/facilities`, body);
    },
    { success: "Збережено", invalidate: [["staff", pid, "facilities"]], onSuccess: onClose },
  );
  return (
    <Modal open onClose={onClose} title={facility ? facility.name : "Нове приміщення"} footer={<Button onClick={() => save.mutate()} loading={save.isPending} disabled={!form.name.trim()}>Зберегти</Button>}>
      <div className="space-y-4">
        <Field label="Назва">{(id) => <Input id={id} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Пральна машина № 3" />}</Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Тип">
            {(id) => (
              <Select id={id} value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value as Facility["kind"] })}>
                {Object.entries(FACILITY_KINDS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </Select>
            )}
          </Field>
          <Field label="Поверх">{(id) => <Input id={id} type="number" value={form.floor} onChange={(e) => setForm({ ...form, floor: e.target.value })} />}</Field>
          <Field label="Відкрито з">{(id) => <Input id={id} type="time" value={form.opens_at} onChange={(e) => setForm({ ...form, opens_at: e.target.value })} />}</Field>
          <Field label="до">{(id) => <Input id={id} type="time" value={form.closes_at} onChange={(e) => setForm({ ...form, closes_at: e.target.value })} />}</Field>
          <Field label="Слот, хв">{(id) => <Input id={id} type="number" min={15} max={240} step={15} value={form.slot_minutes} onChange={(e) => setForm({ ...form, slot_minutes: e.target.value })} />}</Field>
          <Field label="Макс. бронювань на людину">{(id) => <Input id={id} type="number" min={1} max={10} value={form.max_active_per_user} onChange={(e) => setForm({ ...form, max_active_per_user: e.target.value })} />}</Field>
        </div>
        <Checkbox checked={form.is_active} onChange={(v) => setForm({ ...form, is_active: v })} label="Доступне для бронювання" />
      </div>
    </Modal>
  );
}

export function StaffFacilities() {
  const property = useStaffProperty();
  const pid = property.property_id;
  const [edit, setEdit] = useState<Facility | null | undefined>(undefined);
  const query = useQuery({ queryKey: ["staff", pid, "facilities"], queryFn: () => api.get<Facility[]>(`/api/staff/${pid}/facilities`) });
  return (
    <div>
      <PageHeader title="Приміщення для бронювання" description="Пральні, сушарки, навчальні кімнати, кухні, спортзал." actions={<Button icon={<Plus className="size-4" />} onClick={() => setEdit(null)}>Додати</Button>} />
      {query.isPending ? <Loading /> : query.isError ? <ErrorState error={query.error} /> : query.data.length === 0 ? (
        <Empty icon={<CalendarClock />} title="Приміщень ще немає" />
      ) : (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {query.data.map((f) => (
            <Card key={f.facility_id} className={cx("p-4", !f.is_active && "opacity-60")}>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="font-semibold">{f.name}</p>
                  <p className="text-sm text-muted">{FACILITY_KINDS[f.kind]}{f.floor !== null && `, ${f.floor} пов.`}</p>
                </div>
                {!f.is_active && <Badge tone="muted">вимкнено</Badge>}
              </div>
              <p className="mt-2 text-sm text-ink-soft">{f.opens_at.slice(0, 5)}-{f.closes_at.slice(0, 5)} · слот {f.slot_minutes} хв · бронювань сьогодні: {f.bookings_today ?? 0}</p>
              <Button size="sm" variant="secondary" className="mt-3" onClick={() => setEdit(f)}>Налаштувати</Button>
            </Card>
          ))}
        </div>
      )}
      {edit !== undefined && <FacilityForm facility={edit} onClose={() => setEdit(undefined)} />}
    </div>
  );
}
