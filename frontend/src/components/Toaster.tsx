import React from 'react';
import { useUi } from '@/store/ui';

const TONE = {
  success: 'border-emerald-500/50 bg-emerald-50 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-100',
  error: 'border-red-500/50 bg-red-50 text-red-900 dark:bg-red-950 dark:text-red-100',
  info: 'border-blue-500/50 bg-blue-50 text-blue-900 dark:bg-blue-950 dark:text-blue-100',
};

export const Toaster: React.FC = () => {
  const toasts = useUi((s) => s.toasts);
  const dismiss = useUi((s) => s.dismissToast);
  return (
    <div role="status" aria-live="polite" className="fixed bottom-12 right-4 z-50 flex flex-col gap-2 pointer-events-none">
      {toasts.map((t) => (
        <div key={t.id} className={`pointer-events-auto flex items-center gap-3 px-3.5 py-2 rounded-lg border shadow-lg text-xs animate-[toastin_.25s_ease-out] ${TONE[t.kind]}`}>
          <span>{t.text}</span>
          <button type="button" onClick={() => dismiss(t.id)} aria-label="Dismiss message" className="opacity-60 hover:opacity-100">✕</button>
        </div>
      ))}
    </div>
  );
};
