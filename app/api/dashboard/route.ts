import { NextResponse } from "next/server";
import { getSql } from "@/lib/db";

export const dynamic = "force-dynamic";

export async function GET() {
  try {
    const sql = getSql();

    const [plantStats] = await sql`
      SELECT
        COUNT(*)::int AS total_nodes,
        COUNT(*) FILTER (WHERE is_focal_network = true)::int AS focal_nodes,
        COALESCE(ROUND(SUM(capacity_mtpa)::numeric, 2), 0)::float8 AS total_capacity_mtpa
      FROM dim_plants
    `;

    const [riskStats] = await sql`
      SELECT
        COUNT(*)::int AS live_events,
        COALESCE(ROUND(AVG(pred_disruption_prob_72h)::numeric, 4), 0)::float8 AS avg_disruption_prob,
        COALESCE(ROUND(SUM(margin_at_risk_cr)::numeric, 3), 0)::float8 AS total_margin_at_risk_cr,
        COALESCE(ROUND(AVG(pred_fuel_penalty_kg_t)::numeric, 2), 0)::float8 AS avg_fuel_penalty_kg_t
      FROM fact_live_risk
    `;

    const [roiStats] = await sql`
      SELECT
        COALESCE(ROUND(SUM(protected_margin_cr)::numeric, 3), 0)::float8 AS total_protected_margin_cr,
        COALESCE(ROUND(SUM(net_roi_cr)::numeric, 3), 0)::float8 AS total_net_roi_cr
      FROM fact_buffer_roi
    `;

    const recentEvents = await sql`
      SELECT
        r.id,
        r.event_ts,
        r.sim_day,
        r.uid,
        p.city,
        p.country,
        p.supply_chain_tier,
        r.src_uid,
        r.commodity,
        r.delay_days,
        r.buffer_days_remaining,
        r.pred_disruption_prob_72h,
        r.pred_fuel_penalty_kg_t,
        r.margin_at_risk_cr,
        b.net_roi_cr
      FROM fact_live_risk r
      JOIN dim_plants p ON p.uid = r.uid
      LEFT JOIN LATERAL (
        SELECT net_roi_cr
        FROM fact_buffer_roi b2
        WHERE b2.uid = r.uid AND b2.sim_day = r.sim_day
        ORDER BY b2.id DESC
        LIMIT 1
      ) b ON true
      ORDER BY r.id DESC
      LIMIT 25
    `;

    return NextResponse.json({
      kpis: { ...plantStats, ...riskStats, ...roiStats },
      recentEvents,
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : "Unknown database error";
    return NextResponse.json({ error: message }, { status: 500 });
  }
}
