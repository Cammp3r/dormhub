import { format, formatDistanceToNowStrict, isToday, isTomorrow, isYesterday } from "date-fns";
import { uk } from "date-fns/locale";

export const APP_NAME = "Гуртом";

const d = (value: string | Date) => (typeof value === "string" ? new Date(value) : value);

export function fmtDate(value: string | Date | null | undefined, pattern = "d MMMM yyyy") {
  if (!value) return "-";
  return format(d(value), pattern, { locale: uk });
}

export function fmtTime(value: string | Date) {
  return format(d(value), "HH:mm", { locale: uk });
}

/** «Сьогодні, 14:30», «Завтра, 09:00», «21 грудня, 18:00». */
export function fmtWhen(value: string | Date | null | undefined) {
  if (!value) return "-";
  const date = d(value);
  const time = fmtTime(date);
  if (isToday(date)) return `Сьогодні, ${time}`;
  if (isTomorrow(date)) return `Завтра, ${time}`;
  if (isYesterday(date)) return `Вчора, ${time}`;
  const sameYear = date.getFullYear() === new Date().getFullYear();
  return format(date, sameYear ? "d MMMM, HH:mm" : "d MMMM yyyy, HH:mm", { locale: uk });
}

export function fmtAgo(value: string | Date | null | undefined) {
  if (!value) return "";
  const date = d(value);
  if (Date.now() - date.getTime() < 60_000) return "щойно";
  return `${formatDistanceToNowStrict(date, { locale: uk })} тому`;
}

export function fmtMoney(value: number | null | undefined) {
  if (value === null || value === undefined) return "-";
  return `${new Intl.NumberFormat("uk-UA", { maximumFractionDigits: 0 }).format(value)} ₴`;
}

export function plural(n: number, one: string, few: string, many: string) {
  const mod10 = n % 10;
  const mod100 = n % 100;
  if (mod10 === 1 && mod100 !== 11) return `${n} ${one}`;
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return `${n} ${few}`;
  return `${n} ${many}`;
}

export function initials(name: string) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("");
}

/** Значення для <input type="datetime-local"> у місцевому часі. */
export function toLocalInput(date: Date) {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export function localInputToIso(value: string) {
  return new Date(value).toISOString();
}

export function isoDay(date: Date) {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export const AMENITIES: Record<string, string> = {
  wifi: "Wi-Fi",
  laundry: "Пральня",
  kitchen: "Кухня",
  study_room: "Навчальна кімната",
  shelter: "Укриття",
  generator: "Генератор",
  starlink: "Starlink",
  security: "Охорона",
  bike_parking: "Велопарковка",
  gym: "Спортзал",
  cctv: "Відеоспостереження",
  elevator: "Ліфт",
  cleaning: "Прибирання",
  bedding: "Постільна білизна",
  accessible: "Доступність",
  desk: "Робочий стіл",
  wardrobe: "Шафа",
  fridge: "Холодильник",
  private_bathroom: "Власна ванна",
  own_kitchen: "Власна кухня",
  bills_included: "Комунальні включено",
};

export const ROOM_KINDS: Record<string, string> = {
  shared: "Спільна кімната",
  block: "Блок",
  ensuite: "З власною ванною",
  studio: "Студія",
  accessible: "Адаптована",
};

export const ORG_KINDS: Record<string, string> = {
  university: "Університет",
  college: "Коледж",
  private: "Приватна резиденція",
};

export const APPLICATION_STATUS: Record<string, { label: string; tone: Tone }> = {
  submitted: { label: "На розгляді", tone: "info" },
  offered: { label: "Є пропозиція", tone: "amber" },
  accepted: { label: "Очікує підпису", tone: "amber" },
  signed: { label: "Договір підписано", tone: "ok" },
  checked_in: { label: "Заселено", tone: "ok" },
  declined: { label: "Відмовились", tone: "muted" },
  rejected: { label: "Відхилено", tone: "danger" },
  cancelled: { label: "Скасовано", tone: "muted" },
  expired: { label: "Пропозиція минула", tone: "muted" },
};

export const MAINTENANCE_STATE: Record<string, { label: string; tone: Tone }> = {
  new: { label: "Нове", tone: "info" },
  assigned: { label: "Призначено", tone: "amber" },
  in_progress: { label: "У роботі", tone: "amber" },
  resolved: { label: "Виконано", tone: "ok" },
  closed: { label: "Закрито", tone: "muted" },
  cancelled: { label: "Скасовано", tone: "muted" },
};

export const PRIORITY: Record<string, { label: string; tone: Tone }> = {
  low: { label: "Не терміново", tone: "muted" },
  normal: { label: "Звичайне", tone: "info" },
  high: { label: "Терміново", tone: "amber" },
  emergency: { label: "Аварія", tone: "danger" },
};

export const CARRIERS: Record<string, string> = {
  nova_poshta: "Нова Пошта",
  ukrposhta: "Укрпошта",
  meest: "Meest",
  other: "Інша служба",
};

export const FACILITY_KINDS: Record<string, string> = {
  laundry: "Пральня",
  dryer: "Сушильна машина",
  kitchen: "Кухня",
  study_room: "Навчальна кімната",
  gym: "Спортзал",
  other: "Інше",
};

export const GUEST_STATUS: Record<string, { label: string; tone: Tone }> = {
  pending: { label: "Чекає погодження", tone: "amber" },
  approved: { label: "Погоджено", tone: "ok" },
  rejected: { label: "Відхилено", tone: "danger" },
  checked_in: { label: "У будинку", tone: "info" },
  checked_out: { label: "Пішов", tone: "muted" },
  cancelled: { label: "Скасовано", tone: "muted" },
};

export const MARKET_KINDS: Record<string, string> = {
  give: "Віддам",
  sell: "Продам",
  want: "Шукаю",
};

export const BUILDING_LABELS = {
  power: { on: "Світло є", off: "Світла немає", generator: "Генератор" },
  water: { ok: "Вода є", limited: "З перебоями", off: "Води немає" },
  heating: { ok: "Працює", limited: "Слабке", off: "Вимкнено" },
  internet: { ok: "Працює", limited: "З перебоями", off: "Немає" },
} as const;

export type Tone = "ok" | "amber" | "danger" | "info" | "muted" | "pine";
