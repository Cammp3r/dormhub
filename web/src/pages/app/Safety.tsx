import { useQuery } from "@tanstack/react-query";
import { HeartHandshake, Phone, ShieldCheck, Siren } from "lucide-react";
import { api } from "../../lib/api";
import { fmtAgo } from "../../lib/format";
import type { EmergencyContact, Safety as SafetyData } from "../../lib/types";
import { Card, ErrorState, Loading, PageHeader, SectionTitle } from "../../components/ui";
import { BuildingTiles } from "./Home";
import { ShelterCard } from "../public/PropertyPage";

function ContactRow({ contact }: { contact: EmergencyContact }) {
  return (
    <a href={`tel:${contact.phone.replace(/[^\d+]/g, "")}`} className="flex items-center gap-3 px-4 py-3 hover:bg-paper">
      <span className="size-10 rounded-xl bg-pine-50 text-pine-600 flex items-center justify-center shrink-0">
        {contact.kind === "support" ? <HeartHandshake className="size-5" /> : <Phone className="size-5" />}
      </span>
      <span className="flex-1 min-w-0">
        <span className="block font-medium">{contact.title}</span>
        {contact.description && <span className="block text-sm text-muted truncate">{contact.description}</span>}
      </span>
      <span className="font-semibold tabular-nums text-pine-700">{contact.phone}</span>
    </a>
  );
}

export default function Safety() {
  const query = useQuery({ queryKey: ["safety"], queryFn: () => api.get<SafetyData>("/api/safety"), refetchInterval: 30_000 });
  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  const { alert, building, shelters, contacts } = query.data;
  const emergency = contacts.filter((c) => c.kind === "emergency");
  const other = contacts.filter((c) => c.kind !== "emergency");

  return (
    <div className="space-y-8">
      <PageHeader title="Безпека" description="Тривоги, укриття, стан будинку та екстрені контакти." />

      <div className={alert.active ? "rounded-2xl bg-danger text-white p-5" : "rounded-2xl bg-ok-50 text-ok p-5"}>
        <div className="flex items-center gap-3">
          {alert.active ? <Siren className="size-8 shrink-0" /> : <ShieldCheck className="size-8 shrink-0" />}
          <div>
            <p className="font-semibold text-xl">{alert.active ? "Повітряна тривога" : "Тривоги немає"}</p>
            <p className="opacity-90">
              {alert.region ?? "Ваш регіон"}
              {alert.updated_at && ` · оновлено ${fmtAgo(alert.updated_at)}`}
              {alert.source === "manual" && " · дані від адміністрації"}
            </p>
          </div>
        </div>
        {alert.active && <p className="mt-3 text-white/95">Негайно пройдіть до найближчого укриття. Візьміть документи, воду, зарядний пристрій.</p>}
      </div>

      <section>
        <SectionTitle>Стан будинку</SectionTitle>
        <BuildingTiles building={building} />
        {building.note && <p className="mt-2 text-sm text-ink-soft">{building.note}</p>}
        {building.updated_at && (
          <p className="mt-1 text-xs text-muted">
            Оновлено {fmtAgo(building.updated_at)}
            {building.updated_by_name && ` · ${building.updated_by_name}`}
          </p>
        )}
      </section>

      <section>
        <SectionTitle>Укриття</SectionTitle>
        {shelters.length === 0 ? (
          <p className="text-ink-soft">Адміністрація ще не додала укриття. Уточніть у коменданта.</p>
        ) : (
          <div className="grid sm:grid-cols-2 gap-3">
            {shelters.map((s) => (
              <ShelterCard key={s.shelter_id} shelter={s} />
            ))}
          </div>
        )}
      </section>

      <section className="grid lg:grid-cols-2 gap-5">
        <div>
          <SectionTitle>Екстрені служби</SectionTitle>
          <Card>
            <div className="divide-y divide-line">
              {emergency.map((c) => (
                <ContactRow key={c.contact_id} contact={c} />
              ))}
            </div>
          </Card>
        </div>
        <div>
          <SectionTitle>Гуртожиток і підтримка</SectionTitle>
          <Card>
            <div className="divide-y divide-line">
              {other.map((c) => (
                <ContactRow key={c.contact_id} contact={c} />
              ))}
            </div>
          </Card>
        </div>
      </section>
    </div>
  );
}
