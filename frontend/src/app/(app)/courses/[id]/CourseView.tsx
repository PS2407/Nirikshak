"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { Alert, Badge, Button, Card, Empty, Field, Input, Loading, Modal, PageHeader, Table, Td } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { CourseDetail, Module } from "@/lib/types";
import { useLoad } from "@/lib/useLoad";

interface ModuleForm {
  code: string;
  name: string;
  sequence: string;
  hours: string;
  description: string;
}

const EMPTY: ModuleForm = { code: "", name: "", sequence: "", hours: "", description: "" };

export function CourseView() {
  const { id } = useParams<{ id: string }>();
  const { hasRole } = useAuth();
  const isOwner = hasRole("owner");
  const { data, error, loading, reload } = useLoad(() => api<CourseDetail>(`/courses/${id}`), [id]);

  const [editing, setEditing] = useState<Module | "new" | null>(null);
  const [form, setForm] = useState<ModuleForm>(EMPTY);
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function openNew() {
    setForm({ ...EMPTY, sequence: String((data?.modules.length ?? 0) + 1) });
    setFormError(null);
    setEditing("new");
  }

  function openEdit(m: Module) {
    setForm({
      code: m.code,
      name: m.name,
      sequence: String(m.sequence),
      hours: m.hours?.toString() ?? "",
      description: m.description ?? "",
    });
    setFormError(null);
    setEditing(m);
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setFormError(null);
    const payload = {
      name: form.name,
      sequence: Number(form.sequence) || 1,
      hours: form.hours ? Number(form.hours) : null,
      description: form.description || null,
    };
    try {
      if (editing === "new") {
        await api(`/courses/${id}/modules`, { body: { ...payload, code: form.code } });
      } else if (editing) {
        await api(`/modules/${editing.id}`, { method: "PATCH", body: payload });
      }
      setEditing(null);
      reload();
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  if (loading && !data) return <Loading />;
  if (error) return <Alert>{error}</Alert>;
  if (!data) return null;

  return (
    <>
      <p className="mb-2 text-sm">
        <Link href="/courses" className="text-brand-800 hover:underline">← Courses</Link>
      </p>
      <PageHeader
        title={data.name}
        subtitle={<><span className="font-mono text-xs">{data.code}</span>{data.description ? ` · ${data.description}` : ""}</>}
        actions={isOwner && <Button onClick={openNew}>Add module</Button>}
      />
      <Card title="Modules" actions={<span className="text-xs text-slate-500">New modules are added to every active batch of this course.</span>}>
        {data.modules.length === 0 ? (
          <Empty title="No modules yet">{isOwner ? "Add the modules (subjects) of this course." : null}</Empty>
        ) : (
          <Table head={["#", "Code", "Module", "Hours", "Status", ""]}>
            {data.modules.map((m) => (
              <tr key={m.id}>
                <Td className="text-slate-400 tabular-nums">{m.sequence}</Td>
                <Td className="font-mono text-xs">{m.code}</Td>
                <Td>
                  <p className="font-medium text-slate-900">{m.name}</p>
                  {m.description && <p className="text-xs text-slate-500">{m.description}</p>}
                </Td>
                <Td className="tabular-nums">{m.hours ?? "—"}</Td>
                <Td>{m.is_active ? <Badge tone="green">Active</Badge> : <Badge>Inactive</Badge>}</Td>
                <Td className="text-right">
                  {isOwner && <Button variant="ghost" onClick={() => openEdit(m)}>Edit</Button>}
                </Td>
              </tr>
            ))}
          </Table>
        )}
      </Card>

      <Modal
        open={editing !== null}
        title={editing === "new" ? "Add module" : "Edit module"}
        onClose={() => setEditing(null)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setEditing(null)}>Cancel</Button>
            <Button type="submit" form="module-form" loading={busy}>Save</Button>
          </>
        }
      >
        <form id="module-form" onSubmit={save} className="space-y-4">
          {formError && <Alert>{formError}</Alert>}
          <div className="grid grid-cols-3 gap-3">
            <Field label="Code">
              <Input required maxLength={30} disabled={editing !== "new"} value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
            </Field>
            <Field label="Order">
              <Input type="number" min={1} max={100} value={form.sequence} onChange={(e) => setForm({ ...form, sequence: e.target.value })} />
            </Field>
            <Field label="Hours">
              <Input type="number" min={0} value={form.hours} onChange={(e) => setForm({ ...form, hours: e.target.value })} />
            </Field>
          </div>
          <Field label="Name">
            <Input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </Field>
          <Field label="Description">
            <Input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </Field>
        </form>
      </Modal>
    </>
  );
}
