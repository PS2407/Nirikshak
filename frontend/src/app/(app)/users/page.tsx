"use client";

import { useState } from "react";
import { Alert, Badge, Button, Card, Empty, Field, Input, Loading, Modal, PageHeader, Select, Table, Td, TempPassword } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Centre, Course, CreatedAccount, Role, RoleOut, User } from "@/lib/types";
import { ROLE_LABELS } from "@/lib/types";
import { formatDateTime, useLoad } from "@/lib/useLoad";

const STAFF_ROLES: Role[] = ["director", "module_lead", "faculty", "owner"];

function roleText(r: RoleOut) {
  const scope = [r.course_code, r.centre_name].filter(Boolean).join(" · ");
  return scope ? `${ROLE_LABELS[r.role]} (${scope})` : ROLE_LABELS[r.role];
}

export default function UsersPage() {
  const { hasRole } = useAuth();
  const isOwner = hasRole("owner");
  const [roleFilter, setRoleFilter] = useState<string>("");
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const users = useLoad(
    () => api<User[]>("/users", { query: { role: roleFilter || undefined, q: search || undefined } }),
    [roleFilter, search],
  );
  const centres = useLoad(() => api<Centre[]>("/centres"));
  const courses = useLoad(() => api<Course[]>("/courses"));

  const [creating, setCreating] = useState(false);
  const [managing, setManaging] = useState<User | null>(null);
  const [issued, setIssued] = useState<{ name: string; email: string; password: string } | null>(null);

  return (
    <>
      <PageHeader
        title="People"
        subtitle={isOwner ? "Staff accounts and roles. Students are added from their batch." : "People in your scope."}
        actions={isOwner && <Button onClick={() => setCreating(true)} disabled={!centres.data || !courses.data}>Add staff</Button>}
      />
      <form
        className="mb-4 flex flex-wrap gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          setSearch(query);
        }}
      >
        <div className="w-48">
          <Select value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)} aria-label="Filter by role">
          <option value="">All roles</option>
          {(["owner", "director", "module_lead", "faculty", "student"] as Role[]).map((r) => (
            <option key={r} value={r}>{ROLE_LABELS[r]}</option>
          ))}
        </Select>
        </div>
        <div className="w-72">
          <Input placeholder="Search name, email or PRN" value={query} onChange={(e) => setQuery(e.target.value)} />
        </div>
        <Button type="submit" variant="secondary">Search</Button>
      </form>
      {users.error && <Alert>{users.error}</Alert>}
      <Card>
        {users.loading && !users.data ? (
          <Loading />
        ) : !users.data?.length ? (
          <Empty title="No people found" />
        ) : (
          <Table head={["Name", "Email / PRN", "Roles", "Last sign-in", ""]}>
            {users.data.map((u) => (
              <tr key={u.id} className={u.is_active ? "" : "opacity-60"}>
                <Td>
                  <span className="font-medium text-slate-900">{u.full_name}</span>
                  {!u.is_active && <span className="ml-2"><Badge tone="red">Disabled</Badge></span>}
                  {u.must_change_password && u.is_active && <span className="ml-2"><Badge tone="amber">Not signed in yet</Badge></span>}
                </Td>
                <Td>
                  <p>{u.email}</p>
                  {u.prn && <p className="font-mono text-xs text-slate-500">{u.prn}</p>}
                </Td>
                <Td>
                  <ul className="space-y-0.5 text-xs">
                    {u.roles.map((r) => <li key={r.id}>{roleText(r)}</li>)}
                  </ul>
                </Td>
                <Td className="text-xs text-slate-500">{formatDateTime(u.last_login_at)}</Td>
                <Td className="text-right">
                  {isOwner && <Button variant="ghost" onClick={() => setManaging(u)}>Manage</Button>}
                </Td>
              </tr>
            ))}
          </Table>
        )}
      </Card>

      {creating && (
        <CreateStaff
          centres={centres.data ?? []}
          courses={courses.data ?? []}
          onClose={() => setCreating(false)}
          onCreated={(res) => {
            setCreating(false);
            if (res.temporary_password) setIssued({ name: res.user.full_name, email: res.user.email, password: res.temporary_password });
            users.reload();
          }}
        />
      )}
      {managing && (
        <ManageUser
          user={managing}
          centres={centres.data ?? []}
          courses={courses.data ?? []}
          onClose={() => setManaging(null)}
          onChanged={(u) => {
            setManaging(u);
            users.reload();
          }}
          onPassword={(password) => setIssued({ name: managing.full_name, email: managing.email, password })}
        />
      )}
      <Modal open={!!issued} title="Temporary password" onClose={() => setIssued(null)} footer={<Button onClick={() => setIssued(null)}>Done</Button>}>
        <p className="text-sm text-slate-700">
          Give this password to <strong>{issued?.name}</strong> ({issued?.email}). It is shown only once, and they must choose a new
          password at first sign-in.
        </p>
        {issued && <TempPassword value={issued.password} />}
      </Modal>
    </>
  );
}

function RoleScopeFields({ role, centreId, courseId, centres, courses, onChange }: {
  role: Role;
  centreId: string;
  courseId: string;
  centres: Centre[];
  courses: Course[];
  onChange: (centreId: string, courseId: string) => void;
}) {
  if (role === "owner") return null;
  return (
    <div className="grid grid-cols-2 gap-3">
      <Field label="Centre">
        <Select required value={centreId} onChange={(e) => onChange(e.target.value, courseId)}>
          <option value="">Choose…</option>
          {centres.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </Select>
      </Field>
      {role === "module_lead" && (
        <Field label="Course">
          <Select required value={courseId} onChange={(e) => onChange(centreId, e.target.value)}>
            <option value="">Choose…</option>
            {courses.map((c) => <option key={c.id} value={c.id}>{c.code}</option>)}
          </Select>
        </Field>
      )}
    </div>
  );
}

function scopeBody(role: Role, centreId: string, courseId: string) {
  return {
    role,
    centre_id: role === "owner" ? null : Number(centreId) || null,
    course_id: role === "module_lead" ? Number(courseId) || null : null,
  };
}

function CreateStaff({ centres, courses, onClose, onCreated }: {
  centres: Centre[];
  courses: Course[];
  onClose: () => void;
  onCreated: (res: CreatedAccount) => void;
}) {
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    role: "faculty" as Role,
    centre_id: "",
    course_id: "",
  });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // With a single centre (CDAC Mumbai today) it is chosen automatically.
  const centreId = form.centre_id || (centres.length === 1 ? String(centres[0].id) : "");

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onCreated(
        await api<CreatedAccount>("/users", {
          body: {
            full_name: form.full_name,
            email: form.email,
            phone: form.phone || null,
            ...scopeBody(form.role, centreId, form.course_id),
          },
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
      title="Add staff"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="staff-form" loading={busy}>Create account</Button>
        </>
      }
    >
      <form id="staff-form" onSubmit={save} className="space-y-4">
        {error && <Alert>{error}</Alert>}
        <Field label="Full name">
          <Input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Email">
            <Input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </Field>
          <Field label="Phone" hint="Optional">
            <Input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
          </Field>
        </div>
        <Field label="Role" hint={form.role === "module_lead" ? "One module lead per course at each centre." : undefined}>
          <Select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
            {STAFF_ROLES.map((r) => <option key={r} value={r}>{ROLE_LABELS[r]}</option>)}
          </Select>
        </Field>
        <RoleScopeFields
          role={form.role}
          centreId={centreId}
          courseId={form.course_id}
          centres={centres}
          courses={courses}
          onChange={(centre_id, course_id) => setForm({ ...form, centre_id, course_id })}
        />
      </form>
    </Modal>
  );
}

function ManageUser({ user, centres, courses, onClose, onChanged, onPassword }: {
  user: User;
  centres: Centre[];
  courses: Course[];
  onClose: () => void;
  onChanged: (u: User) => void;
  onPassword: (password: string) => void;
}) {
  const { me } = useAuth();
  const [grant, setGrant] = useState({ role: "faculty" as Role, centre_id: "", course_id: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  async function run(label: string, action: () => Promise<void>) {
    setBusy(label);
    setError(null);
    try {
      await action();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  const isSelf = me?.id === user.id;
  const grantCentre = grant.centre_id || (centres.length === 1 ? String(centres[0].id) : "");

  return (
    <Modal open wide title={user.full_name} onClose={onClose} footer={<Button variant="secondary" onClick={onClose}>Close</Button>}>
      {error && <Alert>{error}</Alert>}
      <p className="text-sm text-slate-600">
        {user.email}
        {user.prn && <> · PRN <span className="font-mono">{user.prn}</span></>}
      </p>

      <div>
        <h3 className="mb-2 text-sm font-semibold text-slate-900">Roles</h3>
        <ul className="divide-y divide-slate-100 rounded-md ring-1 ring-slate-200">
          {user.roles.map((r) => (
            <li key={r.id} className="flex items-center justify-between px-3 py-2 text-sm">
              <span>{roleText(r)}</span>
              {r.role !== "student" && (
                <Button
                  variant="ghost"
                  loading={busy === `role-${r.id}`}
                  onClick={() =>
                    run(`role-${r.id}`, async () => {
                      if (!window.confirm(`Remove the role ${roleText(r)}?`)) return;
                      onChanged(await api<User>(`/users/${user.id}/roles/${r.id}`, { method: "DELETE" }));
                    })
                  }
                >
                  Remove
                </Button>
              )}
            </li>
          ))}
        </ul>
      </div>

      <form
        className="space-y-3 rounded-md bg-slate-50 p-3 ring-1 ring-slate-200"
        onSubmit={(e) => {
          e.preventDefault();
          run("grant", async () => {
            onChanged(await api<User>(`/users/${user.id}/roles`, { body: scopeBody(grant.role, grantCentre, grant.course_id) }));
          });
        }}
      >
        <p className="text-sm font-medium text-slate-800">Add a role</p>
        <Select value={grant.role} onChange={(e) => setGrant({ ...grant, role: e.target.value as Role })}>
          {STAFF_ROLES.map((r) => <option key={r} value={r}>{ROLE_LABELS[r]}</option>)}
        </Select>
        <RoleScopeFields
          role={grant.role}
          centreId={grantCentre}
          courseId={grant.course_id}
          centres={centres}
          courses={courses}
          onChange={(centre_id, course_id) => setGrant({ ...grant, centre_id, course_id })}
        />
        <Button type="submit" variant="secondary" loading={busy === "grant"}>Add role</Button>
      </form>

      <div className="flex flex-wrap gap-2 border-t border-slate-200 pt-4">
        <Button
          variant="secondary"
          loading={busy === "reset"}
          onClick={() =>
            run("reset", async () => {
              if (!window.confirm(`Reset the password for ${user.full_name}? They will be signed out.`)) return;
              const res = await api<CreatedAccount>(`/users/${user.id}/reset-password`, { method: "POST" });
              onChanged(res.user);
              if (res.temporary_password) onPassword(res.temporary_password);
            })
          }
        >
          Reset password
        </Button>
        {!isSelf && (
          <Button
            variant={user.is_active ? "danger" : "secondary"}
            loading={busy === "active"}
            onClick={() =>
              run("active", async () => {
                onChanged(await api<User>(`/users/${user.id}`, { method: "PATCH", body: { is_active: !user.is_active } }));
              })
            }
          >
            {user.is_active ? "Disable account" : "Enable account"}
          </Button>
        )}
      </div>
    </Modal>
  );
}
