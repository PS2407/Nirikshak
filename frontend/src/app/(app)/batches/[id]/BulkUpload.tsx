"use client";

import { useState } from "react";
import { Alert, Button, Field, Modal } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { BatchDetail, BulkUploadResult } from "@/lib/types";

function csvCell(value: string) {
  return /[",\n]/.test(value) ? `"${value.replace(/"/g, '""')}"` : value;
}

function downloadCredentials(batch: BatchDetail, result: BulkUploadResult) {
  const lines = [
    ["PRN", "Full Name", "Email", "Temporary Password"].join(","),
    ...result.credentials.map((c) => [c.prn, c.full_name, c.email, c.temporary_password].map(csvCell).join(",")),
  ];
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${batch.course_code}-${batch.name}-credentials.csv`.replace(/\s+/g, "-");
  a.click();
  URL.revokeObjectURL(url);
}

const FIELD_NAMES = { prn: "PRN", full_name: "Full name", email: "Email", phone: "Phone" } as const;

function Summary({ result }: { result: BulkUploadResult }) {
  const items = [
    { label: result.dry_run ? "Will be created" : "Created", value: result.created },
    { label: result.dry_run ? "Existing accounts to enrol" : "Existing accounts enrolled", value: result.enrolled_existing },
    { label: "Already in this batch", value: result.already_enrolled },
    { label: "Rows with problems", value: result.errors.length },
  ];
  const columns = (Object.keys(FIELD_NAMES) as (keyof typeof FIELD_NAMES)[]).filter((f) => result.columns?.[f]);
  return (
    <div className="space-y-3">
      {columns.length > 0 && (
        <div className="text-sm text-slate-700">
          <p className="mb-1 font-medium text-slate-800">Columns used from your sheet:</p>
          <ul className="grid grid-cols-1 gap-x-4 gap-y-0.5 sm:grid-cols-2">
            {columns.map((f) => (
              <li key={f}>
                <span className="text-slate-500">{FIELD_NAMES[f]}:</span> {result.columns[f]}
              </li>
            ))}
          </ul>
        </div>
      )}
      <dl className="grid grid-cols-2 gap-2">
        {items.map((i) => (
          <div key={i.label} className="rounded-md bg-slate-50 px-3 py-2 ring-1 ring-slate-200">
            <dt className="text-xs text-slate-500">{i.label}</dt>
            <dd className="text-lg font-semibold tabular-nums">{i.value}</dd>
          </div>
        ))}
      </dl>
      {result.errors.length > 0 && (
        <div>
          <p className="mb-1 text-sm font-medium text-slate-800">These rows will be skipped:</p>
          <ul className="max-h-48 overflow-y-auto rounded-md text-sm ring-1 ring-red-200">
            {result.errors.map((e) => (
              <li key={`${e.row}-${e.message}`} className="border-b border-red-100 px-3 py-1.5 last:border-0">
                <span className="font-mono text-xs text-red-800">Row {e.row}</span> <span className="text-slate-700">{e.message}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

export function BulkUpload({ batch, onClose, onDone }: { batch: BatchDetail; onClose: () => void; onDone: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<BulkUploadResult | null>(null);
  const [result, setResult] = useState<BulkUploadResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function send(dryRun: boolean) {
    if (!file) return;
    setBusy(true);
    setError(null);
    const form = new FormData();
    form.append("file", file);
    try {
      const res = await api<BulkUploadResult>(`/batches/${batch.id}/students/bulk`, { form, query: { dry_run: dryRun } });
      if (dryRun) setPreview(res);
      else {
        setResult(res);
        onDone();
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  const footer = result ? (
    <>
      {result.credentials.length > 0 && (
        <Button variant="secondary" onClick={() => downloadCredentials(batch, result)}>Download passwords (CSV)</Button>
      )}
      <Button onClick={onClose}>Done</Button>
    </>
  ) : preview ? (
    <>
      <Button variant="secondary" onClick={() => { setPreview(null); setFile(null); }}>Choose another file</Button>
      <Button onClick={() => send(false)} loading={busy} disabled={preview.created + preview.enrolled_existing === 0}>
        Add {preview.created + preview.enrolled_existing} student{preview.created + preview.enrolled_existing === 1 ? "" : "s"}
      </Button>
    </>
  ) : (
    <>
      <Button variant="secondary" onClick={onClose}>Cancel</Button>
      <Button onClick={() => send(true)} loading={busy} disabled={!file}>Check file</Button>
    </>
  );

  return (
    <Modal open wide title={`Upload students · ${batch.course_code} ${batch.name}`} onClose={onClose} footer={footer}>
      {error && <Alert>{error}</Alert>}
      {result ? (
        <>
          <Alert tone="green">
            Upload complete. {result.credentials.length > 0 && "Download the temporary passwords now: they are not shown again."}
          </Alert>
          <Summary result={result} />
        </>
      ) : preview ? (
        <>
          <Alert tone="blue">This is a check only. Nothing has been saved yet.</Alert>
          <Summary result={preview} />
        </>
      ) : (
        <>
          <p className="text-sm text-slate-700">
            Upload an Excel (.xlsx) sheet with columns for <strong>PRN</strong>, <strong>name</strong>, <strong>email</strong> and
            optionally <strong>phone</strong>. Headings like &ldquo;Student PRN&rdquo; or &ldquo;Contact Number&rdquo; work too; when there are
            two email columns, the institute email is used rather than a personal one. The file is checked first, then you confirm.
          </p>
          <a href="/api/students/template.xlsx" className="inline-block text-sm text-brand-800 hover:underline">
            Download the template
          </a>
          <Field label="Excel file" hint="Up to 1,000 students and 2 MB per file.">
            <input
              type="file"
              accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="block w-full text-sm text-slate-700 file:mr-3 file:rounded-md file:border-0 file:bg-brand-50 file:px-3 file:py-2 file:text-sm file:font-medium file:text-brand-800 hover:file:bg-brand-100"
            />
          </Field>
        </>
      )}
    </Modal>
  );
}
