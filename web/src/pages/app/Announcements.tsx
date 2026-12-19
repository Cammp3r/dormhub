import { useEffect, useRef } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCheck, Megaphone, Pin } from "lucide-react";
import { api } from "../../lib/api";
import { fmtAgo, fmtWhen } from "../../lib/format";
import { useAction } from "../../lib/hooks";
import type { Announcement } from "../../lib/types";
import { Badge, Button, Card, Empty, ErrorState, Loading, PageHeader, cx } from "../../components/ui";

export function PriorityBadge({ priority }: { priority: Announcement["priority"] }) {
  if (priority === "urgent") return <Badge tone="danger">Терміново</Badge>;
  if (priority === "important") return <Badge tone="amber">Важливо</Badge>;
  return null;
}

export default function Announcements() {
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ["announcements"], queryFn: () => api.get<Announcement[]>("/api/announcements", { limit: 50 }) });
  const marked = useRef(new Set<number>());

  // Усе, що користувач побачив на сторінці, позначаємо прочитаним.
  useEffect(() => {
    const unread = (query.data ?? []).filter((a) => !a.read_at && !marked.current.has(a.announcement_id));
    if (!unread.length) return;
    unread.forEach((a) => marked.current.add(a.announcement_id));
    Promise.all(unread.map((a) => api.post(`/api/announcements/${a.announcement_id}/read`).catch(() => null))).then(() => {
      queryClient.invalidateQueries({ queryKey: ["home"] });
    });
  }, [query.data, queryClient]);

  const ack = useAction((id: number) => api.post(`/api/announcements/${id}/ack`), {
    success: "Дякуємо, підтвердження надіслано",
    invalidate: [["announcements"], ["home"]],
  });

  return (
    <div>
      <PageHeader title="Оголошення" description="Новини від адміністрації гуртожитку." />
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => query.refetch()} />
      ) : query.data.length === 0 ? (
        <Empty icon={<Megaphone />} title="Оголошень поки немає" />
      ) : (
        <div className="space-y-3">
          {query.data.map((a) => {
            const needsAck = a.requires_ack && !a.acknowledged_at;
            return (
              <Card key={a.announcement_id} as="article" className={cx("p-4 sm:p-5", needsAck && "border-amber-400/60", a.priority === "urgent" && "border-danger/40")}>
                <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
                  {a.pinned && (
                    <span className="inline-flex items-center gap-1 text-pine-700">
                      <Pin className="size-3.5" />
                      Закріплено
                    </span>
                  )}
                  <PriorityBadge priority={a.priority} />
                  {a.floor !== null && <Badge tone="pine">{a.floor} поверх</Badge>}
                  <span title={fmtWhen(a.created_at)}>{fmtAgo(a.created_at)}</span>
                  <span>· {a.author_name}</span>
                </div>
                <h2 className="mt-2 text-[18px] font-semibold">{a.title}</h2>
                <p className="mt-2 text-[15px] leading-relaxed whitespace-pre-line text-ink-soft">{a.body}</p>
                {a.requires_ack && (
                  <div className="mt-4">
                    {a.acknowledged_at ? (
                      <span className="inline-flex items-center gap-1.5 text-sm text-ok">
                        <CheckCheck className="size-4" />
                        Ви підтвердили ознайомлення {fmtAgo(a.acknowledged_at)}
                      </span>
                    ) : (
                      <Button onClick={() => ack.mutate(a.announcement_id)} loading={ack.isPending && ack.variables === a.announcement_id}>
                        Ознайомлений(-а)
                      </Button>
                    )}
                  </div>
                )}
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
