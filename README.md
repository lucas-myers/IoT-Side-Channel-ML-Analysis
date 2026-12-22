## Detecting Presence Through IoT Camera Side-Channel Information

**Lucas Myers**
> **TL;DR:** This project investigates whether physical motion can be detected from ESP32-S3 MJPEG camera network metadata and packet timing alone—avoiding video frame decoding and its privacy/compute overhead. Using 3-second feature windows, `LeaveOneGroupOut` cross-validation, and a `RandomForestClassifier`, the pipeline achieved ~72.41% accuracy.

## Architecture Flow

```mermaid
flowchart LR
    A["NullLab ESP32-S3<br/>OV3660 + 8MB PSRAM<br/>CAMERA_IP"] -->|HTTP / MJPEG<br/>2.4 GHz Wi-Fi| B["Bridged Ubuntu VM<br/>tcpdump on enp0s3<br/>VM_IP"]
    B -->|.pcap captures| C["analyze_side_channel.py<br/>Scapy / Pandas / NumPy<br/>3s Windows"]
    C -->|side_channel_features.csv| D["scikit-learn ML<br/>RandomForest / LogReg<br/>LeaveOneGroupOut"]
```
    
## The Problem and Objective

In a regular IoT camera the motion detection is usually must rely on video frames being decoded and the visual processing to happen on a camera or on the server. In this project I want to see if it is possible to tell if physical motion can be detected from looking at the network traffic and timing of metadata without looking at the video frames, using no motion as a baseline against motion in the camera with other scenarios of the environment to help.

## Evaluation Plan

**Test Conditions:**

1. Static Room (control)
2. Active Motion of person moving around (baseline motion)
3. Light flickering
4. Varying Distance (Close and Far)

**Metrics:** I evaluated the cross-run performance with using the metric `LeaveOneGroupOut` which I grouped with `run_id` to track the accuracy overall, the standard deviation across all the splits, the false positives and motion detection rate when a person enters and exits, all the data feature metrics such as `mean_pkt_size`, `std_pkt_size`, `throughputs_kbps`, and the interarrival times.

## System Architecture

- **IoT Camera Node:** The NullLab ESP32-S3 camera module (with an OV3660 sensor and 8 MB PSRAM) that captures video and streams MJPEG traffic over local 2.4 GHz Wi-Fi.
- **Observation/Analysis Node:** A Virtual Machine of Ubuntu (4 Cores, 8GB RAM) ran on Virtual Box that is bridged to the 2.4GHz Wi-Fi of my home network.
- **Analysis with a ML Pipeline:** Python Scripts read `.pcap` captures and puts them into fixed time windows that way they can be distributed into a `.csv` table. Then using machine learning model `scikit-learn` to classify the motion vs. No-motion.

## Hardware and Software Components

- **Hardware**
  - NullLab ESP32-S3 Camera Module (OV3660 camera sensor, 8 MB PSRAM, Wi-Fi)
  - Windows host PC running Oracle VirtualBox
- **Software & Libraries Used**
  - Arduino IDE (`CameraWebServer` firmware and custom `board_config.h` pin setup)
  - Ubuntu Linux VM
  - `Tcpdump` for capturing raw network traffic
  - Python (`~/Desktop/venv`) with `scapy`, `pandas`, `numpy`, and `scikit-learn`

## Communication/Network Design

- **ESP32-S3 Connection:** The ESP32-S3 communicates over my local 2.4GHz local Wi-Fi network using HTTP & TCP/IP to show its MJPEG video stream when I go to the address of `http://192.168.1.116`, this device acts as the source for the streaming on the subnet and creates data of different frames size with packet bursts and throughput shifting when there is motion or different scenarios of scenery on the camera.
- **Ubuntu VM Connection:** This VM runs on the bridged network adapter on the local subnet with the IP of `192.168.1.118` letting the VM have direct connection to the IoT camera `192.168.116`. The VM captures packets on interface `enp0s3` filtered only for the IP `192.168.1.116` so the `.pcap` logs are only of the cameras stream without looking at any of the video frame decoding.

## Current Implementation

- **Hardware & Firmware Setup:** I used Arduino IDE for the ESP32-S3 Dev Module, I used the default settings but changed it to use with OPI PSRAM, 8MB flash(8mb with spiffs), and used the custom NullLab OV3660 camera pin mappings from the GitHub for `board_config.h`.
- **Monitoring and Capturing Flow:** I built the Ubuntu Linux in VirtualBox with 4 cores, 8GB Ram and used a bridged adapter on the interface `enp0s3` at the IP `192.168.1.118` with reachability to the camera `192.168.1.116`. I captured the traffic passively with `tcpdump` on `enp0s3` that was filtered to the host `192.168.1.116` during an active stream, which standard runs that I did were about 30 seconds long and I organized these captures in my desktop folder `~/Desktop/captures/scenarios/`.
- **Extraction and Modelling:** For extracting the data after it was recorded, I wrote a python file of `analyze_side_channel` that ultimately made `parse_pcap` and `extract_window_features` using the `scapy`, `pandas`, and `numpy` libraries to slice the `.pcap` files into descrete time windows of 1.0s, 2.0s, and 3.0s to get data that was easily able to compare with each other using different variables such as `packet_count`, `total_bytes`, `mean_pkt_size`, `std_pkt_size`, `max_pkt_size`, `max_pkt_size_` `mean_iat_ms`, `std_iat_ms`, and `throughput_kpbs` all into a file called `side_channel_features.csv` that tracks the `run_id`, `label`, and `source_file`. In modeling this data I looked at the Random Forest and Logistic Regression classifiers by `scikit-learn` using `LeaveOneGroupOut` cross validation grouped by `run_id`, and then I created visual charts like of the results and wrote wrote scripts to score teh scenario based captures.

## Preliminary Results

- **Window Size & Model Performance:**
  - **Time Windows:** The packet captures from the NullLab ESP32-S3 on `192.168.1.116` that are bridged to the Ubuntu VM are sliced into 3 second windows that contain the data `packet_count`, `total_bytes`, `mean_pkt_size`, `std_pkt_size`, `max_pkt_size`, `max_pkt_size_` `mean_iat_ms`, `std_iat_ms`, and `throughput_kpbs`. These windows balance the temporal resolution with the packet volume so any short bursts arent being washed out and keep enough of the packets per a window so that is consistent results.
  - **Classifier Performance:** A `RandomForestClassifier` was trained on `sidechannel_features.csv` and was able to achieve roughly 72.41% accuracy on evaluating the data, which shows that the frame size and timing shifts in the encrypted/HTTP MJPEG traffic carry's enough detectable signal without inspecting physical video frames.
- **Six Controlled Runs (Baseline):** I looked first at how no motion and active motion look on capture intervals, I evaluated how the capture behaves as details of the `.pcap`. To keep the results focused and easily repeatable I excluded entering and exiting from the primary scenario and focused on detecting motion at the primary result.

<img width="1736" height="544" alt="vs" src="https://github.com/user-attachments/assets/5636324b-6c94-40fd-84cb-17357685495a" />


- **Lighting Flicker Scenario:** (`Lighting_30s_r1.pcap`)
  - **Traffic & Window Summary:** Captured 3,862 raw packets (3,860 IP packets; 3,862 kept) across 11 three-second windows (0s–33s), maintaining a fairly steady throughput (~45.53–83.26 kbps across most windows, dipping to 10.86 kbps in Window 9).
  - **Model Predictions:** Only 1 of 11 windows (9.1%) was predicted as motion—Window 4 (12s–15s) with `p(motion) = 0.53` (`p(no_motion) = 0.47`). All other 10 windows were predicted as `no_motion` with `p(motion)` between 0.25 and 0.39, demonstrating strong resistance to false positives under lighting changes.

<img width="1688" height="576" alt="flicker" src="https://github.com/user-attachments/assets/283a2470-933f-4854-8229-084b55a69517" />


- **Distance scenario** (`enter_exit_far_30s_r1.pcap`)
  - **Traffic & Window Summary:** Captured 1,387 raw packets (1,382 IP packets; 1,387 kept) across 21 three-second windows (`enter_exit_far_30s_r1_3s.csv`). Unlike the steady stream in the lighting test, distant entry/exit exhibits sharp, episodic bursts separated by low-traffic windows (1–17 packets; 0.49–9.18 kbps):
  - **Window 14 (Peak burst):** 286 packets, 432,104 bytes, 140.66 kbps, 14.32 ms mean IAT.
  - **Window 11 (Secondary burst):** 188 packets, 251,411 bytes, 81.84 kbps, 5.94 ms mean IAT.
  - **Window 18 (Moderate burst):** 119 packets, 176,454 bytes, 57.44 kbps, 3.54 ms mean IAT.
  - **Window 5 (Minor bump):** 43 packets, 64,070 bytes, 20.86 kbps, 38.39 ms mean IAT.
  - **Interpretation:** Even at distance, entering and exiting produces distinct packet-count and throughput spikes relative to quiet windows, though sparse intervals between bursts highlight why window alignment and multi-run averaging are important in the final evaluation.

<img width="1440" height="698" alt="window" src="https://github.com/user-attachments/assets/288c2d3c-8757-4fc5-b2a1-22c08db0a204" />

## Problems or Challenges Encountered

**CDC On Boot Problem ESP32-S3:** The serial monitor was staying blank and was not displaying any network details, after I put CDC on boot on and held the reset button it then showed me the IP that it was using for the network.

**Bridging VM Network:** I had issues connecting all of the equipment together as I was initially using a 5.0GHz Wi-Fi but it was not able to read the IoT device so then I switched it to 2.4 GHz Wi-Fi connection and was able to see the Http traffic of the IoT device. The VM was also having issues as having the default NAT was isolating the VM and bridging the network to the network adapter fixed this issue letting everything connect the right way.

**Capture Timing:** Having captures that were small didn't make enough packets to have steady statistics, and the `sudo timeout` CLI command didn't always work and needed to be interrupted by `Ctrl + C`, in that case the capture had to be ran again to get accurate testing.

## Future Improvements

**Dataset Expansion:** In the future collecting more data across the different scenarios would be a keyway to reduce the small sample variance of 58 baseline windows and single window false positives.

**Real Time Detection:** It could prove to be way more complex but, in the future, I believe I could from a batch of `.pcap` files to a live packet reading script to get a real time detection of when someone is in front of the camera.

To go about doing this I would need to make a script with Scapy to actively sniff on the network adapter for the IoT device and have it appended to a buffer to evaluate the data every 3 second window.

The reason that it creates a lot more complexity it must stream over 2.4 GHz Wi-Fi, the packets could have wrong scheduling or experience issues to wireless jitter. The math would have to be small on arrays of data so that the extraction of it would finish before another window has occurred.

You also need 2 out of 3 of the windows to trigger and says its motion before you can deploy an alert saying that it is motion through the network.

## Conclusion

The project shows that physical movement and activity in the environment can be observed from an ESP32-S3 camera stream using network metadata and packet timing alone, avoiding the computational cost and privacy risks of decoding video frames. Using a passive bridged Ubuntu monitoring setup, 3 second feature windows, and a `RandomForestClassifier`, the pipeline achieved approximately 72.41% accuracy on analysis of the data, with `packet_size` and timing cues that providide strong side-channel evidence

## Setup 

Step-by-step what I did:

- Plugged in esp32 device into my computer and attached the camera. I knew it was on and working because all of the lights turned on.

- Downloaded Arduino IDE as this is what I will use to program the device and downloaded the esp32 package from Espressif Systems.

- Found my board on tools > board > esp32 > esp32s3 dev module.

- Now that I have the board connected I need to connect the camera to the local Wi-Fi. File > Examples > ESP32 > Camera > CameraWebServer

- Once in there you go to board_config.h and it has all the cameras there commented out

- With the ESP32-S3 coming from a 3rd party getting the board configured was tricky. You have to map all the pins from https://github.com/nulllaborg/esp32s3-cam. So you have to create a definition for them then set up the camera config enabled by uncommenting it. Some of the settings needed to be changed PSRAM "Disabled" to "OPI PSRAM", Flash size "4MB (32Mb)" to "8MB (64Mb)", Partition Scheme "Default 4MB with spiffs..." to "8M with spiffs (3MB APP/1.5MB SPIFFS)". Once that was changed I was able to configure it to the Wi-Fi and hard I understood it worked because it started displaying messages of it writing it into memory. 

<img width="1270" height="455" alt="image" src="https://github.com/user-attachments/assets/b679c3af-fcb9-44a7-88f4-e08be4ec8c73" />

- Trying to get it to connect to my Wi-Fi was also a problem but I figured that it was because I was trying to connect with 5MHZ and switched it to 2.5MHZ I was able to connect and get an IP to the ESP32S3 

<img width="1157" height="226" alt="image" src="https://github.com/user-attachments/assets/a9aec3e8-bddc-407a-a31b-3bc6fe96bb4e" />

- Once I have the IP I am able to get to a GUI of the camera for the ESP32S3 through HTTP. 

<img width="1585" height="875" alt="image" src="https://github.com/user-attachments/assets/7d50bc66-d172-4a58-a5b3-c7e240ed1c1d" />

- I now have made a VM for where I will be taking logs from the IoT camera. The OS I am using is Ubuntu.

<img width="1693" height="900" alt="image" src="https://github.com/user-attachments/assets/33b2fbf3-0aa2-4d06-b61a-24118f682c5e" />

- I have gotten the IP from my VM and verified I was able to reach the camera by pinging it.

- I installed tcpdump as that is what I will be using to record the video. 

- Here are the settings I am going to use, I played around with them until I got the most clear and fast image.

<img width="390" height="892" alt="image" src="https://github.com/user-attachments/assets/304645d1-52f6-484a-aafb-07d8c3fe90c0" />

- I will now record the video of no motion in the camera for 60 seconds and then I will record a video with 60 seconds of me walking in front of the camera.

- I now have 2 files motion.pcap and nomotion.pcap. Going to replicate this multiple times to start training the model.

- I started developing a Python Parsing script that utilizes libraries Scapy and Pandas to slice the .pcap files into time windows and calculate the metrics. (packet counts, byte sums, packet sizes, throughput in KB/s, and inter-arrival times).


