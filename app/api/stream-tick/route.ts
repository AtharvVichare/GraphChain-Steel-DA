import { NextRequest, NextResponse } from "next/server";
import { getSql } from "@/lib/db";

export const dynamic = "force-dynamic";

const BUFFER_ADD_DAYS = 5.0;
const DAILY_HOLDING_COST_CR_PER_MTPA = 0.00018;

function authorize(req: NextRequest): boolean {
  const secret = process.env.CRON_SECRET;
  if (!secret) return true;
  const authHeader = req.headers.get("authorization");
  const querySecret = req.nextUrl.searchParams.get("secret");
  return authHeader === `Bearer ${secret}` || querySecret === secret;
}

async function publishToQStash(payload: Record<string, unknown>): Promise<boolean> {
  const token = process.env.QSTASH_TOKEN;
  const targetUrl =
    process.env.QSTASH_TARGET_URL ||
    (process.env.VERCEL_URL ? `https://${process.env.VERCEL_URL}/api/dashboard` : "");
  if (!token || !targetUrl) return false;

  const baseUrl = (process.env.QSTASH_URL || "https://qstash.upstash.io").replace(/\/+$/, "");
  try {
    const res = await fetch(`${baseUrl}/v2/publish/${encodeURIComponent(targetUrl)}`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });
    return res.ok;
  } catch {
    return false;
  }
}

async function handleStreamTick(req: NextRequest) {
  if (!authorize(req)) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  try {
    const sql = getSql();
    const plants = await sql`
      SELECT uid, city, country, capacity_mtpa, hourly_margin_cr
      FROM dim_plants
      WHERE is_focal_network = true OR supply_chain_tier = 'Tier-2 Midstream (Crude Steel)'
      ORDER BY is_focal_network DESC, pagerank_score DESC
      LIMIT 12
    `;

    if (plants.length === 0) {
      return NextResponse.json({ error: "dim_plants is empty. Run seed script first." }, { status: 400 });
    }

    const body = req.method === "POST" ? await req.json().catch(() => ({})) : {};
    const shockParam = req.nextUrl.searchParams.get("shock");
    const isShock = shockParam === "1" || shockParam === "true" || Boolean(body.shock);

    const target =
      (body.uid && plants.find((p) => p.uid === body.uid)) ||
      plants[Math.floor(Math.random() * plants.length)];

    const simDay = Number.isFinite(Number(body.sim_day))
      ? Number(body.sim_day)
      : Math.floor(Math.random() * 365) + 1;
    const isMonsoon = isShock || (simDay >= 150 && simDay <= 270);

    let delayDays = Math.random() * 4.0 + (isMonsoon ? 1.5 : 0.2);
    let moisturePct = 5.0 + Math.random() * 4.5 + (isMonsoon ? 2.2 : 0.0);
    let bufferDays = 3.0 + Math.random() * 6.0;

    if (isShock) {
      delayDays += 4.5;
      moisturePct += 2.5;
      bufferDays = Math.max(0.5, bufferDays - 2.5);
    }

    delayDays = Number(delayDays.toFixed(2));
    moisturePct = Number(moisturePct.toFixed(2));
    bufferDays = Number(bufferDays.toFixed(2));

    const rawRisk = 0.05 + delayDays * 0.045 + Math.max(0, moisturePct - 7.0) * 0.02 - bufferDays * 0.008;
    const baseProb = Number(Math.min(0.95, Math.max(0.02, rawRisk)).toFixed(4));
    const bufferedProb = Number(Math.max(0.01, baseProb * 0.72 - 0.02).toFixed(4));
    const fuelPenalty = Number((Math.max(0, moisturePct - 6.5) * 0.45).toFixed(2));

    const hourlyMargin = Number(target.hourly_margin_cr || 0.05);
    const capMtpa = Number(target.capacity_mtpa || 1.0);
    const marginAtRisk = Number((hourlyMargin * 72 * baseProb).toFixed(4));
    const protectedMargin = Number((hourlyMargin * 72 * Math.max(0, baseProb - bufferedProb)).toFixed(4));
    const holdingCost = Number((capMtpa * DAILY_HOLDING_COST_CR_PER_MTPA * BUFFER_ADD_DAYS).toFixed(4));
    const netRoi = Number((protectedMargin - holdingCost).toFixed(4));

    const [riskRow] = await sql`
      INSERT INTO fact_live_risk (
        sim_day, uid, src_uid, commodity, is_monsoon, delay_days,
        moisture_pct, buffer_days_remaining, pred_disruption_prob_72h,
        pred_fuel_penalty_kg_t, margin_at_risk_cr
      ) VALUES (
        ${simDay}, ${target.uid}, ${"HUB_COAL_AUS"}, ${"Coking Coal"},
        ${isMonsoon}, ${delayDays}, ${moisturePct}, ${bufferDays},
        ${baseProb}, ${fuelPenalty}, ${marginAtRisk}
      )
      RETURNING id, event_ts, uid, sim_day, pred_disruption_prob_72h, pred_fuel_penalty_kg_t, margin_at_risk_cr
    `;

    const [roiRow] = await sql`
      INSERT INTO fact_buffer_roi (
        sim_day, uid, baseline_prob_72h, buffered_prob_72h,
        buffer_added_days, protected_margin_cr, holding_cost_cr, net_roi_cr
      ) VALUES (
        ${simDay}, ${target.uid}, ${baseProb}, ${bufferedProb},
        ${BUFFER_ADD_DAYS}, ${protectedMargin}, ${holdingCost}, ${netRoi}
      )
      RETURNING id, protected_margin_cr, holding_cost_cr, net_roi_cr
    `;

    const qstashPublished = await publishToQStash({
      event: "steel.telemetry.scored",
      shock: isShock,
      risk: riskRow,
      roi: roiRow,
    });

    return NextResponse.json({
      status: "ok",
      shock_injected: isShock,
      qstash_published: qstashPublished,
      risk: riskRow,
      roi: roiRow,
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : "Unknown stream-tick error";
    return NextResponse.json({ error: message }, { status: 500 });
  }
}

export async function POST(req: NextRequest) {
  return handleStreamTick(req);
}

export async function GET(req: NextRequest) {
  return handleStreamTick(req);
}
