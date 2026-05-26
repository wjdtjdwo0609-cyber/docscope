/**
 * Global error capture — app errors, console.error, and uncaught rejections
 * all land here so the user can open a single panel and copy the list for
 * debugging instead of seeing only the latest setError() value.
 */

export interface ErrorEntry {
  id: string;
  ts: number;
  message: string;
  source?: string;
  stack?: string;
  /** Optional structured extras (HTTP status, URL, response body, etc.). */
  detail?: Record<string, unknown>;
}

type Listener = (entries: ErrorEntry[]) => void;

const entries: ErrorEntry[] = [];
const listeners = new Set<Listener>();
const MAX_ENTRIES = 200;

function notify() {
  const snapshot = entries.slice();
  listeners.forEach((l) => l(snapshot));
}

function safeId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export interface LogErrorOptions {
  source?: string;
  stack?: string;
  detail?: Record<string, unknown>;
}

export function logError(
  message: unknown,
  sourceOrOptions?: string | LogErrorOptions,
  stack?: string,
): ErrorEntry {
  const opts: LogErrorOptions =
    typeof sourceOrOptions === "string"
      ? { source: sourceOrOptions, stack }
      : { ...(sourceOrOptions ?? {}), stack: sourceOrOptions?.stack ?? stack };

  let text: string;
  let detail = opts.detail;
  if (message instanceof Error) {
    text = message.message || message.name || String(message);
    opts.stack = opts.stack ?? message.stack;
    // ApiError instances carry structured detail — pull it through automatically.
    const extra = (message as Error & { detail?: Record<string, unknown> }).detail;
    if (extra && typeof extra === "object") {
      detail = { ...extra, ...(detail ?? {}) };
    }
  } else if (typeof message === "string") {
    text = message;
  } else {
    try {
      text = JSON.stringify(message, null, 2);
    } catch {
      text = String(message);
    }
  }

  const entry: ErrorEntry = {
    id: safeId(),
    ts: Date.now(),
    message: text,
    source: opts.source,
    stack: opts.stack,
    detail,
  };
  entries.push(entry);
  if (entries.length > MAX_ENTRIES) entries.splice(0, entries.length - MAX_ENTRIES);
  notify();
  return entry;
}

export function getErrors(): ErrorEntry[] {
  return entries.slice();
}

export function clearErrors(): void {
  entries.length = 0;
  notify();
}

export function subscribe(listener: Listener): () => void {
  listeners.add(listener);
  listener(entries.slice());
  return () => listeners.delete(listener);
}

/** Format one entry for clipboard/paste. Used by inline error UI and the panel. */
export function formatEntry(entry: ErrorEntry): string {
  const t = new Date(entry.ts).toISOString();
  const src = entry.source ? ` [${entry.source}]` : "";
  const lines = [`[${t}]${src} ${entry.message}`];
  if (entry.detail && Object.keys(entry.detail).length > 0) {
    let detailText: string;
    try {
      detailText = JSON.stringify(entry.detail, null, 2);
    } catch {
      detailText = String(entry.detail);
    }
    lines.push("--- detail ---", detailText);
  }
  if (entry.stack) {
    lines.push("--- stack ---", entry.stack);
  }
  return lines.join("\n");
}

export async function copyToClipboard(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

// 무시할 양성 경고 패턴 — React Flow 등 라이브러리에서 흔히 발생.
// ResizeObserver loop 경고는 한 프레임 내에서 콜백이 다 못 끝났다는 신호일 뿐
// 실제 기능에는 영향 없음 (Chromium/Firefox 모두 공식적으로 무해 표기).
const BENIGN_PATTERNS = [
  /ResizeObserver loop/i,
];

function isBenign(msg: unknown): boolean {
  const s = msg instanceof Error ? msg.message : String(msg ?? "");
  return BENIGN_PATTERNS.some((p) => p.test(s));
}

let installed = false;
export function installGlobalErrorHandlers(): void {
  if (installed) return;
  installed = true;

  window.addEventListener("error", (e) => {
    if (isBenign(e.error ?? e.message)) return;
    logError(e.error ?? e.message, {
      source: "window.error",
      detail: {
        filename: e.filename,
        line: e.lineno,
        column: e.colno,
      },
    });
  });
  window.addEventListener("unhandledrejection", (e) => {
    if (isBenign(e.reason)) return;
    logError(e.reason ?? "unhandled promise rejection", "unhandled-rejection");
  });

  const origError = console.error.bind(console);
  console.error = (...args: unknown[]) => {
    const msg = args.map((a) => (a instanceof Error ? a.message : String(a))).join(" ");
    if (!isBenign(msg)) {
      logError(msg, "console.error");
    }
    origError(...args);
  };
}
