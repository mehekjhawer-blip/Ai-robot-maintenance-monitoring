"""
Generate labelled synthetic maintenance sessions from healthy telemetry.

IMPORTANT:
The uploaded/source CSV contains healthy telemetry only. We therefore do NOT
pretend its rows are WARNING/CRITICAL. Instead, this script creates complete
time-series sessions and injects physically motivated faults with a staged
NORMAL -> WARNING -> CRITICAL progression.
"""
from __future__ import annotations
import argparse, os
import numpy as np
import pandas as pd

FAULTS = ["overcurrent", "overheat", "battery_sag", "combined"]

def inject_fault(session, fault, severity, rng):
    x = session.copy()
    n = len(x)
    p = np.linspace(0, 1, n)

    # Deliberately create a clear but gradual fault signature. The original
    # healthy data has current/temperature variation, so the fault magnitudes
    # are chosen above that healthy envelope.
    if fault in ("overcurrent", "combined"):
        mult = 1.0 + severity * (1.0 + 0.4*p)
        x["motor_current"] = x["motor_current"] * mult + severity * 1.0
        x["motor_current"] += rng.normal(0, 0.08, n)

    if fault in ("overheat", "combined"):
        ramp = severity * (12.0 + 35.0*p)
        x["motor_temperature"] += ramp
        x["motor_temperature"] += np.cumsum(rng.normal(0, 0.02, n))

    if fault in ("battery_sag", "combined"):
        sag = severity * (0.8 + 3.5*p)
        x["battery_voltage"] -= sag
        x["battery_soc"] -= severity * (5.0 + 20.0*p)

    x["motor_current"] = x["motor_current"].clip(0, 15)
    x["motor_temperature"] = x["motor_temperature"].clip(28, 120)
    x["battery_voltage"] = x["battery_voltage"].clip(18, 24)
    x["battery_soc"] = x["battery_soc"].clip(0, 100)
    return x

def make_session(base, fault, rng, session_id):
    n = len(base)
    # 55% normal, then warning, then critical. These are fault *stages*.
    a, b = int(.55*n), int(.78*n)
    x = base.copy().reset_index(drop=True)
    x["session_id"] = session_id
    x["label"] = "NORMAL"
    x["fault"] = "none"

    warning = x.index >= a
    critical = x.index >= b
    x.loc[warning, "label"] = "WARNING"
    x.loc[critical, "label"] = "CRITICAL"
    x.loc[warning, "fault"] = fault
    x.loc[critical, "fault"] = fault

    # Apply the fault separately by stage so the transition is visible.
    if a < n:
        w = inject_fault(x.loc[a:].copy(), fault, 1.0, rng)
        x.loc[a:, ["motor_current","motor_temperature","battery_voltage","battery_soc"]] = \
            w[["motor_current","motor_temperature","battery_voltage","battery_soc"]].values
    if b < n:
        c = inject_fault(x.loc[b:].copy(), fault, 2.2, rng)
        x.loc[b:, ["motor_current","motor_temperature","battery_voltage","battery_soc"]] = \
            c[["motor_current","motor_temperature","battery_voltage","battery_soc"]].values

    # New synthetic session clock.
    start = float(base["timestamp"].iloc[0])
    x["timestamp"] = start + np.arange(n) * 0.2
    return x

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data/maintenance_data.csv")
    ap.add_argument("--output", default="ai/data/training_sessions.csv")
    ap.add_argument("--sessions", type=int, default=80)
    ap.add_argument("--length", type=int, default=300)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    rng = np.random.default_rng(args.seed)
    clean = pd.read_csv(args.input).sort_values("timestamp").reset_index(drop=True)
    clean = clean.drop_duplicates("timestamp")
    needed = ["timestamp","linear_speed","angular_speed","motor_current",
              "motor_temperature","battery_voltage","battery_soc"]
    clean = clean[needed].dropna()
    # Use the early, demonstrably healthy operating region as the reference.
    # Later rows in the provided CSV contain deliberate/accumulated degradation.
    clean = clean.iloc[:min(len(clean), 1500)].copy()

    sessions = []
    max_start = len(clean) - args.length
    if max_start <= 0:
        raise ValueError("Not enough clean rows for the requested session length.")

    for i in range(args.sessions):
        start = int(rng.integers(0, max_start))
        base = clean.iloc[start:start+args.length].copy()
        fault = FAULTS[i % len(FAULTS)]
        sessions.append(make_session(base, fault, rng, f"s{i:03d}"))

    # Add healthy-only sessions so NORMAL isn't represented only by pre-fault rows.
    for j in range(max(5, args.sessions//10)):
        start = int(rng.integers(0, max_start))
        base = clean.iloc[start:start+args.length].copy()
        base["session_id"] = f"healthy_{j:03d}"
        base["label"] = "NORMAL"
        base["fault"] = "none"
        base["timestamp"] = float(base["timestamp"].iloc[0]) + np.arange(len(base))*0.2
        sessions.append(base)

    out = pd.concat(sessions, ignore_index=True)
    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    out.to_csv(args.output, index=False)
    print(f"Wrote {len(out):,} rows / {out.session_id.nunique()} sessions -> {args.output}")
    print(out.groupby(["label","fault"]).size())

if __name__ == "__main__":
    main()
