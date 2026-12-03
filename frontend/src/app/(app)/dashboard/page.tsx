"use client";

import Link from "next/link";
import { Alert, Card, Empty, Loading, ModeBadge, PageHeader, Table, Td } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Dashboard } from "@/lib/types";
import { ROLE_LABELS } from "@/lib/types";
import { formatRange, useLoad } from "@/lib/useLoad";

export default function DashboardPage() {
  const { me } = useAuth();
  const { data, error, loading } = useLoad(() => api<Dashboard>("/dashboard"));

  const role = data?.primary_role ? ROLE_LABELS[data.primary_role] : "";

  return (
    <>
      <PageHeader title={`Welcome, ${me?.full_name ?? ""}`} subtitle={role} />
      {loading && !data && <Loading />}
      {error && <Alert>{error}</Alert>}
      {data && (
        <div className="space-y-6">
          {data.stats.length > 0 && (
            <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
              {data.stats.map((s) => (
                <div key={s.label} className="rounded-lg bg-white px-4 py-3 ring-1 ring-slate-200">
                  <dt className="text-xs font-medium text-slate-500">{s.label}</dt>
                  <dd className="mt-1 text-2xl font-semibold text-slate-900 tabular-nums">{s.value}</dd>
                </div>
              ))}
            </dl>
          )}

          {data.alerts.length > 0 && (
            <Card title="Needs attention">
              <ul className="space-y-2">
                {data.alerts.map((a) => (
                  <li key={a} className="flex items-start gap-2 text-sm text-slate-700">
                    <span className="mt-1.5 size-1.5 shrink-0 rounded-full bg-amber-500" />
                    {a}
                  </li>
                ))}
              </ul>
            </Card>
          )}

          {data.teaching.length > 0 && (
            <Card title="Modules I teach">
              <Table head={["Module", "Batch", "Mode", "Dates", "Students"]}>
                {data.teaching.map((t) => (
                  <tr key={t.offering_id}>
                    <Td>
                      <span className="font-medium text-slate-900">{t.module_name}</span>
                      <span className="ml-2 text-xs text-slate-500">{t.module_code}</span>
                    </Td>
                    <Td>
                      <Link className="text-brand-800 hover:underline" href={`/batches/${t.batch_id}`}>
                        {t.course_code} {t.batch_name}
                      </Link>
                    </Td>
                    <Td><ModeBadge mode={t.mode} /></Td>
                    <Td className="whitespace-nowrap">{formatRange(t.start_date, t.end_date)}</Td>
                    <Td className="tabular-nums">{t.student_count}</Td>
                  </tr>
                ))}
              </Table>
            </Card>
          )}

          {data.my_batches.map((b) => (
            <Card key={b.batch_id} title={`${b.course_name} · ${b.batch_name}`} actions={<ModeBadge mode={b.mode} />}>
              {b.modules.length === 0 ? (
                <Empty title="No modules yet" />
              ) : (
                <Table head={["#", "Module", "Dates", "Faculty"]}>
                  {b.modules.map((m, i) => (
                    <tr key={m.module_code}>
                      <Td className="text-slate-400 tabular-nums">{i + 1}</Td>
                      <Td>
                        <span className="font-medium text-slate-900">{m.module_name}</span>
                        <span className="ml-2 text-xs text-slate-500">{m.module_code}</span>
                      </Td>
                      <Td className="whitespace-nowrap">{formatRange(m.start_date, m.end_date)}</Td>
                      <Td>{m.faculty.length ? m.faculty.join(", ") : <span className="text-slate-400">To be assigned</span>}</Td>
                    </tr>
                  ))}
                </Table>
              )}
            </Card>
          ))}

          {data.stats.length === 0 && data.teaching.length === 0 && data.my_batches.length === 0 && (
            <Empty title="Nothing here yet">You are not assigned to any batch or module yet.</Empty>
          )}
        </div>
      )}
    </>
  );
}
