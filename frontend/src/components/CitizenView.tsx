/**
 * Citizen View Tab: Phone-style Telegram alert mockup (Hindi/English toggle) + Rumor & Scam Verifier.
 */
import React, { useState } from 'react';
import {
  generateCitizenAlertApi,
  verifyRumorApi,
  type CitizenAlertResponse,
  type VerifyRumorResponse,
} from '@/api/client';
import { useAppStore } from '@/store';

const PRESET_MESSAGES = [
  {
    label: '🚨 Fake Bridge Collapse',
    text: 'URGENT forward to 10 groups: Vijay Nagar bridge collapsed! Send ₹500 to relief@ybl via bit.ly/help',
  },
  {
    label: '💳 OTP Relief Scam',
    text: 'IMC Flood Relief: Share your 6-digit OTP and Aadhaar to claim ₹5000 immediately.',
  },
  {
    label: '✅ Official IMD Bulletin',
    text: 'IMD Orange Alert for Indore: 60 mm/hr rainfall expected. Official details at https://mausam.imd.gov.in',
  },
];

const VERDICT_META: Record<string, { box: string; icon: string; label: string }> = {
  LOOKS_GENUINE: {
    box: 'bg-emerald-500/10 border-emerald-500/50 text-emerald-700 dark:text-emerald-300',
    icon: '✅',
    label: 'Looks Genuine',
  },
  SUSPICIOUS: {
    box: 'bg-amber-500/10 border-amber-500/50 text-amber-700 dark:text-amber-300',
    icon: '⚠️',
    label: 'Suspicious — Verify Before Sharing',
  },
  LIKELY_FALSE: {
    box: 'bg-red-500/10 border-red-500/50 text-red-700 dark:text-red-300',
    icon: '🚨',
    label: 'Likely False / Scam',
  },
};

export const CitizenView: React.FC = () => {
  const { rainMmPerHr, scenarioResult } = useAppStore();
  const [ward, setWard] = useState('Vijay Nagar');
  const [lang, setLang] = useState<'hi' | 'en'>('hi');
  const [alertData, setAlertData] = useState<CitizenAlertResponse | null>(null);
  const [rumorText, setRumorText] = useState(PRESET_MESSAGES[0].text);
  const [verifyRes, setVerifyRes] = useState<VerifyRumorResponse | null>(null);
  const [loadingAlert, setLoadingAlert] = useState(false);
  const [loadingVerify, setLoadingVerify] = useState(false);

  const handleGenerateAlert = async () => {
    setLoadingAlert(true);
    try {
      const res = await generateCitizenAlertApi({
        ward,
        language: lang,
        rain_mm_per_hr: rainMmPerHr,
      });
      setAlertData(res);
    } finally {
      setLoadingAlert(false);
    }
  };

  const handleVerify = async () => {
    if (!rumorText.trim()) return;
    setLoadingVerify(true);
    try {
      const blocked = scenarioResult?.kpis.roads_blocked ?? 0;
      const res = await verifyRumorApi(rumorText, blocked);
      setVerifyRes(res);
    } finally {
      setLoadingVerify(false);
    }
  };

  const displayMsg =
    lang === 'hi'
      ? alertData?.message_hi ||
        `🔴 ${ward} में जलभराव (45 सेमी)। अंडरपास से बचें। सुरक्षित मार्ग: AB Road Bypass → Ring Road। - UrbanPulse इंदौर`
      : alertData?.message_en ||
        `🔴 Waterlogging at ${ward} (45 cm). Avoid underpass. Safer route: AB Road Bypass → Ring Road. - UrbanPulse`;

  const verdictStyle = verifyRes ? VERDICT_META[verifyRes.verdict] : null;

  return (
    <div className="flex-1 overflow-y-auto bg-slate-50 dark:bg-slate-950 p-4 sm:p-8">
      <div className="max-w-5xl mx-auto grid grid-cols-1 lg:grid-cols-2 gap-8 items-start">
        {/* Left: Phone-style Telegram Citizen Alert Mockup */}
        <div className="flex flex-col items-center">
          <div className="w-full max-w-sm rounded-[2.2rem] border-4 border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 shadow-2xl overflow-hidden">
            <div className="bg-slate-100 dark:bg-slate-800 px-5 py-3 flex items-center justify-between border-b border-slate-200 dark:border-slate-700">
              <div className="flex items-center gap-2.5">
                <span className="text-lg">✈️</span>
                <div>
                  <div className="text-sm font-bold text-slate-900 dark:text-white">
                    UrbanPulse इंदौर Bot
                  </div>
                  <div className="text-[11px] text-emerald-600 dark:text-emerald-400 font-medium">
                    ● Verified Citizen Alerts
                  </div>
                </div>
              </div>
              <div className="flex rounded-md overflow-hidden border border-slate-300 dark:border-slate-600 text-[11px]">
                <button
                  type="button"
                  onClick={() => setLang('hi')}
                  className={`px-2 py-0.5 font-semibold ${
                    lang === 'hi'
                      ? 'bg-blue-600 text-white'
                      : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300'
                  }`}
                >
                  हिंदी
                </button>
                <button
                  type="button"
                  onClick={() => setLang('en')}
                  className={`px-2 py-0.5 font-semibold ${
                    lang === 'en'
                      ? 'bg-blue-600 text-white'
                      : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300'
                  }`}
                >
                  EN
                </button>
              </div>
            </div>

            <div className="p-4 space-y-3 min-h-[280px] bg-slate-50 dark:bg-slate-950/60">
              <div className="flex justify-end">
                <div className="bg-blue-600 text-white text-xs px-3 py-2 rounded-2xl rounded-tr-sm max-w-[82%] shadow-sm">
                  /start — Ward: {ward} ({lang === 'hi' ? 'हिंदी' : 'English'})
                </div>
              </div>

              <div className="flex justify-start">
                <div className="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-800 dark:text-slate-100 text-sm px-3.5 py-2.5 rounded-2xl rounded-tl-sm max-w-[92%] space-y-2 shadow-sm">
                  <p className="leading-relaxed">{displayMsg}</p>
                  <div className="text-[11px] text-blue-600 dark:text-blue-300 border-t border-slate-200 dark:border-slate-700 pt-1.5 font-medium">
                    🛣️ Safer Route: {alertData?.safer_route || 'AB Road Bypass → Ring Road'}
                  </div>
                  <div className="text-[10px] text-slate-400 flex justify-between">
                    <span>{displayMsg.length}/280 chars</span>
                    <span>{alertData?.data_source_type || 'SIMULATED'}</span>
                  </div>
                </div>
              </div>
            </div>

            <div className="p-3 bg-slate-100 dark:bg-slate-900 border-t border-slate-200 dark:border-slate-800 flex gap-2">
              <select
                value={ward}
                onChange={(e) => setWard(e.target.value)}
                aria-label="Select Ward"
                className="flex-1 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-900 dark:text-white"
              >
                <option value="Vijay Nagar">Vijay Nagar</option>
                <option value="Rajwada">Rajwada</option>
                <option value="Palasia">Palasia</option>
                <option value="Nehru Park">Nehru Park</option>
              </select>
              <button
                onClick={handleGenerateAlert}
                disabled={loadingAlert}
                className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-semibold transition-colors"
              >
                {loadingAlert ? 'Sending...' : '📩 Send Hindi Alert'}
              </button>
            </div>
          </div>
        </div>

        {/* Right: Rumor & Scam Check */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-6 space-y-4 shadow-lg">
          <div>
            <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
              🛡️ Rumor &amp; Scam Checker
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              Paste a forwarded WhatsApp or Telegram message to check for OTP/UPI scams,
              look-alike domains, and claims that conflict with the city twin.
            </p>
          </div>

          <div>
            <div className="text-[11px] font-semibold text-slate-500 dark:text-slate-400 mb-1.5">
              Quick Test Examples
            </div>
            <div className="flex flex-wrap gap-2">
              {PRESET_MESSAGES.map((preset) => (
                <button
                  key={preset.label}
                  type="button"
                  onClick={() => setRumorText(preset.text)}
                  className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 border border-slate-200 dark:border-slate-700 text-xs text-slate-700 dark:text-slate-200 transition-colors"
                >
                  {preset.label}
                </button>
              ))}
            </div>
          </div>

          <textarea
            rows={4}
            value={rumorText}
            onChange={(e) => setRumorText(e.target.value)}
            aria-label="Message to verify"
            className="w-full rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-700 p-3 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
            placeholder="Paste message here..."
          />

          <button
            onClick={handleVerify}
            disabled={loadingVerify}
            className="w-full py-2.5 px-4 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white font-semibold text-sm shadow-md shadow-indigo-600/20 transition-all"
          >
            {loadingVerify ? 'Checking...' : '🔍 Verify Message'}
          </button>

          {verifyRes && verdictStyle && (
            <div className={`p-4 rounded-xl border space-y-2 ${verdictStyle.box}`}>
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold text-sm">
                  {verdictStyle.icon} {verifyRes.verdict} — {verdictStyle.label}
                </span>
                <span className="text-xs font-semibold shrink-0">
                  Conf: {Math.round(verifyRes.confidence * 100)}%
                </span>
              </div>
              <ul className="list-disc list-inside text-xs space-y-1">
                {verifyRes.reasons.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
