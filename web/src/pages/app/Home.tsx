import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Building2,
  CalendarClock,
  ChevronRight,
  ClipboardList,
  Droplets,
  Flame,
  KeyRound,
  Megaphone,
  Package,
  PartyPopper,
  Plus,
  ShieldAlert,
  Siren,
  Wifi,
  Wrench,
  Zap,
} from "lucide-react";
import { api } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import {
  APPLICATION_STATUS,
  BUILDING_LABELS,
  CARRIERS,
  MAINTENANCE_STATE,
  fmtAgo,
  fmtTime,
  fmtWhen,
} from "../../lib/format";
import type { BuildingStatus, HomeApplicant, HomeResident } from "../../lib/types";
import { Badge, Card, ErrorState, LinkButton, Loading, Notice, cx } from "../../components/ui";

function greeting() {
  const hour = new Date().getHours();
  if (hour < 5) return "Доброї ночі";
  if (hour < 12) return "Доброго ранку";
  if (hour < 18) return "Добрий день";
  return "Добрий вечір";
}

export function BuildingTiles({ building, compact }: { building: BuildingStatus; compact?: boolean }) {
  const tiles = [
    { key: "power", icon: <Zap />, label: "Світло", value: BUILDING_LABELS.power[building.power], bad: building.power === "off", warn: building.power === "generator" },
    { key: "water", icon: <Droplets />, label: "Вода", value: BUILDING_LABELS.water[building.water], bad: building.water === "off", warn: building.water === "limited" },
    { key: "heating", icon: <Flame />, label: "Опалення", value: BUILDING_LABELS.heating[building.heating], bad: building.heating === "off", warn: building.heating === "limited" },
    { key: "internet", icon: <Wifi />, label: "Інтернет", value: BUILDING_LABELS.internet[building.internet], bad: building.internet === "off", warn: building.internet === "limited" },
  ];
  return (
    <div className={cx("grid grid-cols-2 gap-2", !compact && "sm:grid-cols-4")}>
      {tiles.map((tile) => (
        <div
          key={tile.key}
          className={cx(
            "rounded-xl px-3 py-2.5 border [&_svg]:size-4",
            tile.bad ? "bg-danger-50 border-danger/20 text-danger" : tile.warn ? "bg-amber-50 border-amber-400/40 text-amber-700" : "bg-card border-line",
          )}
        >
          <div className="flex items-center gap-1.5 text-xs opacity-80">
            {tile.icon}
            {tile.label}
          </div>
          <p className="mt-0.5 font-semibold text-[15px]">{tile.value}</p>
        </div>
      ))}
    </div>
  );
}

function Tile({ to, icon, title, children, count }: { to: string; icon: React.ReactNode; title: string; children: React.ReactNode; count?: number }) {
  return (
    <Card className="p-4 sm:p-5 flex flex-col">
      <Link to={to} className="flex items-center justify-between gap-2 group">
        <span className="flex items-center gap-2 font-semibold [&_svg]:size-[18px] [&_svg]:text-pine-600">
          {icon}
          {title}
          {count !== undefined && count > 0 && <Badge tone="amber">{count}</Badge>}
        </span>
        <ChevronRight className="size-4 text-muted group-hover:text-ink" />
      </Link>
      <div className="mt-3 flex-1">{children}</div>
    </Card>
  );
}

function ResidentHome({ data }: { data: HomeResident }) {
  const { me } = useAuth();
  const unread = data.announcements.filter((a) => !a.read_at || (a.requires_ack && !a.acknowledged_at));
  return (
    <div className="space-y-5">
      <div>
        <p className="text-ink-soft lg:hidden">{me?.residency?.property_name}, кімната {me?.residency?.room_number}</p>
        <h1 className="font-display text-[28px] font-semibold mt-0.5">
          {greeting()}, {me?.user.first_name}
        </h1>
      </div>

      {data.alert.active ? (
        <Link to="/safety" className="block rounded-2xl bg-danger text-white p-4 sm:p-5">
          <div className="flex items-center gap-3">
            <Siren className="size-7 shrink-0" />
            <div>
              <p className="font-semibold text-lg">Повітряна тривога{data.alert.region ? ` · ${data.alert.region}` : ""}</p>
              {data.nearest_shelter && (
                <p className="text-white/90">
                  Найближче укриття: {data.nearest_shelter.name}
                  {data.nearest_shelter.walk_minutes ? `, ${data.nearest_shelter.walk_minutes} хв пішки` : ""}
                </p>
              )}
            </div>
          </div>
        </Link>
      ) : null}

      <div>
        <BuildingTiles building={data.building} />
        {data.building.note && (
          <p className="mt-2 text-sm text-ink-soft">
            {data.building.note}
            {data.building.updated_at && <span className="text-muted"> · {fmtAgo(data.building.updated_at)}</span>}
          </p>
        )}
      </div>

      {data.condition_report_due && (
        <Notice tone="amber" title="Заповніть акт стану кімнати" action={<LinkButton to="/tenancy" size="sm" variant="amber">Заповнити</LinkButton>}>
          Зафіксуйте стан меблів і техніки, щоб під час виселення не було суперечок.
        </Notice>
      )}

      {data.parcels.length > 0 && (
        <Link to="/parcels" className="block">
          <Card className="p-4 sm:p-5 border-pine-200 bg-pine-50">
            <div className="flex items-center gap-3">
              <span className="size-11 rounded-xl bg-pine-600 text-white flex items-center justify-center shrink-0">
                <Package className="size-5" />
              </span>
              <div className="flex-1 min-w-0">
                <p className="font-semibold">
                  {data.parcels.length === 1 ? "На вас чекає посилка" : `На вас чекають посилки: ${data.parcels.length}`}
                </p>
                <p className="text-sm text-ink-soft">{CARRIERS[data.parcels[0].carrier]} · назвіть код на вахті</p>
              </div>
              <span className="font-mono text-2xl font-semibold tracking-[0.2em] text-pine-700">{data.parcels[0].pickup_code}</span>
            </div>
          </Card>
        </Link>
      )}

      <div className="grid sm:grid-cols-2 gap-4">
        <Tile to="/announcements" icon={<Megaphone />} title="Оголошення" count={unread.length}>
          {data.announcements.length === 0 ? (
            <p className="text-sm text-muted">Поки тихо.</p>
          ) : (
            <ul className="space-y-2.5">
              {data.announcements.slice(0, 3).map((a) => (
                <li key={a.announcement_id} className="flex items-start gap-2">
                  <span className={cx("mt-2 size-2 rounded-full shrink-0", !a.read_at ? "bg-amber-500" : "bg-line-strong")} />
                  <span className="min-w-0">
                    <Link to="/announcements" className={cx("block truncate", !a.read_at && "font-medium")}>{a.title}</Link>
                    <span className="text-xs text-muted">
                      {fmtAgo(a.created_at)}
                      {a.requires_ack && !a.acknowledged_at && " · потрібно підтвердити"}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Tile>

        <Tile to="/bookings" icon={<CalendarClock />} title="Мої бронювання">
          {data.bookings.length === 0 ? (
            <div className="flex items-center justify-between gap-2">
              <p className="text-sm text-muted">Немає бронювань.</p>
              <LinkButton to="/bookings" size="sm" variant="secondary" icon={<Plus className="size-4" />}>Забронювати</LinkButton>
            </div>
          ) : (
            <ul className="space-y-2">
              {data.bookings.slice(0, 3).map((b) => (
                <li key={b.booking_id} className="flex justify-between gap-2 text-[15px]">
                  <span className="truncate">{b.name}</span>
                  <span className="text-ink-soft whitespace-nowrap">{fmtWhen(b.starts_at)}-{fmtTime(b.ends_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </Tile>

        <Tile to="/maintenance" icon={<Wrench />} title="Звернення на ремонт">
          {data.requests.length === 0 ? (
            <div className="flex items-center justify-between gap-2">
              <p className="text-sm text-muted">Усе працює?</p>
              <LinkButton to="/maintenance?new=1" size="sm" variant="secondary" icon={<Plus className="size-4" />}>Повідомити</LinkButton>
            </div>
          ) : (
            <ul className="space-y-2">
              {data.requests.slice(0, 3).map((r) => (
                <li key={r.request_id} className="flex justify-between items-center gap-2 text-[15px]">
                  <span className="truncate">{r.category}</span>
                  <Badge tone={MAINTENANCE_STATE[r.state].tone}>{MAINTENANCE_STATE[r.state].label}</Badge>
                </li>
              ))}
            </ul>
          )}
        </Tile>

        <Tile to="/community" icon={<PartyPopper />} title="Події">
          {data.events.length === 0 ? (
            <p className="text-sm text-muted">Найближчим часом подій немає.</p>
          ) : (
            <ul className="space-y-2">
              {data.events.slice(0, 3).map((e) => (
                <li key={e.event_id} className="text-[15px]">
                  <span className="block truncate font-medium">{e.title}</span>
                  <span className="text-xs text-muted">
                    {fmtWhen(e.starts_at)} · {e.location}
                    {e.is_going && " · ви йдете"}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Tile>
      </div>

      {data.nearest_shelter && !data.alert.active && (
        <Link to="/safety" className="flex items-center gap-3 rounded-2xl border border-line bg-card p-4 hover:border-pine-200">
          <ShieldAlert className="size-5 text-pine-600" />
          <span className="flex-1 min-w-0 text-[15px]">
            Найближче укриття: <span className="font-medium">{data.nearest_shelter.name}</span>
            {data.nearest_shelter.walk_minutes ? ` · ${data.nearest_shelter.walk_minutes} хв` : ""}
          </span>
          <ChevronRight className="size-4 text-muted" />
        </Link>
      )}
    </div>
  );
}

function ApplicantHome({ data }: { data: HomeApplicant }) {
  const { me } = useAuth();
  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-[28px] font-semibold">
          {greeting()}, {me?.user.first_name}
        </h1>
        <p className="mt-1 text-ink-soft">Знайдіть житло на навчальний рік або приєднайтеся до гуртожитку, де вже живете.</p>
      </div>

      {data.applications.length > 0 && (
        <section className="space-y-3">
          <h2 className="font-semibold text-[17px]">Мої заявки</h2>
          {data.applications.map((a) => (
            <Link key={a.application_id} to="/applications" className="block">
              <Card className="p-4 flex items-center justify-between gap-3 hover:border-pine-200">
                <div className="min-w-0">
                  <p className="font-medium truncate">{a.property_name}</p>
                  <p className="text-sm text-muted">{a.period_name}</p>
                  {a.status === "offered" && a.offer_expires_at && (
                    <p className="text-sm text-amber-700 mt-1">Пропозиція діє до {fmtWhen(a.offer_expires_at)}</p>
                  )}
                </div>
                <Badge tone={APPLICATION_STATUS[a.status].tone}>{APPLICATION_STATUS[a.status].label}</Badge>
              </Card>
            </Link>
          ))}
        </section>
      )}

      {data.claim && (
        <Notice tone={data.claim.status === "pending" ? "info" : "danger"} icon={<KeyRound className="size-5" />} title={data.claim.status === "pending" ? "Запит на підтвердження проживання надіслано" : "Запит відхилено"}>
          Кімната {data.claim.room_number}. {data.claim.status === "pending" ? "Комендант перевірить і підтвердить його." : <Link to="/join" className="underline">Подати ще раз</Link>}
        </Notice>
      )}

      <div className="grid sm:grid-cols-2 gap-4">
        <Link to="/catalog" className="rounded-2xl bg-pine-600 text-white p-5 hover:bg-pine-700 transition-colors">
          <Building2 className="size-6 text-amber-400" />
          <p className="mt-4 font-semibold text-lg">Знайти житло</p>
          <p className="text-white/80 text-sm mt-1">Гуртожитки та резиденції з вільними місцями. Заявка - за 5 хвилин.</p>
          <span className="mt-4 inline-flex items-center gap-1 text-sm font-medium">
            До каталогу <ArrowRight className="size-4" />
          </span>
        </Link>
        <Link to="/join" className="rounded-2xl bg-card border border-line p-5 hover:border-pine-200">
          <KeyRound className="size-6 text-pine-600" />
          <p className="mt-4 font-semibold text-lg">Я вже живу в гуртожитку</p>
          <p className="text-ink-soft text-sm mt-1">Введіть код від коменданта і номер кімнати, щоб отримати доступ до оголошень, чатів і сервісів.</p>
          <span className="mt-4 inline-flex items-center gap-1 text-sm font-medium text-pine-700">
            Ввести код <ArrowRight className="size-4" />
          </span>
        </Link>
      </div>

      {data.applications.length === 0 && (
        <Card className="p-5">
          <p className="font-semibold flex items-center gap-2">
            <ClipboardList className="size-5 text-pine-600" />
            Як працює поселення
          </p>
          <ol className="mt-3 space-y-2 text-[15px] text-ink-soft list-decimal pl-5">
            <li>Оберіть резиденцію і тип кімнати, вкажіть пільги та додайте документи.</li>
            <li>Персонал перевіряє заявку. Позиція в черзі залежить від пільг, відстані до дому й курсу.</li>
            <li>Отримуєте пропозицію місця: у вас є 3 доби, щоб прийняти її.</li>
            <li>Підписуєте договір онлайн і заселяєтесь у визначений день.</li>
          </ol>
        </Card>
      )}
    </div>
  );
}

export default function Home() {
  const query = useQuery({ queryKey: ["home"], queryFn: () => api.get<HomeResident | HomeApplicant>("/api/home"), refetchInterval: 60_000 });
  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  return query.data.resident ? <ResidentHome data={query.data} /> : <ApplicantHome data={query.data} />;
}
