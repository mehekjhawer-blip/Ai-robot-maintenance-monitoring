# AI maintenance pipeline

## What is implemented

1. `generate_dataset.py` creates labelled time-series sessions from the healthy
   early operating region of `data/maintenance_data.csv`.
2. `features.py` creates sensor trends, rolling statistics and physical ratios.
3. `train_model.py` trains:
   - RandomForest classifier: `NORMAL / WARNING / CRITICAL`
   - IsolationForest anomaly detector trained only on NORMAL training rows
   - session-level train/test split to avoid temporal leakage
4. `live_inference.py` subscribes to ROS 2 telemetry and publishes the AI result.

## Install

```bash
python3 -m pip install -r ai/requirements.txt
```

Source ROS 2 and the workspace before live inference:

```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
```

## Regenerate and train

```bash
python3 ai/generate_dataset.py
python3 ai/train_model.py
```

The trained files are written to `ai/models/`.

## Live inference

Start Gazebo + the existing telemetry nodes first. Then:

```bash
python3 ai/live_inference.py
```

Check:

```bash
ros2 topic echo /maintenance_status
ros2 topic echo /maintenance_confidence
ros2 topic echo /maintenance_anomaly
ros2 topic echo /maintenance_reason
ros2 topic echo /maintenance_recommendation
```

## Dashboard

In another terminal:

```bash
python3 -m pip install -r dashboard/requirements.txt
source /opt/ros/humble/setup.bash
source install/setup.bash
python3 -m streamlit run dashboard/app.py
```

The dashboard now displays the live AI condition, confidence, anomaly flag,
reason, and maintenance recommendation.

## Important dataset note

The source CSV is healthy telemetry only, but the later part of that file
already contains low battery and high temperature because the simulator ran
for a long time. The training generator therefore uses the early healthy
operating region as its NORMAL reference and injects explicit staged faults.
This makes the training labels synthetic, not real-world fault labels.

For a production-quality model, replace those synthetic sessions with labelled
fault experiments or real maintenance/failure data.
