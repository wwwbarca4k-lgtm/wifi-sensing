import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.metrics import accuracy_score, classification_report
import pickle
import os

def main():
    print("Loading Real Wi-Fi CSI dataset...")
    import glob
    
    csv_files = glob.glob("data/real_*.csv")
    if not csv_files:
        print("Error: No real data files found in data/")
        return
        
    df_list = []
    for f in csv_files:
        # Use on_bad_lines='skip' to ignore any corrupted high-speed serial packets
        temp_df = pd.read_csv(f, on_bad_lines='skip')
        df_list.append(temp_df)
        
    df = pd.concat(df_list, ignore_index=True)
    
    # --- BULLETPROOF PREPROCESSING ---
    # We only want the 64 subcarrier amplitude columns.
    # By observing the data collector, parts[2:66] are the 64 amplitudes.
    # That means data_2 through data_65. We will dynamically extract them.
    
    # 1. Isolate target
    y = df["label"].astype(str)
    
    # 2. Isolate features and force float extraction
    # Grab all columns that start with 'data_' except data_0 (CSIData string) and data_1 (RSSI)
    feature_cols = [c for c in df.columns if c.startswith('data_') and c not in ('data_0', 'data_1')]
    
    # If for some reason we don't have exactly 64, take the first 64
    if len(feature_cols) > 64:
        feature_cols = feature_cols[:64]
        
    X = df[feature_cols].copy()
    
    # Force absolute float conversion. If a string like "CSI_DATA" snuck into a data column, 
    # it becomes NaN.
    for col in X.columns:
        X[col] = pd.to_numeric(X[col], errors='coerce')
        
    # Replace any NaNs with 0 (which might have been caused by bad lines)
    X = X.fillna(0)
    
    # Lock the type to float32 so Scikit-Learn doesn't complain at all
    X = X.astype(np.float32)
    
    # ------------------------------------------------------------------------
    # HUGE ACCURACY FIX: Row-wise Normalization
    # Wi-Fi signal power shifts constantly. By subtracting the mean and dividing
    # by the standard deviation for *each packet individually*, the AI ignores
    # ambient signal drops and focuses purely on the "fingerprint" of the gesture.
    # ------------------------------------------------------------------------
    X_mean = X.mean(axis=1)
    X_std = X.std(axis=1) + 1e-8
    X = X.subtract(X_mean, axis=0).divide(X_std, axis=0)

    # Remove any rows where the label is weird (e.g. if the label column caught serial noise)
    valid_labels = ['empty', 'sitting', 'walking', 'falling']
    mask = y.isin(valid_labels)
    X = X[mask]
    y = y[mask]
    
    print(f"Dataset shape: {df.shape}")
    print("\nAction Distribution:")
    print(y.value_counts())

    # Split into Training (80%) and Testing (20%) sets
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    # Phase 3: Model Training
    print("\n--- Training Random Forest Classifier ---")
    rf_model = RandomForestClassifier(n_estimators=100, random_state=42)
    rf_model.fit(X_train, y_train)

    print("\n--- Training Support Vector Machine (SVM) ---")
    svm_model = SVC(kernel='rbf', C=1.0)
    svm_model.fit(X_train, y_train)

    # Phase 4: Evaluation
    print("\n--- Model Evaluation Results ---")
    
    rf_preds = rf_model.predict(X_test)
    rf_acc = accuracy_score(y_test, rf_preds)
    print(f"Random Forest Accuracy: {rf_acc * 100:.2f}%")
    
    svm_preds = svm_model.predict(X_test)
    svm_acc = accuracy_score(y_test, svm_preds)
    print(f"SVM Accuracy: {svm_acc * 100:.2f}%")
    
    print("\nDetailed Random Forest Report:")
    print(classification_report(y_test, rf_preds))
    
    # Save the best model
    best_model = rf_model if rf_acc > svm_acc else svm_model
    os.makedirs("models", exist_ok=True)
    with open("models/best_model.pkl", "wb") as f:
        pickle.dump(best_model, f)
    print("Saved best model to models/best_model.pkl")

if __name__ == "__main__":
    main()
