"""Command-line entry point.

    python -m analytics_engine check            # run data-quality checks
    python -m analytics_engine train --out out/ # train the satisfaction model

Both commands read the warehouse URL from ``--db-url`` or ``DB_URL``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from analytics_engine.db import get_engine
from analytics_engine.features import build_features, satisfaction_query
from analytics_engine.model import train_satisfaction_model
from analytics_engine.quality import format_report, run_checks, warehouse_checks


def cmd_check(args: argparse.Namespace) -> int:
    with get_engine(args.db_url).connect() as conn:
        results = run_checks(conn, warehouse_checks())
    print(format_report(results))
    return 0 if all(r.passed for r in results) else 1


def cmd_train(args: argparse.Namespace) -> int:
    with get_engine(args.db_url).connect() as conn:
        df = pd.read_sql(text(satisfaction_query()), conn)
    features = build_features(df)
    result = train_satisfaction_model(features.X, features.y, random_state=args.seed)

    metrics = {k: round(float(v), 4) for k, v in result.metrics.items()}
    print(json.dumps({"rows": len(df), **metrics}, indent=2))
    print("\nTop features:")
    print(result.feature_importance.head(5).to_string(index=False))

    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        pd.DataFrame([metrics]).to_csv(out / "satisfaction_model_performance.csv", index=False)
        result.feature_importance.to_csv(out / "satisfaction_feature_importance.csv", index=False)
        print(f"\nWrote metrics to {out}/")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="analytics_engine", description=__doc__.split("\n")[0])
    parser.add_argument("--db-url", help="SQLAlchemy URL (defaults to $DB_URL)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("check", help="run warehouse data-quality checks")
    train = sub.add_parser("train", help="train the customer satisfaction model")
    train.add_argument("--seed", type=int, default=42)
    train.add_argument("--out", help="directory for metric CSVs")

    args = parser.parse_args(argv)
    handlers = {"check": cmd_check, "train": cmd_train}
    return handlers[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
