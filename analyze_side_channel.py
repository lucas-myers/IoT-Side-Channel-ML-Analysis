#!/usr/bin/env python3
"""
Multi-Run Side-Channel Network Traffic Analyzer for ESP32-S3 Motion Detection.
Loads multiple .pcap files per label (e.g., no_motion_*.pcap and motion_*.pcap),
extracts windowed traffic features, and saves a combined CSV dataset.
"""

import glob
import os
import sys
import numpy as np
import pandas as pd

try:
    from scapy.all import IP, rdpcap
except ImportError:
    print("Error: Scapy is not installed. Run: pip install scapy pandas numpy")
    sys.exit(1)


def parse_pcap(file_path, label, run_id, camera_ip="192.168.1.116"):
    """Reads a single .pcap file and extracts chronological packet metadata."""
    if not os.path.exists(file_path):
        print(f"Warning: File '{file_path}' not found.")
        return pd.DataFrame()

    packets = rdpcap(file_path)
    records = []
    total_pkts = len(packets)
    ip_pkts = 0

    for pkt in packets:
        length = len(pkt)
        timestamp = float(pkt.time)

        if IP in pkt:
            ip_pkts += 1
            src = pkt[IP].src
            dst = pkt[IP].dst
            if src == camera_ip or dst == camera_ip or not camera_ip:
                direction = "outbound_from_cam" if src == camera_ip else "inbound_to_cam"
                records.append({
                    "timestamp": timestamp,
                    "length": length,
                    "direction": direction,
                    "label": label,
                    "run_id": run_id,
                    "source_file": os.path.basename(file_path),
                })
        else:
            records.append({
                "timestamp": timestamp,
                "length": length,
                "direction": "other",
                "label": label,
                "run_id": run_id,
                "source_file": os.path.basename(file_path),
            })

    print(
        f"  [{label} | {run_id}] '{os.path.basename(file_path)}' -> "
        f"total: {total_pkts}, IP: {ip_pkts}, kept: {len(records)}"
    )

    df = pd.DataFrame(records)
    if not df.empty:
        df = df.sort_values("timestamp").reset_index(drop=True)
        df["rel_time"] = df["timestamp"] - df["timestamp"].iloc[0]
        df["iat_ms"] = df["rel_time"].diff().fillna(0.0) * 1000.0
    return df


def extract_window_features(df, window_sec=1.0):
    """Aggregates packet metrics over fixed time windows within a single run."""
    if df.empty:
        return pd.DataFrame()

    cam_out = df[df["direction"] == "outbound_from_cam"].copy()
    if cam_out.empty:
        cam_out = df.copy()

    cam_out["window_id"] = (cam_out["rel_time"] // window_sec).astype(int)

    features = (
        cam_out.groupby("window_id")
        .agg(
            packet_count=("length", "count"),
            total_bytes=("length", "sum"),
            mean_pkt_size=("length", "mean"),
            std_pkt_size=("length", "std"),
            max_pkt_size=("length", "max"),
            mean_iat_ms=("iat_ms", "mean"),
            std_iat_ms=("iat_ms", "std"),
            label=("label", "first"),
            run_id=("run_id", "first"),
            source_file=("source_file", "first"),
        )
        .fillna(0.0)
    )

    features["throughput_kbps"] = (features["total_bytes"] / 1024.0) / window_sec
    return features.reset_index(drop=True)


def print_run_summary(df, run_name):
    """Prints summary stats for a single capture run."""
    if df.empty:
        print(f"  {run_name}: no packets")
        return

    duration = float(df["rel_time"].max())
    total_packets = len(df)
    total_kb = float(df["length"].sum()) / 1024.0
    avg_kbps = total_kb / duration if duration > 0 else 0.0
    mean_iat = float(df["iat_ms"].mean())

    print(
        f"  {run_name:<22} | dur: {duration:5.2f}s | pkts: {total_packets:4d} | "
        f"avg: {avg_kbps:6.2f} KB/s | mean IAT: {mean_iat:6.2f} ms"
    )


def discover_files(captures_dir, pattern):
    """Finds matching .pcap files sorted naturally."""
    matches = sorted(glob.glob(os.path.join(captures_dir, pattern)))
    if not matches:
        matches = sorted(glob.glob(pattern))
    return matches


def main():
    captures_dir = os.path.expanduser("~/Desktop/captures")
    desktop_dir = os.path.expanduser("~/Desktop")
    camera_ip = "192.168.1.116"
    window_size_sec = 3.0

    nomotion_files = discover_files(captures_dir, "no_motion_*.pcap")
    motion_files = discover_files(captures_dir, "motion_*.pcap")

    if not nomotion_files and not motion_files:
        print("Error: No 'no_motion_*.pcap' or 'motion_*.pcap' files found.")
        sys.exit(1)

    all_windows = []
    all_dfs = []

    print("=== PARSING NO-MOTION RUNS ===")
    for idx, fpath in enumerate(nomotion_files, start=1):
        run_id = os.path.splitext(os.path.basename(fpath))[0] or f"no_motion_{idx}"
        df_run = parse_pcap(fpath, label="no_motion", run_id=run_id, camera_ip=camera_ip)
        if not df_run.empty:
            all_dfs.append(df_run)
            all_windows.append(extract_window_features(df_run, window_sec=window_size_sec))

    print("\n=== PARSING MOTION RUNS ===")
    for idx, fpath in enumerate(motion_files, start=1):
        run_id = os.path.splitext(os.path.basename(fpath))[0] or f"motion_{idx}"
        df_run = parse_pcap(fpath, label="motion", run_id=run_id, camera_ip=camera_ip)
        if not df_run.empty:
            all_dfs.append(df_run)
            all_windows.append(extract_window_features(df_run, window_sec=window_size_sec))

    if not all_windows:
        print("Error: No valid packet windows extracted.")
        sys.exit(1)

    print("\n=== PER-RUN SUMMARY ===")
    for df_run in all_dfs:
        print_run_summary(df_run, df_run["run_id"].iloc[0])

    combined_features = pd.concat(all_windows, ignore_index=True)

    # Write to ~/Desktop/side_channel_features.csv (and CWD if different)
    out_paths = {os.path.join(desktop_dir, "side_channel_features.csv")}
    cwd_csv = os.path.abspath("side_channel_features.csv")
    out_paths.add(cwd_csv)

    for path in out_paths:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        combined_features.to_csv(path, index=False)

    print(f"\n[+] Extracted {len(combined_features)} total time-window samples across {len(all_dfs)} runs.")
    print("[+] Class window counts:")
    print(combined_features["label"].value_counts().to_string())
    for path in sorted(out_paths):
        print(f"[+] Saved feature dataset to '{path}'")


if __name__ == "__main__":
    main()
