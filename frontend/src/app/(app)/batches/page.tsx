"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { Alert, Badge, Button, Card, Empty, Field, Input, Loading, ModeBadge, Modal, PageHeader, Select, Table, Td } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Batch, BatchDetail, Centre, Course } from "@/lib/types";
import { formatRange, useLoad } from "@/lib/useLoad";
import { useRouter } from "next/navigation";

export default function BatchesPage() {
  const router = useRouter();
  const { me, hasRole } = useAuth();
  const isOwner = hasRole("owner");
  const leadScopes = useMemo(
    () => me?.roles.filter((r) => r.role === "module_lead" && r.centre_id && r.course_id) ?? [],
    [me],
  );
  const canCreate = isOwner || leadScopes.length > 0;

  const [courseFilter, setCourseFilter] = useState("");
  const [showInactive, setShowInactive] = useState(false);
  const batches = useLoad(() => api<Batch[]>("/batches"));
  const courses = useLoad(() => api<Course[]>("/courses"));
  const centres = useLoad(() => api<Centre[]>("/centres"));

  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ centre_id: "", course_id: "", name: "", mode: "offline", start_date: "", end_date: "" });
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // A module lead may only create batches for their own course at their centre.
  const centreOptions = isOwner
    ? (centres.data ?? [])
    : (centres.data ?? []).filter((c) => leadScopes.some((s) => s.centre_id === c.id));
  const courseOptions = isOwner
    ? (courses.data ?? []).filter((c) => c.is_active)
    : (courses.data ?? []).filter((c) =>
        leadScopes.some((s) => s.course_id === c.id && (!form.centre_id || s.centre_id === Number(form.centre_id))),
      );

  function openCreate() {
    setForm({
      centre_id: centreOptions.length === 1 ? String(centreOptions[0].id) : "",
      course_id: courseOptions.length === 1 ? String(courseOptions[0].id) : "",
      name: "",
      mode: "offline",
      start_date: "",
      end_date: "",
    });
    setFormError(null);
    setOpen(true);
  }

  async function create(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setFormError(null);
    try {
      const batch = await api<BatchDetail>("/batches", {
        body: {
          centre_id: Number(form.centre_id),
          course_id: Number(form.course_id),
          name: form.name,
          mode: form.mode,
          start_date: form.start_date,
          end_date: form.end_date || null,
        },
      });
      router.push(`/batches/${batch.id}`);
    } catch (err) {
      setFormError(errorMessage(err));
      setBusy(false);
    }
  }

  const rows = (batches.data ?? []).filter(
    (b) => (showInactive || b.is_active) && (!courseFilter || b.course_id === Number(courseFilter)),
  );

  return (
    <>
      <PageHeader
        title="Batches"
        subtitle="Each batch is one run of a course at a centre."
        actions={canCreate && <Button onClick={openCreate} disabled={!centres.data || !courses.data}>New batch</Button>}
      />
      {batches.error && <Alert>{batches.error}</Alert>}
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="w-48">
          <Select value={courseFilter} onChange={(e) => setCourseFilter(e.target.value)} aria-label="Filter by course">
          <option value="">All courses</option>
          {(courses.data ?? []).map((c) => (
            <option key={c.id} value={c.id}>{c.code}</option>
          ))}
        </Select>
        </div>
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" checked={showInactive} onChange={(e) => setShowInactive(e.target.checked)} />
          Show finished batches
        </label>
      </div>
      <Card>
        {batches.loading && !batches.data ? (
          <Loading />
        ) : rows.length === 0 ? (
          <Empty title="No batches to show">{canCreate ? "Create the first batch with New batch." : null}</Empty>
        ) : (
          <Table head={["Batch", "Centre", "Mode", "Dates", "Students", ""]}>
            {rows.map((b) => (
              <tr key={b.id}>
                <Td>
                  <Link href={`/batches/${b.id}`} className="font-medium text-brand-800 hover:underline">
                    {b.course_code} · {b.name}
                  </Link>
                  <p className="text-xs text-slate-500">{b.course_name}</p>
                </Td>
                <Td>{b.centre_name}</Td>
                <Td><ModeBadge mode={b.mode} /></Td>
                <Td className="whitespace-nowrap">{formatRange(b.start_date, b.end_date)}</Td>
                <Td className="tabular-nums">{b.student_count}</Td>
                <Td>{!b.is_active && <Badge>Finished</Badge>}</Td>
              </tr>
            ))}
          </Table>
        )}
      </Card>

      <Modal
        open={open}
        title="New batch"
        onClose={() => setOpen(false)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" form="batch-form" loading={busy}>Create batch</Button>
          </>
        }
      >
        <form id="batch-form" onSubmit={create} className="space-y-4">
          {formError && <Alert>{formError}</Alert>}
          <div className="grid grid-cols-2 gap-3">
            <Field label="Centre">
              <Select required value={form.centre_id} onChange={(e) => setForm({ ...form, centre_id: e.target.value })}>
                <option value="">Choose…</option>
                {centreOptions.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </Select>
            </Field>
            <Field label="Course">
              <Select required value={form.course_id} onChange={(e) => setForm({ ...form, course_id: e.target.value })}>
                <option value="">Choose…</option>
                {courseOptions.map((c) => (
                  <option key={c.id} value={c.id}>{c.code}</option>
                ))}
              </Select>
            </Field>
          </div>
          <Field label="Batch name" hint="e.g. Feb 2026">
            <Input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </Field>
          <Field label="Mode" hint="Online batches get the live classroom and webcam monitoring in later phases.">
            <Select value={form.mode} onChange={(e) => setForm({ ...form, mode: e.target.value })}>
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
          <p className="text-xs text-slate-500">All active modules of the course are added to the batch automatically.</p>
        </form>
      </Modal>
    </>
  );
}
