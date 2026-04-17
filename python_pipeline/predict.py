import pandas as pd
import numpy as np
import pickle
import time
import os

def print_header():
    os.system('clear')
    print("="*50)
    print("   📡 Wi-Fi CSI Gesture Recognition System 📡")
    print("="*50)
    print("\nLoading AI Model...")

def main():
    print_header()
    
    try:
        with open("models/best_model.pkl", "rb") as f:
            model = pickle.load(f)
    except FileNotFoundError:
        print("Model not found. Please run train_model.py first!")
        return
        
    try:
        df = pd.read_csv("data/csi_dataset.csv")
    except FileNotFoundError:
        print("Data not found. Please run generate_synthetic_csi.py first!")
        return
        
    print("AI Model loaded successfully!\n")
    print("Welcome to the Demo. We will input a random Wi-Fi signal snapshot")
    print("into the AI, and it will predict what the human was doing.\n")
    
    while True:
        input("Press [ENTER] to capture a live Wi-Fi signal (or Type 'q' to quit)... ")
        
        # Pick a random sample from our dataset to simulate a "live" reading
        sample_idx = np.random.randint(0, len(df))
        actual_label = df.iloc[sample_idx]["label"]
        csi_features = df.drop(columns=["label"]).iloc[sample_idx].values.reshape(1, -1)
        
        print("\n--- 📡 Capturing Wi-Fi CSI Subcarriers ---")
        time.sleep(1)
        print(f"Subcarrier 1-10 amplitudes: {np.round(csi_features[0][:10], 2)}")
        print("...")
        time.sleep(1)
        
        print("\n🧠 AI Analyzing Interference Pattern...")
        time.sleep(1.5)
        
        prediction = model.predict(csi_features)[0]
        
        # Calculate pseudo-confidence based on probabilities if available
        if hasattr(model, "predict_proba"):
            confidence = np.max(model.predict_proba(csi_features)[0]) * 100
        else:
            confidence = 95.0 # default fallback
            
        print("\n" + "*"*40)
        print(f"👉 AI PREDICTION: '{prediction.upper()}'")
        print(f"👉 CONFIDENCE:    {confidence:.1f}%")
        print("*"*40)
        
        # Only show this in debug mode/for the presenter, it shouldn't be what the "user" sees
        print(f"(Ground Truth was: {actual_label})")
        print("\n" + "-"*50 + "\n")

if __name__ == "__main__":
    main()
