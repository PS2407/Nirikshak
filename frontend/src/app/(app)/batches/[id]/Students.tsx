"use client";

import { useState } from "react";
import { Alert, Badge, Button, Card, Empty, Field, Input, Loading, Modal, Table, Td, TempPassword } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { BatchDetail, CreatedAccount, StudentRow } from "@/lib/types";
import { formatDateTime, useLoad } from "@/lib/useLoad";
import { BulkUpload } from "./BulkUpload";

export function Students({ batch, onCountChange }: { batch: BatchDetail; onCountChange: (n: number) => void }) {
  const { data, error, loading, reload } = useLoad(() => api<StudentRow[]>(`/batches/${batch.id}/students`), [batch.id]);
  const [filter, setFilter] = useState("");
  const [adding, setAdding] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [issued, setIssued] = useState<{ name: string; password: string } | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  async function refresh() {
    const rows = await reload();
    if (rows) onCountChange(rows.filter((r) => r.enrollment_status === "active").length);
  }

  async function setStatus(row: StudentRow, status: "active" | "withdrawn") {
    setActionError(null);
    try {
      await api(`/batches/${batch.id}/students/${row.user_id}`, { method: "PATCH", query: { status } });
      refresh();
    } catch (err) {
      setActionError(errorMessage(err));
    }
  }

  async function resetPassword(row: StudentRow) {
    if (!window.confirm(`Reset the password for ${row.full_name}? They will be signed out.`)) return;
    setActionError(null);
    try {
      const res = await api<CreatedAccount>(`/users/${row.user_id}/reset-password`, { method: "POST" });
      if (res.temporary_password) setIssued({ name: row.full_name, password: res.temporary_password });
    } catch (err) {
      setActionError(errorMessage(err));
    }
  }

  const q = filter.trim().toLowerCase();
  const rows = (data ?? []).filter((r) => !q || `${r.prn} ${r.full_name} ${r.email}`.toLowerCase().includes(q));

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="w-full max-w-xs">
          <Input placeholder="Search by PRN, name or email" value={filter} onChange={(e) => setFilter(e.target.value)} />
        </div>
        {batch.can_manage && (
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => setUploading(true)}>Upload Excel</Button>
            <Button onClick={() => setAdding(true)}>Add student</Button>
          </div>
        )}
      </div>
      {error && <Alert>{error}</Alert>}
      {actionError && <div className="mb-4"><Alert>{actionError}</Alert></div>}
      <Card>
        {loading && !data ? (
          <Loading />
        ) : !data?.length ? (
          <Empty title="No students yet">{batch.can_manage ? "Add students one by one or upload an Excel sheet." : null}</Empty>
        ) : (
          <Table head={["PRN", "Name", "Email", "Last sign-in", "Status", ""]}>
            {rows.map((r) => (
              <tr key={r.user_id} className={r.enrollment_status === "withdrawn" ? "opacity-60" : ""}>
                <Td className="font-mono text-xs">{r.prn}</Td>
                <Td className="font-medium text-slate-900">{r.full_name}</Td>
                <Td>{r.email}</Td>
                <Td className="text-xs text-slate-500">{formatDateTime(r.last_login_at)}</Td>
                <Td>
                  {r.enrollment_status === "withdrawn" ? <Badge>Withdrawn</Badge> : <Badge tone="green">Active</Badge>}
                  {!r.is_active && <span className="ml-1"><Badge tone="red">Account disabled</Badge></span>}
                </Td>
                <Td className="text-right whitespace-nowrap">
                  {batch.can_manage && (
                    <>
                      <Button variant="ghost" onClick={() => resetPassword(r)}>Reset password</Button>
                      {r.enrollment_status === "active" ? (
                        <Button variant="ghost" onClick={() => setStatus(r, "withdrawn")}>Withdraw</Button>
                      ) : (
                        <Button variant="ghost" onClick={() => setStatus(r, "active")}>Re-enrol</Button>
                      )}
                    </>
                  )}
                </Td>
              </tr>
            ))}
          </Table>
        )}
      </Card>

      {adding && (
        <AddStudent
          batchId={batch.id}
          onClose={() => setAdding(false)}
          onAdded={(res) => {
            setAdding(false);
            if (res.temporary_password) setIssued({ name: res.user.full_name, password: res.temporary_password });
            refresh();
          }}
        />
      )}
      {uploading && <BulkUpload batch={batch} onClose={() => setUploading(false)} onDone={refresh} />}
      <Modal open={!!issued} title="Temporary password" onClose={() => setIssued(null)} footer={<Button onClick={() => setIssued(null)}>Done</Button>}>
        <p className="text-sm text-slate-700">
          Give this password to <strong>{issued?.name}</strong>. It is shown only once. They sign in with their PRN or email and must choose
          a new password straight away.
        </p>
        {issued && <TempPassword value={issued.password} />}
      </Modal>
    </>
  );
}

function AddStudent({ batchId, onClose, onAdded }: {
  batchId: number;
  onClose: () => void;
  onAdded: (res: CreatedAccount) => void;
}) {
  const [form, setForm] = useState({ prn: "", full_name: "", email: "", phone: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onAdded(await api<CreatedAccount>(`/batches/${batchId}/students`, { body: { ...form, phone: form.phone || null } }));
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <Modal
      open
      title="Add student"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="student-form" loading={busy}>Add student</Button>
        </>
      }
    >
      <form id="student-form" onSubmit={save} className="space-y-4">
        {error && <Alert>{error}</Alert>}
        <Field label="PRN">
          <Input required maxLength={30} value={form.prn} onChange={(e) => setForm({ ...form, prn: e.target.value })} />
        </Field>
        <Field label="Full name">
          <Input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
        </Field>
        <Field label="Email">
          <Input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        </Field>
        <Field label="Phone" hint="Optional">
          <Input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
        </Field>
        <p className="text-xs text-slate-500">
          If the student already has an account (same PRN and email), they are enrolled in this batch with their existing login.
        </p>
      </form>
    </Modal>
  );
}
