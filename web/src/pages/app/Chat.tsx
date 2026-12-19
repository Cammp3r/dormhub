import { useEffect, useLayoutEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Flag, Hash, Layers, MessagesSquare, Reply, SendHorizontal, Trash2, X } from "lucide-react";
import { api, tokenStore, wsUrl } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { fmtAgo, fmtTime } from "../../lib/format";
import { useAction } from "../../lib/hooks";
import type { Channel, Message } from "../../lib/types";
import { Avatar, Badge, Button, Empty, ErrorState, Field, Loading, Modal, Textarea, cx } from "../../components/ui";

/** Живі повідомлення через WebSocket з автоматичним перепідключенням. */
function useChatSocket(propertyId: number | undefined, onMessage: (message: Message) => void, onDelete: (id: number) => void) {
  const handlers = useRef({ onMessage, onDelete });
  handlers.current = { onMessage, onDelete };
  useEffect(() => {
    const token = tokenStore.get();
    if (!token) return;
    let socket: WebSocket | null = null;
    let closed = false;
    let retry: ReturnType<typeof setTimeout>;
    let ping: ReturnType<typeof setInterval>;
    const connect = () => {
      const query = new URLSearchParams({ token });
      if (propertyId) query.set("property_id", String(propertyId));
      socket = new WebSocket(wsUrl(`/api/chat/ws?${query}`));
      socket.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.type === "message") handlers.current.onMessage(data.message);
          if (data.type === "deleted") handlers.current.onDelete(data.message_id);
        } catch {
          /* ігноруємо */
        }
      };
      socket.onopen = () => {
        ping = setInterval(() => socket?.readyState === WebSocket.OPEN && socket.send("ping"), 25_000);
      };
      socket.onclose = () => {
        clearInterval(ping);
        if (!closed) retry = setTimeout(connect, 3000);
      };
    };
    connect();
    return () => {
      closed = true;
      clearTimeout(retry);
      clearInterval(ping);
      socket?.close();
    };
  }, [propertyId]);
}

function ChannelList({ channels, activeId, propertyId }: { channels: Channel[]; activeId?: number; propertyId?: number }) {
  return (
    <ul className="divide-y divide-line">
      {channels.map((c) => (
        <li key={c.channel_id}>
          <Link
            to={`/chat/${c.channel_id}${propertyId ? `?property=${propertyId}` : ""}`}
            className={cx("flex items-center gap-3 px-4 py-3.5 hover:bg-paper", activeId === c.channel_id && "bg-pine-50")}
          >
            <span className="size-10 rounded-xl bg-pine-100 text-pine-700 flex items-center justify-center shrink-0">
              {c.kind === "property" ? <Hash className="size-5" /> : <Layers className="size-5" />}
            </span>
            <span className="min-w-0 flex-1">
              <span className="flex items-center justify-between gap-2">
                <span className="font-medium truncate">{c.name}</span>
                {c.last_at && <span className="text-xs text-muted whitespace-nowrap">{fmtAgo(c.last_at)}</span>}
              </span>
              <span className="flex items-center justify-between gap-2">
                <span className="text-sm text-ink-soft truncate">
                  {c.last_body ? `${c.last_author}: ${c.last_body}` : "Ще немає повідомлень"}
                </span>
                {c.unread > 0 && (
                  <span className="min-w-5 h-5 px-1.5 rounded-full bg-amber-500 text-ink text-xs font-semibold flex items-center justify-center">{c.unread}</span>
                )}
              </span>
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

function ChannelView({ channel, propertyId, canModerate }: { channel: Channel; propertyId?: number; canModerate: boolean }) {
  const { me } = useAuth();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const key = ["chat", channel.channel_id];
  const [body, setBody] = useState("");
  const [replyTo, setReplyTo] = useState<Message | null>(null);
  const [report, setReport] = useState<Message | null>(null);
  const [reason, setReason] = useState("");
  const [older, setOlder] = useState<Message[]>([]);
  const [noMore, setNoMore] = useState(false);
  const listRef = useRef<HTMLDivElement>(null);
  const stickToBottom = useRef(true);

  const query = useQuery({ queryKey: key, queryFn: () => api.get<Message[]>(`/api/chat/channels/${channel.channel_id}/messages`, { limit: 50 }) });
  const messages = [...older, ...(query.data ?? [])];

  useEffect(() => {
    setOlder([]);
    setNoMore(false);
    stickToBottom.current = true;
  }, [channel.channel_id]);

  useEffect(() => {
    const last = query.data?.[query.data.length - 1];
    if (!last) return;
    api.post(`/api/chat/channels/${channel.channel_id}/read`, undefined, { message_id: last.message_id }).then(() =>
      queryClient.invalidateQueries({ queryKey: ["chat", "channels"] }),
    );
  }, [query.data, channel.channel_id, queryClient]);

  useLayoutEffect(() => {
    const el = listRef.current;
    if (el && stickToBottom.current) el.scrollTop = el.scrollHeight;
  }, [query.data]);

  useChatSocket(
    propertyId,
    (message) => {
      if (message.channel_id === channel.channel_id) {
        queryClient.setQueryData<Message[]>(key, (list = []) =>
          list.some((m) => m.message_id === message.message_id) ? list : [...list, message],
        );
      } else {
        queryClient.invalidateQueries({ queryKey: ["chat", "channels"] });
      }
    },
    (id) => {
      queryClient.setQueryData<Message[]>(key, (list = []) => list.map((m) => (m.message_id === id ? { ...m, body: "", deleted_at: new Date().toISOString() } : m)));
    },
  );

  const send = useAction(
    (payload: { body: string; reply_to_id: number | null }) => api.post<Message>(`/api/chat/channels/${channel.channel_id}/messages`, payload),
    {
      onSuccess: (message) => {
        stickToBottom.current = true;
        queryClient.setQueryData<Message[]>(key, (list = []) =>
          list.some((m) => m.message_id === message.message_id) ? list : [...list, message],
        );
        setBody("");
        setReplyTo(null);
      },
    },
  );
  const remove = useAction((id: number) => api.delete(`/api/chat/messages/${id}`), { success: "Повідомлення видалено", invalidate: [key] });
  const sendReport = useAction((p: { id: number; reason: string }) => api.post(`/api/chat/messages/${p.id}/report`, { reason: p.reason }), {
    success: "Скаргу надіслано модератору",
    onSuccess: () => {
      setReport(null);
      setReason("");
    },
  });

  async function loadOlder() {
    const first = messages[0];
    if (!first) return;
    stickToBottom.current = false;
    const page = await api.get<Message[]>(`/api/chat/channels/${channel.channel_id}/messages`, { before_id: first.message_id, limit: 50 });
    if (page.length < 50) setNoMore(true);
    setOlder((list) => [...page, ...list]);
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    const text = body.trim();
    if (!text) return;
    send.mutate({ body: text, reply_to_id: replyTo?.message_id ?? null });
  }

  return (
    <div className="flex flex-col h-full min-h-0">
      <div className="flex items-center gap-2 px-3 sm:px-4 h-14 border-b border-line shrink-0">
        <button onClick={() => navigate(`/chat${propertyId ? `?property=${propertyId}` : ""}`)} className="lg:hidden size-9 flex items-center justify-center rounded-lg hover:bg-paper" aria-label="Назад">
          <ArrowLeft className="size-5" />
        </button>
        <p className="font-semibold">{channel.name}</p>
      </div>
      <div
        ref={listRef}
        className="flex-1 overflow-y-auto scrollbar-thin px-3 sm:px-4 py-4 space-y-3"
        onScroll={(e) => {
          const el = e.currentTarget;
          stickToBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
        }}
      >
        {query.isPending ? (
          <Loading />
        ) : query.isError ? (
          <ErrorState error={query.error} />
        ) : (
          <>
            {messages.length >= 50 && !noMore && (
              <div className="text-center">
                <Button variant="ghost" size="sm" onClick={loadOlder}>
                  Показати попередні
                </Button>
              </div>
            )}
            {messages.length === 0 && <Empty icon={<MessagesSquare />} title="Напишіть перше повідомлення" />}
            {messages.map((m, i) => {
              const mine = m.author_id === me?.user.user_id;
              const grouped = i > 0 && messages[i - 1].author_id === m.author_id && !messages[i - 1].deleted_at;
              return (
                <div key={m.message_id} className={cx("group flex gap-2.5", mine && "flex-row-reverse", grouped && "-mt-2")}>
                  <div className="w-8 shrink-0">{!grouped && !mine && <Avatar name={m.author_name} url={m.avatar_url} size={32} />}</div>
                  <div className={cx("max-w-[80%] min-w-0", mine && "items-end flex flex-col")}>
                    {!grouped && !mine && (
                      <p className="text-xs text-muted mb-0.5 px-1">
                        <span className="font-medium text-ink-soft">{m.author_name}</span>
                        {m.author_is_staff ? <Badge tone="amber" className="ml-1.5 !py-0">персонал</Badge> : m.author_room && ` · кімн. ${m.author_room}`}
                      </p>
                    )}
                    <div
                      className={cx(
                        "rounded-2xl px-3.5 py-2 text-[15px] break-words",
                        m.deleted_at ? "bg-paper text-muted italic border border-line" : mine ? "bg-pine-600 text-white rounded-tr-md" : "bg-card border border-line rounded-tl-md",
                      )}
                    >
                      {m.reply_body && !m.deleted_at && (
                        <p className={cx("text-xs border-l-2 pl-2 mb-1 truncate", mine ? "border-white/50 text-white/80" : "border-pine-200 text-ink-soft")}>
                          {m.reply_author}: {m.reply_body}
                        </p>
                      )}
                      {m.deleted_at ? "Повідомлення видалено" : <span className="whitespace-pre-wrap">{m.body}</span>}
                      <span className={cx("ml-2 text-[11px] align-bottom", mine ? "text-white/70" : "text-muted")}>{fmtTime(m.created_at)}</span>
                    </div>
                    {!m.deleted_at && (
                      <div className={cx("flex gap-1 mt-0.5 opacity-0 group-hover:opacity-100 focus-within:opacity-100 transition-opacity", mine && "justify-end")}>
                        <button className="p-1 text-muted hover:text-ink" title="Відповісти" onClick={() => setReplyTo(m)}>
                          <Reply className="size-3.5" />
                        </button>
                        {!mine && (
                          <button className="p-1 text-muted hover:text-danger" title="Поскаржитися" onClick={() => setReport(m)}>
                            <Flag className="size-3.5" />
                          </button>
                        )}
                        {(mine || canModerate) && (
                          <button className="p-1 text-muted hover:text-danger" title="Видалити" onClick={() => remove.mutate(m.message_id)}>
                            <Trash2 className="size-3.5" />
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </>
        )}
      </div>
      <form onSubmit={submit} className="border-t border-line p-3 shrink-0 bg-card">
        {replyTo && (
          <div className="flex items-center gap-2 text-sm bg-paper rounded-lg px-3 py-1.5 mb-2">
            <Reply className="size-4 text-muted" />
            <span className="truncate flex-1">
              <span className="font-medium">{replyTo.author_name}:</span> {replyTo.body}
            </span>
            <button type="button" onClick={() => setReplyTo(null)} aria-label="Скасувати відповідь">
              <X className="size-4" />
            </button>
          </div>
        )}
        <div className="flex items-end gap-2">
          <textarea
            value={body}
            onChange={(e) => setBody(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                submit(e);
              }
            }}
            rows={1}
            maxLength={2000}
            placeholder="Повідомлення"
            className="flex-1 resize-none rounded-xl border border-line-strong px-3.5 py-2.5 text-[15px] max-h-32 focus:outline-none focus:border-pine-500"
          />
          <Button type="submit" className="!h-11 !w-11 !p-0" loading={send.isPending} aria-label="Надіслати">
            {!send.isPending && <SendHorizontal className="size-5" />}
          </Button>
        </div>
        <p className="text-[11px] text-muted mt-1.5">Будьте ввічливими. Повідомлення бачать усі учасники каналу та персонал.</p>
      </form>

      <Modal
        open={Boolean(report)}
        onClose={() => setReport(null)}
        title="Поскаржитися на повідомлення"
        footer={
          <>
            <Button variant="secondary" onClick={() => setReport(null)}>Скасувати</Button>
            <Button variant="danger" loading={sendReport.isPending} disabled={reason.trim().length < 3} onClick={() => report && sendReport.mutate({ id: report.message_id, reason })}>
              Надіслати
            </Button>
          </>
        }
      >
        <p className="text-sm text-ink-soft mb-3 border-l-2 border-line pl-3">{report?.body}</p>
        <Field label="Що не так?">{(id) => <Textarea id={id} rows={3} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Образи, спам, особисті дані…" />}</Field>
      </Modal>
    </div>
  );
}

export default function Chat({ propertyId }: { propertyId?: number }) {
  const { channelId } = useParams();
  const { me } = useAuth();
  const channels = useQuery({
    queryKey: ["chat", "channels", propertyId],
    queryFn: () => api.get<Channel[]>("/api/chat/channels", { property_id: propertyId }),
    refetchInterval: 30_000,
  });
  const active = channels.data?.find((c) => c.channel_id === Number(channelId));
  const pid = propertyId ?? me?.residency?.property_id;
  const canModerate = Boolean(me?.is_superadmin || me?.staff_properties.some((p) => p.property_id === pid && p.role === "staff"));

  if (channels.isPending) return <Loading />;
  if (channels.isError) return <ErrorState error={channels.error} onRetry={() => channels.refetch()} />;

  return (
    <div className="-mx-4 sm:mx-0 -mt-4 sm:mt-0">
      <div className="bg-card sm:border border-line sm:rounded-2xl overflow-hidden grid lg:grid-cols-[300px_1fr] h-[calc(100dvh-8.5rem)] lg:h-[calc(100dvh-7rem)]">
        <div className={cx("border-r border-line overflow-y-auto scrollbar-thin", active && "hidden lg:block")}>
          <div className="px-4 h-14 flex items-center border-b border-line">
            <h1 className="font-semibold text-lg">Чати</h1>
          </div>
          <ChannelList channels={channels.data} activeId={active?.channel_id} propertyId={propertyId} />
        </div>
        <div className={cx("min-h-0", !active && "hidden lg:block")}>
          {active ? (
            <ChannelView key={active.channel_id} channel={active} propertyId={propertyId} canModerate={canModerate} />
          ) : (
            <Empty icon={<MessagesSquare />} title="Оберіть чат">
              Загальний чат будинку та чат вашого поверху.
            </Empty>
          )}
        </div>
      </div>
    </div>
  );
}
