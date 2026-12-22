import os
import sys
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
import analyze_side_channel as asc

default_pcap = "/home/lucas/Desktop/captures/scenarios/lighting_change_30s_r1.pcap"
pcap_path = sys.argv[1] if len(sys.argv) > 1 else default_pcap

if not os.path.isabs(pcap_path):
    pcap_path = os.path.abspath(pcap_path)

stem = os.path.splitext(os.path.basename(pcap_path))[0]
out_csv = os.path.join(os.path.dirname(pcap_path), f"{stem}_3s.csv")
label = f"scenario_{stem}"

df_raw = asc.parse_pcap(
    pcap_path,
    label=label,
    run_id=stem,
    camera_ip="192.168.1.116",
)
print("Raw packets:", len(df_raw))

df_win = asc.extract_window_features(df_raw, window_sec=3.0)
print("Window columns:", list(df_win.columns))

cols = [
    c
    for c in [
        "packet_count",
        "total_bytes",
        "mean_pkt_size",
        "std_pkt_size",
        "mean_iat_ms",
        "throughput_kbps",
    ]
    if c in df_win.columns
]
print(f"\n=== 3.0s WINDOWS ({stem.upper()}) ===")
print(df_win[cols].round(2).to_string())
df_win.to_csv(out_csv, index=False)

train_df = pd.read_csv("/home/lucas/Desktop/side_channel_features.csv")
