"""
ROS 2 live maintenance AI inference.

Subscribes to existing telemetry topics and publishes:
  /maintenance_status       std_msgs/String
  /maintenance_confidence   std_msgs/Float32
  /maintenance_anomaly      std_msgs/Float32
  /maintenance_reason       std_msgs/String
  /maintenance_recommendation std_msgs/String

Run after sourcing ROS 2/workspace:
  python3 ai/live_inference.py
"""
from __future__ import annotations
import argparse, json, os, threading
from collections import deque
from datetime import datetime, timezone
import joblib, numpy as np, pandas as pd
import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
from std_msgs.msg import Float32, String
from features import make_features, FEATURE_COLUMNS

class MaintenanceAI(Node):
    def __init__(self, model_dir):
        super().__init__("maintenance_ai")
        self.classifier=joblib.load(os.path.join(model_dir,"condition_classifier.joblib"))
        self.anomaly=joblib.load(os.path.join(model_dir,"anomaly_detector.joblib"))
        self.window=25
        self.lock=threading.Lock()
        self.rows=deque(maxlen=100)
        self.values={}
        self.last_time={}

        for topic,key in [
            ("/motor_current","motor_current"),
            ("/motor_temperature","motor_temperature"),
            ("/battery_voltage","battery_voltage"),
            ("/battery_soc","battery_soc")]:
            self.create_subscription(Float32,topic,lambda m,k=key:self.value_cb(k,m.data),10)
        self.create_subscription(Odometry,"/odom",self.odom_cb,10)

        self.status_pub=self.create_publisher(String,"/maintenance_status",10)
        self.conf_pub=self.create_publisher(Float32,"/maintenance_confidence",10)
        self.anom_pub=self.create_publisher(Float32,"/maintenance_anomaly",10)
        self.reason_pub=self.create_publisher(String,"/maintenance_reason",10)
        self.rec_pub=self.create_publisher(String,"/maintenance_recommendation",10)
        self.timer=self.create_timer(0.2,self.infer)
        self.get_logger().info("Maintenance AI inference node started")

    def value_cb(self,key,value):
        self.values[key]=float(value)

    def odom_cb(self,msg):
        v=msg.twist.twist
        self.values["linear_speed"]=float((v.linear.x**2+v.linear.y**2)**0.5)
        self.values["angular_speed"]=float(abs(v.angular.z))

    def infer(self):
        required=["linear_speed","angular_speed","motor_current","motor_temperature","battery_voltage","battery_soc"]
        if not all(k in self.values for k in required): return
        now=self.get_clock().now().nanoseconds/1e9
        row={"timestamp":now,**{k:self.values[k] for k in required}}
        self.rows.append(row)
        if len(self.rows)<self.window: return

        frame=pd.DataFrame(list(self.rows))
        f=make_features(frame,window=self.window).iloc[[-1]]
        X=f[FEATURE_COLUMNS]
        probs=self.classifier.predict_proba(X)[0]
        classes=self.classifier.classes_
        idx=int(np.argmax(probs))
        status=str(classes[idx])
        confidence=float(probs[idx])

        # IsolationForest: +1 normal, -1 anomaly.
        # Publish a simple 0/1 anomaly flag so the dashboard is unambiguous.
        anomaly_score = 1.0 if int(self.anomaly.predict(X)[0]) == -1 else 0.0

        # An anomaly should not silently override a strong CRITICAL classifier.
        if anomaly_score > 0.72 and status=="NORMAL":
            status="WARNING"
            confidence=max(confidence, anomaly_score)
        reason,recommendation=self.explain(status,row,anomaly_score)

        for pub,msg in [
            (self.status_pub,String(data=status)),
            (self.reason_pub,String(data=reason)),
            (self.rec_pub,String(data=recommendation))]:
            pub.publish(msg)
        self.conf_pub.publish(Float32(data=confidence))
        self.anom_pub.publish(Float32(data=anomaly_score))

    def explain(self,status,row,anom):
        if status=="CRITICAL":
            if row["motor_temperature"]>=80:
                return "Motor temperature is critically high","Stop robot and inspect/cool the motor."
            if row["motor_current"]>=10:
                return "Motor current is critically high","Stop robot and inspect motor load, drivetrain, and wiring."
            if row["battery_voltage"]<=20 or row["battery_soc"]<=25:
                return "Battery condition is critical","Stop robot and inspect/recharge the battery."
            return "Multiple telemetry indicators indicate critical condition","Stop operation and inspect the robot."
        if status=="WARNING":
            if row["motor_temperature"]>=50:
                return "Motor temperature is elevated","Reduce load and monitor motor temperature."
            if row["motor_current"]>=6:
                return "Motor current is elevated","Reduce motion/load and inspect drivetrain if persistent."
            if row["battery_voltage"]<=22 or row["battery_soc"]<=50:
                return "Battery condition is declining","Reduce load and monitor battery voltage/SOC."
            if anom>0.72:
                return "Telemetry pattern is anomalous","Monitor closely and investigate the changing sensor pattern."
            return "Early maintenance warning detected","Continue cautiously and monitor telemetry."
        return "Telemetry is within learned normal behavior","No immediate maintenance action required."

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--model-dir",default="ai/models")
    args=ap.parse_args()
    rclpy.init()
    node=MaintenanceAI(args.model_dir)
    try:rclpy.spin(node)
    finally:
        node.destroy_node(); rclpy.shutdown()

if __name__=="__main__":
    main()
