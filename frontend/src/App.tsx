/**
 * UrbanPulse — Main Application Component
 */
import React, { useState } from 'react';
import { Map3D } from '@/components/Map3D';
import { DataSourceBadge } from '@/components/DataSourceBadge';
import { ScenarioControls } from '@/components/ScenarioControls';
import { RiskPanel } from '@/components/RiskPanel';
import { CitizenView } from '@/components/CitizenView';
import { useAppStore } from '@/store';
import { Controllers } from '@/components/Controllers';
import { RainOverlay } from '@/components/RainOverlay';
import { MapHud } from '@/components/MapHud';
import { Toaster } from '@/components/Toaster';

const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'twin' | 'citizen'>('twin');
  const [mobilePanel, setMobilePanel] = useState<'none' | 'controls' | 'risks'>('none');
  const { darkMode, toggleDarkMode, dataSourceType, lastUpdate, isOfflineDemo, toggleOfflineDemo } =
    useAppStore();

  return (
    <div className={`h-[100dvh] w-screen flex flex-col overflow-hidden ${darkMode ? 'dark bg-slate-950 text-slate-100' : 'bg-slate-50 text-slate-900'}`}>
      <Controllers />
      <Toaster />
      {/* Top Bar */}
      <header className="flex flex-wrap items-center justify-between gap-2 px-4 py-2 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 z-30">
        <div className="flex items-center gap-2.5">
          <span className="text-xl">🏙️</span>
          <h1 className="text-slate-900 dark:text-white font-bold text-lg tracking-tight">
            UrbanPulse
          </h1>
          <span className="hidden sm:inline text-slate-400 dark:text-slate-500 text-xs font-medium px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800">
            Vijay Nagar / Rajwada • Indore
          </span>
        </div>

        <div className="flex items-center gap-2">
          {/* View Tabs */}
          <nav className="flex rounded-xl bg-slate-100 dark:bg-slate-800 p-0.5 border border-slate-200 dark:border-slate-700 text-xs">
            <button
              onClick={() => setActiveTab('twin')}
              className={`px-3 py-1.5 rounded-lg font-semibold transition-colors ${
                activeTab === 'twin'
                  ? 'bg-blue-600 text-white shadow-sm'
                  : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white'
              }`}
            >
              🗺️ Planner 3D Twin
            </button>
            <button
              onClick={() => setActiveTab('citizen')}
              className={`px-3 py-1.5 rounded-lg font-semibold transition-colors ${
                activeTab === 'citizen'
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white'
              }`}
            >
              📱 Citizen View
            </button>
          </nav>

          {/* Tablet/Mobile Panel Toggles */}
          {activeTab === 'twin' && (
            <div className="flex xl:hidden items-center gap-1">
              <button
                type="button"
                onClick={() => setMobilePanel((p) => (p === 'controls' ? 'none' : 'controls'))}
                className={`lg:hidden px-2.5 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${
                  mobilePanel === 'controls'
                    ? 'bg-blue-600 border-blue-600 text-white'
                    : 'bg-slate-100 dark:bg-slate-800 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200'
                }`}
              >
                🎛️ Controls
              </button>
              <button
                type="button"
                onClick={() => setMobilePanel((p) => (p === 'risks' ? 'none' : 'risks'))}
                className={`px-2.5 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${
                  mobilePanel === 'risks'
                    ? 'bg-amber-600 border-amber-600 text-white'
                    : 'bg-slate-100 dark:bg-slate-800 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200'
                }`}
              >
                ⚠️ Risks
              </button>
            </div>
          )}

          {/* Offline demo toggle */}
          <button
            onClick={toggleOfflineDemo}
            className={`hidden md:inline-flex px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
              isOfflineDemo
                ? 'bg-amber-500 text-white'
                : 'bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
            }`}
            title="Toggle offline demo mode"
          >
            {isOfflineDemo ? '📴 Offline Demo' : '🌐 Online'}
          </button>

          {/* Dark/Light mode toggle */}
          <button
            onClick={toggleDarkMode}
            className="p-2 rounded-lg bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 transition-colors"
            title={darkMode ? 'Switch to light mode' : 'Switch to dark mode'}
            aria-label="Toggle color mode"
          >
            {darkMode ? '☀️' : '🌙'}
          </button>
        </div>
      </header>

      {/* Main content */}
      {activeTab === 'citizen' ? (
        <CitizenView />
      ) : (
        <div className="flex-1 flex relative overflow-hidden">
          {/* Left sidebar: Scenario Controls */}
          <aside
            className={`${
              mobilePanel === 'controls' ? 'flex absolute inset-y-0 left-0 z-20 shadow-2xl' : 'hidden'
            } lg:flex lg:static flex-col w-80 bg-white dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800 p-4 overflow-y-auto`}
          >
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-slate-900 dark:text-white font-bold text-sm flex items-center gap-2">
                🎛️ Scenario Controls
              </h2>
              <button
                type="button"
                onClick={() => setMobilePanel('none')}
                className="lg:hidden text-xs text-slate-400 hover:text-slate-600"
              >
                ✕
              </button>
            </div>
            <ScenarioControls />
          </aside>

          {/* Map */}
          <main className="flex-1 relative min-w-0">
            <Map3D darkMode={darkMode} />
            <RainOverlay />
            <MapHud />
          </main>

          {/* Right sidebar: Risk Panel */}
          <aside
            className={`${
              mobilePanel === 'risks' ? 'flex absolute inset-y-0 right-0 z-20 shadow-2xl' : 'hidden'
            } xl:flex xl:static flex-col w-80 bg-white dark:bg-slate-900 border-l border-slate-200 dark:border-slate-800 p-4 overflow-y-auto`}
          >
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-slate-900 dark:text-white font-bold text-sm flex items-center gap-2">
                ⚠️ Risk &amp; Cascade Panel
              </h2>
              <button
                type="button"
                onClick={() => setMobilePanel('none')}
                className="xl:hidden text-xs text-slate-400 hover:text-slate-600"
              >
                ✕
              </button>
            </div>
            <RiskPanel />
          </aside>
        </div>
      )}

      {/* Bottom bar */}
      <footer className="flex items-center justify-between px-4 py-1.5 bg-white dark:bg-slate-900 border-t border-slate-200 dark:border-slate-800 z-20">
        <DataSourceBadge type={dataSourceType} lastUpdate={lastUpdate} />

        <div className="flex items-center gap-4 text-xs text-slate-500 dark:text-slate-400">
          <span>v1.0.0</span>
          <span className="hidden sm:inline">Offline-Ready</span>
          <a
            href="/api/twin/stats"
            target="_blank"
            rel="noopener noreferrer"
            className="hover:text-slate-800 dark:hover:text-slate-200 transition-colors"
          >
            API Stats ↗
          </a>
        </div>
      </footer>
    </div>
  );
};

export default App;
