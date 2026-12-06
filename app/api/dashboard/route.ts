import { NextRequest, NextResponse } from "next/server";
import { getSql } from "@/lib/db";

export const dynamic = "force-dynamic";

export async function GET(req: NextRequest) {
  try {
    const sql = getSql();
    const sp = req.nextUrl.searchParams;
    const country = sp.get("country") || "";
    const tier = sp.get("tier") || "";
    const commodity = sp.get("commodity") || "";
    const focalOnly = sp.get("focalOnly") === "true";
    const minProb = Number.parseFloat(sp.get("minProb") || "0") || 0;

    const [plantStats] = await sql`
      SELECT
        COUNT(*)::int AS total_nodes,
        COUNT(*) FILTER (WHERE is_focal_network = true)::int AS focal_nodes,
        COALESCE(ROUND(SUM(capacity_mtpa)::numeric, 2), 0)::float8 AS total_capacity_mtpa
      FROM dim_plants
      WHERE (${country} = '' OR country = ${country})
        AND (${tier} = '' OR supply_chain_tier = ${tier})
        AND (${!focalOnly} OR is_focal_network = true)
    `;

    const [riskStats] = await sql`
      SELECT
        COUNT(*)::int AS live_events,
        COALESCE(ROUND(AVG(r.pred_disruption_prob_72h)::numeric, 4), 0)::float8 AS avg_disruption_prob,
        COALESCE(ROUND(SUM(r.margin_at_risk_cr)::numeric, 3), 0)::float8 AS total_margin_at_risk_cr,
        COALESCE(ROUND(AVG(r.pred_fuel_penalty_kg_t)::numeric, 2), 0)::float8 AS avg_fuel_penalty_kg_t
      FROM fact_live_risk r
      JOIN dim_plants p ON p.uid = r.uid
      WHERE (${country} = '' OR p.country = ${country})
        AND (${tier} = '' OR p.supply_chain_tier = ${tier})
        AND (${commodity} = '' OR r.commodity = ${commodity})
        AND (${!focalOnly} OR p.is_focal_network = true)
        AND r.pred_disruption_prob_72h >= ${minProb}
    `;

    const [roiStats] = await sql`
      SELECT
        COALESCE(ROUND(SUM(b.protected_margin_cr)::numeric, 3), 0)::float8 AS total_protected_margin_cr,
        COALESCE(ROUND(SUM(b.holding_cost_cr)::numeric, 3), 0)::float8 AS total_holding_cost_cr,
        COALESCE(ROUND(SUM(b.net_roi_cr)::numeric, 3), 0)::float8 AS total_net_roi_cr
      FROM fact_buffer_roi b
      JOIN dim_plants p ON p.uid = b.uid
      WHERE (${country} = '' OR p.country = ${country})
        AND (${tier} = '' OR p.supply_chain_tier = ${tier})
        AND (${!focalOnly} OR p.is_focal_network = true)
        AND b.baseline_prob_72h >= ${minProb}
    `;

    const topAtRiskPlants = await sql`
      SELECT
        r.uid,
        p.city,
        p.country,
        COUNT(*)::int AS event_count,
        ROUND(AVG(r.pred_disruption_prob_72h)::numeric, 4)::float8 AS avg_prob,
        ROUND(SUM(r.margin_at_risk_cr)::numeric, 3)::float8 AS total_risk_cr
      FROM fact_live_risk r
      JOIN dim_plants p ON p.uid = r.uid
      WHERE (${country} = '' OR p.country = ${country})
        AND (${tier} = '' OR p.supply_chain_tier = ${tier})
        AND (${commodity} = '' OR r.commodity = ${commodity})
        AND (${!focalOnly} OR p.is_focal_network = true)
        AND r.pred_disruption_prob_72h >= ${minProb}
      GROUP BY r.uid, p.city, p.country
      ORDER BY total_risk_cr DESC
      LIMIT 8
    `;

    const tierBreakdown = await sql`
      SELECT
        supply_chain_tier AS tier,
        COUNT(*)::int AS node_count,
        ROUND(SUM(capacity_mtpa)::numeric, 1)::float8 AS capacity_mtpa
      FROM dim_plants
      WHERE (${country} = '' OR country = ${country})
        AND (${!focalOnly} OR is_focal_network = true)
      GROUP BY supply_chain_tier
      ORDER BY node_count DESC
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
        r.moisture_pct,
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
      WHERE (${country} = '' OR p.country = ${country})
        AND (${tier} = '' OR p.supply_chain_tier = ${tier})
        AND (${commodity} = '' OR r.commodity = ${commodity})
        AND (${!focalOnly} OR p.is_focal_network = true)
        AND r.pred_disruption_prob_72h >= ${minProb}
      ORDER BY r.id DESC
      LIMIT 30
    `;

    const countriesRes = await sql`SELECT DISTINCT country FROM dim_plants WHERE country <> '' ORDER BY country`;
    const tiersRes = await sql`SELECT DISTINCT supply_chain_tier FROM dim_plants WHERE supply_chain_tier <> '' ORDER BY supply_chain_tier`;
    const commoditiesRes = await sql`SELECT DISTINCT commodity FROM fact_live_risk WHERE commodity <> '' ORDER BY commodity`;

    return NextResponse.json({
      kpis: { ...plantStats, ...riskStats, ...roiStats },
      topAtRiskPlants,
      tierBreakdown,
      trendSeries: [...recentEvents].reverse(),
      recentEvents,
      filters: {
        countries: countriesRes.map((r) => r.country),
        tiers: tiersRes.map((r) => r.supply_chain_tier),
        commodities: commoditiesRes.map((r) => r.commodity),
      },
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : "Unknown database error";
    return NextResponse.json({ error: message }, { status: 500 });
  }
}
