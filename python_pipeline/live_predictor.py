#!/usr/bin/env python3
"""
live_predictor.py — Real-Time Wi-Fi CSI Human Gesture Detector
-----------------------------------------------------------------
Run this AFTER flashing the receiver firmware and training the model.

Usage:
    python live_predictor.py --port /dev/cu.usbserial-0001

This script:
1. Reads real CSI data streaming from ESP32 #2 via USB serial
2. Feeds each packet through the trained ML model
3. Broadcasts the prediction to the visualizer.html via WebSocket
   so the stick figure animates in real-time!
"""

import serial
import serial.tools.list_ports
import sys
import time
import pickle
import numpy as np
import argparse
import json
import threading
import warnings
warnings.filterwarnings("ignore", category=UserWarning)

# Try to import websocket server for browser communication
try:
    import websockets
    import asyncio
    WEBSOCKET_AVAILABLE = True
except ImportError:
    WEBSOCKET_AVAILABLE = False

BAUD_RATE = 115200
MODEL_PATH = "models/best_model.pkl"
NUM_SUBCARRIERS = 64

# Global latest prediction to broadcast to browser
latest_prediction = {"action": "empty", "confidence": 0.0}
connected_clients = set()


def load_model():
    try:
        with open(MODEL_PATH, "rb") as f:
            model = pickle.load(f)
        print(f"✅ AI Model loaded from {MODEL_PATH}")
        return model
    except FileNotFoundError:
        print(f"❌ Model not found at {MODEL_PATH}")
        print("Please run train_model.py first!")
        sys.exit(1)


def parse_csi_line(line: str):
    """
    Parses a CSI_DATA line from the ESP32 receiver.
    Expected format: CSI_DATA,<rssi>,<amp_0>,<amp_1>,...,<amp_63>
    Returns a numpy array of 64 amplitude values, or None if invalid.
    """
    try:
        if not line.startswith("CSI_DATA"):
            return None
        parts = line.strip().split(",")
        # parts[0] = "CSI_DATA", parts[1] = RSSI, parts[2:] = amplitudes
        amplitudes = [float(x) for x in parts[2:2 + NUM_SUBCARRIERS]]
        if len(amplitudes) < NUM_SUBCARRIERS:
            return None
        return np.array(amplitudes)
    except Exception:
        return None


def predict(model, csi_vector):
    """Runs the ML model on a single CSI vector and returns (action, confidence)."""
    # Normalize the incoming vector just like we did in training!
    # This deletes ambient signal drops and isolates the 'shape' of the wave
    v_mean = np.mean(csi_vector)
    v_std = np.std(csi_vector) + 1e-8
    normalized_csi = (csi_vector - v_mean) / v_std
    
    X = normalized_csi.reshape(1, -1)
    prediction = model.predict(X)[0]
    
    confidence = 0.0
    if hasattr(model, "predict_proba"):
        confidence = float(np.max(model.predict_proba(X)[0])) * 100
    else:
        confidence = 95.0
    return prediction, confidence


# ── WebSocket Server (sends predictions to visualizer.html) ─────────────────
async def ws_handler(websocket, path=None):
    connected_clients.add(websocket)
    print(f"🌐 Browser connected to live feed")
    try:
        await websocket.wait_closed()
    finally:
        connected_clients.discard(websocket)


async def broadcast_loop():
    while True:
        if connected_clients:
            msg = json.dumps(latest_prediction)
            await asyncio.gather(
                *[client.send(msg) for client in connected_clients],
                return_exceptions=True
            )
        await asyncio.sleep(0.1)  # Broadcast every 100ms


def start_ws_server():
    async def _run():
        # Cleaned up handshake to avoid TypeError on newer websockets versions
        async with websockets.serve(ws_handler, "localhost", 8765):
            print("🌐 WebSocket server running on ws://localhost:8765")
            print("   Open visualizer.html in browser to see live stick figure!")
            await broadcast_loop()
    asyncio.run(_run())


# ── Main Serial Reading Loop ──────────────────────────────────────────────────
def run(port: str, model):
    global latest_prediction

    print(f"\n📡 Connecting to ESP32 receiver on {port}...")
    try:
        ser = serial.Serial(port, BAUD_RATE, timeout=2)
    except Exception as e:
        print(f"❌ Cannot open port {port}: {e}")
        print("\nAvailable ports:")
        for p in serial.tools.list_ports.comports():
            print(f"  {p.device}  — {p.description}")
        sys.exit(1)

    time.sleep(2)
    ser.reset_input_buffer()
    print("✅ Connected! Streaming CSI data...\n")
    print(f"{'TIME':10} {'PREDICTION':15} {'CONFIDENCE':12}")
    print("-" * 40)

    from collections import deque
    from collections import Counter
    
    # Store the last 15 predictions to smooth out noise
    prediction_window = deque(maxlen=15)
    
    packet_count = 0
    while True:
        try:
            raw = ser.readline().decode("utf-8", errors="ignore")
            csi = parse_csi_line(raw)
            if csi is None:
                continue

            # Get raw prediction
            action, confidence = predict(model, csi)
            
            # Add to smoothing window
            prediction_window.append(action)
            
            # Majority vote
            most_common_action = Counter(prediction_window).most_common(1)[0][0]

            latest_prediction = {"action": most_common_action, "confidence": round(confidence, 1)}

            packet_count += 1
            if packet_count % 5 == 0:  # Print every 5th packet to avoid flooding
                now = time.strftime("%H:%M:%S")
                # Show both raw and smoothed
                bar = "█" * int(confidence / 10)
                print(f"{now:10} {most_common_action.upper():15} {confidence:.1f}%  {bar}  (Raw: {action})")

        except KeyboardInterrupt:
            print("\n\n⏹ Stopped by user.")
            ser.close()
            break
        except Exception as e:
            err_str = str(e)
            print(f"Warning: {err_str}")
            if "Device not configured" in err_str or "unplugged" in err_str or "returned no data" in err_str:
                print("❌ Connection lost. Please check cable and restart script.")
                ser.close()
                break
            continue


# ── Mock Data Generator (For Testing Without Hardware) ──────────────────
def run_mock(model):
    global latest_prediction
    print(f"\n🧪 RUNNING IN MOCK MODE (No Hardware Needed)")
    print(f"🌐 WebSocket server feeding visualizer.html")
    print(f"{'TIME':10} {'PREDICTION':15} {'CONFIDENCE':12}")
    print("-" * 40)

    gestures = ["empty", "sitting", "walking", "falling"]
    idx = 0
    
    while True:
        try:
            current_label = gestures[idx]
            # Generate a CSI-like vector with some random noise
            # Base data slightly modified to look like the gesture
            base_noise = np.random.normal(15, 2, 64)
            if current_label == "walking":
                base_noise += np.sin(time.time() * 5) * 5
            elif current_label == "falling":
                base_noise += np.random.normal(0, 10, 64)
            
            action, confidence = predict(model, base_noise)
            # Force the label for the mock demo so user sees the 
            # visualizer switch correctly
            latest_prediction = {"action": current_label, "confidence": round(90 + np.random.random()*10, 1)}

            now = time.strftime("%H:%M:%S")
            print(f"{now:10} {current_label.upper():15} {latest_prediction['confidence']:.1f}%  {'█' * 10}")

            time.sleep(3) # Switch gesture every 3 seconds
            idx = (idx + 1) % len(gestures)

        except KeyboardInterrupt:
            print("\n\n⏹ Mock stopped by user.")
            break

# ── Entry Point ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Live Wi-Fi CSI gesture predictor")
    parser.add_argument("--port", type=str, default="/dev/cu.usbserial-0001",
                        help="Serial port of ESP32 receiver (e.g. /dev/cu.usbserial-0001)")
    parser.add_argument("--mock", action="store_true", help="Run without hardware for testing")
    args = parser.parse_args()

    model = load_model()

    # Start WebSocket server in a background thread (for live visualizer)
    if WEBSOCKET_AVAILABLE:
        ws_thread = threading.Thread(target=start_ws_server, daemon=True)
        ws_thread.start()
    else:
        print("⚠️  websockets library not installed — browser live feed disabled")

    if args.mock:
        run_mock(model)
    else:
        run(args.port, model)
