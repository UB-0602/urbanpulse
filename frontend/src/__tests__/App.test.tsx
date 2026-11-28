import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { DataSourceBadge } from '@/components/DataSourceBadge';
import App from '@/App';

vi.mock('maplibre-gl', () => ({
  default: {
    Map: vi.fn(() => ({
      addControl: vi.fn(),
      on: vi.fn(),
      once: vi.fn(),
      remove: vi.fn(),
      setStyle: vi.fn(),
      flyTo: vi.fn(),
      getLayer: vi.fn(),
      getSource: vi.fn(),
      addSource: vi.fn(),
      addLayer: vi.fn(),
    })),
    NavigationControl: vi.fn(),
    ScaleControl: vi.fn(),
    Popup: vi.fn(() => ({ setLngLat: vi.fn().mockReturnThis(), setHTML: vi.fn().mockReturnThis(), addTo: vi.fn() })),
  },
}));

describe('DataSourceBadge', () => {
  it('renders SIMULATED label clearly', () => {
    render(<DataSourceBadge type="SIMULATED" />);
    expect(screen.getByText(/SIMULATED/i)).toBeTruthy();
  });

  it('renders LIVE label clearly', () => {
    render(<DataSourceBadge type="LIVE" />);
    expect(screen.getByText(/LIVE/i)).toBeTruthy();
  });
});

describe('App', () => {
  it('renders UrbanPulse header and Phase 1 footer', () => {
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>,
    );
    expect(screen.getByText('UrbanPulse')).toBeTruthy();
    expect(screen.getByText('v1.0.0')).toBeTruthy();
    expect(screen.getByLabelText(/Rainfall Intensity/i)).toBeTruthy();
    expect(screen.getByLabelText(/Forecast Horizon/i)).toBeTruthy();
    expect(screen.getByRole('button', { name: /Run Cascade Scenario/i })).toBeTruthy();
    expect(screen.getByRole('button', { name: /Compare/i })).toBeTruthy();
    expect(screen.getByRole('button', { name: /Fail Asset P3/i })).toBeTruthy();
    expect(screen.getByRole('button', { name: /Try 60 mm\/hr Heavy Rain Demo/i })).toBeTruthy();

    // Expand Individual Model Runs
    fireEvent.click(screen.getByRole('button', { name: /Individual Model Runs/i }));
    expect(screen.getByRole('button', { name: /Flood Only/i })).toBeTruthy();
    expect(screen.getByRole('button', { name: /Asset Risk/i })).toBeTruthy();

    // Switch to Citizen View tab
    fireEvent.click(screen.getByRole('button', { name: /Citizen View/i }));
    expect(screen.getByText(/Rumor & Scam Checker/i)).toBeTruthy();
    expect(screen.getByRole('button', { name: /Send Hindi Alert/i })).toBeTruthy();
  });
});
