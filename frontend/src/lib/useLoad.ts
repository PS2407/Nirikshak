"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { errorMessage } from "./api";

interface LoadState<T> {
  data: T | null;
  error: string | null;
  loading: boolean;
}

/**
 * Load data when the component mounts and whenever `deps` change.
 * `reload()` fetches again and resolves with the fresh data (or null on error).
 */
export function useLoad<T>(loader: () => Promise<T>, deps: unknown[] = []) {
  const [state, setState] = useState<LoadState<T>>({ data: null, error: null, loading: true });
  const loaderRef = useRef(loader);
  useEffect(() => {
    loaderRef.current = loader;
  });

  const key = JSON.stringify(deps);
  useEffect(() => {
    let cancelled = false;
    loaderRef.current().then(
      (data) => !cancelled && setState({ data, error: null, loading: false }),
      (err) => !cancelled && setState((s) => ({ ...s, error: errorMessage(err), loading: false })),
    );
    return () => {
      cancelled = true;
    };
  }, [key]);

  const reload = useCallback(async (): Promise<T | null> => {
    setState((s) => ({ ...s, loading: true }));
    try {
      const data = await loaderRef.current();
      setState({ data, error: null, loading: false });
      return data;
    } catch (err) {
      setState((s) => ({ ...s, error: errorMessage(err), loading: false }));
      return null;
    }
  }, []);

  const setData = useCallback((data: T) => setState((s) => ({ ...s, data })), []);

  return { ...state, setData, reload };
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const [y, m, d] = value.slice(0, 10).split("-").map(Number);
  return `${d} ${MONTHS[m - 1]} ${y}`;
}

export function formatRange(start: string | null | undefined, end: string | null | undefined): string {
  if (!start && !end) return "Dates not set";
  if (!end) return `From ${formatDate(start)}`;
  if (!start) return `Until ${formatDate(end)}`;
  return `${formatDate(start)} – ${formatDate(end)}`;
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "Never";
  return new Date(value).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}
