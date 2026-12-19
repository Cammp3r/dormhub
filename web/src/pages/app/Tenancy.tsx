import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { BedDouble, CheckCircle2, ClipboardCheck, FileText, Phone } from "lucide-react";
import { api } from "../../lib/api";
import { fmtDate, fmtMoney } from "../../lib/format";
import { useAction } from "../../lib/hooks";
import type { ConditionItem, Photo, Tenancy as TenancyData } from "../../lib/types";
import { Avatar, Badge, Button, Card, ErrorState, Field, Input, KeyValue, Loading, MediaPicker, Notice, PageHeader, PhotoStrip, SectionTitle, Textarea, cx } from "../../components/ui";

const STATES: { value: ConditionItem["state"]; label: string }[] = [
  { value: "ok", label: "Усе гаразд" },
  { value: "issue", label: "Є пошкодження" },
  { value: "missing", label: "Відсутнє" },
];

function ConditionForm({ items }: { items: string[] }) {
  const [rows, setRows] = useState<ConditionItem[]>(items.map((item) => ({ item, state: "ok", note: "" })));
  const [notes, setNotes] = useState("");
  const [photos, setPhotos] = useState<Photo[]>([]);
  const submit = useAction(
    () => api.post("/api/tenancy/condition-report", { items: rows, notes, media_ids: photos.map((p) => p.media_id) }),
    { success: "Акт надіслано коменданту", invalidate: [["tenancy"], ["home"]] },
  );
  const update = (i: number, patch: Partial<ConditionItem>) => setRows(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));

  return (
    <Card className="p-4 sm:p-5">
      <p className="text-ink-soft mb-4">Позначте стан кожного предмета. Додайте фото пошкоджень - це захистить вас під час виселення.</p>
      <div className="divide-y divide-line">
        {rows.map((row, i) => (
          <div key={row.item} className="py-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-medium">{row.item}</span>
              <div className="flex gap-1">
                {STATES.map((s) => (
                  <button
                    key={s.value}
                    type="button"
                    onClick={() => update(i, { state: s.value })}
                    className={cx(
                      "h-8 px-2.5 rounded-lg text-sm border",
                      row.state === s.value
                        ? s.value === "ok" ? "bg-ok-50 border-ok/30 text-ok" : "bg-amber-50 border-amber-400 text-amber-700"
                        : "border-line text-ink-soft hover:bg-paper",
                    )}
                  >
                    {s.label}
                  </button>
                ))}
              </div>
            </div>
            {row.state !== "ok" && (
              <Input className="mt-2 !h-9 text-sm" placeholder="Що саме?" value={row.note} onChange={(e) => update(i, { note: e.target.value })} />
            )}
          </div>
        ))}
      </div>
      <Field label="Загальні примітки" className="mt-4">{(id) => <Textarea id={id} rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} />}</Field>
      <Field label="Фото" className="mt-4">{() => <MediaPicker value={photos} onChange={setPhotos} max={10} />}</Field>
      <Button className="mt-5" onClick={() => submit.mutate()} loading={submit.isPending}>Надіслати акт</Button>
    </Card>
  );
}

export default function Tenancy() {
  const query = useQuery({ queryKey: ["tenancy"], queryFn: () => api.get<TenancyData>("/api/tenancy") });
  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  const t = query.data;

  return (
    <div className="space-y-8">
      <PageHeader title={`Кімната ${t.room_number}`} description={`${t.property_name} · ${t.city}, ${t.address}`} />

      <div className="grid lg:grid-cols-2 gap-5">
        <Card className="p-5">
          <SectionTitle>
            <span className="flex items-center gap-2"><BedDouble className="size-5 text-pine-600" />Проживання</span>
          </SectionTitle>
          <KeyValue
            items={[
              ["Поверх", t.floor ?? "-"],
              ["Місце", `№ ${t.place_number}`],
              ["Тип кімнати", t.room_type ?? "-"],
              ["Вартість", t.price_month ? `${fmtMoney(t.price_month)} / міс` : "-"],
              ["Заселення", fmtDate(t.started_at)],
              ["Договір", t.contract_number ? `№ ${t.contract_number}` : "паперовий / не внесено"],
              ...(t.contract_ends_on ? ([["Діє до", fmtDate(t.contract_ends_on)]] as [string, string][]) : []),
            ]}
          />
          {t.contract_id && (
            <Link to={`/contracts/${t.contract_id}`} className="mt-4 inline-flex items-center gap-1.5 text-pine-700 font-medium hover:underline">
              <FileText className="size-4" />
              Переглянути договір
            </Link>
          )}
        </Card>

        <Card className="p-5">
          <SectionTitle>Сусіди по кімнаті</SectionTitle>
          {t.roommates.length === 0 ? (
            <p className="text-ink-soft">Ви поки живете самі.</p>
          ) : (
            <ul className="space-y-3">
              {t.roommates.map((r) => (
                <li key={r.place_number} className="flex items-center gap-3">
                  <Avatar name={`${r.first_name} ${r.last_initial}`} url={r.avatar_url} />
                  <span>
                    <span className="block font-medium">{r.first_name} {r.last_initial}</span>
                    <span className="block text-sm text-muted">Місце № {r.place_number}</span>
                  </span>
                </li>
              ))}
            </ul>
          )}
          {(t.contact_phone || t.contact_email) && (
            <div className="mt-5 pt-4 border-t border-line">
              <p className="text-sm text-muted">Комендант</p>
              {t.contact_phone && (
                <a href={`tel:${t.contact_phone.replace(/\s/g, "")}`} className="mt-1 inline-flex items-center gap-1.5 font-medium text-pine-700">
                  <Phone className="size-4" />
                  {t.contact_phone}
                </a>
              )}
              {t.contact_email && <p className="text-sm text-ink-soft">{t.contact_email}</p>}
            </div>
          )}
        </Card>
      </div>

      <section>
        <SectionTitle>
          <span className="flex items-center gap-2"><ClipboardCheck className="size-5 text-pine-600" />Акт стану кімнати</span>
        </SectionTitle>
        {t.condition_report ? (
          <Card className="p-5">
            <div className="flex flex-wrap items-center gap-2 mb-3">
              <Badge tone="ok"><CheckCircle2 className="size-3.5" />Надіслано {fmtDate(t.condition_report.submitted_at)}</Badge>
              {t.condition_report.reviewed_at ? <Badge tone="pine">Переглянуто комендантом</Badge> : <Badge tone="muted">Очікує перегляду</Badge>}
            </div>
            <ul className="grid sm:grid-cols-2 gap-x-6">
              {t.condition_report.items.map((item) => (
                <li key={item.item} className="flex justify-between gap-3 py-1.5 border-b border-line text-[15px]">
                  <span>{item.item}</span>
                  <span className={item.state === "ok" ? "text-ok" : "text-amber-700"}>
                    {STATES.find((s) => s.value === item.state)?.label}
                    {item.note && `: ${item.note}`}
                  </span>
                </li>
              ))}
            </ul>
            {t.condition_report.notes && <p className="mt-3 text-sm text-ink-soft">{t.condition_report.notes}</p>}
            {t.condition_report.photos.length > 0 && <div className="mt-3"><PhotoStrip photos={t.condition_report.photos} /></div>}
          </Card>
        ) : (
          <>
            <Notice tone="amber" title="Акт ще не заповнено">Заповніть протягом перших днів після заселення.</Notice>
            <div className="mt-3">
              <ConditionForm items={t.condition_items} />
            </div>
          </>
        )}
      </section>

      {t.rules && (
        <section>
          <SectionTitle>Правила проживання</SectionTitle>
          <Card className="p-5 whitespace-pre-line text-ink-soft leading-relaxed">{t.rules}</Card>
        </section>
      )}

      <Notice tone="info" title="Реєстрація місця проживання">
        Задекларувати адресу гуртожитку можна в застосунку «Дія» або в ЦНАП. Після виселення не забудьте змінити адресу.
      </Notice>
    </div>
  );
}
