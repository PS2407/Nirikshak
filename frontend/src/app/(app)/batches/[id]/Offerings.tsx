"use client";

import { useState } from "react";
import { Alert, Button, Card, Empty, Field, Input, Loading, Modal, Table, Td } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { BatchDetail, Offering, User } from "@/lib/types";
import { formatRange, useLoad } from "@/lib/useLoad";

export function Offerings({ batch, onChange }: { batch: BatchDetail; onChange: (b: BatchDetail) => void }) {
  const [dates, setDates] = useState<Offering | null>(null);
  const [faculty, setFaculty] = useState<Offering | null>(null);

  return (
    <Card>
      {batch.offerings.length === 0 ? (
        <Empty title="This course has no modules yet">The owner adds modules on the course page.</Empty>
      ) : (
        <Table head={["#", "Module", "Dates", "Faculty", ""]}>
          {batch.offerings.map((o, i) => (
            <tr key={o.id}>
              <Td className="text-slate-400 tabular-nums">{i + 1}</Td>
              <Td>
                <span className="font-medium text-slate-900">{o.module_name}</span>
                <span className="ml-2 text-xs text-slate-500">{o.module_code}</span>
              </Td>
              <Td className="whitespace-nowrap">{formatRange(o.start_date, o.end_date)}</Td>
              <Td>
                {o.faculty.length ? (
                  o.faculty.map((f) => f.full_name).join(", ")
                ) : (
                  <span className="text-amber-700">Not assigned</span>
                )}
              </Td>
              <Td className="text-right whitespace-nowrap">
                {batch.can_manage && (
                  <>
                    <Button variant="ghost" onClick={() => setDates(o)}>Dates</Button>
                    <Button variant="ghost" onClick={() => setFaculty(o)}>Faculty</Button>
                  </>
                )}
              </Td>
            </tr>
          ))}
        </Table>
      )}
      {dates && <DatesModal offering={dates} onClose={() => setDates(null)} onSaved={(b) => { onChange(b); setDates(null); }} />}
      {faculty && (
        <FacultyModal batch={batch} offering={faculty} onClose={() => setFaculty(null)} onSaved={(b) => { onChange(b); setFaculty(null); }} />
      )}
    </Card>
  );
}

function DatesModal({ offering, onClose, onSaved }: {
  offering: Offering;
  onClose: () => void;
  onSaved: (b: BatchDetail) => void;
}) {
  const [start, setStart] = useState(offering.start_date ?? "");
  const [end, setEnd] = useState(offering.end_date ?? "");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      onSaved(
        await api<BatchDetail>(`/offerings/${offering.id}`, {
          method: "PATCH",
          body: { start_date: start || null, end_date: end || null },
        }),
      );
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <Modal
      open
      title={`Dates · ${offering.module_name}`}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="dates-form" loading={busy}>Save</Button>
        </>
      }
    >
      <form id="dates-form" onSubmit={save} className="grid grid-cols-2 gap-3">
        {error && <div className="col-span-2"><Alert>{error}</Alert></div>}
        <Field label="Start date">
          <Input type="date" value={start} onChange={(e) => setStart(e.target.value)} />
        </Field>
        <Field label="End date">
          <Input type="date" value={end} min={start} onChange={(e) => setEnd(e.target.value)} />
        </Field>
      </form>
    </Modal>
  );
}

function FacultyModal({ batch, offering, onClose, onSaved }: {
  batch: BatchDetail;
  offering: Offering;
  onClose: () => void;
  onSaved: (b: BatchDetail) => void;
}) {
  const { data: people, error: loadError, loading } = useLoad(
    () => api<User[]>("/users", { query: { role: "faculty", centre_id: batch.centre_id } }),
    [batch.centre_id],
  );
  const [selected, setSelected] = useState<Set<number>>(new Set(offering.faculty.map((f) => f.id)));
  const [filter, setFilter] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const visible = (people ?? []).filter(
    (p) => p.is_active && `${p.full_name} ${p.email}`.toLowerCase().includes(filter.toLowerCase()),
  );

  async function save() {
    setBusy(true);
    try {
      onSaved(await api<BatchDetail>(`/offerings/${offering.id}/faculty`, { method: "PUT", body: { user_ids: [...selected] } }));
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <Modal
      open
      title={`Faculty · ${offering.module_name}`}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button onClick={save} loading={busy}>Save</Button>
        </>
      }
    >
      {error && <Alert>{error}</Alert>}
      {loadError && <Alert>{loadError}</Alert>}
      <Input placeholder="Search faculty" value={filter} onChange={(e) => setFilter(e.target.value)} />
      {loading && !people ? (
        <Loading />
      ) : visible.length === 0 ? (
        <Empty title="No faculty found">The owner adds faculty accounts on the People page.</Empty>
      ) : (
        <ul className="max-h-72 divide-y divide-slate-100 overflow-y-auto rounded-md ring-1 ring-slate-200">
          {visible.map((p) => (
            <li key={p.id}>
              <label className="flex cursor-pointer items-center gap-3 px-3 py-2 hover:bg-slate-50">
                <input
                  type="checkbox"
                  checked={selected.has(p.id)}
                  onChange={(e) => {
                    const next = new Set(selected);
                    if (e.target.checked) next.add(p.id);
                    else next.delete(p.id);
                    setSelected(next);
                  }}
                />
                <span className="text-sm">
                  <span className="font-medium text-slate-900">{p.full_name}</span>
                  <span className="ml-2 text-slate-500">{p.email}</span>
                </span>
              </label>
            </li>
          ))}
        </ul>
      )}
    </Modal>
  );
}
