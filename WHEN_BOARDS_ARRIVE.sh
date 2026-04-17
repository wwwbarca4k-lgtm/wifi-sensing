#!/bin/bash
# ╔══════════════════════════════════════════════════════════════╗
# ║       Wi-Fi CSI Sensing — Day-1 Board Setup Script          ║
# ║  Run this the moment your ESP32 boards arrive!              ║
# ╚══════════════════════════════════════════════════════════════╝

set -e
cd "$(dirname "$0")"

# ── Colours ──────────────────────────────────────────────────────
GREEN='\033[0;32m'
CYAN='\033[0;36m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
RESET='\033[0m'

echo ""
echo -e "${CYAN}╔══════════════════════════════════════════════╗${RESET}"
echo -e "${CYAN}║    Wi-Fi CSI Sensing — Board Setup           ║${RESET}"
echo -e "${CYAN}╚══════════════════════════════════════════════╝${RESET}"
echo ""

# ── Step 1: Detect the ESP32 serial port ─────────────────────────
echo -e "${YELLOW}[Step 1/6]${RESET} Detecting ESP32 boards..."

# List available serial ports (supporting both Silicon Labs and WCH)
PORTS=$(ls /dev/cu.usbserial* /dev/cu.wchusbserial* /dev/cu.usb* 2>/dev/null || true)

if [ -z "$PORTS" ]; then
    echo -e "${RED}❌ No ESP32 board detected!${RESET}"
    exit 1
fi

PORT=$(echo "$PORTS" | head -1)
echo -e "${GREEN}✅ Using port: $PORT${RESET}"

# ── Step 2: Activate ESP-IDF ─────────────────────────────────────
echo ""
echo -e "${YELLOW}[Step 2/6]${RESET} Activating ESP-IDF..."
source ~/esp/esp-idf/export.sh > /dev/null 2>&1
echo -e "${GREEN}✅ ESP-IDF ready${RESET}"

# ── Step 3: Flash Transmitter ────────────────────────────────────
echo ""
echo -e "${YELLOW}[Step 3/4]${RESET} Flashing TRANSMITTER firmware..."
echo "Please ensure Board #1 is connected."
echo "If connection hangs, HOLD the BOOT button for 2 seconds."
cd firmware/transmitter
idf.py -p "$PORT" flash
echo -e "${GREEN}✅ Transmitter flashed!${RESET}"

# ── Step 4: Flash Receiver ───────────────────────────────────────
echo ""
echo -e "${YELLOW}[Step 4/4]${RESET} Flashing RECEIVER firmware..."
echo "Please UNPLUG Board #1 and PLUG IN Board #2."
read -p "Press ENTER when Board #2 is plugged in..."
cd ../receiver
idf.py -p "$PORT" flash
echo -e "${GREEN}✅ Receiver flashed!${RESET}"

echo ""
echo -e "${CYAN}🎉 ALL BOARDS FLASHED!${RESET}"
echo ""
echo "1. Plug Board #1 into a wall charger."
echo "2. Keep Board #2 plugged into your Mac."
echo "3. Run this to start the live dashboard:"
echo -e "${YELLOW}cd ~/Desktop/wifi/python_pipeline && source venv/bin/activate && python live_predictor.py${RESET}"
