import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Building2, MapPin, Search } from "lucide-react";
import { api } from "../../lib/api";
import { AMENITIES, ORG_KINDS, ROOM_KINDS, fmtMoney, plural } from "../../lib/format";
import type { CatalogProperty } from "../../lib/types";
import { Badge, Empty, ErrorState, Input, Loading, Select } from "../../components/ui";

export function PropertyCover({ property, className }: { property: { cover_url: string | null; name: string }; className?: string }) {
  if (property.cover_url) return <img src={property.cover_url} alt="" className={`object-cover ${className}`} />;
  return (
    <div className={`bg-pine-100 flex items-end p-4 ${className}`} aria-hidden>
      <svg viewBox="0 0 200 120" className="w-full h-full">
        <rect x="30" y="30" width="80" height="90" fill="#2f5d50" />
        <rect x="110" y="55" width="60" height="65" fill="#3f7766" />
        {[0, 1, 2, 3].map((row) =>
          [0, 1, 2].map((col) => (
            <rect key={`${row}-${col}`} x={40 + col * 24} y={40 + row * 20} width="12" height="10" fill={(row + col) % 3 === 0 ? "#e9a23b" : "#b0cdc0"} />
          )),
        )}
        {[0, 1, 2].map((row) =>
          [0, 1].map((col) => <rect key={`b${row}-${col}`} x={120 + col * 24} y={65 + row * 18} width="12" height="9" fill={(row + col) % 2 ? "#e9a23b" : "#d7e6df"} />),
        )}
      </svg>
    </div>
  );
}

export default function Catalog() {
  const [params, setParams] = useSearchParams();
  const [q, setQ] = useState(params.get("q") ?? "");
  const filters = {
    city: params.get("city") ?? "",
    kind: params.get("kind") ?? "",
    max_price: params.get("max_price") ?? "",
    q: params.get("q") ?? "",
  };
  const set = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  };

  const cities = useQuery({ queryKey: ["cities"], queryFn: () => api.get<{ city: string; properties: number }[]>("/api/catalog/cities") });
  const list = useQuery({
    queryKey: ["catalog", filters],
    queryFn: () => api.get<CatalogProperty[]>("/api/catalog/properties", filters),
  });

  return (
    <div className="mx-auto max-w-6xl px-4 sm:px-6 py-10">
      <h1 className="font-display text-[30px] sm:text-[36px] font-semibold">Гуртожитки та резиденції</h1>
      <p className="mt-2 text-ink-soft">Порівняйте умови й подайте заявку на поселення онлайн.</p>

      <form
        className="mt-6 grid gap-3 sm:grid-cols-[1fr_180px_200px_160px]"
        onSubmit={(e) => {
          e.preventDefault();
          set("q", q.trim());
        }}
      >
        <div className="relative">
          <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 size-4 text-muted" />
          <Input value={q} onChange={(e) => setQ(e.target.value)} onBlur={() => set("q", q.trim())} placeholder="Назва, адреса або заклад освіти" className="pl-10" />
        </div>
        <Select value={filters.city} onChange={(e) => set("city", e.target.value)} aria-label="Місто">
          <option value="">Усі міста</option>
          {cities.data?.map((c) => (
            <option key={c.city} value={c.city}>
              {c.city}
            </option>
          ))}
        </Select>
        <Select value={filters.kind} onChange={(e) => set("kind", e.target.value)} aria-label="Тип кімнати">
          <option value="">Будь-який тип кімнати</option>
          {Object.entries(ROOM_KINDS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </Select>
        <Select value={filters.max_price} onChange={(e) => set("max_price", e.target.value)} aria-label="Ціна">
          <option value="">Будь-яка ціна</option>
          <option value="1000">до 1 000 ₴</option>
          <option value="2000">до 2 000 ₴</option>
          <option value="5000">до 5 000 ₴</option>
          <option value="10000">до 10 000 ₴</option>
        </Select>
      </form>

      <div className="mt-8">
        {list.isPending ? (
          <Loading />
        ) : list.isError ? (
          <ErrorState error={list.error} onRetry={() => list.refetch()} />
        ) : list.data.length === 0 ? (
          <Empty icon={<Building2 />} title="Нічого не знайдено">
            Спробуйте змінити фільтри або місто.
          </Empty>
        ) : (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {list.data.map((p) => (
              <Link key={p.property_id} to={`/catalog/${p.property_id}`} className="group bg-card border border-line rounded-2xl overflow-hidden hover:border-pine-200 transition-colors flex flex-col">
                <PropertyCover property={p} className="h-40 w-full" />
                <div className="p-4 flex flex-col flex-1">
                  <div className="flex items-start justify-between gap-2">
                    <h2 className="font-semibold text-[17px] group-hover:text-pine-700">{p.name}</h2>
                    {p.free_places > 0 ? (
                      <Badge tone="ok">{plural(p.free_places, "вільне місце", "вільні місця", "вільних місць")}</Badge>
                    ) : (
                      <Badge tone="muted">Місць немає</Badge>
                    )}
                  </div>
                  <p className="mt-1 text-sm text-ink-soft flex items-center gap-1">
                    <MapPin className="size-3.5" />
                    {p.city}, {p.address}
                  </p>
                  <p className="mt-1 text-xs text-muted">
                    {ORG_KINDS[p.organization_kind]} · {p.organization_name}
                  </p>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {p.amenities.slice(0, 4).map((a) => (
                      <span key={a} className="text-xs rounded-md bg-paper border border-line px-2 py-0.5 text-ink-soft">
                        {AMENITIES[a] ?? a}
                      </span>
                    ))}
                    {p.amenities.length > 4 && <span className="text-xs text-muted px-1 py-0.5">+{p.amenities.length - 4}</span>}
                  </div>
                  <div className="flex-1" />
                  <p className="mt-4 text-[15px]">
                    <span className="text-muted">від </span>
                    <span className="font-semibold text-lg">{fmtMoney(p.price_from)}</span>
                    <span className="text-muted"> / міс</span>
                  </p>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
