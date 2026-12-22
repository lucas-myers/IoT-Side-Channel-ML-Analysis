#!/usr/bin/env python3
"""
Trains and evaluates baseline side-channel classifiers on side_channel_features.csv
and generates a visual comparison chart.
"""

import os
import sys
import numpy as np
import pandas as pd

try:
    from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
except ImportError:
    print("Error: scikit-learn is not installed. Run: pip install scikit-learn matplotlib")
    sys.exit(1)

try:
    import matplotlib.pyplot as plt
except ImportError:
    print("Error: matplotlib is not installed. Run: pip install matplotlib")
    sys.exit(1)

CSV_FILE = "side_channel_features.csv"
FEATURE_COLS = [
    "packet_count",
    "total_bytes",
    "mean_pkt_size",
    "std_pkt_size",
    "max_pkt_size",
    "mean_iat_ms",
    "std_iat_ms",
    "throughput_kbps",
]


def main():
    if not os.path.exists(CSV_FILE):
        print(f"Error: '{CSV_FILE}' not found in current directory.")
        sys.exit(1)

    df = pd.read_csv(CSV_FILE).dropna(subset=FEATURE_COLS + ["label"])
    print(f"Loaded {len(df)} samples from '{CSV_FILE}'.")
    print("Class distribution:\n", df["label"].value_counts(), "\n")

    if df["label"].nunique() < 2:
        print("Error: Need at least 2 classes (e.g., 'no_motion' and 'motion') to train a classifier.")
        sys.exit(1)

    X = df[FEATURE_COLS]
    y = df["label"]

    # Stratified K-Fold CV (adjust splits if dataset is very small)
    min_class_count = int(y.value_counts().min())
    n_splits = max(2, min(5, min_class_count))
    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)

    rf_clf = RandomForestClassifier(n_estimators=100, random_state=42)
    lr_clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, random_state=42))

    rf_cv = cross_val_score(rf_clf, X, y, cv=cv, scoring="accuracy")
    lr_cv = cross_val_score(lr_clf, X, y, cv=cv, scoring="accuracy")

    print(f"=== {n_splits}-FOLD CROSS-VALIDATION ACCURACY ===")
    print(f"Random Forest:       {rf_cv.mean()*100:.2f}% (+/- {rf_cv.std()*100:.2f}%)")
    print(f"Logistic Regression: {lr_cv.mean()*100:.2f}% (+/- {lr_cv.std()*100:.2f}%)\n")

    # Hold-out split for detailed report & confusion matrix
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.3, stratify=y, random_state=42
    )
    rf_clf.fit(X_train, y_train)
    y_pred = rf_clf.predict(X_test)

    print("=== HOLD-OUT TEST EVALUATION (RANDOM FOREST) ===")
    print(f"Test Accuracy: {accuracy_score(y_test, y_pred)*100:.2f}%")
    print("Confusion Matrix (rows=actual, cols=predicted):")
    print(confusion_matrix(y_test, y_pred, labels=sorted(y.unique())))
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred))

    # Feature importances from full fit
    rf_clf.fit(X, y)
    importances = pd.Series(rf_clf.feature_importances_, index=FEATURE_COLS).sort_values(ascending=False)
    print("=== FEATURE IMPORTANCES (RANDOM FOREST) ===")
    for feat, imp in importances.items():
        print(f"  {feat:<16} {imp:.4f}")

    # Generate 2-panel comparison plot
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

    # Left: Mean feature values normalized or key metric boxplots
    df.boxplot(column="throughput_kbps", by="label", ax=axes[0])
    axes[0].set_title("Throughput (KB/s) by State")
    axes[0].set_xlabel("State Label")
    axes[0].set_ylabel("Throughput (KB/s)")

    # Right: Feature importance horizontal bar chart
    importances.iloc[::-1].plot(kind="barh", ax=axes[1], color="#2b6cb0")
    axes[1].set_title("Side-Channel Feature Importance")
    axes[1].set_xlabel("Importance Score")

    plt.suptitle("ESP32-S3 Network Side-Channel Analysis")
    plt.tight_layout()
    out_img = "side_channel_results.png"
    plt.savefig(out_img, dpi=150)
    print(f"\n[+] Saved chart to '{out_img}'.")


if __name__ == "__main__":
    main()
