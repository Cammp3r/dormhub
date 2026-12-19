import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { addHours, setHours, setMinutes } from "date-fns";
import { Moon, Plus, UserPlus } from "lucide-react";
import { api } from "../../lib/api";
import { GUEST_STATUS, fmtTime, fmtWhen, localInputToIso, toLocalInput } from "../../lib/format";
import { useAction } from "../../lib/hooks";
import type { GuestVisit, Tenancy } from "../../lib/types";
import { Badge, Button, Card, Checkbox, Empty, ErrorState, Field, Input, Loading, Modal, Notice, PageHeader } from "../../components/ui";

function NewGuest({ open, onClose, tenancy }: { open: boolean; onClose: () => void; tenancy?: Tenancy }) {
  const start = setMinutes(setHours(addHours(new Date(), 1), new Date().getHours() + 1), 0);
  const [form, setForm] = useState({ guest_name: "", guest_phone: "", starts_at: toLocalInput(start), ends_at: toLocalInput(addHours(start, 2)), overnight: false });
  const create = useAction(
    () =>
      api.post<{ visit_id: number; status: string }>("/api/guests", {
        ...form,
        starts_at: localInputToIso(form.starts_at),
        ends_at: localInputToIso(form.ends_at),
      }),
    {
      success: (r) => (r.status === "approved" ? "Гостя зареєстровано. Охорона знає про візит." : "Запит на ночівлю надіслано коменданту"),
      invalidate: [["guests"], ["home"]],
      onSuccess: onClose,
    },
  );
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Запросити гостя"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Скасувати</Button>
          <Button onClick={() => create.mutate()} loading={create.isPending} disabled={form.guest_name.trim().length < 3}>
            Зареєструвати
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label="Ім'я та прізвище гостя" hint="Як у документі, який гість покаже на вході.">
          {(id) => <Input id={id} value={form.guest_name} onChange={(e) => setForm({ ...form, guest_name: e.target.value })} />}
        </Field>
        <Field label="Телефон гостя (необов'язково)">
          {(id) => <Input id={id} type="tel" value={form.guest_phone} onChange={(e) => setForm({ ...form, guest_phone: e.target.value })} />}
        </Field>
        <div className="grid sm:grid-cols-2 gap-3">
          <Field label="Прихід">{(id) => <Input id={id} type="datetime-local" value={form.starts_at} onChange={(e) => setForm({ ...form, starts_at: e.target.value })} />}</Field>
          <Field label="Вихід">{(id) => <Input id={id} type="datetime-local" value={form.ends_at} onChange={(e) => setForm({ ...form, ends_at: e.target.value })} />}</Field>
        </div>
        <Checkbox
          checked={form.overnight}
          onChange={(v) => setForm({ ...form, overnight: v })}
          label="Гість залишиться на ніч"
          hint={tenancy ? `Потрібне погодження коменданта. Ліміт: ${tenancy.overnight_guest_limit} ночівель на місяць.` : "Потрібне погодження коменданта."}
        />
        {tenancy && !form.overnight && (
          <p className="text-sm text-ink-soft">
            Денні візити: з {tenancy.guest_hours_from.slice(0, 5)} до {tenancy.guest_hours_to.slice(0, 5)}, погоджуються автоматично.
          </p>
        )}
      </div>
    </Modal>
  );
}

export default function Guests() {
  const [open, setOpen] = useState(false);
  const guests = useQuery({ queryKey: ["guests"], queryFn: () => api.get<GuestVisit[]>("/api/guests") });
  const tenancy = useQuery({ queryKey: ["tenancy"], queryFn: () => api.get<Tenancy>("/api/tenancy") });
  const cancel = useAction((id: number) => api.post(`/api/guests/${id}/cancel`), { success: "Візит скасовано", invalidate: [["guests"]] });

  return (
    <div>
      <PageHeader
        title="Гості"
        description="Зареєструйте гостя заздалегідь - охорона пропустить без дзвінків і записів у журнал."
        actions={<Button icon={<Plus className="size-4" />} onClick={() => setOpen(true)}>Запросити гостя</Button>}
      />
      {tenancy.data && (
        <Notice tone="pine" icon={<Moon className="size-5" />}>
          Гості з {tenancy.data.guest_hours_from.slice(0, 5)} до {tenancy.data.guest_hours_to.slice(0, 5)}. Ночівля - за погодженням, до {tenancy.data.overnight_guest_limit} разів на місяць.
        </Notice>
      )}
      <div className="mt-5">
        {guests.isPending ? (
          <Loading />
        ) : guests.isError ? (
          <ErrorState error={guests.error} onRetry={() => guests.refetch()} />
        ) : guests.data.length === 0 ? (
          <Empty icon={<UserPlus />} title="Ви ще не запрошували гостей" />
        ) : (
          <div className="space-y-2">
            {guests.data.map((g) => (
              <Card key={g.visit_id} className="p-4 flex flex-wrap items-center gap-3">
                <div className="flex-1 min-w-[200px]">
                  <p className="font-medium">
                    {g.guest_name}
                    {g.overnight && <Badge tone="info" className="ml-2">з ночівлею</Badge>}
                  </p>
                  <p className="text-sm text-ink-soft">
                    {fmtWhen(g.starts_at)} - {g.overnight ? fmtWhen(g.ends_at) : fmtTime(g.ends_at)}
                  </p>
                  {g.staff_note && <p className="text-sm text-muted mt-0.5">Комендант: {g.staff_note}</p>}
                </div>
                <Badge tone={GUEST_STATUS[g.status].tone}>{GUEST_STATUS[g.status].label}</Badge>
                {(g.status === "pending" || g.status === "approved") && new Date(g.ends_at) > new Date() && (
                  <Button size="sm" variant="ghost" onClick={() => cancel.mutate(g.visit_id)}>
                    Скасувати
                  </Button>
                )}
              </Card>
            ))}
          </div>
        )}
      </div>
      <NewGuest open={open} onClose={() => setOpen(false)} tenancy={tenancy.data} />
    </div>
  );
}
