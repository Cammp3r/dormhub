import { useQuery } from "@tanstack/react-query";
import { Package } from "lucide-react";
import { api } from "../../lib/api";
import { CARRIERS, fmtWhen } from "../../lib/format";
import type { Parcel } from "../../lib/types";
import { Badge, Card, Empty, ErrorState, Loading, PageHeader } from "../../components/ui";

export default function Parcels() {
  const query = useQuery({ queryKey: ["parcels"], queryFn: () => api.get<Parcel[]>("/api/parcels") });
  const waiting = (query.data ?? []).filter((p) => p.status === "awaiting");
  const history = (query.data ?? []).filter((p) => p.status !== "awaiting");

  return (
    <div>
      <PageHeader title="Посилки" description="Коли на вахту привезуть посилку, ви отримаєте сповіщення та код видачі." />
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => query.refetch()} />
      ) : (
        <>
          {waiting.length === 0 ? (
            <Card className="mb-6">
              <Empty icon={<Package />} title="Посилок, що чекають, немає" />
            </Card>
          ) : (
            <div className="grid sm:grid-cols-2 gap-3 mb-8">
              {waiting.map((p) => (
                <Card key={p.parcel_id} className="p-5 border-pine-200">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold">{CARRIERS[p.carrier]}</p>
                      <p className="text-sm text-muted">Прибула {fmtWhen(p.received_at)}</p>
                    </div>
                    <Badge tone="ok">Чекає на вас</Badge>
                  </div>
                  <p className="mt-4 text-sm text-ink-soft">Код видачі</p>
                  <p className="font-mono text-[40px] leading-none font-semibold tracking-[0.25em] text-pine-700 mt-1">{p.pickup_code}</p>
                  {p.tracking_number && <p className="mt-3 text-xs text-muted">ТТН {p.tracking_number}</p>}
                  {p.note && <p className="mt-1 text-sm">{p.note}</p>}
                  <p className="mt-3 text-xs text-muted">Назвіть код на вахті. Не передавайте його іншим людям.</p>
                </Card>
              ))}
            </div>
          )}
          {history.length > 0 && (
            <>
              <h2 className="font-semibold mb-3">Отримані</h2>
              <Card>
                <ul className="divide-y divide-line">
                  {history.map((p) => (
                    <li key={p.parcel_id} className="px-4 py-3 flex items-center justify-between gap-3 text-[15px]">
                      <span>
                        {CARRIERS[p.carrier]}
                        <span className="text-muted text-sm"> · {p.tracking_number || "без ТТН"}</span>
                      </span>
                      <span className="text-sm text-ink-soft">{p.status === "returned" ? "Повернуто відправнику" : fmtWhen(p.collected_at)}</span>
                    </li>
                  ))}
                </ul>
              </Card>
            </>
          )}
        </>
      )}
    </div>
  );
}
