import { useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Building2, ClipboardList, FileSignature, KeyRound, Printer } from "lucide-react";
import { api } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { APPLICATION_STATUS, ROOM_KINDS, fmtDate, fmtMoney, fmtWhen } from "../../lib/format";
import { useAction } from "../../lib/hooks";
import type { Benefit, Claim, Contract, MyApplication, Photo, PropertyDetail } from "../../lib/types";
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
  KeyValue,
  LinkButton,
  Loading,
  MediaPicker,
  Notice,
  PageHeader,
  Select,
  Textarea,
  cx,
} from "../../components/ui";

const STEPS = ["submitted", "offered", "accepted", "signed", "checked_in"];
const STEP_LABELS = ["Подано", "Пропозиція", "Прийнято", "Договір", "Заселено"];

function Progress({ status }: { status: string }) {
  const index = STEPS.indexOf(status);
  if (index < 0) return null;
  return (
    <ol className="flex items-center gap-1 mt-4">
      {STEPS.map((step, i) => (
        <li key={step} className="flex-1">
          <div className={cx("h-1.5 rounded-full", i <= index ? "bg-pine-600" : "bg-line")} />
          <p className={cx("mt-1.5 text-[11px] sm:text-xs", i <= index ? "text-ink" : "text-muted")}>{STEP_LABELS[i]}</p>
        </li>
      ))}
    </ol>
  );
}

function ApplicationCard({ a }: { a: MyApplication }) {
  const navigate = useNavigate();
  const [confirm, setConfirm] = useState<"cancel" | "decline" | null>(null);
  const invalidate = [["applications"], ["home"], ["me"]];
  const cancel = useAction(() => api.post(`/api/applications/${a.application_id}/cancel`), { success: "Заявку скасовано", invalidate, onSuccess: () => setConfirm(null) });
  const decline = useAction(() => api.post(`/api/applications/${a.application_id}/decline`), { success: "Ви відмовилися від пропозиції", invalidate, onSuccess: () => setConfirm(null) });
  const accept = useAction(() => api.post<{ contract_id: number }>(`/api/applications/${a.application_id}/accept`), {
    invalidate,
    onSuccess: (r) => navigate(`/contracts/${r.contract_id}`),
  });
  const status = APPLICATION_STATUS[a.status];

  return (
    <Card className="p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <Link to={`/catalog/${a.property_id}`} className="font-semibold text-[17px] hover:text-pine-700">{a.property_name}</Link>
          <p className="text-sm text-muted">{a.period_name} · подано {fmtDate(a.created_at)}</p>
        </div>
        <Badge tone={status.tone}>{status.label}</Badge>
      </div>
      <Progress status={a.status} />

      {a.status === "offered" && (
        <div className="mt-4 rounded-xl bg-amber-50 p-4">
          <p className="font-semibold">Вам пропонують місце</p>
          <p className="mt-1 text-[15px]">
            Кімната {a.offered_room}, місце № {a.offered_place}
            {a.offered_floor !== null && `, ${a.offered_floor} поверх`} · {a.offered_room_type} · {fmtMoney(a.offered_price)} / міс
          </p>
          {a.offer_expires_at && <p className="mt-1 text-sm text-amber-700">Відповісти потрібно до {fmtWhen(a.offer_expires_at)}</p>}
          <div className="mt-3 flex flex-wrap gap-2">
            <Button onClick={() => accept.mutate()} loading={accept.isPending}>Прийняти й перейти до договору</Button>
            <Button variant="secondary" onClick={() => setConfirm("decline")}>Відмовитися</Button>
          </div>
        </div>
      )}
      {a.status === "accepted" && a.contract_id && (
        <Notice tone="amber" title="Підпишіть договір" action={<LinkButton to={`/contracts/${a.contract_id}`} size="sm">Відкрити</LinkButton>}>
          Місце закріплене за вами, поки ви не підпишете договір.
        </Notice>
      )}
      {a.status === "signed" && (
        <Notice tone="ok" title="Договір підписано">
          Кімната {a.offered_room}, місце № {a.offered_place}. {a.check_in_info}
        </Notice>
      )}
      {a.status === "rejected" && a.rejection_reason && <Notice tone="danger" title="Причина відмови">{a.rejection_reason}</Notice>}

      <div className="mt-4 grid sm:grid-cols-2 gap-x-6 text-sm">
        <KeyValue
          items={[
            ["Бажаний тип", a.room_type_name ?? "будь-який"],
            ["Пільги", a.benefits.length ? `${a.benefits.length}${a.benefits_verified ? ", підтверджено" : ", на перевірці"}` : "немає"],
          ]}
        />
        <KeyValue items={[["Звідки", a.home_city || "-"], ["Відстань", a.distance_km ? `${a.distance_km} км` : "-"]]} />
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        {a.contract_id && a.status !== "accepted" && (
          <LinkButton to={`/contracts/${a.contract_id}`} variant="secondary" size="sm" icon={<FileSignature className="size-4" />}>Договір</LinkButton>
        )}
        {a.status === "submitted" && (
          <Button size="sm" variant="ghost" onClick={() => setConfirm("cancel")}>Скасувати заявку</Button>
        )}
      </div>

      <Confirm
        open={confirm !== null}
        onClose={() => setConfirm(null)}
        onConfirm={() => (confirm === "cancel" ? cancel.mutate() : decline.mutate())}
        loading={cancel.isPending || decline.isPending}
        title={confirm === "cancel" ? "Скасувати заявку?" : "Відмовитися від місця?"}
        confirmLabel={confirm === "cancel" ? "Скасувати заявку" : "Відмовитися"}
        danger
      >
        {confirm === "cancel" ? "Ви втратите місце в черзі." : "Місце запропонують наступному в черзі. Подати нову заявку на цей період можна буде знову."}
      </Confirm>
    </Card>
  );
}

export default function Applications() {
  const apps = useQuery({ queryKey: ["applications"], queryFn: () => api.get<MyApplication[]>("/api/applications/my") });
  const claims = useQuery({ queryKey: ["claims"], queryFn: () => api.get<Claim[]>("/api/claims/my") });
  const cancelClaim = useAction((id: number) => api.post(`/api/claims/${id}/cancel`), { success: "Запит скасовано", invalidate: [["claims"], ["home"]] });

  return (
    <div>
      <PageHeader
        title="Заявки й договори"
        description="Статус поселення, пропозиції місць і підписання договору."
        actions={<LinkButton to="/catalog" icon={<Building2 className="size-4" />}>Нова заявка</LinkButton>}
      />
      {apps.isPending ? (
        <Loading />
      ) : apps.isError ? (
        <ErrorState error={apps.error} onRetry={() => apps.refetch()} />
      ) : apps.data.length === 0 ? (
        <Empty icon={<ClipboardList />} title="Заявок ще немає" action={<LinkButton to="/catalog">Обрати житло</LinkButton>}>
          Оберіть гуртожиток або резиденцію в каталозі й подайте заявку.
        </Empty>
      ) : (
        <div className="space-y-4">
          {apps.data.map((a) => (
            <ApplicationCard key={a.application_id} a={a} />
          ))}
        </div>
      )}

      {claims.data && claims.data.length > 0 && (
        <section className="mt-10">
          <h2 className="font-semibold mb-3">Запити «я тут живу»</h2>
          <div className="space-y-2">
            {claims.data.map((c) => (
              <Card key={c.claim_id} className="p-4 flex flex-wrap items-center gap-3">
                <KeyRound className="size-5 text-pine-600" />
                <span className="flex-1">
                  {c.property_name}, кімната {c.room_number}
                  <span className="block text-sm text-muted">{fmtDate(c.created_at)}{c.rejection_reason && ` · ${c.rejection_reason}`}</span>
                </span>
                <Badge tone={c.status === "approved" ? "ok" : c.status === "pending" ? "info" : "muted"}>
                  {{ pending: "На перевірці", approved: "Підтверджено", rejected: "Відхилено", cancelled: "Скасовано" }[c.status]}
                </Badge>
                {c.status === "pending" && <Button size="sm" variant="ghost" onClick={() => cancelClaim.mutate(c.claim_id)}>Скасувати</Button>}
              </Card>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

/* ---------- Подання заявки ---------- */

export function ApplyPage() {
  const { propertyId } = useParams();
  const navigate = useNavigate();
  const { me } = useAuth();
  const property = useQuery({ queryKey: ["catalog", "property", propertyId], queryFn: () => api.get<PropertyDetail>(`/api/catalog/properties/${propertyId}`) });
  const benefits = useQuery({ queryKey: ["benefits"], queryFn: () => api.get<Benefit[]>("/api/benefits") });
  const [form, setForm] = useState({ period_id: "", room_type_id: "", home_city: me?.user.home_city ?? "", distance_km: "", message: "" });
  const [chosen, setChosen] = useState<string[]>([]);
  const [docs, setDocs] = useState<Photo[]>([]);
  const [agree, setAgree] = useState(false);

  const submit = useAction(
    () =>
      api.post("/api/applications", {
        property_id: Number(propertyId),
        period_id: Number(form.period_id || property.data?.periods[0]?.period_id),
        room_type_id: form.room_type_id ? Number(form.room_type_id) : null,
        benefits: chosen,
        home_city: form.home_city.trim(),
        distance_km: Number(form.distance_km) || 0,
        message: form.message.trim(),
        document_media_ids: docs.map((d) => d.media_id),
      }),
    { success: "Заявку подано. Ми повідомимо про зміну статусу.", invalidate: [["applications"], ["home"]], onSuccess: () => navigate("/applications") },
  );

  const points = useMemo(() => (benefits.data ?? []).filter((b) => chosen.includes(b.code)).reduce((s, b) => s + b.points, 0), [benefits.data, chosen]);

  if (property.isPending) return <Loading />;
  if (property.isError) return <ErrorState error={property.error} />;
  const p = property.data;
  if (!p.periods.length) return <Empty title="Зараз ця резиденція не приймає заявки" action={<LinkButton to="/catalog">До каталогу</LinkButton>} />;

  const needsDocs = chosen.length > 0 && docs.length === 0;

  return (
    <div className="max-w-2xl">
      <Link to={`/catalog/${p.property_id}`} className="inline-flex items-center gap-1.5 text-sm text-ink-soft hover:text-ink mb-4">
        <ArrowLeft className="size-4" />
        {p.name}
      </Link>
      <PageHeader title="Заявка на поселення" description={`${p.name}, ${p.city}`} />

      <div className="space-y-6">
        <Card className="p-5 space-y-4">
          <h2 className="font-semibold">Період і кімната</h2>
          <Field label="Навчальний рік">
            {(id) => (
              <Select id={id} value={form.period_id || String(p.periods[0].period_id)} onChange={(e) => setForm({ ...form, period_id: e.target.value })}>
                {p.periods.map((period) => (
                  <option key={period.period_id} value={period.period_id}>{period.name}</option>
                ))}
              </Select>
            )}
          </Field>
          <Field label="Бажаний тип кімнати" hint="Персонал врахує побажання, але може запропонувати інший тип, якщо потрібного немає.">
            {(id) => (
              <Select id={id} value={form.room_type_id} onChange={(e) => setForm({ ...form, room_type_id: e.target.value })}>
                <option value="">Будь-який</option>
                {p.room_types.map((t) => (
                  <option key={t.room_type_id} value={t.room_type_id}>
                    {t.name} · {ROOM_KINDS[t.kind]} · {fmtMoney(t.price_month)}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        </Card>

        <Card className="p-5 space-y-4">
          <h2 className="font-semibold">Звідки ви</h2>
          <div className="grid sm:grid-cols-2 gap-3">
            <Field label="Місто чи село">{(id) => <Input id={id} value={form.home_city} onChange={(e) => setForm({ ...form, home_city: e.target.value })} />}</Field>
            <Field label="Відстань до дому, км" hint="Більша відстань - вищий пріоритет.">
              {(id) => <Input id={id} type="number" min={0} max={3000} value={form.distance_km} onChange={(e) => setForm({ ...form, distance_km: e.target.value })} />}
            </Field>
          </div>
        </Card>

        <Card className="p-5 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-semibold">Пільги</h2>
            {points > 0 && <Badge tone="pine">+{points} балів пріоритету</Badge>}
          </div>
          <p className="text-sm text-ink-soft">Відповідно до правил поселення пільгові категорії отримують місце першими. Пільгу потрібно підтвердити документом.</p>
          <div className="space-y-3">
            {benefits.data?.map((b) => (
              <Checkbox
                key={b.code}
                checked={chosen.includes(b.code)}
                onChange={(v) => setChosen(v ? [...chosen, b.code] : chosen.filter((c) => c !== b.code))}
                label={b.label}
              />
            ))}
          </div>
          {chosen.length > 0 && (
            <Field label="Підтвердні документи" hint="Фото або PDF: довідка ВПО, посвідчення тощо. Бачить лише персонал резиденції." error={needsDocs ? "Додайте хоча б один документ" : null}>
              {() => <MediaPicker value={docs} onChange={setDocs} accept="image/jpeg,image/png,image/webp,application/pdf" label="Додати файл" />}
            </Field>
          )}
        </Card>

        <Card className="p-5 space-y-4">
          <Field label="Коментар (необов'язково)" hint="Наприклад, з ким хочете жити або особливі потреби.">
            {(id) => <Textarea id={id} rows={3} maxLength={1000} value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} />}
          </Field>
          <Checkbox checked={agree} onChange={setAgree} label="Підтверджую, що дані правдиві, і погоджуюся на їх обробку для поселення." />
        </Card>

        <Button size="lg" className="w-full sm:w-auto" onClick={() => submit.mutate()} loading={submit.isPending} disabled={!agree || needsDocs}>
          Подати заявку
        </Button>
      </div>
    </div>
  );
}

/* ---------- Договір ---------- */

export function ContractPage() {
  const { id } = useParams();
  const { me } = useAuth();
  const contract = useQuery({ queryKey: ["contract", id], queryFn: () => api.get<Contract>(`/api/contracts/${id}`) });
  const [name, setName] = useState("");
  const [agree, setAgree] = useState(false);
  const sign = useAction(() => api.post(`/api/contracts/${id}/sign`, { full_name: name.trim(), agree }), {
    success: "Договір підписано",
    invalidate: [["contract", id], ["applications"], ["home"]],
  });

  if (contract.isPending) return <Loading />;
  if (contract.isError) return <ErrorState error={contract.error} />;
  const c = contract.data;
  const isTenant = me?.user.user_id === c.user_id;

  return (
    <div className="max-w-3xl">
      <Link to="/applications" className="inline-flex items-center gap-1.5 text-sm text-ink-soft hover:text-ink mb-4 print:hidden">
        <ArrowLeft className="size-4" />
        Заявки й договори
      </Link>
      <PageHeader
        title={`Договір № ${c.number}`}
        description={`${c.property_name} · ${fmtDate(c.starts_on)} - ${fmtDate(c.ends_on)}`}
        actions={<Button variant="secondary" icon={<Printer className="size-4" />} onClick={() => window.print()} className="print:hidden">Друк</Button>}
      />
      <div className="flex flex-wrap gap-2 mb-4">
        {c.status === "signed" && <Badge tone="ok">Підписано {fmtWhen(c.signed_at)} · {c.signed_name}</Badge>}
        {c.status === "pending_signature" && <Badge tone="amber">Очікує підпису</Badge>}
        {c.status === "terminated" && <Badge tone="muted">Розірвано</Badge>}
        <Badge tone="pine">{fmtMoney(c.price_month)} / міс</Badge>
      </div>
      <Card className="p-5 sm:p-8">
        <pre className="whitespace-pre-wrap font-sans text-[15px] leading-relaxed">{c.body}</pre>
      </Card>

      {c.status === "pending_signature" && isTenant && (
        <Card className="p-5 mt-5 space-y-4 print:hidden">
          <h2 className="font-semibold">Електронний підпис</h2>
          <p className="text-sm text-ink-soft">
            Введіть повне ім'я так, як воно зазначено в договорі: <span className="font-medium text-ink">{c.tenant_name}</span>. Це проста електронна згода; кваліфікований підпис через «Дія.Підпис» буде додано пізніше.
          </p>
          <Field label="Ім'я та прізвище">{(fid) => <Input id={fid} value={name} onChange={(e) => setName(e.target.value)} />}</Field>
          <Checkbox checked={agree} onChange={setAgree} label="Я ознайомився(-лась) з договором і правилами проживання та погоджуюся з ними." />
          <Button onClick={() => sign.mutate()} loading={sign.isPending} disabled={!agree || name.trim().length < 3} icon={<FileSignature className="size-4" />}>
            Підписати договір
          </Button>
        </Card>
      )}
    </div>
  );
}

/* ---------- Приєднання за кодом ---------- */

export function JoinPage() {
  const { me } = useAuth();
  const navigate = useNavigate();
  const [code, setCode] = useState("");
  const [room, setRoom] = useState("");
  const [note, setNote] = useState("");
  const [found, setFound] = useState<{ property_id: number; name: string; city: string; address: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);

  const submit = useAction(() => api.post("/api/claims", { join_code: code.trim().toUpperCase(), room_number: room.trim(), note: note.trim() }), {
    success: "Запит надіслано коменданту",
    invalidate: [["claims"], ["home"]],
    onSuccess: () => navigate("/home"),
  });

  async function check() {
    setChecking(true);
    setError(null);
    try {
      setFound(await api.get(`/api/join/${encodeURIComponent(code.trim().toUpperCase())}`));
    } catch (e) {
      setFound(null);
      setError(e instanceof Error ? e.message : "Код не знайдено");
    } finally {
      setChecking(false);
    }
  }

  if (me?.residency) {
    return (
      <Notice tone="ok" title="Ви вже мешканець">
        {me.residency.property_name}, кімната {me.residency.room_number}.
      </Notice>
    );
  }

  return (
    <div className="max-w-lg">
      <PageHeader title="Я вже живу в гуртожитку" description="Введіть код гуртожитку від коменданта і номер своєї кімнати. Після підтвердження відкриється доступ до оголошень, чатів і сервісів." />
      <Card className="p-5 space-y-4">
        <Field label="Код гуртожитку" error={error}>
          {(id) => (
            <div className="flex gap-2">
              <Input id={id} value={code} onChange={(e) => { setCode(e.target.value); setFound(null); }} placeholder="Напр. GURTOM04" className="uppercase tracking-wider font-mono" />
              <Button variant="secondary" onClick={check} loading={checking} disabled={code.trim().length < 4}>Перевірити</Button>
            </div>
          )}
        </Field>
        {found && (
          <>
            <Notice tone="pine" icon={<Building2 className="size-5" />} title={found.name}>{found.city}, {found.address}</Notice>
            <Field label="Номер кімнати">{(id) => <Input id={id} value={room} onChange={(e) => setRoom(e.target.value)} placeholder="307" />}</Field>
            <Field label="Коментар для коменданта (необов'язково)">{(id) => <Textarea id={id} rows={2} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Заселилась у вересні, місце біля вікна" />}</Field>
            <Button className="w-full" onClick={() => submit.mutate()} loading={submit.isPending} disabled={!room.trim()}>Надіслати запит</Button>
          </>
        )}
      </Card>
      <p className="mt-4 text-sm text-muted">Комендант звірить вас зі списком мешканців. Зазвичай це займає до доби.</p>
    </div>
  );
}
