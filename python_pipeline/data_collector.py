import serial
import csv
import time
import argparse
import sys
import os

def collect_data(port, baudrate, duration, output_filename, label):
    """
    Connects to the ESP32 via serial and listens for CSI packets.
    Saves the output to a CSV file.
    """
    print(f"[{time.strftime('%H:%M:%S')}] Connecting to {port} at {baudrate} baud...")
    
    try:
        ser = serial.Serial(port, baudrate, timeout=1)
    except Exception as e:
        print(f"Error opening serial port: {e}")
        print("Make sure the ESP32 is plugged in and you have the correct port.")
        sys.exit(1)

    print(f"[{time.strftime('%H:%M:%S')}] Connected! Collecting data for {duration} seconds with label '{label}'...")
    
    # Let the connection settle
    time.sleep(2)
    ser.reset_input_buffer()

    end_time = time.time() + duration
    packet_count = 0
    
    # Open the CSV file
    os.makedirs(os.path.dirname(output_filename), exist_ok=True)
    with open(output_filename, 'w', newline='') as csvfile:
        csvwriter = None
        
        while time.time() < end_time:
            try:
                raw_line = ser.readline()
                if not raw_line:
                    continue
                    
                line = raw_line.decode('utf-8', errors='ignore').strip()
                
                if "CSI_DATA" in line:
                    parts = line.split(',')
                    
                    # Initialize CSV writer on first valid packet
                    if csvwriter is None:
                        headers = ["timestamp", "label"] + [f"data_{i}" for i in range(len(parts))]
                        csvwriter = csv.writer(csvfile)
                        csvwriter.writerow(headers)
                        
                    # Write the row
                    csvwriter.writerow([time.time(), label] + parts)
                    packet_count += 1
                    
                    if packet_count % 50 == 0:
                        print(f"[{time.strftime('%H:%M:%S')}] Captured {packet_count} packets...")
            except Exception as e:
                pass # Ignore port read errors and keep trying

    ser.close()
    print(f"[{time.strftime('%H:%M:%S')}] Collection finished. Total packets saved: {packet_count}")
    print(f"Data saved to {output_filename}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Collect Wi-Fi CSI data from an ESP32.")
    # On Mac USB serial ports often look like /dev/tty.usbserial-* or /dev/cu.usbserial-*
    parser.add_argument("--port", type=str, default="/dev/cu.usbserial-0001", help="Serial port to connect to")
    parser.add_argument("--baudrate", type=int, default=115200, help="Baud rate (must match ESP32 firmware)")
    parser.add_argument("--duration", type=int, default=60, help="Duration to record in seconds")
    parser.add_argument("--label", type=str, required=True, help="Label for this data (e.g. 'empty', 'walking', 'sitting')")
    parser.add_argument("--output", type=str, default="data/output.csv", help="Output CSV file path")

    args = parser.parse_args()
    
    collect_data(args.port, args.baudrate, args.duration, args.output, args.label)
