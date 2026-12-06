"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

type Kpis = {
  total_nodes: number;
  focal_nodes: number;
  total_capacity_mtpa: number;
  live_events: number;
  avg_disruption_prob: number;
  total_margin_at_risk_cr: number;
  avg_fuel_penalty_kg_t: number;
  total_protected_margin_cr: number;
  total_holding_cost_cr: number;
  total_net_roi_cr: number;
};

type EventRow = {
  id: number;
  event_ts: string;
  sim_day: number;
  uid: string;
  city: string;
  country: string;
  supply_chain_tier: string;
  commodity: string;
  delay_days: number;
  moisture_pct: number;
  buffer_days_remaining: number;
  pred_disruption_prob_72h: number;
  pred_fuel_penalty_kg_t: number;
  margin_at_risk_cr: number;
  net_roi_cr: number | null;
};

type AtRiskPlant = {
  uid: string;
  city: string;
  country: string;
  event_count: number;
  avg_prob: number;
  total_risk_cr: number;
};

type TierRow = {
  tier: string;
  node_count: number;
  capacity_mtpa: number;
};

type DashboardData = {
  kpis: Kpis;
  topAtRiskPlants: AtRiskPlant[];
  tierBreakdown: TierRow[];
  trendSeries: EventRow[];
  recentEvents: EventRow[];
  filters: {
    countries: string[];
    tiers: string[];
    commodities: string[];
  };
};

type TabKey = "overview" | "maps" | "simulator";

function TrendLineChart({ series }: { series: EventRow[] }) {
  if (series.length === 0) {
    return <p style={{ color: "#94a3b8", margin: 0 }}>Waiting for live events...</p>;
  }
  const width = 620;
  const height = 210;
  const pad = 28;
  const maxProb = Math.max(0.5, ...series.map((s) => s.pred_disruption_prob_72h));
  const maxRoi = Math.max(0.5, ...series.map((s) => Math.abs(s.net_roi_cr ?? 0)));

  const xFor = (idx: number) =>
    series.length === 1 ? width / 2 : pad + (idx / (series.length - 1)) * (width - pad * 2);

  const probPoints = series
    .map((s, idx) => `${xFor(idx)},${height - pad - (s.pred_disruption_prob_72h / maxProb) * (height - pad * 2)}`)
    .join(" ");

  const roiPoints = series
    .map((s, idx) => `${xFor(idx)},${height - pad - (Math.max(0, s.net_roi_cr ?? 0) / maxRoi) * (height - pad * 2)}`)
    .join(" ");

  return (
    <div>
      <svg viewBox={`0 0 ${width} ${height}`} style={{ width: "100%", height: 210, display: "block" }}>
        <line x1={pad} y1={height - pad} x2={width - pad} y2={height - pad} stroke="#334155" strokeWidth="1" />
        <line x1={pad} y1={pad} x2={pad} y2={height - pad} stroke="#334155" strokeWidth="1" />
        <polyline fill="none" stroke="#38bdf8" strokeWidth="2.5" points={probPoints} />
        <polyline fill="none" stroke="#4ade80" strokeWidth="2.5" strokeDasharray="5 3" points={roiPoints} />
        {series.map((s, idx) => (
          <circle
            key={s.id}
            cx={xFor(idx)}
            cy={height - pad - (s.pred_disruption_prob_72h / maxProb) * (height - pad * 2)}
            r="3.2"
            fill="#38bdf8"
          >
            <title>{`${s.uid} (Day ${s.sim_day}): ${(s.pred_disruption_prob_72h * 100).toFixed(1)}% prob | ROI ₹${(s.net_roi_cr ?? 0).toFixed(3)} Cr`}</title>
          </circle>
        ))}
      </svg>
      <div style={{ display: "flex", gap: 18, fontSize: 12, color: "#94a3b8", marginTop: 4 }}>
        <span><span style={{ color: "#38bdf8" }}>●</span> 72h Disruption Prob (max {(maxProb * 100).toFixed(0)}%)</span>
        <span><span style={{ color: "#4ade80" }}>▬</span> +5d Net Buffer ROI (max ₹{maxRoi.toFixed(2)} Cr)</span>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [activeTab, setActiveTab] = useState<TabKey>("overview");
  const [mapView, setMapView] = useState<"global" | "india" | "interactive_global" | "interactive_india">("global");
  const [loading, setLoading] = useState(true);
  const [ticking, setTicking] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [lastUpdated, setLastUpdated] = useState<string>("");
  const [error, setError] = useState<string | null>(null);

  // Power BI-style slicers
  const [country, setCountry] = useState("");
  const [tier, setTier] = useState("");
  const [commodity, setCommodity] = useState("");
  const [focalOnly, setFocalOnly] = useState(false);
  const [minProbPct, setMinProbPct] = useState(0);

  // What-If Simulator sliders
  const [simBufferDays, setSimBufferDays] = useState(5);
  const [simDelayShock, setSimDelayShock] = useState(3.5);
  const [simPlantCapacity, setSimPlantCapacity] = useState(9.6);

  const fetchDashboard = useCallback(async () => {
    try {
      const qs = new URLSearchParams();
      if (country) qs.set("country", country);
      if (tier) qs.set("tier", tier);
      if (commodity) qs.set("commodity", commodity);
      if (focalOnly) qs.set("focalOnly", "true");
      if (minProbPct > 0) qs.set("minProb", (minProbPct / 100).toFixed(2));

      const res = await fetch(`/api/dashboard?${qs.toString()}`, { cache: "no-store" });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Failed to fetch dashboard");
      setData(json);
      setLastUpdated(new Date().toLocaleTimeString());
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error loading dashboard");
    } finally {
      setLoading(false);
    }
  }, [country, tier, commodity, focalOnly, minProbPct]);

  // Automatic initial load + real-time 5s polling (no manual click needed)
  useEffect(() => {
    fetchDashboard();
    if (!autoRefresh) return undefined;
    const timer = setInterval(fetchDashboard, 5000);
    return () => clearInterval(timer);
  }, [fetchDashboard, autoRefresh]);

  const triggerTick = async (shock: boolean) => {
    setTicking(true);
    try {
      const res = await fetch(`/api/stream-tick${shock ? "?shock=1" : ""}`, { method: "POST" });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Tick failed");
      await fetchDashboard();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Stream tick error");
    } finally {
      setTicking(false);
    }
  };

  // Interactive What-If ROI calculation
  const whatIf = useMemo(() => {
    const baseProb = Math.min(0.95, 0.08 + simDelayShock * 0.055);
    const mitigation = Math.min(0.75, simBufferDays * 0.065);
    const bufferedProb = Math.max(0.02, baseProb * (1 - mitigation));
    const hourlyMargin = simPlantCapacity * 0.05;
    const risk72h = hourlyMargin * 72 * baseProb;
    const protectedMargin = hourlyMargin * 72 * (baseProb - bufferedProb);
    const holdingCost = simPlantCapacity * 0.00018 * simBufferDays;
    return {
      baseProb,
      bufferedProb,
      risk72h,
      protectedMargin,
      holdingCost,
      netRoi: protectedMargin - holdingCost,
    };
  }, [simBufferDays, simDelayShock, simPlantCapacity]);

  const kpis = data?.kpis;
  const maxPlantRisk = Math.max(0.01, ...(data?.topAtRiskPlants.map((p) => p.total_risk_cr) || [1]));
  const maxTierNodes = Math.max(1, ...(data?.tierBreakdown.map((t) => t.node_count) || [1]));

  return (
    <main style={{ maxWidth: 1280, margin: "0 auto", padding: "24px 20px 48px" }}>
      {/* Header */}
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 14, marginBottom: 18 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 25, fontWeight: 700 }}>Global Steel Supply Chain Digital Twin</h1>
          <p style={{ margin: "4px 0 0", color: "#94a3b8", fontSize: 13 }}>
            Lakebase Postgres (Neon) Live Telemetry • {autoRefresh ? "Auto-refreshing every 5s" : "Paused"} {lastUpdated ? `• Updated ${lastUpdated}` : ""}
          </p>
        </div>

        <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
          <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13, color: "#cbd5e1", cursor: "pointer" }}>
            <input type="checkbox" checked={autoRefresh} onChange={(e) => setAutoRefresh(e.target.checked)} />
            Live Auto-Sync (5s)
          </label>
          <button
            onClick={() => triggerTick(false)}
            disabled={ticking}
            style={{ background: "#0284c7", color: "#fff", border: "none", borderRadius: 8, padding: "9px 14px", fontWeight: 600, cursor: "pointer" }}
          >
            {ticking ? "Scoring..." : "Score Live Tick"}
          </button>
          <button
            onClick={() => triggerTick(true)}
            disabled={ticking}
            style={{ background: "#dc2626", color: "#fff", border: "none", borderRadius: 8, padding: "9px 14px", fontWeight: 600, cursor: "pointer" }}
          >
            Inject Disruption Shock
          </button>
        </div>
      </header>

      {/* Navigation Tabs */}
      <nav style={{ display: "flex", gap: 8, marginBottom: 18, borderBottom: "1px solid #334155", paddingBottom: 10 }}>
        {[
          { key: "overview", label: "Overview & Live Risk" },
          { key: "maps", label: "Global & India Network Maps" },
          { key: "simulator", label: "Buffer ROI & What-If Simulator" },
        ].map((t) => (
          <button
            key={t.key}
            onClick={() => setActiveTab(t.key as TabKey)}
            style={{
              background: activeTab === t.key ? "#1d4ed8" : "#1e293b",
              color: activeTab === t.key ? "#fff" : "#cbd5e1",
              border: "1px solid #334155",
              borderRadius: 8,
              padding: "8px 16px",
              fontWeight: 600,
              cursor: "pointer",
            }}
          >
            {t.label}
          </button>
        ))}
      </nav>

      {/* Power BI-style Slicer Bar */}
      <section style={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 10, padding: "12px 16px", marginBottom: 20, display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(175px, 1fr))", gap: 12, alignItems: "end" }}>
        <div>
          <label style={{ display: "block", fontSize: 11, color: "#94a3b8", marginBottom: 4 }}>COUNTRY</label>
          <select value={country} onChange={(e) => setCountry(e.target.value)} style={{ width: "100%", padding: 7, borderRadius: 6, background: "#0f172a", color: "#e2e8f0", border: "1px solid #334155" }}>
            <option value="">All Countries</option>
            {(data?.filters.countries || []).map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
        <div>
          <label style={{ display: "block", fontSize: 11, color: "#94a3b8", marginBottom: 4 }}>SUPPLY CHAIN TIER</label>
          <select value={tier} onChange={(e) => setTier(e.target.value)} style={{ width: "100%", padding: 7, borderRadius: 6, background: "#0f172a", color: "#e2e8f0", border: "1px solid #334155" }}>
            <option value="">All Tiers</option>
            {(data?.filters.tiers || []).map((t) => <option key={t} value={t}>{t}</option>)}
          </select>
        </div>
        <div>
          <label style={{ display: "block", fontSize: 11, color: "#94a3b8", marginBottom: 4 }}>COMMODITY</label>
          <select value={commodity} onChange={(e) => setCommodity(e.target.value)} style={{ width: "100%", padding: 7, borderRadius: 6, background: "#0f172a", color: "#e2e8f0", border: "1px solid #334155" }}>
            <option value="">All Commodities</option>
            {(data?.filters.commodities || []).map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
        <div>
          <label style={{ display: "block", fontSize: 11, color: "#94a3b8", marginBottom: 4 }}>MIN DISRUPTION PROB: {minProbPct}%</label>
          <input type="range" min={0} max={80} step={5} value={minProbPct} onChange={(e) => setMinProbPct(Number(e.target.value))} style={{ width: "100%" }} />
        </div>
        <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, paddingBottom: 6, cursor: "pointer" }}>
          <input type="checkbox" checked={focalOnly} onChange={(e) => setFocalOnly(e.target.checked)} />
          Focal Steel Network Only
        </label>
      </section>

      {error && (
        <div style={{ background: "#7f1d1d", color: "#fecaca", padding: 12, borderRadius: 8, marginBottom: 18 }}>
          {error}
        </div>
      )}

      {loading && !data ? (
        <p style={{ color: "#94a3b8" }}>Loading live supply chain telemetry...</p>
      ) : kpis ? (
        <>
          {/* KPI Strip */}
          <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(185px, 1fr))", gap: 12, marginBottom: 20 }}>
            {[
              { label: "Monitored Nodes", value: kpis.total_nodes.toLocaleString(), sub: `${kpis.total_capacity_mtpa.toLocaleString()} MTPA` },
              { label: "Live Scored Events", value: kpis.live_events.toLocaleString(), sub: `Focal nodes: ${kpis.focal_nodes}` },
              { label: "Avg 72h Disruption Prob", value: `${(kpis.avg_disruption_prob * 100).toFixed(2)}%`, sub: "GAT Risk Forecast" },
              { label: "Margin at Risk (Cr)", value: `₹${kpis.total_margin_at_risk_cr.toFixed(2)}`, sub: "72h Exposure" },
              { label: "Avg Fuel Penalty", value: `${kpis.avg_fuel_penalty_kg_t.toFixed(2)} kg/t`, sub: "Moisture Impact" },
              { label: "Net +5d Buffer ROI", value: `₹${kpis.total_net_roi_cr.toFixed(2)} Cr`, sub: `Protected: ₹${kpis.total_protected_margin_cr.toFixed(2)} Cr` },
            ].map((card) => (
              <div key={card.label} style={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 10, padding: 14 }}>
                <div style={{ fontSize: 11, color: "#94a3b8", textTransform: "uppercase", letterSpacing: 0.5 }}>{card.label}</div>
                <div style={{ fontSize: 22, fontWeight: 700, marginTop: 4 }}>{card.value}</div>
                <div style={{ fontSize: 11, color: "#64748b", marginTop: 2 }}>{card.sub}</div>
              </div>
            ))}
          </section>

          {activeTab === "overview" && (
            <>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(360px, 1fr))", gap: 16, marginBottom: 20 }}>
                <section style={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 10, padding: 16 }}>
                  <h2 style={{ margin: "0 0 10px", fontSize: 16 }}>Live Disruption Prob & Buffer ROI Trend</h2>
                  <TrendLineChart series={data.trendSeries} />
                </section>

                <section style={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 10, padding: 16 }}>
                  <h2 style={{ margin: "0 0 12px", fontSize: 16 }}>Top At-Risk Plants (Margin at Risk Cr)</h2>
                  {data.topAtRiskPlants.length === 0 ? (
                    <p style={{ color: "#94a3b8", margin: 0 }}>No events match the active filters.</p>
                  ) : (
                    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                      {data.topAtRiskPlants.map((p) => (
                        <div key={p.uid}>
                          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, marginBottom: 3 }}>
                            <span><b>{p.uid}</b> ({p.city}, {p.country})</span>
                            <span>₹{p.total_risk_cr.toFixed(2)} Cr • {(p.avg_prob * 100).toFixed(1)}%</span>
                          </div>
                          <div style={{ height: 8, background: "#0f172a", borderRadius: 4, overflow: "hidden" }}>
                            <div style={{ width: `${Math.max(4, (p.total_risk_cr / maxPlantRisk) * 100)}%`, height: "100%", background: "#f97316" }} />
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </section>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 2fr", gap: 16 }}>
                <section style={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 10, padding: 16 }}>
                  <h2 style={{ margin: "0 0 12px", fontSize: 16 }}>Network Nodes by Tier</h2>
                  <div style={{ display: "flex", flexDirection: "column", gap: 9 }}>
                    {data.tierBreakdown.map((t) => (
                      <div key={t.tier}>
                        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, marginBottom: 3 }}>
                          <span>{t.tier}</span>
                          <span>{t.node_count} ({t.capacity_mtpa} MTPA)</span>
                        </div>
                        <div style={{ height: 7, background: "#0f172a", borderRadius: 4, overflow: "hidden" }}>
                          <div style={{ width: `${Math.max(4, (t.node_count / maxTierNodes) * 100)}%`, height: "100%", background: "#38bdf8" }} />
                        </div>
                      </div>
                    ))}
                  </div>
                </section>

                <section style={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 10, padding: 16, overflowX: "auto" }}>
                  <h2 style={{ margin: "0 0 12px", fontSize: 16 }}>Recent Live Risk & Buffer ROI Events</h2>
                  <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12.5 }}>
                    <thead>
                      <tr style={{ textAlign: "left", borderBottom: "1px solid #334155", color: "#94a3b8" }}>
                        <th style={{ padding: "7px 8px" }}>Plant</th>
                        <th style={{ padding: "7px 8px" }}>Location</th>
                        <th style={{ padding: "7px 8px" }}>Day</th>
                        <th style={{ padding: "7px 8px" }}>Delay</th>
                        <th style={{ padding: "7px 8px" }}>72h Prob</th>
                        <th style={{ padding: "7px 8px" }}>Risk (Cr)</th>
                        <th style={{ padding: "7px 8px" }}>+5d ROI (Cr)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.recentEvents.slice(0, 12).map((ev) => (
                        <tr key={ev.id} style={{ borderBottom: "1px solid #0f172a" }}>
                          <td style={{ padding: "7px 8px", fontWeight: 600 }}>{ev.uid}</td>
                          <td style={{ padding: "7px 8px" }}>{ev.city}, {ev.country}</td>
                          <td style={{ padding: "7px 8px" }}>{ev.sim_day}</td>
                          <td style={{ padding: "7px 8px" }}>{ev.delay_days.toFixed(1)}d</td>
                          <td style={{ padding: "7px 8px" }}>{(ev.pred_disruption_prob_72h * 100).toFixed(1)}%</td>
                          <td style={{ padding: "7px 8px" }}>{ev.margin_at_risk_cr.toFixed(3)}</td>
                          <td style={{ padding: "7px 8px", color: (ev.net_roi_cr ?? 0) >= 0 ? "#4ade80" : "#f87171" }}>
                            {(ev.net_roi_cr ?? 0).toFixed(4)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </section>
              </div>
            </>
          )}

          {activeTab === "maps" && (
            <section style={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 10, padding: 16 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10, marginBottom: 14 }}>
                <h2 style={{ margin: 0, fontSize: 17 }}>Multi-Modal Supply Chain Maps (Sea / Rail / Road + Indian-Standard Boundary)</h2>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  {[
                    { k: "global", l: "Global Static Map" },
                    { k: "india", l: "India Local Map" },
                    { k: "interactive_global", l: "Interactive Globe (Hover)" },
                    { k: "interactive_india", l: "Interactive India (Hover)" },
                  ].map((b) => (
                    <button
                      key={b.k}
                      onClick={() => setMapView(b.k as typeof mapView)}
                      style={{
                        background: mapView === b.k ? "#0284c7" : "#0f172a",
                        color: "#e2e8f0",
                        border: "1px solid #334155",
                        borderRadius: 6,
                        padding: "6px 12px",
                        fontSize: 12.5,
                        cursor: "pointer",
                      }}
                    >
                      {b.l}
                    </button>
                  ))}
                </div>
              </div>

              {mapView === "global" && (
                <img src="/maps/phase2_map_global.png" alt="Global Steel Supply Chain Map" style={{ width: "100%", borderRadius: 8, border: "1px solid #334155" }} />
              )}
              {mapView === "india" && (
                <img src="/maps/phase2_map_local_india.png" alt="India Local Steel Supply Chain Map" style={{ width: "100%", maxWidth: 820, display: "block", margin: "0 auto", borderRadius: 8, border: "1px solid #334155" }} />
              )}
              {mapView === "interactive_global" && (
                <iframe src="/maps/phase2_interactive_world_map.html" title="Interactive Global Supply Chain Map" style={{ width: "100%", height: 640, border: "1px solid #334155", borderRadius: 8, background: "#fff" }} />
              )}
              {mapView === "interactive_india" && (
                <iframe src="/maps/phase2_map_local_india.html" title="Interactive India Supply Chain Map" style={{ width: "100%", height: 640, border: "1px solid #334155", borderRadius: 8, background: "#fff" }} />
              )}
            </section>
          )}

          {activeTab === "simulator" && (
            <section style={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 10, padding: 20 }}>
              <h2 style={{ margin: "0 0 14px", fontSize: 17 }}>Buffer Inventory ROI & Disruption What-If Simulator</h2>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: 18, marginBottom: 22 }}>
                <div>
                  <label style={{ display: "block", fontSize: 13, marginBottom: 6 }}>Extra Buffer Inventory: <b>+{simBufferDays} days</b></label>
                  <input type="range" min={1} max={15} step={1} value={simBufferDays} onChange={(e) => setSimBufferDays(Number(e.target.value))} style={{ width: "100%" }} />
                </div>
                <div>
                  <label style={{ display: "block", fontSize: 13, marginBottom: 6 }}>Simulated Delay Shock: <b>{simDelayShock.toFixed(1)} days</b></label>
                  <input type="range" min={0} max={10} step={0.5} value={simDelayShock} onChange={(e) => setSimDelayShock(Number(e.target.value))} style={{ width: "100%" }} />
                </div>
                <div>
                  <label style={{ display: "block", fontSize: 13, marginBottom: 6 }}>Plant Capacity: <b>{simPlantCapacity.toFixed(1)} MTPA</b></label>
                  <input type="range" min={1} max={15} step={0.5} value={simPlantCapacity} onChange={(e) => setSimPlantCapacity(Number(e.target.value))} style={{ width: "100%" }} />
                </div>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))", gap: 12 }}>
                {[
                  { label: "Baseline 72h Prob", val: `${(whatIf.baseProb * 100).toFixed(1)}%` },
                  { label: "Buffered 72h Prob", val: `${(whatIf.bufferedProb * 100).toFixed(1)}%` },
                  { label: "Protected Margin", val: `₹${whatIf.protectedMargin.toFixed(3)} Cr` },
                  { label: "Buffer Holding Cost", val: `₹${whatIf.holdingCost.toFixed(4)} Cr` },
                  { label: "Simulated Net ROI", val: `₹${whatIf.netRoi.toFixed(3)} Cr` },
                ].map((c) => (
                  <div key={c.label} style={{ background: "#0f172a", border: "1px solid #334155", borderRadius: 8, padding: 14 }}>
                    <div style={{ fontSize: 11, color: "#94a3b8", textTransform: "uppercase" }}>{c.label}</div>
                    <div style={{ fontSize: 20, fontWeight: 700, marginTop: 6 }}>{c.val}</div>
                  </div>
                ))}
              </div>
            </section>
          )}
        </>
      ) : null}
    </main>
  );
}
