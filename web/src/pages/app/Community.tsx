import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { CalendarDays, MapPin, Plus, ShoppingBag, Users } from "lucide-react";
import { api } from "../../lib/api";
import { MARKET_KINDS, fmtAgo, fmtDate, fmtMoney, fmtTime, fmtWhen } from "../../lib/format";
import { useAction } from "../../lib/hooks";
import type { EventItem, MarketItem, Photo } from "../../lib/types";
import {
  Avatar,
  Badge,
  Button,
  Card,
  Empty,
  ErrorState,
  Field,
  Input,
  Loading,
  MediaPicker,
  Modal,
  PageHeader,
  Segmented,
  Select,
  Textarea,
} from "../../components/ui";

export function EventCard({ event, onRsvp, busy }: { event: EventItem; onRsvp?: (going: boolean) => void; busy?: boolean }) {
  const full = event.capacity !== null && event.going >= event.capacity && !event.is_going;
  const start = new Date(event.starts_at);
  return (
    <Card className="p-4 sm:p-5 flex gap-4">
      <div className="w-14 shrink-0 rounded-xl bg-amber-50 text-amber-700 text-center py-2 h-fit">
        <p className="text-xs uppercase">{fmtDate(start, "MMM")}</p>
        <p className="font-display text-2xl leading-none mt-0.5">{fmtDate(start, "d")}</p>
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <h3 className="font-semibold text-[17px]">{event.title}</h3>
          {event.cancelled_at && <Badge tone="danger">Скасовано</Badge>}
        </div>
        <p className="text-sm text-ink-soft mt-0.5 flex flex-wrap gap-x-3">
          <span className="inline-flex items-center gap-1"><CalendarDays className="size-3.5" />{fmtWhen(event.starts_at)}{event.ends_at && `-${fmtTime(event.ends_at)}`}</span>
          {event.location && <span className="inline-flex items-center gap-1"><MapPin className="size-3.5" />{event.location}</span>}
        </p>
        {event.description && <p className="mt-2 text-[15px] text-ink-soft">{event.description}</p>}
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <span className="text-sm text-muted inline-flex items-center gap-1">
            <Users className="size-4" />
            {event.going}
            {event.capacity ? ` з ${event.capacity}` : ""} йдуть
          </span>
          {onRsvp && !event.cancelled_at && (
            event.is_going ? (
              <Button size="sm" variant="secondary" loading={busy} onClick={() => onRsvp(false)}>Не піду</Button>
            ) : (
              <Button size="sm" loading={busy} disabled={full} onClick={() => onRsvp(true)}>{full ? "Місць немає" : "Я піду"}</Button>
            )
          )}
        </div>
      </div>
    </Card>
  );
}

function Events() {
  const query = useQuery({ queryKey: ["events"], queryFn: () => api.get<EventItem[]>("/api/events") });
  const rsvp = useAction(
    (p: { id: number; going: boolean }) => (p.going ? api.post(`/api/events/${p.id}/rsvp`) : api.delete(`/api/events/${p.id}/rsvp`)),
    { success: (_r) => undefined, invalidate: [["events"], ["home"]] },
  );
  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  if (!query.data.length) return <Empty icon={<CalendarDays />} title="Найближчих подій немає">Студрада і комендант публікують події тут.</Empty>;
  return (
    <div className="space-y-3">
      {query.data.map((e) => (
        <EventCard key={e.event_id} event={e} busy={rsvp.isPending && rsvp.variables?.id === e.event_id} onRsvp={(going) => rsvp.mutate({ id: e.event_id, going })} />
      ))}
    </div>
  );
}

function NewItem({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [form, setForm] = useState({ kind: "sell", title: "", description: "", price: "", contact: "" });
  const [photos, setPhotos] = useState<Photo[]>([]);
  const create = useAction(
    () =>
      api.post("/api/market", {
        ...form,
        price: form.kind === "sell" && form.price ? Number(form.price) : null,
        media_ids: photos.map((p) => p.media_id),
      }),
    {
      success: "Оголошення опубліковано",
      invalidate: [["market"]],
      onSuccess: () => {
        setForm({ kind: "sell", title: "", description: "", price: "", contact: "" });
        setPhotos([]);
        onClose();
      },
    },
  );
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Нове оголошення"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Скасувати</Button>
          <Button onClick={() => create.mutate()} loading={create.isPending} disabled={form.title.trim().length < 3}>Опублікувати</Button>
        </>
      }
    >
      <div className="space-y-4">
        <Segmented value={form.kind} onChange={(kind) => setForm({ ...form, kind })} options={Object.entries(MARKET_KINDS).map(([value, label]) => ({ value, label }))} />
        <Field label="Заголовок">{(id) => <Input id={id} maxLength={120} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />}</Field>
        <Field label="Опис">{(id) => <Textarea id={id} rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />}</Field>
        {form.kind === "sell" && (
          <Field label="Ціна, ₴">{(id) => <Input id={id} type="number" min={0} value={form.price} onChange={(e) => setForm({ ...form, price: e.target.value })} />}</Field>
        )}
        <Field label="Як з вами зв'язатися" hint="Наприклад: «пишіть у чат поверху» або Telegram.">
          {(id) => <Input id={id} value={form.contact} onChange={(e) => setForm({ ...form, contact: e.target.value })} />}
        </Field>
        <Field label="Фото">{() => <MediaPicker value={photos} onChange={setPhotos} max={4} />}</Field>
      </div>
    </Modal>
  );
}

function Market() {
  const [kind, setKind] = useState("");
  const [open, setOpen] = useState(false);
  const query = useQuery({ queryKey: ["market", kind], queryFn: () => api.get<MarketItem[]>("/api/market", { kind }) });
  const close = useAction((id: number) => api.post(`/api/market/${id}/close`), { success: "Оголошення знято", invalidate: [["market"]] });
  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <Select value={kind} onChange={(e) => setKind(e.target.value)} className="!w-auto" aria-label="Тип">
          <option value="">Усі оголошення</option>
          {Object.entries(MARKET_KINDS).map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </Select>
        <Button icon={<Plus className="size-4" />} onClick={() => setOpen(true)}>Додати</Button>
      </div>
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => query.refetch()} />
      ) : query.data.length === 0 ? (
        <Empty icon={<ShoppingBag />} title="Поки нічого немає">Віддайте непотрібне або знайдіть те, що шукаєте, серед сусідів.</Empty>
      ) : (
        <div className="grid sm:grid-cols-2 gap-3">
          {query.data.map((item) => (
            <Card key={item.item_id} className="overflow-hidden flex flex-col">
              {item.photos[0] && <img src={item.photos[0].url} alt="" className="h-40 w-full object-cover" />}
              <div className="p-4 flex-1 flex flex-col">
                <div className="flex items-start justify-between gap-2">
                  <Badge tone={item.kind === "give" ? "ok" : item.kind === "want" ? "info" : "amber"}>{MARKET_KINDS[item.kind]}</Badge>
                  {item.price !== null && <span className="font-semibold">{fmtMoney(item.price)}</span>}
                </div>
                <h3 className="mt-2 font-semibold">{item.title}</h3>
                {item.description && <p className="mt-1 text-sm text-ink-soft">{item.description}</p>}
                <div className="flex-1" />
                <div className="mt-3 flex items-center gap-2 text-sm">
                  <Avatar name={item.author_name} url={item.avatar_url} size={26} />
                  <span className="text-ink-soft truncate">
                    {item.author_name}
                    {item.author_room && `, кімн. ${item.author_room}`}
                  </span>
                  <span className="text-muted text-xs ml-auto whitespace-nowrap">{fmtAgo(item.created_at)}</span>
                </div>
                {item.contact && <p className="mt-2 text-sm">Контакт: {item.contact}</p>}
                {item.is_mine && (
                  <Button size="sm" variant="secondary" className="mt-3" onClick={() => close.mutate(item.item_id)}>Зняти з публікації</Button>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
      <NewItem open={open} onClose={() => setOpen(false)} />
    </div>
  );
}

export default function Community() {
  const [tab, setTab] = useState<"events" | "market">("events");
  return (
    <div>
      <PageHeader title="Спільнота" description="Події гуртожитку та барахолка між сусідами." />
      <Segmented
        className="mb-5"
        value={tab}
        onChange={setTab}
        options={[
          { value: "events", label: "Події" },
          { value: "market", label: "Барахолка" },
        ]}
      />
      {tab === "events" ? <Events /> : <Market />}
    </div>
  );
}
