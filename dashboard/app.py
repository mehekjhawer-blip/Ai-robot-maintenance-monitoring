"""Maintenance robot dashboard. Run with: streamlit run dashboard/app.py"""

import time
from datetime import timedelta
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_autorefresh import st_autorefresh

try:
    from .analysis import METRICS, statistics
    from .csv_adapter import CsvDataError, load_csv
    from .ros_adapter import RosTelemetryBridge
except ImportError:  # Streamlit executes this file as a top-level script.
    from analysis import METRICS, statistics
    from csv_adapter import CsvDataError, load_csv
    from ros_adapter import RosTelemetryBridge


ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "data" / "maintenance_data.csv"
st.set_page_config(page_title="Robot Maintenance Monitor", page_icon="⚙", layout="wide")


@st.cache_resource
def get_ros_bridge():
    bridge = RosTelemetryBridge()
    bridge.start()
    return bridge


def readings_frame(readings):
    return pd.DataFrame([reading.__dict__ for reading in readings]).sort_values("timestamp")


def render_chart(frame, title, fields, labels, time_window):
    filtered = frame
    if time_window != "All available":
        duration = {"5 minutes": 5, "15 minutes": 15, "1 hour": 60}[time_window]
        filtered = frame[frame.timestamp >= frame.timestamp.max() - timedelta(minutes=duration)]
    fig = px.line(
        filtered,
        x="timestamp",
        y=fields,
        labels=labels,
        title=title,
        render_mode="svg",
    )
    fig.update_layout(
        template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=12, r=12, t=48, b=12), legend_title_text="",
    )
    st.plotly_chart(fig, width="stretch")


def metric_card(label, value, unit, status=None):
    suffix = f" {unit}" if unit else ""
    st.metric(label, f"{value:.2f}{suffix}" if value is not None else "—", delta=status)


def main():
    st.markdown(
        """
        <style>
        .dashboard-heading {
            display: flex;
            align-items: center;
            gap: 0.9rem;
            margin: 0 0 0.2rem;
        }
        .dashboard-heading__accent {
            width: 4px;
            height: 2.6rem;
            flex: 0 0 4px;
            border-radius: 4px;
            background: #68DDB3;
        }
        .dashboard-heading h1 {
            margin: 0;
            color: #F2F5F7;
            font-family: Inter, "Segoe UI", Roboto, system-ui, sans-serif;
            font-size: clamp(2.15rem, 3.6vw, 2.75rem);
            font-weight: 700;
            letter-spacing: -0.045em;
            line-height: 1.12;
        }
        .dashboard-subtitle {
            margin: 0.35rem 0 1.5rem;
            color: #98A4AF;
            font-size: 0.98rem;
            letter-spacing: 0.01em;
        }
        @media (max-width: 600px) {
            .dashboard-heading h1 { font-size: 2rem; }
            .dashboard-heading__accent { height: 2.25rem; }
        }
        </style>
        <div class="dashboard-heading">
            <span class="dashboard-heading__accent" aria-hidden="true"></span>
            <h1>Robot Maintenance Monitor</h1>
        </div>
        <p class="dashboard-subtitle">ROS 2 telemetry for the simulated maintenance robot</p>
        """,
        unsafe_allow_html=True,
    )
    bridge = get_ros_bridge()
    connected, live_readings, bridge_error, ai_assessment = bridge.snapshot()

    if "source" not in st.session_state:
        st.session_state.source = "live" if connected else "disconnected"

    if st.session_state.source == "live" and not connected:
        st.session_state.source = "disconnected"

    if st.session_state.source == "disconnected":
        st_autorefresh(interval=2000, key="connection_check")
        if connected:
            st.session_state.source = "live"
            st.rerun()
        st.error("ROS 2 Disconnected" + (f" · {bridge_error}" if bridge_error else ""))
        left, right = st.columns(2)
        if left.button("Retry Connection", type="primary", width="stretch"):
            bridge.start()
            st.session_state.source = "retrying"
            st.session_state.retry_started = time.time()
            st.rerun()
        if right.button("Use Historical CSV", width="stretch"):
            try:
                st.session_state.csv_readings = load_csv(CSV_PATH)
                st.session_state.source = "historical"
                st.rerun()
            except CsvDataError as exc:
                st.error(str(exc))
        return

    if st.session_state.source == "retrying":
        if connected:
            st.session_state.source = "live"
            st.rerun()
        if time.time() - st.session_state.get("retry_started", 0) > 6:
            st.session_state.source = "disconnected"
            st.rerun()
        st.info("Attempting to connect to ROS 2 telemetry…")
        left, right = st.columns(2)
        if left.button("Retry Connection", type="primary", width="stretch"):
            bridge.start()
            st.session_state.retry_started = time.time()
            st.rerun()
        if right.button("Use Historical CSV", width="stretch"):
            try:
                st.session_state.csv_readings = load_csv(CSV_PATH)
                st.session_state.source = "historical"
                st.rerun()
            except CsvDataError as exc:
                st.error(str(exc))
        st_autorefresh(interval=2000, key="retry_refresh")
        return

    historical = st.session_state.source == "historical"
    if historical:
        readings = st.session_state.csv_readings
        st.warning("Historical Data · Loaded from data/maintenance_data.csv")
    else:
        readings = live_readings
        st.success("ROS 2 Connected · Live telemetry")
        st.caption(f"Last update: {readings[-1].timestamp.astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')}" if readings else "Waiting for the first complete telemetry sample…")

    if not readings:
        st.info("Waiting for readings from /odom and the maintenance sensor topics.")
        st.button("Retry Connection", on_click=lambda: st.rerun())
        st.button("Use Historical CSV", on_click=lambda: st.session_state.update(source="historical"))
        return

    frame = readings_frame(readings)
    nav = st.radio(
        "Section",
        ["Overview", "AI Health", "Sensor Trends", "Maintenance Analysis"],
        horizontal=True,
        label_visibility="collapsed",
    )
    if nav == "Overview":
        latest = readings[-1]
        st.markdown("### Current telemetry")
        metric_columns = st.columns(6)
        metrics = [
            ("Battery voltage", latest.battery_voltage, "V"),
            ("Battery SOC", latest.battery_soc, "%"),
            ("Motor current", latest.motor_current, "A"),
            ("Motor temperature", latest.motor_temperature, "°C"),
            ("Linear speed", latest.linear_speed, "m/s"),
            ("Angular speed", latest.angular_speed, "rad/s"),
        ]
        for column, (label, value, unit) in zip(metric_columns, metrics):
            with column:
                metric_card(label, value, unit)
        time_window = st.selectbox("Chart range", ["5 minutes", "15 minutes", "1 hour", "All available"], index=3, key="overview_range")
        left, right = st.columns(2)
        with left:
            render_chart(frame, "Motor temperature", ["motor_temperature"], {"motor_temperature": "°C"}, time_window)
            render_chart(frame, "Battery voltage", ["battery_voltage"], {"battery_voltage": "V"}, time_window)
        with right:
            render_chart(frame, "Motor current", ["motor_current"], {"motor_current": "A"}, time_window)
            render_chart(frame, "Robot motion", ["linear_speed", "angular_speed"], {"linear_speed": "Linear speed (m/s)", "angular_speed": "Angular speed (rad/s)"}, time_window)
        render_chart(frame, "Battery state of charge", ["battery_soc"], {"battery_soc": "%"}, time_window)
    elif nav == "AI Health":
        st.markdown("### AI Health Monitoring")
        st.caption(
            "Live machine-learning condition assessment from the "
            "Random Forest classifier and Isolation Forest anomaly detector."
        )

        status = (ai_assessment.status or "NO DATA").upper()
        conf = (ai_assessment.confidence or 0.0) * 100.0
        anomaly = (ai_assessment.anomaly_score or 0.0) * 100.0

        # ---------- Status cards ----------
        status_styles = {
            "NORMAL": {
                "icon": "✓",
                "color": "#35d07f",
                "bg": "rgba(53, 208, 127, 0.14)",
                "description": "Robot operating normally",
            },
            "WARNING": {
                "icon": "⚠",
                "color": "#ffb84d",
                "bg": "rgba(255, 184, 77, 0.14)",
                "description": "Abnormal behaviour detected",
            },
            "CRITICAL": {
                "icon": "!",
                "color": "#ff5c5c",
                "bg": "rgba(255, 92, 92, 0.14)",
                "description": "Immediate maintenance required",
            },
        }

        cols = st.columns(3)

        for col, stage in zip(cols, ["NORMAL", "WARNING", "CRITICAL"]):
            cfg = status_styles[stage]
            active = status == stage

            border = f"2px solid {cfg['color']}" if active else "1px solid #303840"
            opacity = "1" if active else "0.38"
            shadow = f"0 0 24px {cfg['color']}35" if active else "none"
            badge = "CURRENT STATE" if active else "STAGE"

            with col:
                st.html(
                    f"""
                    <div style="
                        padding: 1.5rem;
                        border-radius: 14px;
                        border: {border};
                        background: {cfg['bg']};
                        opacity: {opacity};
                        box-shadow: {shadow};
                        min-height: 180px;
                        text-align: center;
                    ">
                        <div style="
                            font-size: 0.72rem;
                            letter-spacing: 0.12em;
                            color: #9ca8b3;
                            margin-bottom: 0.5rem;
                        ">
                            {badge}
                        </div>

                        <div style="
                            color: {cfg['color']};
                            font-size: 2.2rem;
                            font-weight: 800;
                            line-height: 1;
                        ">
                            {cfg['icon']}
                        </div>

                        <div style="
                            color: {cfg['color']};
                            font-size: 1.5rem;
                            font-weight: 800;
                            margin-top: 0.6rem;
                        ">
                            {stage}
                        </div>

                        <div style="
                            color: #aeb8c2;
                            font-size: 0.85rem;
                            margin-top: 0.55rem;
                        ">
                            {cfg['description']}
                        </div>
                    </div>
                    """
                )

        st.markdown("")

        if status == "NORMAL":
            st.success(f"### ✓ Current AI state: NORMAL")
        elif status == "WARNING":
            st.warning(f"### ⚠ Current AI state: WARNING")
        elif status == "CRITICAL":
            st.error(f"### ⛔ Current AI state: CRITICAL")
        else:
            st.info("### Waiting for AI inference...")

        # ---------- AI metrics ----------
        c1, c2, c3 = st.columns(3)

        with c1:
            st.metric("AI confidence", f"{conf:.1f}%")

        with c2:
            st.metric("Anomaly score", f"{anomaly:.1f}%")

        with c3:
            st.metric("Condition", status)

        st.markdown("#### Model confidence")
        st.progress(min(max(conf / 100.0, 0.0), 1.0))

        st.divider()

        # ---------- Diagnosis ----------
        left, right = st.columns(2)

        with left:
            st.markdown("#### Diagnostic reason")
            st.info(ai_assessment.reason or "Waiting for diagnostic information…")

        with right:
            st.markdown("#### Recommended action")

            recommendation = (
                ai_assessment.recommendation
                or "Waiting for maintenance recommendation…"
            )

            if status == "CRITICAL":
                st.error(recommendation)
            elif status == "WARNING":
                st.warning(recommendation)
            else:
                st.success(recommendation)

        st.divider()

        st.markdown("#### Condition stages")

        st.markdown(
            """
            **NORMAL** — sensor behaviour is within the model's learned healthy operating region.

            **WARNING** — abnormal behaviour is developing and the system should be inspected.

            **CRITICAL** — the model detects a severe condition requiring immediate maintenance attention.
            """
        )

    elif nav == "Sensor Trends":
        st.markdown("### Sensor trends")
        time_window = st.selectbox("Time range", ["5 minutes", "15 minutes", "1 hour", "All available"], index=3)
        metric = st.selectbox("Parameter", ["Motor temperature", "Motor current", "Battery voltage", "Battery SOC", "Linear speed", "Angular speed"])
        field, unit = {
            "Motor temperature": ("motor_temperature", "°C"), "Motor current": ("motor_current", "A"),
            "Battery voltage": ("battery_voltage", "V"), "Battery SOC": ("battery_soc", "%"),
            "Linear speed": ("linear_speed", "m/s"), "Angular speed": ("angular_speed", "rad/s"),
        }[metric]
        render_chart(frame, metric, [field], {field: unit}, time_window)
        st.caption(f"{len(frame):,} telemetry samples")
    else:
        st.markdown("### Descriptive maintenance statistics")
        st.caption("Statistics summarize the currently selected data source and available time span.")
        for label, (field, unit) in METRICS.items():
            stats = statistics(readings, field)
            st.markdown(f"#### {label}")
            columns = st.columns(4)
            for column, (name, value) in zip(columns, stats.items() if stats else []):
                with column:
                    metric_card(name, value, unit)
        st.divider()
        st.markdown("#### AI condition assessment")
        if ai_assessment.status:
            status = ai_assessment.status
            conf = (ai_assessment.confidence or 0.0) * 100.0
            anomaly = (ai_assessment.anomaly_score or 0.0) * 100.0
            if status == "NORMAL":
                st.success(f"**{status}** · model confidence {conf:.1f}%")
            elif status == "WARNING":
                st.warning(f"**{status}** · model confidence {conf:.1f}%")
            else:
                st.error(f"**{status}** · model confidence {conf:.1f}%")
            c1, c2 = st.columns(2)
            with c1:
                st.metric("Anomaly score", f"{anomaly:.1f}%")
            with c2:
                st.metric("AI confidence", f"{conf:.1f}%")
            st.info(f"**Reason:** {ai_assessment.reason or '—'}")
            st.caption(f"**Recommendation:** {ai_assessment.recommendation or '—'}")
        else:
            st.info("Waiting for the live AI inference node…")
            st.caption("Start `python3 ai/live_inference.py` after the ROS 2 workspace is sourced.")

    if not historical:
        st.caption("Live view refreshes every 2 seconds.")
        st_autorefresh(interval=2000, key="live_refresh")
    else:
        if st.button("Return to ROS 2 Live", width="content"):
            st.session_state.source = "live" if connected else "disconnected"
            st.rerun()


main()
