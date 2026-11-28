/**
 * Small UI-only store (live mode, playback, toasts, busy flag).
 * Kept separate from the main store so existing state is untouched.
 */
import { create } from 'zustand';

export type ToastKind = 'success' | 'error' | 'info';
export interface Toast {
  id: number;
  kind: ToastKind;
  text: string;
}

interface UiState {
  liveMode: boolean;
  toggleLive: () => void;
  playing: boolean;
  setPlaying: (p: boolean) => void;
  busy: boolean;
  setBusy: (b: boolean) => void;
  toasts: Toast[];
  pushToast: (kind: ToastKind, text: string) => void;
  dismissToast: (id: number) => void;
}

let toastId = 0;

export const useUi = create<UiState>((set, get) => ({
  liveMode: false,
  toggleLive: () => set((s) => ({ liveMode: !s.liveMode })),
  playing: false,
  setPlaying: (playing) => set({ playing }),
  busy: false,
  setBusy: (busy) => set({ busy }),
  toasts: [],
  pushToast: (kind, text) => {
    const id = ++toastId;
    set((s) => ({ toasts: [...s.toasts.slice(-2), { id, kind, text }] }));
    setTimeout(() => get().dismissToast(id), 4200);
  },
  dismissToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}));
