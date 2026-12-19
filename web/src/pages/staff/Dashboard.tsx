import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ChevronRight, Siren } from "lucide-react";
import { api } from "../../lib/api";
import { fmtAgo } from "../../lib/format";
import type { AlertStatus, BuildingStatus } from "../../lib/types";
import { Card, ErrorState, Loading, PageHeader, SectionTitle, Stat } from "../../components/ui";
import { useStaffProperty } from "../../components/layouts";
import { BuildingTiles } from "../app/Home";

type Dashboard = {
  occupancy: { beds: number; occupied: number; reserved: number };
  by_floor: { floor: number | null; beds: number; occupied: number }[];
  applications: Record<string, number>;
  maintenance: Record<string, number>;
  maintenance_quality: { avg_resolution_hours: number | null; avg_rating: number | null; resolved_30d: number };
  maintenance_by_category: { category: string; count: number }[];
  announcement_reach: { expected: number; acknowledged: number };
  building: BuildingStatus;
  alert: AlertStatus;
  parcels_awaiting: number;
  guests_pending: number;
  guests_today: number;
  claims_pending: number;
  reports_open: number;
  reports_to_review: number;
  bookings_today: number;
};

/** Горизонтальний індикатор: одна серія, один відтінок, підпис - текстовими кольорами. */
function Meter({ label, value, max, detail }: { label: string; value: number; max: number; detail: string }) {
  const pct = max > 0 ? Math.min(100, (value / max) * 100) : 0;
  return (
    <div className="grid grid-cols-[88px_1fr_auto] items-center gap-3 py-1.5 group" title={`${label}: ${detail}`}>
      <span className="text-sm text-ink-soft truncate">{label}</span>
      <span className="h-3 rounded-[4px] bg-line/60 overflow-hidden">
        <span className="block h-full rounded-[4px] bg-pine-500 group-hover:bg-pine-600 transition-colors" style={{ width: `${pct}%` }} />
      </span>
      <span className="text-sm tabular-nums text-ink min-w-[70px] text-right">{detail}</span>
    </div>
  );
}

function ActionRow({ to, label, count }: { to: string; label: string; count: number }) {
  return (
    <Link to={to} className="flex items-center justify-between px-4 py-3 hover:bg-paper">
      <span>{label}</span>
      <span className="flex items-center gap-2">
        <span className={count > 0 ? "font-semibold tabular-nums" : "text-muted tabular-nums"}>{count}</span>
        <ChevronRight className="size-4 text-muted" />
      </span>
    </Link>
  );
}

export default function StaffDashboard() {
  const property = useStaffProperty();
  const query = useQuery({
    queryKey: ["staff", property.property_id, "dashboard"],
    queryFn: () => api.get<Dashboard>(`/api/staff/${property.property_id}/dashboard`),
    refetchInterval: 60_000,
  });
  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  const d = query.data;
  const free = d.occupancy.beds - d.occupancy.occupied - d.occupancy.reserved;
  const openRequests = (d.maintenance.new ?? 0) + (d.maintenance.assigned ?? 0) + (d.maintenance.in_progress ?? 0);
  const maxCategory = Math.max(1, ...d.maintenance_by_category.map((c) => c.count));
  const reach = d.announcement_reach.expected ? Math.round((d.announcement_reach.acknowledged / d.announcement_reach.expected) * 100) : null;

  return (
    <div className="space-y-6">
      <PageHeader title={property.name} description="Що відбувається в гуртожитку зараз." />

      {d.alert.active && (
        <Link to="/staff/safety" className="flex items-center gap-3 rounded-2xl bg-danger text-white p-4">
          <Siren className="size-6" />
          <span className="font-semibold">Повітряна тривога{d.alert.region ? ` · ${d.alert.region}` : ""}</span>
        </Link>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <Stat label="Заселено" value={`${d.occupancy.occupied} / ${d.occupancy.beds}`} hint={`${Math.round((d.occupancy.occupied / Math.max(1, d.occupancy.beds)) * 100)}% місць`} />
        <Stat label="Вільних місць" value={free} hint={d.occupancy.reserved ? `ще ${d.occupancy.reserved} зарезервовано` : undefined} />
        <Stat label="Нових заявок" value={d.applications.submitted ?? 0} hint={`пропозицій: ${d.applications.offered ?? 0}`} tone={(d.applications.submitted ?? 0) > 0 ? "amber" : undefined} />
        <Stat label="Відкриті звернення" value={openRequests} hint={`нових: ${d.maintenance.new ?? 0}`} tone={(d.maintenance.new ?? 0) > 0 ? "amber" : undefined} />
      </div>

      <div className="grid lg:grid-cols-[1fr_320px] gap-5 items-start">
        <div className="space-y-5">
          <Card className="p-5">
            <SectionTitle>Заповненість за поверхами</SectionTitle>
            {d.by_floor.map((f) => (
              <Meter key={f.floor ?? "x"} label={f.floor === null ? "Без поверху" : `${f.floor} поверх`} value={f.occupied} max={f.beds} detail={`${f.occupied} з ${f.beds}`} />
            ))}
          </Card>
          <div className="grid sm:grid-cols-2 gap-5">
            <Card className="p-5">
              <SectionTitle>Звернення за категоріями</SectionTitle>
              {d.maintenance_by_category.length === 0 ? (
                <p className="text-sm text-muted">Даних ще немає.</p>
              ) : (
                d.maintenance_by_category.slice(0, 6).map((c) => <Meter key={c.category} label={c.category} value={c.count} max={maxCategory} detail={String(c.count)} />)
              )}
            </Card>
            <Card className="p-5">
              <SectionTitle>Якість сервісу</SectionTitle>
              <dl className="space-y-3">
                <div>
                  <dt className="text-sm text-ink-soft">Середній час виконання</dt>
                  <dd className="text-xl font-semibold tabular-nums">
                    {d.maintenance_quality.avg_resolution_hours !== null ? `${d.maintenance_quality.avg_resolution_hours} год` : "-"}
                  </dd>
                </div>
                <div>
                  <dt className="text-sm text-ink-soft">Оцінка мешканців</dt>
                  <dd className="text-xl font-semibold tabular-nums">{d.maintenance_quality.avg_rating !== null ? `${d.maintenance_quality.avg_rating} / 5` : "-"}</dd>
                </div>
                <div>
                  <dt className="text-sm text-ink-soft">Підтвердили важливі оголошення</dt>
                  <dd className="text-xl font-semibold tabular-nums">{reach !== null ? `${reach}%` : "-"}</dd>
                </div>
              </dl>
            </Card>
          </div>
        </div>

        <div className="space-y-5">
          <Card>
            <p className="px-4 pt-4 pb-2 font-semibold">Потребує уваги</p>
            <div className="divide-y divide-line">
              <ActionRow to="/staff/applications" label="Заявки на розгляді" count={d.applications.submitted ?? 0} />
              <ActionRow to="/staff/residents?tab=claims" label="Запити «я тут живу»" count={d.claims_pending} />
              <ActionRow to="/staff/guests" label="Ночівлі на погодження" count={d.guests_pending} />
              <ActionRow to="/staff/maintenance" label="Нові звернення" count={d.maintenance.new ?? 0} />
              <ActionRow to="/staff/moderation" label="Скарги в чатах" count={d.reports_open} />
              <ActionRow to="/staff/residents?tab=reports" label="Акти стану на перегляд" count={d.reports_to_review} />
              <ActionRow to="/staff/parcels" label="Посилки чекають" count={d.parcels_awaiting} />
            </div>
          </Card>
          <Card className="p-4">
            <div className="flex items-center justify-between mb-3">
              <p className="font-semibold">Стан будинку</p>
              <Link to="/staff/safety" className="text-sm text-pine-700 hover:underline">Змінити</Link>
            </div>
            <BuildingTiles building={d.building} compact />
            {d.building.updated_at && <p className="mt-2 text-xs text-muted">Оновлено {fmtAgo(d.building.updated_at)}</p>}
          </Card>
          <p className="text-sm text-muted px-1">Сьогодні: гостей {d.guests_today}, бронювань {d.bookings_today}.</p>
        </div>
      </div>
    </div>
  );
}
