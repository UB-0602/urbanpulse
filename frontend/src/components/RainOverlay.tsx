/** Decorative rain that scales with the rainfall slider. Never blocks clicks. */
import React, { useEffect, useRef } from 'react';
import { useAppStore } from '@/store';

export const RainOverlay: React.FC = () => {
  const ref = useRef<HTMLCanvasElement>(null);
  const rain = useAppStore((s) => s.rainMmPerHr);
  const level = useRef(rain);
  level.current = rain;

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas || window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches) return;
    let ctx: CanvasRenderingContext2D | null = null;
    try { ctx = canvas.getContext('2d'); } catch { ctx = null; }
    if (!ctx) return;
    const c = ctx;
    type Drop = { x: number; y: number; v: number; l: number };
    let drops: Drop[] = [];
    let raf = 0;
    const resize = () => {
      canvas.width = canvas.clientWidth;
      canvas.height = canvas.clientHeight;
    };
    resize();
    window.addEventListener('resize', resize);
    const frame = () => {
      const w = canvas.width, h = canvas.height;
      const target = Math.round((level.current / 150) * 220);
      while (drops.length < target) {
        drops.push({ x: Math.random() * w, y: Math.random() * h, v: 9 + Math.random() * 9, l: 8 + Math.random() * 14 });
      }
      if (drops.length > target) drops = drops.slice(0, target);
      c.clearRect(0, 0, w, h);
      c.strokeStyle = 'rgba(147,197,253,0.45)';
      c.lineWidth = 1;
      c.beginPath();
      for (const d of drops) {
        c.moveTo(d.x, d.y);
        c.lineTo(d.x - 2, d.y + d.l);
        d.y += d.v;
        d.x -= 0.8;
        if (d.y > h) { d.y = -d.l; d.x = Math.random() * w; }
      }
      c.stroke();
      raf = requestAnimationFrame(frame);
    };
    raf = requestAnimationFrame(frame);
    return () => { cancelAnimationFrame(raf); window.removeEventListener('resize', resize); };
  }, []);

  return <canvas ref={ref} aria-hidden="true" className="pointer-events-none absolute inset-0 w-full h-full z-[5]" />;
};
