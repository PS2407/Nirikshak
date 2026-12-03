"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { Alert, Badge, Button, Field, Input, Loading, ModeBadge, Modal, PageHeader, Select, cx } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { BatchDetail } from "@/lib/types";
import { formatRange, useLoad } from "@/lib/useLoad";
import { Offerings } from "./Offerings";
import { Students } from "./Students";

export function BatchView() {
  const { id } = useParams<{ id: string }>();
  const { me } = useAuth();
  const { data: batch, setData, error, loading } = useLoad(() => api<BatchDetail>(`/batches/${id}`), [id]);
  const [tab, setTab] = useState<"modules" | "students">("modules");
  const [editOpen, setEditOpen] = useState(false);

  if (loading && !batch) return <Loading />;
  if (error) return <Alert>{error}</Alert>;
  if (!batch) return null;

  const isStaff = !!me?.roles.some((r) => r.role !== "student");

  return (
    <>
      <p className="mb-2 text-sm">
        <Link href="/batches" className="text-brand-800 hover:underline">← Batches</Link>
      </p>
      <PageHeader
        title={`${batch.course_code} · ${batch.name}`}
        subtitle={
          <span className="flex flex-wrap items-center gap-2">
            <span>{batch.course_name}</span>
            <span className="text-slate-300">|</span>
            <span>{batch.centre_name}</span>
            <span className="text-slate-300">|</span>
            <span>{formatRange(batch.start_date, batch.end_date)}</span>
            <ModeBadge mode={batch.mode} />
            {!batch.is_active && <Badge>Finished</Badge>}
          </span>
        }
        actions={batch.can_manage && <Button variant="secondary" onClick={() => setEditOpen(true)}>Edit batch</Button>}
      />

      {isStaff && (
        <div className="mb-4 flex gap-1 border-b border-slate-200">
          {(["modules", "students"] as const).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              className={cx(
                "-mb-px border-b-2 px-3 py-2 text-sm font-medium",
                tab === t ? "border-brand-700 text-brand-800" : "border-transparent text-slate-600 hover:text-slate-900",
              )}
            >
              {t === "modules" ? `Modules (${batch.offerings.length})` : `Students (${batch.student_count})`}
            </button>
          ))}
        </div>
      )}

      {tab === "modules" ? (
        <Offerings batch={batch} onChange={setData} />
      ) : (
        <Students batch={batch} onCountChange={(n) => setData({ ...batch, student_count: n })} />
      )}

      {editOpen && <EditBatch batch={batch} onClose={() => setEditOpen(false)} onSaved={(b) => { setData(b); setEditOpen(false); }} />}
    </>
  );
}

function EditBatch({ batch, onClose, onSaved }: {
  batch: BatchDetail;
  onClose: () => void;
  onSaved: (b: BatchDetail) => void;
}) {
  const [form, setForm] = useState({
    name: batch.name,
    mode: batch.mode,
    start_date: batch.start_date,
    end_date: batch.end_date ?? "",
    is_active: batch.is_active,
  });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onSaved(
        await api<BatchDetail>(`/batches/${batch.id}`, {
          method: "PATCH",
          body: { ...form, end_date: form.end_date || null },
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
      title="Edit batch"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="edit-batch" loading={busy}>Save</Button>
        </>
      }
    >
      <form id="edit-batch" onSubmit={save} className="space-y-4">
        {error && <Alert>{error}</Alert>}
        <Field label="Batch name">
          <Input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </Field>
        <Field label="Mode">
          <Select value={form.mode} onChange={(e) => setForm({ ...form, mode: e.target.value as "online" | "offline" })}>
            <option value="offline">Offline</option>
            <option value="online">Online</option>
          </Select>
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Start date">
            <Input type="date" required value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} />
          </Field>
          <Field label="End date">
            <Input type="date" value={form.end_date} min={form.start_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} />
          </Field>
        </div>
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" checked={!form.is_active} onChange={(e) => setForm({ ...form, is_active: !e.target.checked })} />
          Batch has finished
        </label>
      </form>
    </Modal>
  );
}
