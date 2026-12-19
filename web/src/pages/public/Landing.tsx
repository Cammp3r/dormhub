import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  BarChart3,
  BedDouble,
  CalendarClock,
  ClipboardCheck,
  FileSignature,
  Megaphone,
  MessagesSquare,
  Package,
  ShieldAlert,
  Users,
  Wrench,
  Zap,
} from "lucide-react";
import { api } from "../../lib/api";
import { homePath, useAuth } from "../../lib/auth";
import type { AuthResponse } from "../../lib/types";
import { Badge, Button, LinkButton, useToast } from "../../components/ui";
import { useState } from "react";

const residentFeatures = [
  { icon: <Megaphone />, title: "Оголошення без дошки в холі", text: "Відключення води, перевірки, толоки - одразу в телефоні. Важливе можна підтвердити одним дотиком." },
  { icon: <Wrench />, title: "Ремонт із фото та статусом", text: "Описуєте проблему, додаєте фото й бачите, коли технік узяв її в роботу. Після - ставите оцінку." },
  { icon: <Package />, title: "Посилки з кодом видачі", text: "Комендант реєструє посилку, ви отримуєте сповіщення й чотиризначний код. Без журналів і плутанини." },
  { icon: <CalendarClock />, title: "Пральня й навчальна кімната", text: "Бронюйте вільний слот замість черги під дверима. Нагадування - автоматично." },
  { icon: <MessagesSquare />, title: "Чати будинку та поверху", text: "Знайти подовжувач, домовитися про кухню, позичити підручник. Модерація - у коменданта." },
  { icon: <ShieldAlert />, title: "Тривога, укриття, світло", text: "Стан тривоги для вашої області, найближче укриття, чи працює генератор і є вода." },
];

const steps = [
  { icon: <BedDouble />, title: "Обираєте житло", text: "Порівнюєте гуртожитки й резиденції: тип кімнати, ціна, укриття поруч." },
  { icon: <ClipboardCheck />, title: "Подаєте заявку", text: "Вказуєте пільги й додаєте документи. Черга прозора: ВПО, сироти, особи з інвалідністю - першими." },
  { icon: <FileSignature />, title: "Підписуєте договір", text: "Отримуєте пропозицію конкретного місця і підписуєте договір онлайн." },
  { icon: <Users />, title: "Заселяєтесь", text: "Комендант підтверджує заселення, ви заповнюєте акт стану кімнати і стаєте частиною спільноти." },
];

const demoRoles = [
  { role: "resident", label: "Мешканка", hint: "Олена, кімната 307" },
  { role: "applicant", label: "Абітурієнт", hint: "шукає гуртожиток" },
  { role: "staff", label: "Комендантка", hint: "панель керування" },
  { role: "technician", label: "Технік", hint: "звернення на ремонт" },
  { role: "admin", label: "Оператор", hint: "усі резиденції" },
];

export function DemoButtons({ compact }: { compact?: boolean }) {
  const { signIn } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const [busy, setBusy] = useState<string | null>(null);
  async function enter(role: string) {
    setBusy(role);
    try {
      const response = await api.post<AuthResponse>("/api/auth/demo-login", { role });
      signIn(response);
      navigate(homePath(response.me));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Не вдалося увійти");
    } finally {
      setBusy(null);
    }
  }
  return (
    <div className={compact ? "grid grid-cols-2 gap-2" : "grid sm:grid-cols-2 lg:grid-cols-5 gap-3"}>
      {demoRoles.map((item) => (
        <Button
          key={item.role}
          variant="secondary"
          className={compact ? "h-auto py-2 flex-col !items-start !gap-0" : "h-auto py-3 flex-col !items-start !gap-0.5"}
          loading={busy === item.role}
          onClick={() => enter(item.role)}
        >
          <span className="font-semibold">{item.label}</span>
          <span className="text-xs text-muted font-normal">{item.hint}</span>
        </Button>
      ))}
    </div>
  );
}

function PhonePreview() {
  return (
    <div className="relative mx-auto w-[300px] sm:w-[320px]">
      <div className="rounded-[36px] bg-ink p-2.5 shadow-[var(--shadow-pop)]">
        <div className="rounded-[28px] bg-paper overflow-hidden">
          <div className="px-4 pt-4 pb-3 bg-pine-600 text-white">
            <p className="text-xs opacity-80">Гуртожиток № 4 · кімната 307</p>
            <p className="font-display text-lg mt-0.5">Добрий вечір, Олено</p>
            <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
              <div className="rounded-xl bg-white/10 px-2.5 py-2">
                <Zap className="size-4 text-amber-400" />
                <p className="mt-1">Генератор</p>
              </div>
              <div className="rounded-xl bg-white/10 px-2.5 py-2">
                <ShieldAlert className="size-4" />
                <p className="mt-1">Укриття, 3 хв</p>
              </div>
            </div>
          </div>
          <div className="p-3 space-y-2.5 text-[13px]">
            <div className="rounded-xl bg-card border border-line p-3">
              <div className="flex items-center justify-between">
                <span className="font-semibold">Нова Пошта</span>
                <span className="font-mono text-base font-semibold tracking-widest text-pine-700">6835</span>
              </div>
              <p className="text-muted text-xs mt-0.5">Посилка чекає у вахтерки</p>
            </div>
            <div className="rounded-xl bg-card border border-line p-3">
              <div className="flex items-center gap-2">
                <span className="size-2 rounded-full bg-amber-500" />
                <span className="font-semibold">Відключення гарячої води</span>
              </div>
              <p className="text-muted text-xs mt-0.5">23 грудня, 09:00-17:00</p>
              <span className="mt-2 inline-block rounded-lg bg-pine-600 text-white text-xs px-2.5 py-1">Ознайомлена</span>
            </div>
            <div className="rounded-xl bg-card border border-line p-3">
              <p className="font-semibold">Пральна машина № 2</p>
              <div className="mt-2 grid grid-cols-4 gap-1 text-[11px] text-center">
                <span className="rounded-md bg-line/70 py-1 text-muted line-through">18:00</span>
                <span className="rounded-md bg-pine-600 text-white py-1">19:30</span>
                <span className="rounded-md border border-line py-1">21:00</span>
                <span className="rounded-md bg-line/70 py-1 text-muted line-through">22:30</span>
              </div>
            </div>
            <div className="rounded-xl bg-card border border-line p-3 flex items-center justify-between">
              <span>
                <span className="font-semibold block">Сантехніка</span>
                <span className="text-xs text-muted">Технік прийде завтра до 12:00</span>
              </span>
              <span className="rounded-full bg-amber-50 text-amber-700 text-[11px] px-2 py-0.5">У роботі</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function Landing() {
  const { me } = useAuth();
  const config = useQuery({ queryKey: ["config"], queryFn: () => api.get<{ app_name: string; demo_mode: boolean }>("/api/auth/config") });

  return (
    <>
      <section className="mx-auto max-w-6xl px-4 sm:px-6 pt-10 sm:pt-16 pb-16 grid lg:grid-cols-[1.15fr_1fr] gap-12 items-center">
        <div>
          <Badge tone="pine">Для гуртожитків і студентських резиденцій України</Badge>
          <h1 className="font-display mt-5 text-[38px] sm:text-[52px] leading-[1.05] font-semibold">
            Гуртожиток, у якому <span className="text-pine-600">все працює</span>
          </h1>
          <p className="mt-5 text-lg text-ink-soft max-w-xl">
            Поселення, оголошення, ремонти, посилки, пральня, чати й укриття - в одному застосунку для студентів і коменданта.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <LinkButton to="/catalog" size="lg" icon={<ArrowRight className="size-5" />}>
              Знайти житло
            </LinkButton>
            <LinkButton to={me ? homePath(me) : "/join"} size="lg" variant="secondary">
              {me ? "Відкрити мій простір" : "Я вже живу в гуртожитку"}
            </LinkButton>
          </div>
          <dl className="mt-10 grid grid-cols-3 gap-6 max-w-md">
            <div>
              <dt className="text-sm text-muted">Пільги</dt>
              <dd className="font-semibold mt-0.5">враховуються в черзі</dd>
            </div>
            <div>
              <dt className="text-sm text-muted">Договір</dt>
              <dd className="font-semibold mt-0.5">підписується онлайн</dd>
            </div>
            <div>
              <dt className="text-sm text-muted">Оплата</dt>
              <dd className="font-semibold mt-0.5">не потрібна</dd>
            </div>
          </dl>
        </div>
        <PhonePreview />
      </section>

      {config.data?.demo_mode && (
        <section className="mx-auto max-w-6xl px-4 sm:px-6 pb-16">
          <div className="rounded-2xl border border-amber-400/60 bg-amber-50 p-5 sm:p-6">
            <h2 className="font-semibold text-lg">Демо-режим: подивіться застосунок очима різних людей</h2>
            <p className="text-ink-soft mt-1 mb-4">Усі дані вигадані. Вхід без пароля, зміни можна робити вільно.</p>
            <DemoButtons />
          </div>
        </section>
      )}

      <section id="residents" className="bg-card border-y border-line">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 py-16">
          <h2 className="font-display text-[28px] sm:text-[34px] font-semibold max-w-2xl">Усе, що зараз розкидано по Viber-групах і папірцях на дверях</h2>
          <div className="mt-10 grid sm:grid-cols-2 lg:grid-cols-3 gap-x-8 gap-y-10">
            {residentFeatures.map((feature) => (
              <div key={feature.title}>
                <div className="size-11 rounded-xl bg-pine-50 text-pine-600 flex items-center justify-center [&_svg]:size-[22px]">{feature.icon}</div>
                <h3 className="mt-4 font-semibold text-[17px]">{feature.title}</h3>
                <p className="mt-1.5 text-ink-soft">{feature.text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 sm:px-6 py-16">
        <h2 className="font-display text-[28px] sm:text-[34px] font-semibold">Поселення - чесно й без черги під кабінетом</h2>
        <ol className="mt-10 grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {steps.map((step, i) => (
            <li key={step.title} className="rounded-2xl border border-line bg-card p-5">
              <div className="flex items-center justify-between">
                <span className="size-10 rounded-xl bg-amber-100 text-amber-700 flex items-center justify-center [&_svg]:size-5">{step.icon}</span>
                <span className="font-display text-2xl text-line-strong">{i + 1}</span>
              </div>
              <h3 className="mt-4 font-semibold">{step.title}</h3>
              <p className="mt-1.5 text-sm text-ink-soft">{step.text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section id="partners" className="bg-pine-700 text-white">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 py-16 grid lg:grid-cols-2 gap-10">
          <div>
            <h2 className="font-display text-[28px] sm:text-[34px] font-semibold text-white">Для закладів освіти та власників резиденцій</h2>
            <p className="mt-4 text-white/80 text-lg">
              Панель коменданта замінює журнали, Excel і дошку оголошень. Дані мешканців лишаються під контролем закладу: інтеграція з вашою системою - лише за договором.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <a href="mailto:partners@example.com" className="inline-flex items-center h-12 px-5 rounded-xl bg-amber-500 text-ink font-medium hover:bg-amber-400">
                Обговорити пілот
              </a>
            </div>
          </div>
          <ul className="grid sm:grid-cols-2 gap-4">
            {[
              { icon: <ClipboardCheck />, t: "Черга з пільгами", d: "Бали за пільги, відстань і курс; перевірка документів." },
              { icon: <BedDouble />, t: "Облік місць", d: "Поверхи, кімнати, вільні місця, переселення й виселення." },
              { icon: <BarChart3 />, t: "Звітність", d: "Заповненість, швидкість ремонтів, охоплення оголошень." },
              { icon: <ShieldAlert />, t: "Безпека", d: "Стан будинку, укриття, масові сповіщення мешканцям." },
            ].map((item) => (
              <li key={item.t} className="rounded-2xl bg-white/5 border border-white/10 p-5">
                <span className="[&_svg]:size-5 text-amber-400">{item.icon}</span>
                <p className="mt-3 font-semibold">{item.t}</p>
                <p className="mt-1 text-sm text-white/70">{item.d}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 sm:px-6 py-16 text-center">
        <h2 className="font-display text-[26px] sm:text-[30px] font-semibold">Ваш гуртожиток уже тут?</h2>
        <p className="mt-3 text-ink-soft">Попросіть у коменданта код гуртожитку й приєднайтеся за хвилину.</p>
        <div className="mt-6 flex justify-center gap-3 flex-wrap">
          <LinkButton to="/join" size="lg">Приєднатися за кодом</LinkButton>
          <Link to="/catalog" className="inline-flex items-center h-12 px-5 text-pine-700 font-medium hover:underline">Переглянути каталог</Link>
        </div>
      </section>
    </>
  );
}
