import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { addDays } from "date-fns";
import { BookOpen, CalendarClock, Dumbbell, Shirt, UtensilsCrossed, Wind, X } from "lucide-react";
import { api } from "../../lib/api";
import { FACILITY_KINDS, fmtDate, fmtTime, fmtWhen, isoDay } from "../../lib/format";
import { useAction } from "../../lib/hooks";
import type { Booking, Facility, Slot } from "../../lib/types";
import { Card, Empty, ErrorState, Loading, PageHeader, cx } from "../../components/ui";

export const facilityIcon = (kind: string) =>
  ({ laundry: <Shirt />, dryer: <Wind />, kitchen: <UtensilsCrossed />, study_room: <BookOpen />, gym: <Dumbbell /> })[kind] ?? <CalendarClock />;

function SlotGrid({ facility }: { facility: Facility }) {
  const days = [0, 1, 2, 3, 4, 5, 6].map((n) => addDays(new Date(), n));
  const [day, setDay] = useState(isoDay(days[0]));
  const slots = useQuery({
    queryKey: ["slots", facility.facility_id, day],
    queryFn: () => api.get<{ slots: Slot[] }>(`/api/facilities/${facility.facility_id}/slots`, { day }),
  });
  const book = useAction((startsAt: string) => api.post(`/api/facilities/${facility.facility_id}/bookings`, { starts_at: startsAt }), {
    success: "Заброньовано",
    invalidate: [["slots", facility.facility_id], ["bookings"], ["home"]],
  });
  const cancel = useAction((id: number) => api.delete(`/api/facilities/bookings/${id}`), {
    success: "Бронювання скасовано",
    invalidate: [["slots", facility.facility_id], ["bookings"], ["home"]],
  });

  return (
    <div>
      <div className="flex gap-1.5 overflow-x-auto scrollbar-thin pb-1">
        {days.map((d) => {
          const value = isoDay(d);
          return (
            <button
              key={value}
              onClick={() => setDay(value)}
              className={cx(
                "shrink-0 w-14 rounded-xl py-2 text-center border transition-colors",
                value === day ? "bg-pine-600 border-pine-600 text-white" : "bg-card border-line hover:border-pine-200",
              )}
            >
              <span className="block text-xs opacity-80">{fmtDate(d, "EEEEEE")}</span>
              <span className="block font-semibold">{fmtDate(d, "d")}</span>
            </button>
          );
        })}
      </div>
      <div className="mt-4">
        {slots.isPending ? (
          <Loading />
        ) : slots.isError ? (
          <ErrorState error={slots.error} />
        ) : (
          <div className="grid grid-cols-3 sm:grid-cols-5 lg:grid-cols-6 gap-2">
            {slots.data.slots.map((slot) => {
              const busy = (book.isPending && book.variables === slot.starts_at) || (cancel.isPending && cancel.variables === slot.booking_id);
              if (slot.state === "mine") {
                return (
                  <button
                    key={slot.starts_at}
                    onClick={() => slot.booking_id && cancel.mutate(slot.booking_id)}
                    disabled={busy}
                    className="rounded-xl bg-pine-600 text-white py-2.5 text-sm font-medium relative group"
                    title="Скасувати бронювання"
                  >
                    {fmtTime(slot.starts_at)}
                    <span className="block text-[11px] opacity-80 group-hover:hidden">ваше</span>
                    <span className="hidden text-[11px] group-hover:block">скасувати</span>
                  </button>
                );
              }
              return (
                <button
                  key={slot.starts_at}
                  disabled={slot.state !== "free" || busy}
                  onClick={() => book.mutate(slot.starts_at)}
                  className={cx(
                    "rounded-xl py-2.5 text-sm border transition-colors",
                    slot.state === "free" ? "bg-card border-line-strong hover:border-pine-500 hover:bg-pine-50" : "bg-line/50 border-transparent text-muted line-through",
                  )}
                >
                  {fmtTime(slot.starts_at)}
                  <span className="block text-[11px] no-underline">{slot.state === "free" ? "вільно" : slot.state === "booked" ? "зайнято" : "минуло"}</span>
                </button>
              );
            })}
          </div>
        )}
      </div>
      <p className="mt-3 text-xs text-muted">
        Слот: {facility.slot_minutes} хв · працює {facility.opens_at.slice(0, 5)}-{facility.closes_at.slice(0, 5)} · не більше {facility.max_active_per_user} активних бронювань
      </p>
    </div>
  );
}

export default function Bookings() {
  const facilities = useQuery({ queryKey: ["facilities"], queryFn: () => api.get<Facility[]>("/api/facilities") });
  const mine = useQuery({ queryKey: ["bookings"], queryFn: () => api.get<Booking[]>("/api/facilities/bookings/my") });
  const [selected, setSelected] = useState<number | null>(null);
  const cancel = useAction((id: number) => api.delete(`/api/facilities/bookings/${id}`), {
    success: "Бронювання скасовано",
    invalidate: [["slots"], ["bookings"], ["home"]],
  });

  if (facilities.isPending) return <Loading />;
  if (facilities.isError) return <ErrorState error={facilities.error} onRetry={() => facilities.refetch()} />;
  const active = facilities.data.find((f) => f.facility_id === selected) ?? facilities.data[0];

  return (
    <div>
      <PageHeader title="Бронювання" description="Пральня, сушарка, навчальна кімната - займайте зручний час заздалегідь." />

      {mine.data && mine.data.length > 0 && (
        <section className="mb-6">
          <h2 className="font-semibold mb-2">Мої бронювання</h2>
          <div className="flex gap-2 overflow-x-auto scrollbar-thin pb-1">
            {mine.data.map((b) => (
              <Card key={b.booking_id} className="px-4 py-3 shrink-0 flex items-center gap-3">
                <span className="[&_svg]:size-5 text-pine-600">{facilityIcon(b.kind)}</span>
                <span>
                  <span className="block font-medium text-sm">{b.name}</span>
                  <span className="block text-sm text-ink-soft">{fmtWhen(b.starts_at)}-{fmtTime(b.ends_at)}</span>
                </span>
                <button onClick={() => cancel.mutate(b.booking_id)} className="p-1.5 rounded-lg text-muted hover:text-danger hover:bg-danger-50" aria-label="Скасувати">
                  <X className="size-4" />
                </button>
              </Card>
            ))}
          </div>
        </section>
      )}

      {facilities.data.length === 0 ? (
        <Empty icon={<CalendarClock />} title="У вашому гуртожитку ще немає приміщень для бронювання" />
      ) : (
        <div className="grid lg:grid-cols-[260px_1fr] gap-5">
          <div className="flex lg:flex-col gap-2 overflow-x-auto scrollbar-thin">
            {facilities.data.map((f) => (
              <button
                key={f.facility_id}
                onClick={() => setSelected(f.facility_id)}
                className={cx(
                  "shrink-0 flex items-center gap-3 rounded-xl px-3 py-2.5 border text-left transition-colors",
                  active?.facility_id === f.facility_id ? "bg-pine-50 border-pine-200" : "bg-card border-line hover:border-pine-200",
                )}
              >
                <span className="size-9 rounded-lg bg-pine-100 text-pine-700 flex items-center justify-center [&_svg]:size-[18px]">{facilityIcon(f.kind)}</span>
                <span>
                  <span className="block font-medium text-[15px] whitespace-nowrap">{f.name}</span>
                  <span className="block text-xs text-muted">
                    {FACILITY_KINDS[f.kind]}
                    {f.floor !== null && `, ${f.floor} поверх`}
                  </span>
                </span>
              </button>
            ))}
          </div>
          {active && (
            <Card className="p-4 sm:p-5">
              <h2 className="font-semibold text-lg mb-3">{active.name}</h2>
              <SlotGrid key={active.facility_id} facility={active} />
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
