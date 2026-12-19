import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, Navigate, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Bell,
  Building2,
  CalendarClock,
  ClipboardList,
  DoorOpen,
  FileText,
  Grid2x2,
  Home,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Megaphone,
  Menu,
  MessagesSquare,
  Package,
  PartyPopper,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Siren,
  Users,
  UserRound,
  Wrench,
  X,
  BedDouble,
  Flag,
} from "lucide-react";
import { api } from "../lib/api";
import { homePath, useAuth } from "../lib/auth";
import type { Notification, Safety } from "../lib/types";
import { Logo } from "./Logo";
import { Avatar, Loading, buttonClass, cx } from "./ui";

/* ---------- Публічні сторінки ---------- */

export function PublicLayout() {
  const { me } = useAuth();
  const [open, setOpen] = useState(false);
  const location = useLocation();
  useEffect(() => { setOpen(false); }, [location.pathname]);

  return (
    <div className="min-h-dvh flex flex-col">
      <header className="sticky top-0 z-30 bg-paper/90 backdrop-blur border-b border-line">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <Logo />
          <nav className="hidden md:flex items-center gap-1 text-[15px]">
            <NavLink to="/catalog" className={({ isActive }) => cx("px-3 py-2 rounded-lg hover:bg-pine-50", isActive && "text-pine-700 font-medium")}>
              Знайти житло
            </NavLink>
            <a href="/#residents" className="px-3 py-2 rounded-lg hover:bg-pine-50">Мешканцям</a>
            <a href="/#partners" className="px-3 py-2 rounded-lg hover:bg-pine-50">Закладам освіти</a>
          </nav>
          <div className="hidden md:flex items-center gap-2">
            {me ? (
              <Link to={homePath(me)} className={buttonClass("primary")}>
                Мій простір
              </Link>
            ) : (
              <>
                <Link to="/login" className={buttonClass("ghost")}>Увійти</Link>
                <Link to="/register" className={buttonClass("primary")}>Створити акаунт</Link>
              </>
            )}
          </div>
          <button className="md:hidden size-10 flex items-center justify-center rounded-lg hover:bg-pine-50" onClick={() => setOpen(!open)} aria-label="Меню">
            {open ? <X /> : <Menu />}
          </button>
        </div>
        {open && (
          <div className="md:hidden border-t border-line px-4 py-3 flex flex-col gap-1 bg-paper">
            <Link to="/catalog" className="px-3 py-2.5 rounded-lg hover:bg-pine-50">Знайти житло</Link>
            <a href="/#residents" className="px-3 py-2.5 rounded-lg hover:bg-pine-50">Мешканцям</a>
            <a href="/#partners" className="px-3 py-2.5 rounded-lg hover:bg-pine-50">Закладам освіти</a>
            {me ? (
              <Link to={homePath(me)} className={buttonClass("primary", "md", "mt-2")}>Мій простір</Link>
            ) : (
              <div className="grid grid-cols-2 gap-2 mt-2">
                <Link to="/login" className={buttonClass("secondary")}>Увійти</Link>
                <Link to="/register" className={buttonClass("primary")}>Реєстрація</Link>
              </div>
            )}
          </div>
        )}
      </header>
      <main className="flex-1">
        <Outlet />
      </main>
      <footer className="border-t border-line mt-16">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 py-10 grid gap-8 sm:grid-cols-3 text-sm text-ink-soft">
          <div>
            <Logo />
            <p className="mt-3 max-w-xs">Життя в гуртожитку без паперових оголошень, черг і загублених посилок.</p>
          </div>
          <div className="flex flex-col gap-2">
            <p className="font-semibold text-ink">Студентам</p>
            <Link to="/catalog" className="hover:text-ink">Каталог гуртожитків і резиденцій</Link>
            <Link to="/register" className="hover:text-ink">Подати заявку на поселення</Link>
            <Link to="/join" className="hover:text-ink">Приєднатися до свого гуртожитку</Link>
          </div>
          <div className="flex flex-col gap-2">
            <p className="font-semibold text-ink">Важливо</p>
            <p>Під час повітряної тривоги прямуйте в найближче укриття.</p>
            <p>Екстрені служби: 112 · Лінія психологічної підтримки: 7333</p>
          </div>
        </div>
      </footer>
    </div>
  );
}

/* ---------- Захист маршрутів ---------- */

export function RequireAuth({ children }: { children: ReactNode }) {
  const { me, loading } = useAuth();
  const location = useLocation();
  if (loading) return <Loading />;
  if (!me) return <Navigate to={`/login?next=${encodeURIComponent(location.pathname + location.search)}`} replace />;
  return <>{children}</>;
}

/* ---------- Застосунок мешканця ---------- */

type NavItem = { to: string; label: string; icon: ReactNode; end?: boolean };

const residentNav: NavItem[] = [
  { to: "/home", label: "Головна", icon: <Home />, end: true },
  { to: "/announcements", label: "Оголошення", icon: <Megaphone /> },
  { to: "/chat", label: "Чати", icon: <MessagesSquare /> },
  { to: "/maintenance", label: "Ремонт", icon: <Wrench /> },
  { to: "/parcels", label: "Посилки", icon: <Package /> },
  { to: "/bookings", label: "Бронювання", icon: <CalendarClock /> },
  { to: "/guests", label: "Гості", icon: <Users /> },
  { to: "/community", label: "Спільнота", icon: <PartyPopper /> },
  { to: "/safety", label: "Безпека", icon: <ShieldAlert /> },
  { to: "/tenancy", label: "Моя кімната", icon: <BedDouble /> },
];

const applicantNav: NavItem[] = [
  { to: "/home", label: "Головна", icon: <Home />, end: true },
  { to: "/catalog", label: "Знайти житло", icon: <Building2 /> },
  { to: "/applications", label: "Мої заявки", icon: <ClipboardList /> },
  { to: "/join", label: "Я вже тут живу", icon: <KeyRound /> },
];

function useNotifications() {
  return useQuery({
    queryKey: ["notifications"],
    queryFn: () => api.get<{ items: Notification[]; unread: number }>("/api/me/notifications", { limit: 30 }),
    refetchInterval: 30_000,
  });
}

function SideLink({ item, onClick }: { item: NavItem; onClick?: () => void }) {
  return (
    <NavLink
      to={item.to}
      end={item.end}
      onClick={onClick}
      className={({ isActive }) =>
        cx(
          "flex items-center gap-3 h-10 px-3 rounded-xl text-[15px] transition-colors [&_svg]:size-[18px]",
          isActive ? "bg-pine-600 text-white" : "text-ink-soft hover:bg-pine-50 hover:text-ink",
        )
      }
    >
      {item.icon}
      {item.label}
    </NavLink>
  );
}

function UserMenu() {
  const { me, signOut } = useAuth();
  const navigate = useNavigate();
  if (!me) return null;
  const name = `${me.user.first_name} ${me.user.last_name}`;
  return (
    <div className="border-t border-line pt-3 mt-3">
      <Link to="/profile" className="flex items-center gap-3 px-2 py-2 rounded-xl hover:bg-pine-50">
        <Avatar name={name} url={me.user.avatar_url} />
        <span className="min-w-0">
          <span className="block text-sm font-medium truncate">{name}</span>
          <span className="block text-xs text-muted truncate">{me.residency ? `${me.residency.property_name}, кімн. ${me.residency.room_number}` : me.user.email}</span>
        </span>
      </Link>
      <button
        onClick={async () => {
          await signOut();
          navigate("/");
        }}
        className="mt-1 w-full flex items-center gap-3 h-10 px-3 rounded-xl text-[15px] text-ink-soft hover:bg-pine-50 [&_svg]:size-[18px]"
      >
        <LogOut />
        Вийти
      </button>
    </div>
  );
}

function AlertBanner() {
  const { me } = useAuth();
  const { data } = useQuery({
    queryKey: ["safety"],
    queryFn: () => api.get<Safety>("/api/safety"),
    enabled: Boolean(me?.residency),
    refetchInterval: 60_000,
  });
  if (!data?.alert.active) return null;
  const shelter = data.shelters[0];
  return (
    <Link to="/safety" className="block bg-danger text-white">
      <div className="mx-auto max-w-5xl px-4 py-2.5 flex items-center gap-3 text-[15px]">
        <Siren className="size-5 shrink-0" />
        <span className="font-semibold">Повітряна тривога.</span>
        <span className="truncate">
          {shelter ? `Найближче укриття: ${shelter.name}${shelter.walk_minutes ? `, ${shelter.walk_minutes} хв` : ""}` : "Пройдіть в укриття"}
        </span>
      </div>
    </Link>
  );
}

function NotificationBell() {
  const { data } = useNotifications();
  const unread = data?.unread ?? 0;
  return (
    <Link to="/notifications" className="relative size-10 flex items-center justify-center rounded-xl hover:bg-pine-50" aria-label="Сповіщення">
      <Bell className="size-5" />
      {unread > 0 && (
        <span className="absolute top-1.5 right-1.5 min-w-[18px] h-[18px] px-1 rounded-full bg-amber-500 text-ink text-[11px] font-semibold flex items-center justify-center">
          {unread > 9 ? "9+" : unread}
        </span>
      )}
    </Link>
  );
}

export function AppLayout() {
  const { me } = useAuth();
  const location = useLocation();
  const nav = me?.residency ? residentNav : applicantNav;
  const [drawer, setDrawer] = useState(false);
  useEffect(() => { setDrawer(false); }, [location.pathname]);

  const extra: NavItem[] = [];
  if (me?.residency) extra.push({ to: "/applications", label: "Заявки й договори", icon: <FileText /> });
  if (me?.staff_properties.length) extra.push({ to: "/staff", label: "Панель персоналу", icon: <LayoutDashboard /> });

  const sidebar = (onClick?: () => void) => (
    <>
      <nav className="flex flex-col gap-0.5">
        {nav.map((item) => (
          <SideLink key={item.to} item={item} onClick={onClick} />
        ))}
      </nav>
      {extra.length > 0 && (
        <nav className="flex flex-col gap-0.5 border-t border-line pt-3 mt-3">
          {extra.map((item) => (
            <SideLink key={item.to} item={item} onClick={onClick} />
          ))}
        </nav>
      )}
      <div className="flex-1" />
      <UserMenu />
    </>
  );

  const bottom: NavItem[] = me?.residency
    ? [
        { to: "/home", label: "Головна", icon: <Home />, end: true },
        { to: "/announcements", label: "Новини", icon: <Megaphone /> },
        { to: "/chat", label: "Чати", icon: <MessagesSquare /> },
        { to: "/services", label: "Сервіси", icon: <Grid2x2 /> },
        { to: "/profile", label: "Профіль", icon: <UserRound /> },
      ]
    : [
        { to: "/home", label: "Головна", icon: <Home />, end: true },
        { to: "/catalog", label: "Житло", icon: <Building2 /> },
        { to: "/applications", label: "Заявки", icon: <ClipboardList /> },
        { to: "/profile", label: "Профіль", icon: <UserRound /> },
      ];

  return (
    <div className="min-h-dvh lg:flex">
      <aside className="hidden lg:flex flex-col w-64 shrink-0 h-dvh sticky top-0 border-r border-line bg-card px-3 py-4">
        <div className="px-2 mb-5">
          <Logo to="/home" />
        </div>
        {sidebar()}
      </aside>

      {drawer && (
        <div className="lg:hidden fixed inset-0 z-40">
          <div className="absolute inset-0 bg-ink/40" onClick={() => setDrawer(false)} />
          <aside className="absolute left-0 top-0 bottom-0 w-72 bg-card px-3 py-4 flex flex-col overflow-y-auto">
            <div className="px-2 mb-5 flex items-center justify-between">
              <Logo to="/home" />
              <button onClick={() => setDrawer(false)} className="size-9 flex items-center justify-center rounded-lg hover:bg-paper" aria-label="Закрити меню">
                <X className="size-5" />
              </button>
            </div>
            {sidebar(() => setDrawer(false))}
          </aside>
        </div>
      )}

      <div className="flex-1 min-w-0 flex flex-col">
        <AlertBanner />
        <header className="sticky top-0 z-20 bg-paper/90 backdrop-blur border-b border-line lg:border-none lg:bg-transparent lg:backdrop-blur-none">
          <div className="mx-auto max-w-5xl px-4 sm:px-6 h-14 flex items-center justify-between gap-3">
            <div className="flex items-center gap-2 lg:hidden">
              <button onClick={() => setDrawer(true)} className="size-10 -ml-2 flex items-center justify-center rounded-xl hover:bg-pine-50" aria-label="Меню">
                <Menu className="size-5" />
              </button>
              <Logo to="/home" />
            </div>
            <div className="hidden lg:block text-sm text-muted">
              {me?.residency && `${me.residency.property_name} · кімната ${me.residency.room_number}`}
            </div>
            <NotificationBell />
          </div>
        </header>
        <main className="flex-1 mx-auto w-full max-w-5xl px-4 sm:px-6 pt-4 pb-28 lg:pb-12">
          <Outlet />
        </main>
      </div>

      <nav className="lg:hidden fixed bottom-0 inset-x-0 z-30 bg-card border-t border-line pb-safe">
        <div className="flex">
          {bottom.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                cx("flex-1 flex flex-col items-center gap-0.5 pt-2 pb-1.5 text-[11px] [&_svg]:size-[22px]", isActive ? "text-pine-600 font-medium" : "text-muted")
              }
            >
              {item.icon}
              {item.label}
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  );
}

/** Сітка всіх сервісів для мобільної навігації. */
export function ServicesPage() {
  const { me } = useAuth();
  const items = [...residentNav.slice(1), { to: "/applications", label: "Договори", icon: <FileText /> }];
  if (me?.staff_properties.length) items.push({ to: "/staff", label: "Персонал", icon: <LayoutDashboard /> });
  return (
    <div>
      <h1 className="font-display text-[26px] font-semibold mb-5">Сервіси</h1>
      <div className="grid grid-cols-3 sm:grid-cols-4 gap-3">
        {items.map((item) => (
          <Link key={item.to} to={item.to} className="bg-card border border-line rounded-2xl p-3 aspect-square flex flex-col items-center justify-center gap-2 text-center text-sm hover:border-pine-200">
            <span className="size-11 rounded-xl bg-pine-50 text-pine-600 flex items-center justify-center [&_svg]:size-[22px]">{item.icon}</span>
            {item.label}
          </Link>
        ))}
      </div>
    </div>
  );
}

/* ---------- Панель персоналу ---------- */

const staffNav: (NavItem & { manage?: boolean })[] = [
  { to: "/staff", label: "Огляд", icon: <LayoutDashboard />, end: true, manage: true },
  { to: "/staff/applications", label: "Заявки", icon: <ClipboardList />, manage: true },
  { to: "/staff/residents", label: "Мешканці", icon: <Users />, manage: true },
  { to: "/staff/rooms", label: "Кімнати й ціни", icon: <DoorOpen />, manage: true },
  { to: "/staff/announcements", label: "Оголошення", icon: <Megaphone />, manage: true },
  { to: "/staff/maintenance", label: "Звернення", icon: <Wrench /> },
  { to: "/staff/parcels", label: "Посилки", icon: <Package />, manage: true },
  { to: "/staff/guests", label: "Гості", icon: <KeyRound />, manage: true },
  { to: "/staff/facilities", label: "Приміщення", icon: <CalendarClock />, manage: true },
  { to: "/staff/events", label: "Події", icon: <PartyPopper />, manage: true },
  { to: "/staff/moderation", label: "Модерація", icon: <Flag />, manage: true },
  { to: "/chat", label: "Чати мешканців", icon: <MessagesSquare />, manage: true },
  { to: "/staff/safety", label: "Безпека", icon: <ShieldAlert />, manage: true },
  { to: "/staff/settings", label: "Налаштування", icon: <Settings />, manage: true },
];

export function StaffLayout() {
  const { me, staffProperty, setStaffPropertyId } = useAuth();
  const [drawer, setDrawer] = useState(false);
  const location = useLocation();
  useEffect(() => { setDrawer(false); }, [location.pathname]);

  if (!me) return null;
  if (!staffProperty) {
    return <Navigate to="/home" replace />;
  }
  const isManager = staffProperty.role === "staff" || me.is_superadmin;
  const items = staffNav.filter((item) => isManager || !item.manage);
  if (!isManager && location.pathname === "/staff") return <Navigate to="/staff/maintenance" replace />;

  const sidebar = (
    <>
      <div className="px-1 mb-4">
        <label className="block text-xs text-muted mb-1 px-1">Резиденція</label>
        {me.staff_properties.length > 1 ? (
          <select
            value={staffProperty.property_id}
            onChange={(e) => setStaffPropertyId(Number(e.target.value))}
            className="w-full h-10 rounded-xl border border-line-strong bg-card px-3 text-sm"
          >
            {me.staff_properties.map((p) => (
              <option key={p.property_id} value={p.property_id}>
                {p.name}, {p.city}
              </option>
            ))}
          </select>
        ) : (
          <p className="px-1 font-medium">{staffProperty.name}</p>
        )}
      </div>
      <nav className="flex flex-col gap-0.5">
        {items.map((item) => (
          <SideLink key={item.to} item={item} />
        ))}
      </nav>
      {(me.is_superadmin || isManager) && (
        <nav className="flex flex-col gap-0.5 border-t border-line pt-3 mt-3">
          <SideLink item={{ to: "/staff/admin", label: "Адміністрування", icon: <ShieldCheck /> }} />
        </nav>
      )}
      {me.residency && (
        <nav className="flex flex-col gap-0.5 border-t border-line pt-3 mt-3">
          <SideLink item={{ to: "/home", label: "Я як мешканець", icon: <Home /> }} />
        </nav>
      )}
      <div className="flex-1" />
      <UserMenu />
    </>
  );

  return (
    <div className="min-h-dvh lg:flex">
      <aside className="hidden lg:flex flex-col w-64 shrink-0 h-dvh sticky top-0 border-r border-line bg-card px-3 py-4 overflow-y-auto scrollbar-thin">
        <div className="px-2 mb-5 flex items-center gap-2">
          <Logo to="/staff" />
          <span className="text-xs rounded-md bg-amber-100 text-amber-700 px-1.5 py-0.5 font-medium">персонал</span>
        </div>
        {sidebar}
      </aside>
      {drawer && (
        <div className="lg:hidden fixed inset-0 z-40">
          <div className="absolute inset-0 bg-ink/40" onClick={() => setDrawer(false)} />
          <aside className="absolute left-0 top-0 bottom-0 w-72 bg-card px-3 py-4 flex flex-col overflow-y-auto">{sidebar}</aside>
        </div>
      )}
      <div className="flex-1 min-w-0">
        <header className="lg:hidden sticky top-0 z-20 bg-paper/90 backdrop-blur border-b border-line">
          <div className="px-4 h-14 flex items-center gap-2">
            <button onClick={() => setDrawer(true)} className="size-10 -ml-2 flex items-center justify-center rounded-xl hover:bg-pine-50" aria-label="Меню">
              <Menu className="size-5" />
            </button>
            <Logo to="/staff" />
            <span className="ml-auto text-sm text-muted truncate">{staffProperty.name}</span>
          </div>
        </header>
        <main className="mx-auto w-full max-w-6xl px-4 sm:px-6 lg:px-8 py-6 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

export function useStaffProperty() {
  const { staffProperty } = useAuth();
  if (!staffProperty) throw new Error("No staff property");
  return staffProperty;
}
