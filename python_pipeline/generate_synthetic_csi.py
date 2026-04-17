import numpy as np
import pandas as pd
import os

# Set random seed for reproducibility
np.random.seed(42)

# Simulation Parameters
NUM_SUBCARRIERS = 64
SAMPLES_PER_ACTION = 1000  # Number of Wi-Fi packets per action
ACTIONS = ["empty", "sitting", "walking", "falling"]

def generate_base_csi():
    """Generates a baseline CSI amplitude structure across 64 subcarriers."""
    # Often takes a pseudo-parabolic shape due to hardware filters
    x = np.linspace(-1, 1, NUM_SUBCARRIERS)
    base = 20 - 10 * x**2 
    return base

def simulate_action(action, base_csi, num_samples):
    """Simulates realistic CSI amplitude distortions based on the action."""
    data = []
    
    for _ in range(num_samples):
        # Base noise present in all Wi-Fi signals
        noise = np.random.normal(0, 0.5, NUM_SUBCARRIERS)
        sample = base_csi + noise
        
        # Apply action-specific distortions
        if action == "empty":
            # Very small fluctuations
            pass 
        elif action == "sitting":
            # Sustained localized distortion in lower subcarriers
            distortion = np.random.normal(-2, 1, NUM_SUBCARRIERS)
            distortion[32:] = 0 # Only affect front half
            sample += distortion
        elif action == "walking":
            # Rhythmic, high variance distortion across all subcarriers
            distortion = np.random.normal(0, 4, NUM_SUBCARRIERS) * np.sin(np.linspace(0, 4*np.pi, NUM_SUBCARRIERS))
            sample += distortion
        elif action == "falling":
            # Sudden massive variance
            distortion = np.random.normal(-5, 6, NUM_SUBCARRIERS)
            sample += distortion
            
        data.append(sample.tolist())
        
    return data

def main():
    print("Generating Synthetic Wi-Fi CSI Dataset...")
    all_data = []
    labels = []
    
    base_csi = generate_base_csi()
    
    for action in ACTIONS:
        print(f"Simulating '{action}' data...")
        action_data = simulate_action(action, base_csi, SAMPLES_PER_ACTION)
        all_data.extend(action_data)
        labels.extend([action] * SAMPLES_PER_ACTION)
        
    # Build DataFrame
    columns = [f"subcarrier_{i}" for i in range(NUM_SUBCARRIERS)]
    df = pd.DataFrame(all_data, columns=columns)
    df["label"] = labels
    
    # Shuffle the dataset
    df = df.sample(frac=1).reset_index(drop=True)
    
    # Save to CSV
    os.makedirs("data", exist_ok=True)
    df.to_csv("data/csi_dataset.csv", index=False)
    print("Dataset saved to data/csi_dataset.csv!")
    print(f"Total samples: {len(df)}")

if __name__ == "__main__":
    main()
