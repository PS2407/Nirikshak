"use client";

import { useState } from "react";
import { Alert, Badge, Button, Card, Empty, Field, Input, Loading, Modal, PageHeader, Table, Td } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { Centre } from "@/lib/types";
import { useLoad } from "@/lib/useLoad";

export default function CentresPage() {
  const { data, error, loading, reload } = useLoad(() => api<Centre[]>("/centres"));
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ code: "", name: "", city: "" });
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setFormError(null);
    try {
      await api("/centres", { body: { ...form, city: form.city || null } });
      setOpen(false);
      setForm({ code: "", name: "", city: "" });
      reload();
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader title="Centres" subtitle="CDAC centres using Nirikshak." actions={<Button onClick={() => setOpen(true)}>Add centre</Button>} />
      {error && <Alert>{error}</Alert>}
      <Card>
        {loading && !data ? (
          <Loading />
        ) : !data?.length ? (
          <Empty title="No centres yet" />
        ) : (
          <Table head={["Code", "Name", "City", "Status"]}>
            {data.map((c) => (
              <tr key={c.id}>
                <Td className="font-mono text-xs">{c.code}</Td>
                <Td className="font-medium text-slate-900">{c.name}</Td>
                <Td>{c.city ?? "—"}</Td>
                <Td>{c.is_active ? <Badge tone="green">Active</Badge> : <Badge>Inactive</Badge>}</Td>
              </tr>
            ))}
          </Table>
        )}
      </Card>

      <Modal
        open={open}
        title="Add centre"
        onClose={() => setOpen(false)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" form="centre-form" loading={busy}>Add centre</Button>
          </>
        }
      >
        <form id="centre-form" onSubmit={create} className="space-y-4">
          {formError && <Alert>{formError}</Alert>}
          <Field label="Code" hint="Short code, e.g. MUM">
            <Input required maxLength={20} value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
          </Field>
          <Field label="Name">
            <Input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="CDAC Mumbai" />
          </Field>
          <Field label="City">
            <Input value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} />
          </Field>
        </form>
      </Modal>
    </>
  );
}
