"""
Train/evaluate the maintenance condition classifier and anomaly detector.
"""
from __future__ import annotations
import argparse, os, json, joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.metrics import classification_report, confusion_matrix, balanced_accuracy_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from features import make_features, FEATURE_COLUMNS

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input", default="ai/data/training_sessions.csv")
    ap.add_argument("--model-dir", default="ai/models")
    args=ap.parse_args()

    df=pd.read_csv(args.input).sort_values(["session_id","timestamp"]).reset_index(drop=True)
    feat = pd.concat(
        [make_features(g) for _, g in df.groupby("session_id", sort=False)],
        ignore_index=True,
    )
    X=feat[FEATURE_COLUMNS]
    y=df["label"]
    groups=df["session_id"]

    # Split WHOLE SESSIONS, never random rows, to avoid temporal leakage.
    splitter=GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42)
    tr, te=next(splitter.split(X,y,groups))
    Xtr, Xte=X.iloc[tr], X.iloc[te]
    ytr, yte=y.iloc[tr], y.iloc[te]

    clf=Pipeline([
        ("scaler", StandardScaler()),
        ("model", RandomForestClassifier(
            n_estimators=350, min_samples_leaf=3,
            class_weight="balanced", random_state=42, n_jobs=-1
        ))
    ])
    clf.fit(Xtr,ytr)
    pred=clf.predict(Xte)

    print("Balanced accuracy:", round(balanced_accuracy_score(yte,pred),4))
    print(classification_report(yte,pred,digits=4))
    print("Confusion matrix:\n", confusion_matrix(yte,pred,labels=["NORMAL","WARNING","CRITICAL"]))

    # Unsupervised detector learns ONLY healthy training rows.
    healthy_X=Xtr[ytr=="NORMAL"]
    anomaly=Pipeline([
        ("scaler", StandardScaler()),
        ("model", IsolationForest(
            n_estimators=300, contamination=0.05,
            random_state=42, n_jobs=-1
        ))
    ])
    anomaly.fit(healthy_X)

    os.makedirs(args.model_dir,exist_ok=True)
    joblib.dump(clf, os.path.join(args.model_dir,"condition_classifier.joblib"))
    joblib.dump(anomaly, os.path.join(args.model_dir,"anomaly_detector.joblib"))
    with open(os.path.join(args.model_dir,"metadata.json"),"w") as f:
        json.dump({
            "features": FEATURE_COLUMNS,
            "labels":["NORMAL","WARNING","CRITICAL"],
            "window":25,
            "source":args.input,
            "test_sessions":int(len(set(groups.iloc[te]))),
        },f,indent=2)
    print("Saved models to",args.model_dir)

if __name__=="__main__":
    main()
