# ESP32 Wi-Fi CSI Gesture Recognition Project

## How to Resume Work in the Future

When you come back to this project, here is exactly how to start it back up:

### 1. Start the Pipeline
Open a fresh terminal and navigate to the project directory:
```bash
cd ~/Desktop/wifi/python_pipeline

# Activate the Python virtual environment
source venv/bin/activate

# Train the AI Brain (combines your real_*.csv files)
python train_model.py

# Start the Live Stickman Predictor 
python live_predictor.py --port /dev/cu.usbserial-0001
```
*(Note: If the serial port `/dev/cu.usbserial-0001` fails, simply run `python live_predictor.py` with no arguments, and it will list the available connected ports).*

### 2. View the UI
With the live predictor running, immediately double-click the `visualizer.html` file located in the `python_pipeline` folder to open it in Chrome/Safari. You will see the stickman animating based on your real-time data!

### 3. Modifying the ESP32 Hardware (If Needed)
If you need to change the C-code running on the boards or re-flash them, you need to use the ESP-IDF terminal tool:
```bash
# Load the heavy ESP build tools first
source ~/esp/esp-idf/export.sh

# Go into the board folder (e.g., transmitter or receiver)
cd ~/Desktop/wifi/firmware/transmitter

# Flash the board
idf.py -p /dev/cu.usbserial-0001 flash monitor
```

---
**What we accomplished:**
We successfully brought an advanced mathematical simulated radar system onto physical $5 microcontrollers. The model successfully normalizes raw wave amplitudes, eliminating thermal drift and signal decay, extracting pure physical interference patterns. Great work!
