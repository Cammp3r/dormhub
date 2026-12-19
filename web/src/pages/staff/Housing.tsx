import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { BadgeCheck, ClipboardList, DoorOpen, Pencil, Plus, Search, Users } from "lucide-react";
import { api } from "../../lib/api";
import { APPLICATION_STATUS, ROOM_KINDS, fmtDate, fmtMoney, fmtWhen, plural } from "../../lib/format";
import { useAction } from "../../lib/hooks";
import type { ApplicationStatus, ConditionItem, Period, Photo, RoomKind, RoomType } from "../../lib/types";
import {
  Avatar,
  Badge,
  Button,
  Card,
  Checkbox,
  Empty,
  ErrorState,
  Field,
  Input,
  KeyValue,
  Loading,
  Modal,
  PageHeader,
  PhotoStrip,
  Segmented,
  Select,
  Textarea,
  cx,
} from "../../components/ui";
import { useStaffProperty } from "../../components/layouts";

type FreePlace = {
  place_id: number;
  place_number: number;
  room_id: number;
  room_number: string;
  floor: number | null;
  room_type_name: string | null;
  price_month: number | null;
  matches_preference?: boolean;
};

function PlacePicker({ places, value, onChange }: { places: FreePlace[]; value: number | null; onChange: (id: number) => void }) {
  if (!places.length) return <p className="text-sm text-danger">Вільних місць немає.</p>;
  return (
    <div className="max-h-72 overflow-y-auto scrollbar-thin border border-line rounded-xl divide-y divide-line">
      {places.map((p) => (
        <label key={p.place_id} className={cx("flex items-center gap-3 px-3 py-2.5 cursor-pointer hover:bg-paper", value === p.place_id && "bg-pine-50")}>
          <input type="radio" name="place" checked={value === p.place_id} onChange={() => onChange(p.place_id)} className="accent-pine-600" />
          <span className="flex-1 text-[15px]">
            Кімн. {p.room_number}, місце {p.place_number}
            <span className="text-muted text-sm"> · {p.floor ?? "-"} пов. · {p.room_type_name ?? "без типу"}</span>
          </span>
          {p.matches_preference && <Badge tone="ok">як бажає</Badge>}
          {p.price_month !== null && <span className="text-sm text-ink-soft">{fmtMoney(p.price_month)}</span>}
        </label>
      ))}
    </div>
  );
}

/* ---------- Заявки ---------- */

type StaffApplication = {
  application_id: number;
  status: ApplicationStatus;
  benefits: string[];
  benefits_verified: boolean;
  home_city: string;
  distance_km: number;
  message: string;
  offer_expires_at: string | null;
  staff_note: string;
  rejection_reason: string;
  created_at: string;
  room_type_name: string | null;
  period_name: string;
  first_name: string;
  last_name: string;
  email: string;
  phone: string | null;
  university: string | null;
  faculty: string | null;
  study_year: number | null;
  offered_room: string | null;
  offered_place: number | null;
  contract_id: number | null;
  contract_status: string | null;
  priority_score: number;
  queue_position: number | null;
  documents: Photo[];
};

const BENEFIT_SHORT: Record<string, string> = {
  idp: "ВПО",
  orphan: "Сирота",
  disability: "Інвалідність",
  veteran_family: "Сім'я захисника",
  large_family: "Багатодітна",
  low_income: "Малозабезпечена",
};

function ApplicationDetail({ app, onClose }: { app: StaffApplication; onClose: () => void }) {
  const property = useStaffProperty();
  const base = `/api/staff/${property.property_id}/applications/${app.application_id}`;
  const invalidate = [["staff", property.property_id]];
  const [placeId, setPlaceId] = useState<number | null>(null);
  const [hours, setHours] = useState("72");
  const [reason, setReason] = useState("");
  const [note, setNote] = useState(app.staff_note);
  const places = useQuery({ queryKey: ["staff", property.property_id, "free", app.application_id], queryFn: () => api.get<FreePlace[]>(`${base}/free-places`), enabled: app.status === "submitted" });

  const verify = useAction((verified: boolean) => api.post(`${base}/verify`, { verified, staff_note: note }), { success: "Збережено", invalidate });
  const offer = useAction(() => api.post(`${base}/offer`, { place_id: placeId, hours: Number(hours) }), { success: "Пропозицію надіслано студенту", invalidate, onSuccess: onClose });
  const reject = useAction(() => api.post(`${base}/reject`, { reason }), { success: "Заявку відхилено", invalidate, onSuccess: onClose });
  const checkIn = useAction(() => api.post(`${base}/check-in`), { success: "Студента заселено", invalidate, onSuccess: onClose });

  return (
    <Modal open onClose={onClose} title={`${app.first_name} ${app.last_name}`} wide>
      <div className="grid md:grid-cols-2 gap-6">
        <div>
          <div className="flex flex-wrap gap-1.5 mb-3">
            <Badge tone={APPLICATION_STATUS[app.status].tone}>{APPLICATION_STATUS[app.status].label}</Badge>
            {app.queue_position && <Badge tone="pine">№ {app.queue_position} у черзі</Badge>}
            <Badge tone="muted">{app.priority_score} балів</Badge>
          </div>
          <KeyValue
            items={[
              ["Пошта", app.email],
              ["Телефон", app.phone ?? "-"],
              ["Заклад", app.university ?? "-"],
              ["Курс", app.study_year ?? "-"],
              ["Звідки", `${app.home_city || "-"}${app.distance_km ? `, ${app.distance_km} км` : ""}`],
              ["Період", app.period_name],
              ["Бажаний тип", app.room_type_name ?? "будь-який"],
              ["Подано", fmtWhen(app.created_at)],
            ]}
          />
          {app.message && <p className="mt-3 text-[15px] bg-paper rounded-xl p-3">«{app.message}»</p>}
        </div>
        <div className="space-y-5">
          {app.benefits.length > 0 && (
            <div>
              <p className="font-semibold mb-2">Пільги</p>
              <div className="flex flex-wrap gap-1.5 mb-2">
                {app.benefits.map((b) => (
                  <Badge key={b} tone={app.benefits_verified ? "ok" : "amber"}>{BENEFIT_SHORT[b] ?? b}</Badge>
                ))}
              </div>
              <PhotoStrip photos={app.documents} />
              <Field label="Нотатка персоналу" className="mt-3">{(id) => <Input id={id} value={note} onChange={(e) => setNote(e.target.value)} />}</Field>
              <div className="mt-2 flex gap-2">
                <Button size="sm" variant={app.benefits_verified ? "secondary" : "primary"} icon={<BadgeCheck className="size-4" />} onClick={() => verify.mutate(true)} loading={verify.isPending && verify.variables}>
                  Пільги підтверджено
                </Button>
                {app.benefits_verified && <Button size="sm" variant="ghost" onClick={() => verify.mutate(false)}>Зняти підтвердження</Button>}
              </div>
              {!app.benefits_verified && <p className="mt-1 text-xs text-muted">Непідтверджені пільги дають лише половину балів.</p>}
            </div>
          )}

          {app.status === "submitted" && (
            <div>
              <p className="font-semibold mb-2">Запропонувати місце</p>
              {places.isPending ? <Loading /> : places.isError ? <ErrorState error={places.error} /> : <PlacePicker places={places.data} value={placeId} onChange={setPlaceId} />}
              <div className="mt-3 flex items-end gap-2">
                <Field label="Час на відповідь" className="w-40">
                  {(id) => (
                    <Select id={id} value={hours} onChange={(e) => setHours(e.target.value)}>
                      <option value="24">24 години</option>
                      <option value="48">2 доби</option>
                      <option value="72">3 доби</option>
                      <option value="168">7 діб</option>
                    </Select>
                  )}
                </Field>
                <Button onClick={() => offer.mutate()} loading={offer.isPending} disabled={!placeId}>Запропонувати</Button>
              </div>
              <div className="mt-5 pt-4 border-t border-line">
                <Field label="Причина відмови">{(id) => <Textarea id={id} rows={2} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Побачить студент" />}</Field>
                <Button className="mt-2" size="sm" variant="danger" onClick={() => reject.mutate()} loading={reject.isPending} disabled={reason.trim().length < 3}>Відхилити заявку</Button>
              </div>
            </div>
          )}

          {(app.status === "offered" || app.status === "accepted") && (
            <p className="text-[15px]">
              Запропоновано: кімната {app.offered_room}, місце {app.offered_place}.
              {app.offer_expires_at && app.status === "offered" && <> Відповідь до {fmtWhen(app.offer_expires_at)}.</>}
              {app.status === "accepted" && " Студент прийняв пропозицію і має підписати договір."}
            </p>
          )}
          {app.status === "signed" && (
            <div>
              <p className="text-[15px] mb-3">Договір підписано. Кімната {app.offered_room}, місце {app.offered_place}. Коли студент прибуде з документами - підтвердьте заселення.</p>
              <Button onClick={() => checkIn.mutate()} loading={checkIn.isPending}>Заселити</Button>
            </div>
          )}
        </div>
      </div>
    </Modal>
  );
}

export function StaffApplications() {
  const property = useStaffProperty();
  const [status, setStatus] = useState("submitted");
  const [open, setOpen] = useState<StaffApplication | null>(null);
  const query = useQuery({
    queryKey: ["staff", property.property_id, "applications", status],
    queryFn: () => api.get<StaffApplication[]>(`/api/staff/${property.property_id}/applications`, { status: status === "all" ? undefined : status }),
  });
  const current = open && query.data?.find((a) => a.application_id === open.application_id);

  return (
    <div>
      <PageHeader title="Заявки на поселення" description="Черга впорядкована за пріоритетом: пільги, відстань до дому, перший курс, дата подання." />
      <Segmented
        className="mb-4"
        value={status}
        onChange={setStatus}
        options={[
          { value: "submitted", label: "Черга" },
          { value: "offered", label: "Пропозиції" },
          { value: "accepted", label: "Підпис" },
          { value: "signed", label: "До заселення" },
          { value: "all", label: "Усі" },
        ]}
      />
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => query.refetch()} />
      ) : query.data.length === 0 ? (
        <Empty icon={<ClipboardList />} title="Заявок немає" />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-[15px]">
            <thead className="text-left text-sm text-muted border-b border-line">
              <tr>
                {status === "submitted" && <th className="px-4 py-3 font-medium w-12">№</th>}
                <th className="px-4 py-3 font-medium">Студент</th>
                <th className="px-4 py-3 font-medium">Пільги</th>
                <th className="px-4 py-3 font-medium hidden md:table-cell">Звідки</th>
                <th className="px-4 py-3 font-medium hidden lg:table-cell">Період</th>
                <th className="px-4 py-3 font-medium text-right">Бали</th>
                <th className="px-4 py-3 font-medium">Статус</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {query.data.map((a) => (
                <tr key={a.application_id} className="hover:bg-paper cursor-pointer" onClick={() => setOpen(a)}>
                  {status === "submitted" && <td className="px-4 py-3 tabular-nums text-muted">{a.queue_position}</td>}
                  <td className="px-4 py-3">
                    <p className="font-medium">{a.first_name} {a.last_name}</p>
                    <p className="text-xs text-muted">{a.study_year ? `${a.study_year} курс` : ""}{a.room_type_name ? ` · ${a.room_type_name}` : ""}</p>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1">
                      {a.benefits.length === 0 && <span className="text-muted">-</span>}
                      {a.benefits.map((b) => (
                        <Badge key={b} tone={a.benefits_verified ? "ok" : "amber"}>{BENEFIT_SHORT[b] ?? b}</Badge>
                      ))}
                    </div>
                  </td>
                  <td className="px-4 py-3 hidden md:table-cell text-ink-soft">{a.home_city}{a.distance_km ? `, ${a.distance_km} км` : ""}</td>
                  <td className="px-4 py-3 hidden lg:table-cell text-ink-soft">{a.period_name}</td>
                  <td className="px-4 py-3 text-right tabular-nums font-medium">{a.priority_score}</td>
                  <td className="px-4 py-3"><Badge tone={APPLICATION_STATUS[a.status].tone}>{APPLICATION_STATUS[a.status].label}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
      {current && <ApplicationDetail app={current} onClose={() => setOpen(null)} />}
    </div>
  );
}

/* ---------- Мешканці, запити, акти ---------- */

type ResidentRow = {
  student_id: number;
  user_id: number;
  first_name: string;
  last_name: string;
  email: string;
  phone: string | null;
  university: string | null;
  faculty: string | null;
  study_year: number | null;
  room_number: string;
  floor: number | null;
  place_number: number;
  started_at: string;
  source: string;
  avatar_url: string | null;
};

function ResidentActions({ resident, onClose }: { resident: ResidentRow; onClose: () => void }) {
  const property = useStaffProperty();
  const [mode, setMode] = useState<"move" | "out">("move");
  const [reason, setReason] = useState("");
  const [placeId, setPlaceId] = useState<number | null>(null);
  const places = useQuery({ queryKey: ["staff", property.property_id, "free-places"], queryFn: () => api.get<FreePlace[]>(`/api/staff/${property.property_id}/free-places`), enabled: mode === "move" });
  const invalidate = [["staff", property.property_id]];
  const move = useAction(() => api.post(`/api/staff/${property.property_id}/residents/${resident.student_id}/move`, { place_id: placeId, reason }), { success: "Мешканця переселено", invalidate, onSuccess: onClose });
  const out = useAction(() => api.post(`/api/staff/${property.property_id}/residents/${resident.student_id}/check-out`, { reason }), { success: "Мешканця виселено", invalidate, onSuccess: onClose });

  return (
    <Modal
      open
      onClose={onClose}
      title={`${resident.first_name} ${resident.last_name}`}
      footer={
        mode === "move" ? (
          <Button onClick={() => move.mutate()} loading={move.isPending} disabled={!placeId || reason.trim().length < 3}>Переселити</Button>
        ) : (
          <Button variant="danger" onClick={() => out.mutate()} loading={out.isPending} disabled={reason.trim().length < 3}>Виселити</Button>
        )
      }
    >
      <KeyValue items={[["Кімната", `${resident.room_number}, місце ${resident.place_number}`], ["Пошта", resident.email], ["Телефон", resident.phone ?? "-"], ["Живе з", fmtDate(resident.started_at)]]} />
      <Segmented className="my-4" value={mode} onChange={setMode} options={[{ value: "move", label: "Переселити" }, { value: "out", label: "Виселити" }]} />
      {mode === "move" && (
        <div className="mb-3">
          {places.isPending ? <Loading /> : places.isError ? <ErrorState error={places.error} /> : <PlacePicker places={places.data} value={placeId} onChange={setPlaceId} />}
        </div>
      )}
      {mode === "out" && (
        <p className="text-sm text-ink-soft mb-3">Майбутні бронювання та візити гостей буде скасовано, договір - розірвано. Мешканець отримає нагадування змінити задеклароване місце проживання.</p>
      )}
      <Field label="Причина">{(id) => <Input id={id} value={reason} onChange={(e) => setReason(e.target.value)} placeholder={mode === "move" ? "За заявою мешканця" : "Завершення навчання"} />}</Field>
    </Modal>
  );
}

function ResidentsTab() {
  const property = useStaffProperty();
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [floor, setFloor] = useState("");
  const [page, setPage] = useState(0);
  const [selected, setSelected] = useState<ResidentRow | null>(null);
  const limit = 50;
  const query = useQuery({
    queryKey: ["staff", property.property_id, "residents", search, floor, page],
    queryFn: () => api.get<{ items: ResidentRow[]; total: number }>(`/api/staff/${property.property_id}/residents`, { q: search, floor, limit, offset: page * limit }),
  });
  return (
    <div>
      <form className="flex flex-wrap gap-2 mb-4" onSubmit={(e) => { e.preventDefault(); setPage(0); setSearch(q.trim()); }}>
        <div className="relative flex-1 min-w-[220px]">
          <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 size-4 text-muted" />
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ім'я, пошта, телефон або кімната" className="pl-10" />
        </div>
        <Input type="number" value={floor} onChange={(e) => { setFloor(e.target.value); setPage(0); }} placeholder="Поверх" className="!w-28" />
        <Button type="submit" variant="secondary">Знайти</Button>
      </form>
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => query.refetch()} />
      ) : query.data.items.length === 0 ? (
        <Empty icon={<Users />} title="Нікого не знайдено" />
      ) : (
        <>
          <p className="text-sm text-muted mb-2">{plural(query.data.total, "мешканець", "мешканці", "мешканців")}</p>
          <Card className="overflow-x-auto">
            <table className="w-full text-[15px]">
              <thead className="text-left text-sm text-muted border-b border-line">
                <tr>
                  <th className="px-4 py-3 font-medium">Мешканець</th>
                  <th className="px-4 py-3 font-medium">Кімната</th>
                  <th className="px-4 py-3 font-medium hidden md:table-cell">Контакти</th>
                  <th className="px-4 py-3 font-medium hidden lg:table-cell">Навчання</th>
                  <th className="px-4 py-3 font-medium hidden lg:table-cell">Живе з</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {query.data.items.map((r) => (
                  <tr key={r.student_id} className="hover:bg-paper cursor-pointer" onClick={() => setSelected(r)}>
                    <td className="px-4 py-2.5">
                      <span className="flex items-center gap-2.5">
                        <Avatar name={`${r.first_name} ${r.last_name}`} url={r.avatar_url} size={32} />
                        <span className="font-medium">{r.first_name} {r.last_name}</span>
                      </span>
                    </td>
                    <td className="px-4 py-2.5 tabular-nums">{r.room_number}<span className="text-muted">/{r.place_number}</span></td>
                    <td className="px-4 py-2.5 hidden md:table-cell text-sm text-ink-soft">{r.phone ?? r.email}</td>
                    <td className="px-4 py-2.5 hidden lg:table-cell text-sm text-ink-soft">{r.university ?? "-"}{r.study_year ? `, ${r.study_year} курс` : ""}</td>
                    <td className="px-4 py-2.5 hidden lg:table-cell text-sm text-ink-soft">{fmtDate(r.started_at, "dd.MM.yyyy")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
          {query.data.total > limit && (
            <div className="flex items-center justify-between mt-3 text-sm">
              <Button size="sm" variant="secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>Назад</Button>
              <span className="text-muted">Сторінка {page + 1} з {Math.ceil(query.data.total / limit)}</span>
              <Button size="sm" variant="secondary" disabled={(page + 1) * limit >= query.data.total} onClick={() => setPage(page + 1)}>Далі</Button>
            </div>
          )}
        </>
      )}
      {selected && <ResidentActions resident={selected} onClose={() => setSelected(null)} />}
    </div>
  );
}

type StaffClaim = {
  claim_id: number;
  room_number: string;
  note: string;
  status: string;
  created_at: string;
  first_name: string;
  last_name: string;
  email: string;
  phone: string | null;
  free_places_in_room: number;
};

function ClaimsTab() {
  const property = useStaffProperty();
  const query = useQuery({ queryKey: ["staff", property.property_id, "claims"], queryFn: () => api.get<StaffClaim[]>(`/api/staff/${property.property_id}/claims`, { status: "pending" }) });
  const [reject, setReject] = useState<StaffClaim | null>(null);
  const [reason, setReason] = useState("");
  const invalidate = [["staff", property.property_id]];
  const decide = useAction((p: { id: number; approve: boolean; reason?: string }) => api.post(`/api/staff/${property.property_id}/claims/${p.id}/decide`, { approve: p.approve, reason: p.reason ?? "" }), {
    success: (r) => (r === undefined ? "Рішення збережено" : undefined),
    invalidate,
    onSuccess: () => { setReject(null); setReason(""); },
  });
  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} />;
  if (!query.data.length) return <Empty icon={<BadgeCheck />} title="Нових запитів немає">Мешканці надсилають запит за кодом гуртожитку {""}і номером кімнати.</Empty>;
  return (
    <div className="space-y-2">
      {query.data.map((c) => (
        <Card key={c.claim_id} className="p-4 flex flex-wrap items-center gap-3">
          <div className="flex-1 min-w-[220px]">
            <p className="font-medium">{c.first_name} {c.last_name} · кімната {c.room_number}</p>
            <p className="text-sm text-ink-soft">{c.email}{c.phone && ` · ${c.phone}`} · {fmtWhen(c.created_at)}</p>
            {c.note && <p className="text-sm mt-1">«{c.note}»</p>}
            {c.free_places_in_room === 0 && <p className="text-sm text-danger mt-1">У кімнаті немає вільних місць за обліком.</p>}
          </div>
          <Button size="sm" onClick={() => decide.mutate({ id: c.claim_id, approve: true })} disabled={c.free_places_in_room === 0} loading={decide.isPending && decide.variables?.id === c.claim_id && decide.variables.approve}>Підтвердити</Button>
          <Button size="sm" variant="secondary" onClick={() => setReject(c)}>Відхилити</Button>
        </Card>
      ))}
      <Modal open={Boolean(reject)} onClose={() => setReject(null)} title="Відхилити запит" footer={<Button variant="danger" disabled={reason.trim().length < 3} loading={decide.isPending} onClick={() => reject && decide.mutate({ id: reject.claim_id, approve: false, reason })}>Відхилити</Button>}>
        <Field label="Причина (побачить студент)">{(id) => <Input id={id} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Не знайдено у списку мешканців" />}</Field>
      </Modal>
    </div>
  );
}

type StaffReport = { report_id: number; items: ConditionItem[]; notes: string; submitted_at: string; reviewed_at: string | null; first_name: string; last_name: string; room_number: string; issues: number; photos: Photo[] };

function ReportsTab() {
  const property = useStaffProperty();
  const query = useQuery({ queryKey: ["staff", property.property_id, "condition-reports"], queryFn: () => api.get<StaffReport[]>(`/api/staff/${property.property_id}/condition-reports`) });
  const review = useAction((id: number) => api.post(`/api/staff/${property.property_id}/condition-reports/${id}/review`), { success: "Позначено переглянутим", invalidate: [["staff", property.property_id]] });
  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} />;
  if (!query.data.length) return <Empty title="Актів ще немає" />;
  return (
    <div className="space-y-3">
      {query.data.map((r) => (
        <Card key={r.report_id} className="p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-medium">{r.first_name} {r.last_name} · кімната {r.room_number}</p>
            <div className="flex items-center gap-2">
              {r.issues > 0 ? <Badge tone="amber">{plural(r.issues, "зауваження", "зауваження", "зауважень")}</Badge> : <Badge tone="ok">Без зауважень</Badge>}
              {r.reviewed_at ? <Badge tone="muted">Переглянуто</Badge> : <Button size="sm" onClick={() => review.mutate(r.report_id)}>Переглянуто</Button>}
            </div>
          </div>
          <p className="text-sm text-muted">{fmtWhen(r.submitted_at)}</p>
          {r.items.filter((i) => i.state !== "ok").map((i) => (
            <p key={i.item} className="text-sm mt-1"><span className="font-medium">{i.item}:</span> {i.state === "missing" ? "відсутнє" : "пошкодження"}{i.note && ` - ${i.note}`}</p>
          ))}
          {r.notes && <p className="text-sm text-ink-soft mt-1">{r.notes}</p>}
          {r.photos.length > 0 && <div className="mt-2"><PhotoStrip photos={r.photos} /></div>}
        </Card>
      ))}
    </div>
  );
}

export function StaffResidents() {
  const [params, setParams] = useSearchParams();
  const tab = (params.get("tab") ?? "list") as "list" | "claims" | "reports";
  return (
    <div>
      <PageHeader title="Мешканці" description="Список, переселення, виселення, підтвердження проживання та акти стану кімнат." />
      <Segmented
        className="mb-5"
        value={tab}
        onChange={(v) => setParams(v === "list" ? {} : { tab: v }, { replace: true })}
        options={[
          { value: "list", label: "Список" },
          { value: "claims", label: "Запити «я тут живу»" },
          { value: "reports", label: "Акти стану" },
        ]}
      />
      {tab === "list" && <ResidentsTab />}
      {tab === "claims" && <ClaimsTab />}
      {tab === "reports" && <ReportsTab />}
    </div>
  );
}

/* ---------- Кімнати, типи, періоди ---------- */

type StaffRoom = {
  room_id: number;
  room_number: string;
  floor: number | null;
  capacity: number;
  is_available: boolean;
  room_type_id: number | null;
  room_type_name: string | null;
  places: { place_id: number; place_number: number; is_available: boolean; occupant: string | null; student_id: number | null; reserved: boolean }[];
};

function RoomForm({ room, types, onClose }: { room: StaffRoom | null; types: RoomType[]; onClose: () => void }) {
  const property = useStaffProperty();
  const [form, setForm] = useState({
    room_number: room?.room_number ?? "",
    floor: room?.floor !== null && room?.floor !== undefined ? String(room.floor) : "",
    capacity: String(room?.capacity ?? 2),
    room_type_id: room?.room_type_id ? String(room.room_type_id) : "",
    is_available: room?.is_available ?? true,
  });
  const save = useAction(
    () => {
      const body = { room_number: form.room_number.trim(), floor: form.floor === "" ? null : Number(form.floor), capacity: Number(form.capacity), room_type_id: form.room_type_id ? Number(form.room_type_id) : null, is_available: form.is_available };
      return room ? api.patch(`/api/staff/${property.property_id}/rooms/${room.room_id}`, body) : api.post(`/api/staff/${property.property_id}/rooms`, body);
    },
    { success: "Збережено", invalidate: [["staff", property.property_id]], onSuccess: onClose },
  );
  return (
    <Modal open onClose={onClose} title={room ? `Кімната ${room.room_number}` : "Нова кімната"} footer={<Button onClick={() => save.mutate()} loading={save.isPending} disabled={!form.room_number.trim()}>Зберегти</Button>}>
      <div className="space-y-4">
        <div className="grid grid-cols-3 gap-3">
          <Field label="Номер">{(id) => <Input id={id} value={form.room_number} onChange={(e) => setForm({ ...form, room_number: e.target.value })} />}</Field>
          <Field label="Поверх">{(id) => <Input id={id} type="number" value={form.floor} onChange={(e) => setForm({ ...form, floor: e.target.value })} />}</Field>
          <Field label="Місць">{(id) => <Input id={id} type="number" min={1} max={12} value={form.capacity} onChange={(e) => setForm({ ...form, capacity: e.target.value })} />}</Field>
        </div>
        <Field label="Тип кімнати">
          {(id) => (
            <Select id={id} value={form.room_type_id} onChange={(e) => setForm({ ...form, room_type_id: e.target.value })}>
              <option value="">Без типу</option>
              {types.map((t) => <option key={t.room_type_id} value={t.room_type_id}>{t.name}</option>)}
            </Select>
          )}
        </Field>
        <Checkbox checked={form.is_available} onChange={(v) => setForm({ ...form, is_available: v })} label="Кімната доступна для поселення" hint="Вимкніть на час ремонту." />
      </div>
    </Modal>
  );
}

function RoomTypeForm({ type, onClose }: { type: RoomType | null; onClose: () => void }) {
  const property = useStaffProperty();
  const [form, setForm] = useState({
    name: type?.name ?? "",
    kind: (type?.kind ?? "shared") as RoomKind,
    beds_per_room: String(type?.beds_per_room ?? 2),
    area_m2: type?.area_m2 ? String(type.area_m2) : "",
    price_month: type ? String(type.price_month) : "",
    description: type?.description ?? "",
    amenities: (type?.amenities ?? []).join(", "),
    is_active: type?.is_active ?? true,
  });
  const save = useAction(
    () => {
      const body = {
        ...form,
        beds_per_room: Number(form.beds_per_room),
        area_m2: form.area_m2 ? Number(form.area_m2) : null,
        price_month: Number(form.price_month),
        amenities: form.amenities.split(",").map((s) => s.trim()).filter(Boolean),
        media_ids: [],
      };
      return type ? api.patch(`/api/staff/${property.property_id}/room-types/${type.room_type_id}`, body) : api.post(`/api/staff/${property.property_id}/room-types`, body);
    },
    { success: "Збережено", invalidate: [["staff", property.property_id]], onSuccess: onClose },
  );
  return (
    <Modal open onClose={onClose} title={type ? type.name : "Новий тип кімнати"} footer={<Button onClick={() => save.mutate()} loading={save.isPending} disabled={!form.name.trim() || !form.price_month}>Зберегти</Button>}>
      <div className="space-y-4">
        <Field label="Назва">{(id) => <Input id={id} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />}</Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Вид">
            {(id) => (
              <Select id={id} value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value as RoomKind })}>
                {Object.entries(ROOM_KINDS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </Select>
            )}
          </Field>
          <Field label="Ліжок у кімнаті">{(id) => <Input id={id} type="number" min={1} max={4} value={form.beds_per_room} onChange={(e) => setForm({ ...form, beds_per_room: e.target.value })} />}</Field>
          <Field label="Площа, м²">{(id) => <Input id={id} type="number" value={form.area_m2} onChange={(e) => setForm({ ...form, area_m2: e.target.value })} />}</Field>
          <Field label="Ціна за місце, ₴/міс">{(id) => <Input id={id} type="number" min={0} value={form.price_month} onChange={(e) => setForm({ ...form, price_month: e.target.value })} />}</Field>
        </div>
        <Field label="Опис">{(id) => <Textarea id={id} rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />}</Field>
        <Field label="Зручності" hint="Через кому: desk, wardrobe, fridge, private_bathroom, own_kitchen, bills_included">{(id) => <Input id={id} value={form.amenities} onChange={(e) => setForm({ ...form, amenities: e.target.value })} />}</Field>
        <Checkbox checked={form.is_active} onChange={(v) => setForm({ ...form, is_active: v })} label="Показувати в каталозі" />
      </div>
    </Modal>
  );
}

function PeriodForm({ period, onClose }: { period: Period | null; onClose: () => void }) {
  const property = useStaffProperty();
  const [form, setForm] = useState({ name: period?.name ?? "", starts_on: period?.starts_on ?? "", ends_on: period?.ends_on ?? "", applications_open: period?.applications_open ?? true });
  const save = useAction(
    () => (period ? api.patch(`/api/staff/${property.property_id}/periods/${period.period_id}`, form) : api.post(`/api/staff/${property.property_id}/periods`, form)),
    { success: "Збережено", invalidate: [["staff", property.property_id]], onSuccess: onClose },
  );
  return (
    <Modal open onClose={onClose} title={period ? period.name : "Новий період"} footer={<Button onClick={() => save.mutate()} loading={save.isPending} disabled={!form.name || !form.starts_on || !form.ends_on}>Зберегти</Button>}>
      <div className="space-y-4">
        <Field label="Назва">{(id) => <Input id={id} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="2027/28 навчальний рік" />}</Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Початок">{(id) => <Input id={id} type="date" value={form.starts_on} onChange={(e) => setForm({ ...form, starts_on: e.target.value })} />}</Field>
          <Field label="Кінець">{(id) => <Input id={id} type="date" value={form.ends_on} onChange={(e) => setForm({ ...form, ends_on: e.target.value })} />}</Field>
        </div>
        <Checkbox checked={form.applications_open} onChange={(v) => setForm({ ...form, applications_open: v })} label="Приймати заявки на цей період" />
      </div>
    </Modal>
  );
}

export function StaffRooms() {
  const property = useStaffProperty();
  const pid = property.property_id;
  const [tab, setTab] = useState<"rooms" | "types" | "periods">("rooms");
  const [roomForm, setRoomForm] = useState<StaffRoom | null | undefined>(undefined);
  const [typeForm, setTypeForm] = useState<RoomType | null | undefined>(undefined);
  const [periodForm, setPeriodForm] = useState<Period | null | undefined>(undefined);
  const rooms = useQuery({ queryKey: ["staff", pid, "rooms"], queryFn: () => api.get<StaffRoom[]>(`/api/staff/${pid}/rooms`) });
  const types = useQuery({ queryKey: ["staff", pid, "room-types"], queryFn: () => api.get<RoomType[]>(`/api/staff/${pid}/room-types`) });
  const periods = useQuery({ queryKey: ["staff", pid, "periods"], queryFn: () => api.get<Period[]>(`/api/staff/${pid}/periods`), enabled: tab === "periods" });
  const togglePlace = useAction((p: { id: number; available: boolean }) => api.patch(`/api/staff/${pid}/places/${p.id}`, { is_available: p.available }), { invalidate: [["staff", pid]] });

  const floors = new Map<string, StaffRoom[]>();
  for (const room of rooms.data ?? []) {
    const key = room.floor === null ? "Без поверху" : `${room.floor} поверх`;
    floors.set(key, [...(floors.get(key) ?? []), room]);
  }

  return (
    <div>
      <PageHeader
        title="Кімнати й ціни"
        actions={
          tab === "rooms" ? <Button icon={<Plus className="size-4" />} onClick={() => setRoomForm(null)}>Кімната</Button>
          : tab === "types" ? <Button icon={<Plus className="size-4" />} onClick={() => setTypeForm(null)}>Тип кімнати</Button>
          : <Button icon={<Plus className="size-4" />} onClick={() => setPeriodForm(null)}>Період</Button>
        }
      />
      <Segmented className="mb-5" value={tab} onChange={setTab} options={[{ value: "rooms", label: "Кімнати" }, { value: "types", label: "Типи та ціни" }, { value: "periods", label: "Періоди поселення" }]} />

      {tab === "rooms" && (rooms.isPending ? <Loading /> : rooms.isError ? <ErrorState error={rooms.error} /> : rooms.data.length === 0 ? (
        <Empty icon={<DoorOpen />} title="Кімнат ще немає" action={<Button onClick={() => setRoomForm(null)}>Додати кімнату</Button>} />
      ) : (
        <div className="space-y-6">
          <p className="text-sm text-ink-soft flex flex-wrap gap-x-4 gap-y-1">
            <span className="inline-flex items-center gap-1.5"><span className="size-3 rounded bg-pine-500" />зайняте</span>
            <span className="inline-flex items-center gap-1.5"><span className="size-3 rounded bg-amber-400" />зарезервоване</span>
            <span className="inline-flex items-center gap-1.5"><span className="size-3 rounded border border-line-strong bg-card" />вільне</span>
            <span className="inline-flex items-center gap-1.5"><span className="size-3 rounded bg-line" />закрите</span>
            <span className="text-muted">Натисніть на вільне місце, щоб закрити або відкрити його.</span>
          </p>
          {[...floors.entries()].map(([floor, list]) => (
            <section key={floor}>
              <h2 className="font-semibold mb-2">{floor}</h2>
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2">
                {list.map((room) => (
                  <Card key={room.room_id} className={cx("p-3", !room.is_available && "opacity-60")}>
                    <div className="flex items-center justify-between">
                      <span className="font-semibold tabular-nums">{room.room_number}</span>
                      <button onClick={() => setRoomForm(room)} className="p-1 text-muted hover:text-ink" aria-label="Редагувати"><Pencil className="size-3.5" /></button>
                    </div>
                    <p className="text-xs text-muted truncate">{room.room_type_name ?? "без типу"}</p>
                    <div className="mt-2 flex gap-1">
                      {room.places.map((p) => (
                        <button
                          key={p.place_id}
                          title={p.occupant ?? (p.reserved ? "Зарезервовано" : p.is_available ? "Вільне - натисніть, щоб закрити" : "Закрите - натисніть, щоб відкрити")}
                          disabled={Boolean(p.occupant) || p.reserved}
                          onClick={() => togglePlace.mutate({ id: p.place_id, available: !p.is_available })}
                          className={cx("h-6 flex-1 rounded-[4px]", p.occupant ? "bg-pine-500" : p.reserved ? "bg-amber-400" : p.is_available ? "border border-line-strong bg-card hover:border-pine-500" : "bg-line")}
                        />
                      ))}
                    </div>
                  </Card>
                ))}
              </div>
            </section>
          ))}
        </div>
      ))}

      {tab === "types" && (types.isPending ? <Loading /> : types.isError ? <ErrorState error={types.error} /> : (
        <div className="space-y-2">
          {types.data.map((t) => (
            <Card key={t.room_type_id} className="p-4 flex flex-wrap items-center gap-3">
              <div className="flex-1 min-w-[200px]">
                <p className="font-medium">{t.name} {!t.is_active && <Badge tone="muted">приховано</Badge>}</p>
                <p className="text-sm text-muted">{ROOM_KINDS[t.kind]} · {t.beds_per_room} ліжк. · {plural(t.rooms ?? 0, "кімната", "кімнати", "кімнат")}</p>
              </div>
              <span className="font-semibold">{fmtMoney(t.price_month)}</span>
              <Button size="sm" variant="secondary" onClick={() => setTypeForm(t)}>Змінити</Button>
            </Card>
          ))}
        </div>
      ))}

      {tab === "periods" && (periods.isPending ? <Loading /> : periods.isError ? <ErrorState error={periods.error} /> : (
        <div className="space-y-2">
          {periods.data.map((p) => (
            <Card key={p.period_id} className="p-4 flex flex-wrap items-center gap-3">
              <div className="flex-1">
                <p className="font-medium">{p.name}</p>
                <p className="text-sm text-muted">{fmtDate(p.starts_on)} - {fmtDate(p.ends_on)}</p>
              </div>
              {p.applications_open ? <Badge tone="ok">Заявки приймаються</Badge> : <Badge tone="muted">Заявки закрито</Badge>}
              <Button size="sm" variant="secondary" onClick={() => setPeriodForm(p)}>Змінити</Button>
            </Card>
          ))}
        </div>
      ))}

      {roomForm !== undefined && <RoomForm room={roomForm} types={types.data ?? []} onClose={() => setRoomForm(undefined)} />}
      {typeForm !== undefined && <RoomTypeForm type={typeForm} onClose={() => setTypeForm(undefined)} />}
      {periodForm !== undefined && <PeriodForm period={periodForm} onClose={() => setPeriodForm(undefined)} />}
    </div>
  );
}
