import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, BatteryCharging, Check, Droplets, Footprints, MapPin, Phone, ShieldCheck, Wifi } from "lucide-react";
import { api } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { AMENITIES, ORG_KINDS, ROOM_KINDS, fmtDate, fmtMoney, plural } from "../../lib/format";
import type { PropertyDetail, Shelter } from "../../lib/types";
import { Badge, Button, Card, ErrorState, Loading, SectionTitle } from "../../components/ui";
import { PropertyCover } from "./Catalog";

export function ShelterCard({ shelter }: { shelter: Shelter }) {
  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="font-semibold">{shelter.name}</p>
          <p className="text-sm text-ink-soft">{shelter.address}</p>
        </div>
        {shelter.walk_minutes !== null && (
          <Badge tone="pine">
            <Footprints className="size-3.5" />
            {shelter.walk_minutes} хв
          </Badge>
        )}
      </div>
      {shelter.description && <p className="mt-2 text-sm text-ink-soft">{shelter.description}</p>}
      <div className="mt-3 flex flex-wrap gap-1.5">
        {shelter.has_power && <Badge tone="ok"><BatteryCharging className="size-3.5" />Живлення</Badge>}
        {shelter.has_water && <Badge tone="ok"><Droplets className="size-3.5" />Вода</Badge>}
        {shelter.has_internet && <Badge tone="ok"><Wifi className="size-3.5" />Інтернет</Badge>}
        {shelter.is_accessible && <Badge tone="info">Доступне для крісла колісного</Badge>}
        {shelter.capacity && <Badge tone="muted">до {shelter.capacity} осіб</Badge>}
      </div>
    </Card>
  );
}

export function OsmMap({ lat, lng, title }: { lat: number; lng: number; title: string }) {
  const d = 0.006;
  const src = `https://www.openstreetmap.org/export/embed.html?bbox=${lng - d},${lat - d / 2},${lng + d},${lat + d / 2}&layer=mapnik&marker=${lat},${lng}`;
  return (
    <div className="rounded-2xl overflow-hidden border border-line">
      <iframe title={`Карта: ${title}`} src={src} className="w-full h-64 block" loading="lazy" />
      <a
        className="block text-xs text-ink-soft px-3 py-2 bg-card hover:text-ink"
        href={`https://www.openstreetmap.org/?mlat=${lat}&mlon=${lng}#map=17/${lat}/${lng}`}
        target="_blank"
        rel="noreferrer"
      >
        Відкрити на OpenStreetMap
      </a>
    </div>
  );
}

export default function PropertyPage() {
  const { id } = useParams();
  const { me } = useAuth();
  const navigate = useNavigate();
  const query = useQuery({ queryKey: ["catalog", "property", id], queryFn: () => api.get<PropertyDetail>(`/api/catalog/properties/${id}`) });

  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  const p = query.data;
  const canApply = p.periods.length > 0;
  const apply = () => navigate(me ? `/apply/${p.property_id}` : `/register?next=/apply/${p.property_id}`);

  return (
    <div className="mx-auto max-w-6xl px-4 sm:px-6 py-8">
      <Link to="/catalog" className="inline-flex items-center gap-1.5 text-sm text-ink-soft hover:text-ink mb-4">
        <ArrowLeft className="size-4" />
        Усі резиденції
      </Link>

      <div className="grid lg:grid-cols-[1fr_340px] gap-8 items-start">
        <div className="min-w-0">
          <div className="rounded-2xl overflow-hidden">
            <PropertyCover property={p} className="w-full h-56 sm:h-72" />
          </div>
          {p.photos.length > 0 && (
            <div className="mt-2 flex gap-2 overflow-x-auto scrollbar-thin">
              {p.photos.map((photo) => (
                <img key={photo.media_id} src={photo.url} alt="" className="h-20 w-28 rounded-lg object-cover shrink-0" />
              ))}
            </div>
          )}

          <h1 className="font-display mt-6 text-[28px] sm:text-[34px] font-semibold">{p.name}</h1>
          <p className="mt-1 text-ink-soft flex items-center gap-1.5">
            <MapPin className="size-4" />
            {p.city}, {p.address}
          </p>
          <p className="mt-1 text-sm text-muted">
            {ORG_KINDS[p.organization_kind]} · {p.organization_name}
          </p>
          <p className="mt-5 text-[17px] leading-relaxed whitespace-pre-line">{p.description}</p>

          <section className="mt-10">
            <SectionTitle>Типи кімнат</SectionTitle>
            <div className="grid gap-3">
              {p.room_types.map((t) => (
                <Card key={t.room_type_id} className="p-4 sm:p-5">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="font-semibold text-[17px]">{t.name}</p>
                      <p className="text-sm text-muted mt-0.5">
                        {ROOM_KINDS[t.kind]} · {plural(t.beds_per_room, "ліжко", "ліжка", "ліжок")} у кімнаті{t.area_m2 ? ` · ${t.area_m2} м²` : ""}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-lg font-semibold">{fmtMoney(t.price_month)}</p>
                      <p className="text-xs text-muted">за місце на місяць</p>
                    </div>
                  </div>
                  {t.description && <p className="mt-2 text-ink-soft">{t.description}</p>}
                  <div className="mt-3 flex flex-wrap items-center gap-1.5">
                    {(t.free_places ?? 0) > 0 ? (
                      <Badge tone="ok">{plural(t.free_places ?? 0, "вільне місце", "вільні місця", "вільних місць")}</Badge>
                    ) : (
                      <Badge tone="muted">Зараз немає вільних місць</Badge>
                    )}
                    {t.amenities.map((a) => (
                      <span key={a} className="text-xs rounded-md bg-paper border border-line px-2 py-0.5 text-ink-soft">
                        {AMENITIES[a] ?? a}
                      </span>
                    ))}
                  </div>
                </Card>
              ))}
            </div>
          </section>

          <section className="mt-10">
            <SectionTitle>Що є в будинку</SectionTitle>
            <ul className="grid grid-cols-2 sm:grid-cols-3 gap-x-4 gap-y-2.5">
              {p.amenities.map((a) => (
                <li key={a} className="flex items-center gap-2 text-[15px]">
                  <Check className="size-4 text-pine-600" />
                  {AMENITIES[a] ?? a}
                </li>
              ))}
            </ul>
          </section>

          {p.shelters.length > 0 && (
            <section className="mt-10">
              <SectionTitle>Укриття поруч</SectionTitle>
              <div className="grid sm:grid-cols-2 gap-3">
                {p.shelters.map((s) => (
                  <ShelterCard key={s.shelter_id} shelter={s} />
                ))}
              </div>
            </section>
          )}

          {p.rules && (
            <section className="mt-10">
              <SectionTitle>Правила проживання</SectionTitle>
              <Card className="p-5 whitespace-pre-line text-ink-soft leading-relaxed">{p.rules}</Card>
            </section>
          )}

          {p.lat && p.lng && (
            <section className="mt-10">
              <SectionTitle>На карті</SectionTitle>
              <OsmMap lat={p.lat} lng={p.lng} title={p.name} />
            </section>
          )}
        </div>

        <aside className="lg:sticky lg:top-24 space-y-4">
          <Card className="p-5">
            <p className="text-sm text-muted">Вартість</p>
            <p className="text-2xl font-semibold mt-0.5">
              від {fmtMoney(Math.min(...p.room_types.map((t) => t.price_month)))}
              <span className="text-base font-normal text-muted"> / міс</span>
            </p>
            {canApply ? (
              <>
                <p className="mt-4 text-sm text-ink-soft">Приймаємо заявки на:</p>
                <ul className="mt-1 text-sm">
                  {p.periods.map((period) => (
                    <li key={period.period_id} className="py-1">
                      <span className="font-medium">{period.name}</span>
                      <span className="text-muted"> · з {fmtDate(period.starts_on, "d MMMM yyyy")}</span>
                    </li>
                  ))}
                </ul>
                <Button size="lg" className="w-full mt-4" onClick={apply}>
                  Подати заявку
                </Button>
                <p className="mt-2 text-xs text-muted text-center">Безкоштовно. Оплата в застосунку не потрібна.</p>
              </>
            ) : (
              <p className="mt-4 text-sm text-ink-soft">Зараз заявки не приймаються.</p>
            )}
          </Card>
          {p.check_in_info && (
            <Card className="p-5">
              <p className="font-semibold flex items-center gap-2">
                <ShieldCheck className="size-4 text-pine-600" />
                Заселення
              </p>
              <p className="mt-2 text-sm text-ink-soft whitespace-pre-line">{p.check_in_info}</p>
            </Card>
          )}
          {(p.contact_phone || p.contact_email) && (
            <Card className="p-5 text-sm space-y-1.5">
              <p className="font-semibold">Контакти</p>
              {p.contact_phone && (
                <a href={`tel:${p.contact_phone.replace(/\s/g, "")}`} className="flex items-center gap-2 text-pine-700 hover:underline">
                  <Phone className="size-4" />
                  {p.contact_phone}
                </a>
              )}
              {p.contact_email && <p className="text-ink-soft">{p.contact_email}</p>}
              <p className="text-muted pt-1">Гості: {p.guest_hours_from.slice(0, 5)}-{p.guest_hours_to.slice(0, 5)}</p>
            </Card>
          )}
        </aside>
      </div>
    </div>
  );
}
