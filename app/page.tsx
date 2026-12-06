"use client";

import { useCallback, useEffect, useState } from "react";

type Kpis = {
  total_nodes: number;
  focal_nodes: number;
  total_capacity_mtpa: number;
  live_events: number;
  avg_disruption_prob: number;
  total_margin_at_risk_cr: number;
  avg_fuel_penalty_kg_t: number;
  total_protected_margin_cr: number;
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
  buffer_days_remaining: number;
  pred_disruption_prob_72h: number;
  pred_fuel_penalty_kg_t: number;
  margin_at_risk_cr: number;
  net_roi_cr: number | null;
};

export default function DashboardPage() {
  const [kpis, setKpis] = useState<Kpis | null>(null);
  const [events, setEvents] = useState<EventRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [ticking, setTicking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchDashboard = useCallback(async () => {
    try {
      const res = await fetch("/api/dashboard", { cache: "no-store" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Failed to fetch dashboard");
      setKpis(data.kpis);
      setEvents(data.recentEvents || []);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error loading dashboard");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchDashboard();
  }, [fetchDashboard]);

  const handleSimulateTick = async () => {
    setTicking(true);
    try {
      const res = await fetch("/api/stream-tick", { method: "POST" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Tick failed");
      await fetchDashboard();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Stream tick error");
    } finally {
      setTicking(false);
    }
  };

  return (
    <main style={{ maxWidth: 1180, margin: "0 auto", padding: "32px 20px" }}>
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 16, marginBottom: 24 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 26, fontWeight: 700 }}>Global Steel Supply Chain Digital Twin</h1>
          <p style={{ margin: "6px 0 0", color: "#94a3b8", fontSize: 14 }}>
            Focal Steel Network • Lakebase Postgres (Neon) Live Telemetry & +5d Buffer ROI
          </p>
        </div>
        <button
          onClick={handleSimulateTick}
          disabled={ticking}
          style={{
            background: ticking ? "#475569" : "#0284c7",
            color: "#fff",
            border: "none",
            borderRadius: 8,
            padding: "10px 18px",
            fontWeight: 600,
            cursor: ticking ? "not-allowed" : "pointer",
          }}
        >
          {ticking ? "Scoring Event..." : "Simulate Live Telemetry Tick"}
        </button>
      </header>

      {error && (
        <div style={{ background: "#7f1d1d", color: "#fecaca", padding: 12, borderRadius: 8, marginBottom: 20 }}>
          {error}
        </div>
      )}

      {loading && !kpis ? (
        <p style={{ color: "#94a3b8" }}>Loading live supply chain metrics...</p>
      ) : kpis ? (
        <>
          <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 14, marginBottom: 28 }}>
            {[
              { label: "Monitored Nodes", value: kpis.total_nodes.toLocaleString() },
              { label: "Live Scored Events", value: kpis.live_events.toLocaleString() },
              { label: "Avg 72h Disruption Prob", value: `${(kpis.avg_disruption_prob * 100).toFixed(2)}%` },
              { label: "Margin at Risk (Cr)", value: `₹${kpis.total_margin_at_risk_cr.toFixed(2)}` },
              { label: "Net +5d Buffer ROI (Cr)", value: `₹${kpis.total_net_roi_cr.toFixed(2)}` },
            ].map((card) => (
              <div key={card.label} style={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 10, padding: 16 }}>
                <div style={{ fontSize: 12, color: "#94a3b8", textTransform: "uppercase", letterSpacing: 0.5 }}>{card.label}</div>
                <div style={{ fontSize: 24, fontWeight: 700, marginTop: 6 }}>{card.value}</div>
              </div>
            ))}
          </section>

          <section style={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 10, padding: 16, overflowX: "auto" }}>
            <h2 style={{ margin: "0 0 14px", fontSize: 17 }}>Recent Live Risk & Buffer ROI Events</h2>
            {events.length === 0 ? (
              <p style={{ color: "#94a3b8", margin: 0 }}>No live events yet. Click &ldquo;Simulate Live Telemetry Tick&rdquo; to score an event.</p>
            ) : (
              <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
                <thead>
                  <tr style={{ textAlign: "left", borderBottom: "1px solid #334155", color: "#94a3b8" }}>
                    <th style={{ padding: "8px 10px" }}>Plant</th>
                    <th style={{ padding: "8px 10px" }}>Location</th>
                    <th style={{ padding: "8px 10px" }}>Day</th>
                    <th style={{ padding: "8px 10px" }}>Delay (d)</th>
                    <th style={{ padding: "8px 10px" }}>72h Prob</th>
                    <th style={{ padding: "8px 10px" }}>Risk (Cr)</th>
                    <th style={{ padding: "8px 10px" }}>+5d ROI (Cr)</th>
                  </tr>
                </thead>
                <tbody>
                  {events.map((ev) => (
                    <tr key={ev.id} style={{ borderBottom: "1px solid #1e293b" }}>
                      <td style={{ padding: "8px 10px", fontWeight: 600 }}>{ev.uid}</td>
                      <td style={{ padding: "8px 10px" }}>{ev.city}, {ev.country}</td>
                      <td style={{ padding: "8px 10px" }}>{ev.sim_day}</td>
                      <td style={{ padding: "8px 10px" }}>{ev.delay_days.toFixed(2)}</td>
                      <td style={{ padding: "8px 10px" }}>{(ev.pred_disruption_prob_72h * 100).toFixed(1)}%</td>
                      <td style={{ padding: "8px 10px" }}>{ev.margin_at_risk_cr.toFixed(3)}</td>
                      <td style={{ padding: "8px 10px", color: (ev.net_roi_cr ?? 0) >= 0 ? "#4ade80" : "#f87171" }}>
                        {(ev.net_roi_cr ?? 0).toFixed(4)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        </>
      ) : null}
    </main>
  );
}
