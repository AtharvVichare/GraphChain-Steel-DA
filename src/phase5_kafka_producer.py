"""Phase 5: Kafka producer streaming steel supply chain telemetry events.

Run check:
1. Start services: docker compose up -d
2. Run producer:  python src/phase5_kafka_producer.py --interval 2.0 --shock-prob 0.1
"""

import argparse
import json
import time
from pathlib import Path
import numpy as np
import pandas as pd
from confluent_kafka import Producer

BASE_DIR = Path(__file__).resolve().parent.parent
TELEMETRY_PATH = BASE_DIR / "data" / "processed" / "historical_telemetry_365d.csv"


def _delivery_report(err, msg) -> None:
    if err is not None:
        print(f"Delivery failed for {msg.key()}: {err}")


def stream_telemetry(
    bootstrap_servers: str = "localhost:9092",
    topic: str = "steel.telemetry.events",
    interval: float = 2.0,
    shock_prob: float = 0.08,
    max_events: int = 0,
    telemetry_path: Path = TELEMETRY_PATH,
) -> None:
    """Stream telemetry rows with live jitter and optional shock injection to Kafka."""
    if not telemetry_path.exists():
        raise FileNotFoundError(f"Telemetry file not found: {telemetry_path}")

    df = pd.read_csv(telemetry_path)
    producer = Producer({"bootstrap.servers": bootstrap_servers})
    rng = np.random.default_rng(42)

    print(f"Streaming {len(df)} telemetry rows to '{topic}' on {bootstrap_servers} (interval={interval}s)...")
    sent = 0
    try:
        while True:
            for _, row in df.iterrows():
                is_shock = bool(rng.random() < shock_prob)
                delay = max(0.0, float(row["delay_days"]) + float(rng.normal(0.0, 0.25)))
                moisture = max(0.0, float(row["moisture_pct"]) + float(rng.normal(0.0, 0.2)))
                buffer_days = max(0.5, float(row["buffer_days_remaining"]) + float(rng.normal(0.0, 0.3)))
                is_monsoon = int(row["is_monsoon"])

                if is_shock:
                    delay += 4.5
                    moisture += 2.5
                    buffer_days = max(0.5, buffer_days - 2.5)
                    is_monsoon = 1

                payload = {
                    "day": int(row["day"]),
                    "src": str(row["src"]),
                    "dst": str(row["dst"]),
                    "commodity": str(row["commodity"]),
                    "is_monsoon": is_monsoon,
                    "bom_ratio": float(row["bom_ratio"]),
                    "delay_days": round(delay, 3),
                    "moisture_pct": round(moisture, 3),
                    "buffer_days_remaining": round(buffer_days, 3),
                    "shock_injected": is_shock,
                }

                producer.produce(
                    topic=topic,
                    key=payload["dst"].encode("utf-8"),
                    value=json.dumps(payload).encode("utf-8"),
                    callback=_delivery_report,
                )
                producer.poll(0)
                sent += 1
                print(
                    f"[{sent}] Sent day={payload['day']} {payload['src']}->{payload['dst']} "
                    f"(delay={payload['delay_days']}d, shock={is_shock})"
                )

                if max_events > 0 and sent >= max_events:
                    producer.flush(10)
                    return
                time.sleep(interval)
    except KeyboardInterrupt:
        print("\nProducer stopped by user.")
    finally:
        producer.flush(10)


def main() -> None:
    parser = argparse.ArgumentParser(description="Stream steel telemetry events to Kafka.")
    parser.add_argument("--bootstrap-servers", default="localhost:9092")
    parser.add_argument("--topic", default="steel.telemetry.events")
    parser.add_argument("--interval", type=float, default=2.0, help="Seconds between events.")
    parser.add_argument("--shock-prob", type=float, default=0.08, help="Probability of live disruption shock.")
    parser.add_argument("--max-events", type=int, default=0, help="Stop after N events (0 = continuous).")
    args = parser.parse_args()

    stream_telemetry(
        bootstrap_servers=args.bootstrap_servers,
        topic=args.topic,
        interval=args.interval,
        shock_prob=args.shock_prob,
        max_events=args.max_events,
    )


if __name__ == "__main__":
    main()
