import time
import threading
import joblib
import numpy as np
import pandas as pd
from collections import deque
from pymongo import MongoClient
from sklearn.linear_model import SGDRegressor
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.metrics import mean_absolute_error
import warnings
warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────
MONGO_URI        = "mongodb://localhost:27017/"
DB_NAME          = "housing"
COLLECTION_NAME  = "houses"
MODEL_PATH       = "house_price_model.pkl"
SCALER_PATH      = "house_price_scaler.pkl"
BUFFER_SIZE      = 1000   # max records to keep in memory
RETRAIN_EVERY    = 20     # retrain every N new documents
MIN_TRAIN_SIZE   = 10     # minimum docs before first training

# Sample house used for prediction after every retrain
SAMPLE_DOC = {
    "area": 7420, "bedrooms": 4, "bathrooms": 2, "stories": 3,
    "mainroad": "yes", "guestroom": "no", "basement": "no",
    "hotwaterheating": "no", "airconditioning": "yes",
    "parking": 2, "prefarea": "yes", "furnishingstatus": "furnished"
}

# ─────────────────────────────────────────────
# FEATURE ENGINEERING
# ─────────────────────────────────────────────
BINARY_COLS = [
    "mainroad", "guestroom", "basement",
    "hotwaterheating", "airconditioning", "prefarea"
]

FURNISHING_MAP = {
    "furnished": 2,
    "semi-furnished": 1,
    "unfurnished": 0
}

FEATURE_COLS = [
    "area", "bedrooms", "bathrooms", "stories",
    "mainroad", "guestroom", "basement",
    "hotwaterheating", "airconditioning", "parking",
    "prefarea", "furnishingstatus"
]

def preprocess_doc(doc):
    """Convert a raw MongoDB document into a feature vector."""
    try:
        features = {}

        # Numeric fields
        features["area"]       = float(doc["area"])
        features["bedrooms"]   = float(doc["bedrooms"])
        features["bathrooms"]  = float(doc["bathrooms"])
        features["stories"]    = float(doc["stories"])
        features["parking"]    = float(doc["parking"])

        # Binary yes/no fields
        for col in BINARY_COLS:
            features[col] = 1.0 if doc.get(col, "no").lower() == "yes" else 0.0

        # Furnishing status
        features["furnishingstatus"] = float(
            FURNISHING_MAP.get(doc.get("furnishingstatus", "unfurnished").lower(), 0)
        )

        X = np.array([[features[col] for col in FEATURE_COLS]])
        y = float(doc["price"])
        return X, y

    except (KeyError, ValueError, TypeError) as e:
        print(f"[WARN] Skipping invalid document: {e}")
        return None, None


# ─────────────────────────────────────────────
# MODEL & SCALER
# ─────────────────────────────────────────────
def load_or_create_model():
    try:
        model  = joblib.load(MODEL_PATH)
        scaler = joblib.load(SCALER_PATH)
        print("[INFO] Loaded existing model from disk.")
    except FileNotFoundError:
        model  = SGDRegressor(
            learning_rate="adaptive",
            eta0=0.01,
            max_iter=1,
            tol=None,
            warm_start=True
        )
        scaler = StandardScaler()
        print("[INFO] Created new model.")
    return model, scaler


# ─────────────────────────────────────────────
# TRAINING
# ─────────────────────────────────────────────
def retrain(model, scaler, buffer, is_first_train):
    """Retrain model using a time-based 80/20 train/validation split.

    The deque preserves insertion order, so the first 80% are the oldest
    (training) docs and the last 20% are the most recent (validation) docs.
    MAE is computed on the held-out validation set — not the training data.
    """
    df_list = list(buffer)
    if len(df_list) < MIN_TRAIN_SIZE:
        print(f"[INFO] Not enough data yet ({len(df_list)}/{MIN_TRAIN_SIZE})")
        return model, scaler, is_first_train

    # ── Time-based split (80 % train | 20 % validation) ──────────────────
    split_idx = max(1, int(len(df_list) * 0.8))
    train_docs = df_list[:split_idx]
    val_docs   = df_list[split_idx:]

    def build_arrays(docs):
        X_list, y_list = [], []
        for doc in docs:
            X, y = preprocess_doc(doc)
            if X is not None:
                X_list.append(X[0])
                y_list.append(y)
        return np.array(X_list), np.array(y_list)

    X_train, y_train = build_arrays(train_docs)
    X_val,   y_val   = build_arrays(val_docs)

    if len(X_train) == 0:
        print("[WARN] No valid training samples — skipping retrain.")
        return model, scaler, is_first_train

    # Fit scaler on training data only, then transform both sets
    scaler.fit(X_train)
    X_train_scaled = scaler.transform(X_train)

    # Train on the older 80 %
    model.partial_fit(X_train_scaled, y_train)

    # Evaluate on the most-recent 20 % (out-of-sample)
    if len(X_val) > 0:
        X_val_scaled = scaler.transform(X_val)
        val_mae = mean_absolute_error(y_val, model.predict(X_val_scaled))
        mae_str = f"Val-MAE (last {len(y_val)}): {val_mae:,.0f}"
    else:
        mae_str = "Val-MAE: N/A (not enough data for split)"

    # Save to disk
    joblib.dump(model, MODEL_PATH)
    joblib.dump(scaler, SCALER_PATH)

    print(f"[MODEL] Updated | Train: {len(y_train)} | {mae_str}")

    # Re-predict on sample house after every retrain
    predicted = predict_price(model, scaler, SAMPLE_DOC)
    if predicted:
        print(f"[PREDICT] Sample house updated price: {predicted:,.0f}")

    return model, scaler, False


# ─────────────────────────────────────────────
# INITIAL TRAINING (on existing data in DB)
# ─────────────────────────────────────────────
def initial_train(collection, model, scaler):
    print("[INFO] Loading existing data from MongoDB for initial training...")
    docs = list(collection.find({}, {"_id": 0}))

    if not docs:
        print("[INFO] No existing data found. Waiting for new data...")
        return model, scaler

    X_all, y_all = [], []
    for doc in docs:
        X, y = preprocess_doc(doc)
        if X is not None:
            X_all.append(X[0])
            y_all.append(y)

    X_all  = np.array(X_all)
    y_all  = np.array(y_all)

    scaler.fit(X_all)
    X_scaled = scaler.transform(X_all)
    model.partial_fit(X_scaled, y_all)

    mae = mean_absolute_error(y_all, model.predict(X_scaled))
    joblib.dump(model, MODEL_PATH)
    joblib.dump(scaler, SCALER_PATH)

    print(f"[MODEL] Initial training done | Samples: {len(y_all)} | MAE: {mae:,.0f}")
    return model, scaler


# ─────────────────────────────────────────────
# CHANGE STREAM LISTENER
# ─────────────────────────────────────────────
def listen_for_changes(collection, model, scaler):
    buffer         = deque(maxlen=BUFFER_SIZE)
    counter        = 0
    is_first_train = True
    lock           = threading.Lock()

    # Pre-fill buffer with existing data
    for doc in collection.find({}, {"_id": 0}):
        buffer.append(doc)

    print(f"[INFO] Buffer pre-filled with {len(buffer)} existing documents.")
    print(f"[INFO] Listening for new inserts on '{COLLECTION_NAME}'...\n")

    pipeline = [{"$match": {"operationType": {"$in": ["insert", "update", "replace"]}}}]

    with collection.watch(pipeline, full_document="updateLookup") as stream:
        for change in stream:
            op   = change["operationType"]
            doc  = change.get("fullDocument", {})

            if not doc or "price" not in doc:
                continue

            # Remove MongoDB internal fields
            doc.pop("_id", None)

            with lock:
                buffer.append(doc)
                counter += 1

                print(f"[NEW DOC] op={op} | price={doc.get('price')} | "
                      f"area={doc.get('area')} | buffer={len(buffer)}")

                # Retrain every N new documents
                if counter % RETRAIN_EVERY == 0 or (is_first_train and len(buffer) >= MIN_TRAIN_SIZE):
                    t = threading.Thread(
                        target=lambda: retrain(model, scaler, buffer, is_first_train)
                    )
                    t.start()


# ─────────────────────────────────────────────
# PREDICTION HELPER
# ─────────────────────────────────────────────
def predict_price(model, scaler, sample_doc):
    """Use the trained model to predict a house price."""
    X, _ = preprocess_doc({**sample_doc, "price": 0})
    if X is None:
        return None
    X_scaled = scaler.transform(X)
    return model.predict(X_scaled)[0]


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
if __name__ == "__main__":
    # Connect
    client     = MongoClient(MONGO_URI)
    db         = client[DB_NAME]
    collection = db[COLLECTION_NAME]

    # Load or create model
    model, scaler = load_or_create_model()

    # Train on existing data first
    model, scaler = initial_train(collection, model, scaler)

    # Initial prediction using the global sample house
    predicted = predict_price(model, scaler, SAMPLE_DOC)
    if predicted:
        print(f"\n[PREDICT] Sample house initial price: {predicted:,.0f}\n")

    # Start listening for real-time updates
    try:
        listen_for_changes(collection, model, scaler)
    except KeyboardInterrupt:
        print("\n[INFO] Stopped.")
    finally:
        client.close()