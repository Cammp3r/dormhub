import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Plus, Star, Wrench } from "lucide-react";
import { api } from "../../lib/api";
import { MAINTENANCE_STATE, PRIORITY, fmtAgo, fmtWhen } from "../../lib/format";
import { useAction } from "../../lib/hooks";
import type { MaintenanceRequest, Photo, Priority } from "../../lib/types";
import {
  Badge,
  Button,
  Card,
  Checkbox,
  Empty,
  ErrorState,
  Field,
  Loading,
  MediaPicker,
  Modal,
  PageHeader,
  PhotoStrip,
  Segmented,
  Select,
  Textarea,
  cx,
} from "../../components/ui";

export function RequestTimeline({ request }: { request: MaintenanceRequest }) {
  return (
    <ol className="relative border-l border-line ml-2 space-y-3">
      {request.history.map((h, i) => (
        <li key={i} className="ml-4">
          <span className="absolute -left-[5px] mt-1.5 size-2.5 rounded-full bg-pine-500" />
          <p className="text-sm">
            <span className="font-medium">{MAINTENANCE_STATE[h.state]?.label ?? h.state}</span>
            <span className="text-muted"> · {fmtWhen(h.changed_at)}{h.changed_by_name ? ` · ${h.changed_by_name}` : ""}</span>
          </p>
          {h.comment && <p className="text-sm text-ink-soft">{h.comment}</p>}
        </li>
      ))}
    </ol>
  );
}

function NewRequest({ open, onClose }: { open: boolean; onClose: () => void }) {
  const categories = useQuery({ queryKey: ["maintenance", "categories"], queryFn: () => api.get<string[]>("/api/maintenance/categories"), enabled: open });
  const [form, setForm] = useState({ category: "", description: "", priority: "normal" as Priority, location: "room", location_note: "", permission_to_enter: true });
  const [photos, setPhotos] = useState<Photo[]>([]);
  const create = useAction(
    () => api.post("/api/maintenance", { ...form, media_ids: photos.map((p) => p.media_id) }),
    {
      success: "Звернення надіслано. Ми повідомимо, коли його візьмуть у роботу.",
      invalidate: [["maintenance"], ["home"]],
      onSuccess: () => {
        setForm({ category: "", description: "", priority: "normal", location: "room", location_note: "", permission_to_enter: true });
        setPhotos([]);
        onClose();
      },
    },
  );
  const valid = form.category && form.description.trim().length >= 5;

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Нове звернення"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Скасувати</Button>
          <Button onClick={() => create.mutate()} loading={create.isPending} disabled={!valid}>Надіслати</Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label="Що сталося?">
          {(id) => (
            <Select id={id} value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
              <option value="">Оберіть категорію</option>
              {categories.data?.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </Select>
          )}
        </Field>
        <Field label="Опис" hint="Що саме не працює, з якого часу, де саме.">
          {(id) => <Textarea id={id} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} maxLength={2000} />}
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Терміновість">
            {(id) => (
              <Select id={id} value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value as Priority })}>
                {Object.entries(PRIORITY).map(([value, p]) => (
                  <option key={value} value={value}>{p.label}</option>
                ))}
              </Select>
            )}
          </Field>
          <Field label="Де">
            {(id) => (
              <Select id={id} value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })}>
                <option value="room">У моїй кімнаті</option>
                <option value="common">Спільне приміщення</option>
              </Select>
            )}
          </Field>
        </div>
        {form.location === "common" && (
          <Field label="Яке приміщення?">
            {(id) => <input id={id} className="w-full h-11 rounded-xl border border-line-strong px-3.5" placeholder="Кухня 3 поверху, душова праворуч" value={form.location_note} onChange={(e) => setForm({ ...form, location_note: e.target.value })} />}
          </Field>
        )}
        {form.location === "room" && (
          <Checkbox
            checked={form.permission_to_enter}
            onChange={(v) => setForm({ ...form, permission_to_enter: v })}
            label="Можна заходити без мене"
            hint="Технік зможе прийти, навіть якщо вас немає в кімнаті."
          />
        )}
        {form.priority === "emergency" && (
          <p className="text-sm text-danger">Якщо є загроза життю, пожежа або сильне затоплення - телефонуйте 112 та черговому.</p>
        )}
        <Field label="Фото">{() => <MediaPicker value={photos} onChange={setPhotos} />}</Field>
      </div>
    </Modal>
  );
}

function RateModal({ request, onClose }: { request: MaintenanceRequest | null; onClose: () => void }) {
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState("");
  const rate = useAction((reopen: boolean) => api.post(`/api/maintenance/${request?.request_id}/rate`, { rating, comment, reopen }), {
    success: "Дякуємо за відгук",
    invalidate: [["maintenance"], ["home"]],
    onSuccess: onClose,
  });
  return (
    <Modal
      open={Boolean(request)}
      onClose={onClose}
      title="Як виконали роботу?"
      footer={
        <>
          <Button variant="secondary" onClick={() => rate.mutate(true)} loading={rate.isPending && rate.variables}>Проблема залишилась</Button>
          <Button onClick={() => rate.mutate(false)} loading={rate.isPending && !rate.variables}>Підтвердити</Button>
        </>
      }
    >
      <div className="flex gap-1 justify-center my-2">
        {[1, 2, 3, 4, 5].map((n) => (
          <button key={n} onClick={() => setRating(n)} aria-label={`${n} з 5`}>
            <Star className={cx("size-9", n <= rating ? "fill-amber-500 text-amber-500" : "text-line-strong")} />
          </button>
        ))}
      </div>
      <Field label="Коментар (необов'язково)" className="mt-4">
        {(id) => <Textarea id={id} rows={3} value={comment} onChange={(e) => setComment(e.target.value)} />}
      </Field>
    </Modal>
  );
}

export default function Maintenance() {
  const [params, setParams] = useSearchParams();
  const [filter, setFilter] = useState<"open" | "done">("open");
  const [rateFor, setRateFor] = useState<MaintenanceRequest | null>(null);
  const query = useQuery({ queryKey: ["maintenance"], queryFn: () => api.get<MaintenanceRequest[]>("/api/maintenance") });
  const cancel = useAction((id: number) => api.post(`/api/maintenance/${id}/cancel`), { success: "Звернення скасовано", invalidate: [["maintenance"], ["home"]] });
  const open = params.get("new") === "1";
  const setOpen = (value: boolean) => setParams(value ? { new: "1" } : {}, { replace: true });

  const list = (query.data ?? []).filter((r) => (filter === "open" ? ["new", "assigned", "in_progress", "resolved"].includes(r.state) : ["closed", "cancelled"].includes(r.state)));

  return (
    <div>
      <PageHeader
        title="Ремонт"
        description="Повідомте про поломку - технік отримає звернення одразу."
        actions={<Button icon={<Plus className="size-4" />} onClick={() => setOpen(true)}>Нове звернення</Button>}
      />
      <Segmented
        className="mb-4"
        value={filter}
        onChange={setFilter}
        options={[
          { value: "open", label: "Активні", count: (query.data ?? []).filter((r) => ["new", "assigned", "in_progress", "resolved"].includes(r.state)).length },
          { value: "done", label: "Архів" },
        ]}
      />
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => query.refetch()} />
      ) : list.length === 0 ? (
        <Empty icon={<Wrench />} title={filter === "open" ? "Активних звернень немає" : "Архів порожній"} />
      ) : (
        <div className="space-y-3">
          {list.map((r) => (
            <Card key={r.request_id} className="p-4 sm:p-5">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="font-semibold text-[17px]">{r.category}</p>
                  <p className="text-sm text-muted">
                    №{r.request_id} · {fmtAgo(r.created_at)} · {r.location === "room" ? `кімната ${r.room_number ?? ""}` : r.location_note || "спільне приміщення"}
                  </p>
                </div>
                <div className="flex gap-1.5">
                  {r.priority !== "normal" && <Badge tone={PRIORITY[r.priority].tone}>{PRIORITY[r.priority].label}</Badge>}
                  <Badge tone={MAINTENANCE_STATE[r.state].tone}>{MAINTENANCE_STATE[r.state].label}</Badge>
                </div>
              </div>
              <p className="mt-2 text-[15px] text-ink-soft whitespace-pre-line">{r.description}</p>
              {r.photos.length > 0 && <div className="mt-3"><PhotoStrip photos={r.photos} /></div>}
              {r.assignee_name && <p className="mt-3 text-sm">Виконавець: <span className="font-medium">{r.assignee_name}</span></p>}
              {r.response && <p className="mt-1 text-sm">Коментар: {r.response}</p>}
              <details className="mt-3">
                <summary className="text-sm text-pine-700 cursor-pointer select-none">Історія</summary>
                <div className="mt-3"><RequestTimeline request={r} /></div>
              </details>
              {r.state === "closed" && r.rating && (
                <p className="mt-3 text-sm flex items-center gap-1">
                  Ваша оцінка:
                  {Array.from({ length: r.rating }).map((_, i) => <Star key={i} className="size-4 fill-amber-500 text-amber-500" />)}
                </p>
              )}
              <div className="mt-4 flex flex-wrap gap-2">
                {r.state === "resolved" && <Button size="sm" onClick={() => setRateFor(r)}>Підтвердити виконання</Button>}
                {(r.state === "new" || r.state === "assigned") && (
                  <Button size="sm" variant="secondary" onClick={() => cancel.mutate(r.request_id)} loading={cancel.isPending && cancel.variables === r.request_id}>
                    Скасувати
                  </Button>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
      <NewRequest open={open} onClose={() => setOpen(false)} />
      <RateModal request={rateFor} onClose={() => setRateFor(null)} />
    </div>
  );
}
