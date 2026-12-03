"use client";

import Link from "next/link";
import { useState } from "react";
import { Alert, Badge, Button, Card, Empty, Field, Input, Loading, Modal, PageHeader, Table, Td } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Course } from "@/lib/types";
import { useLoad } from "@/lib/useLoad";

export default function CoursesPage() {
  const { hasRole } = useAuth();
  const isOwner = hasRole("owner");
  const { data, error, loading, reload } = useLoad(() => api<Course[]>("/courses"));
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ code: "", name: "", description: "" });
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setFormError(null);
    try {
      await api("/courses", { body: { ...form, description: form.description || null } });
      setOpen(false);
      setForm({ code: "", name: "", description: "" });
      reload();
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Courses"
        subtitle="The central course catalogue, shared by all centres."
        actions={isOwner && <Button onClick={() => setOpen(true)}>Add course</Button>}
      />
      {error && <Alert>{error}</Alert>}
      <Card>
        {loading && !data ? (
          <Loading />
        ) : !data?.length ? (
          <Empty title="No courses yet" />
        ) : (
          <Table head={["Code", "Name", "Modules", "Status"]}>
            {data.map((c) => (
              <tr key={c.id}>
                <Td className="font-mono text-xs">{c.code}</Td>
                <Td>
                  <Link href={`/courses/${c.id}`} className="font-medium text-brand-800 hover:underline">
                    {c.name}
                  </Link>
                </Td>
                <Td className="tabular-nums">{c.module_count}</Td>
                <Td>{c.is_active ? <Badge tone="green">Active</Badge> : <Badge>Inactive</Badge>}</Td>
              </tr>
            ))}
          </Table>
        )}
      </Card>

      <Modal
        open={open}
        title="Add course"
        onClose={() => setOpen(false)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" form="course-form" loading={busy}>Add course</Button>
          </>
        }
      >
        <form id="course-form" onSubmit={create} className="space-y-4">
          {formError && <Alert>{formError}</Alert>}
          <Field label="Code" hint="e.g. PGCP-AC">
            <Input required maxLength={30} value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
          </Field>
          <Field label="Name">
            <Input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="PGCP in Advanced Computing" />
          </Field>
          <Field label="Description">
            <Input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </Field>
        </form>
      </Modal>
    </>
  );
}
