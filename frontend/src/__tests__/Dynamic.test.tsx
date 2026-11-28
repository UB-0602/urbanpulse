import { describe, it, expect } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MapHud } from '@/components/MapHud';
import { useUi } from '@/store/ui';
import { useAppStore } from '@/store';

describe('MapHud', () => {
  it('toggles playback and live mode', () => {
    render(<MapHud />);
    fireEvent.click(screen.getByRole('button', { name: 'Play forecast' }));
    expect(useUi.getState().playing).toBe(true);
    fireEvent.click(screen.getByRole('button', { name: 'Pause forecast' }));
    expect(useUi.getState().playing).toBe(false);
    fireEvent.click(screen.getByRole('button', { name: /Live update/ }));
    expect(useUi.getState().liveMode).toBe(true);
  });

  it('jumps to an hour from the timeline dots', () => {
    render(<MapHud />);
    fireEvent.click(screen.getByRole('radio', { name: 'Show hour plus 4' }));
    expect(useAppStore.getState().selectedHour).toBe(3);
  });
});
