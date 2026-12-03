export function Logo({ className = "size-8" }: { className?: string }) {
  // An eye inside a shield: watching over classes and exams.
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <path d="M16 2 4 6.5v8.2c0 7.4 5.1 13.3 12 15.3 6.9-2 12-7.9 12-15.3V6.5z" fill="currentColor" />
      <path d="M8.5 15.5c2-3.3 4.6-5 7.5-5s5.5 1.7 7.5 5c-2 3.3-4.6 5-7.5 5s-5.5-1.7-7.5-5z" fill="white" />
      <circle cx="16" cy="15.5" r="2.6" fill="currentColor" />
    </svg>
  );
}

export function AuthCard({ title, subtitle, children }: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  return (
    <main className="flex min-h-screen items-center justify-center px-4 py-12">
      <div className="w-full max-w-sm">
        <div className="mb-8 flex flex-col items-center text-center">
          <Logo className="size-12 text-brand-700" />
          <p className="mt-3 text-lg font-semibold text-slate-900">Nirikshak</p>
          <p className="text-xs tracking-wide text-slate-500">CDAC Mumbai</p>
        </div>
        <div className="rounded-lg bg-white p-6 shadow-sm ring-1 ring-slate-200">
          <h1 className="text-base font-semibold text-slate-900">{title}</h1>
          {subtitle && <p className="mt-1 text-sm text-slate-600">{subtitle}</p>}
          <div className="mt-5">{children}</div>
        </div>
      </div>
    </main>
  );
}
