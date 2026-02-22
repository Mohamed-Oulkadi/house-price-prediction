"""
ml_engine.py
------------
Thread-safe singleton that wraps the SGDRegressor + StandardScaler logic.
All model state lives here; views call into this module.
"""

import threading
import joblib
import numpy as np
from collections import deque
from sklearn.linear_model import SGDRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error
import warnings

warnings.filterwarnings("ignore")

# ── Feature schema ────────────────────────────────────────────────────────────

BINARY_COLS = [
    "mainroad", "guestroom", "basement",
    "hotwaterheating", "airconditioning", "prefarea",
]

FURNISHING_MAP = {"furnished": 2, "semi-furnished": 1, "unfurnished": 0}

FEATURE_COLS = [
    "area", "bedrooms", "bathrooms", "stories",
    "mainroad", "guestroom", "basement",
    "hotwaterheating", "airconditioning", "parking",
    "prefarea", "furnishingstatus",
]


# ── Preprocessing ─────────────────────────────────────────────────────────────

def preprocess_doc(doc, require_price=True):
    """
    Convert a raw document dict into (X, y).

    Parameters
    ----------
    doc          : dict  – raw house document
    require_price: bool  – if False, y is returned as None (for prediction)

    Returns
    -------
    (X: np.ndarray shape (1, n_features), y: float | None)
    or (None, None) on error.
    """
    try:
        features = {
            "area":      float(doc["area"]),
            "bedrooms":  float(doc["bedrooms"]),
            "bathrooms": float(doc["bathrooms"]),
            "stories":   float(doc["stories"]),
            "parking":   float(doc["parking"]),
        }

        for col in BINARY_COLS:
            features[col] = 1.0 if str(doc.get(col, "no")).lower() == "yes" else 0.0

        features["furnishingstatus"] = float(
            FURNISHING_MAP.get(str(doc.get("furnishingstatus", "unfurnished")).lower(), 0)
        )

        X = np.array([[features[col] for col in FEATURE_COLS]])
        y = float(doc["price"]) if require_price else None
        return X, y

    except (KeyError, ValueError, TypeError) as exc:
        return None, str(exc)


# ── Singleton engine ──────────────────────────────────────────────────────────

class MLEngine:
    """
    Holds the model, scaler, rolling buffer, and training statistics.
    Instantiated once at app startup (see apps.py).
    """

    def __init__(self, model_path, scaler_path, buffer_size, retrain_every, min_train_size):
        self.model_path     = model_path
        self.scaler_path    = scaler_path
        self.retrain_every  = retrain_every
        self.min_train_size = min_train_size

        self._lock          = threading.Lock()
        self._buffer        = deque(maxlen=buffer_size)
        self._counter       = 0          # total docs ingested since startup
        self._trained       = False      # has the model been trained at all?

        # Public-facing stats (updated after every retrain)
        self.stats = {
            "train_samples": 0,
            "val_samples":   0,
            "val_mae":       None,
            "retrain_count": 0,
        }

        self.model, self.scaler = self._load_or_create()

    # ── Persistence ───────────────────────────────────────────────────────────

    def _load_or_create(self):
        try:
            model  = joblib.load(self.model_path)
            scaler = joblib.load(self.scaler_path)
            self._trained = True
            return model, scaler
        except FileNotFoundError:
            model = SGDRegressor(
                learning_rate="adaptive",
                eta0=0.01,
                max_iter=1,
                tol=None,
                warm_start=True,
            )
            scaler = StandardScaler()
            return model, scaler

    def _save(self):
        joblib.dump(self.model,  self.model_path)
        joblib.dump(self.scaler, self.scaler_path)

    # ── Buffer helpers ────────────────────────────────────────────────────────

    def _build_arrays(self, docs):
        X_list, y_list = [], []
        for doc in docs:
            X, y = preprocess_doc(doc, require_price=True)
            if X is not None and y is not None:
                X_list.append(X[0])
                y_list.append(y)
        if not X_list:
            return np.empty((0, len(FEATURE_COLS))), np.empty(0)
        return np.array(X_list), np.array(y_list)

    # ── Initial bulk training ─────────────────────────────────────────────────

    def initial_train(self, docs):
        """Train on all existing MongoDB documents at startup."""
        if not docs:
            return {"status": "skipped", "reason": "no existing data"}

        X_all, y_all = self._build_arrays(docs)
        if len(X_all) == 0:
            return {"status": "skipped", "reason": "no valid documents"}

        with self._lock:
            self._buffer.extend(docs)
            self.scaler.fit(X_all)
            X_scaled = self.scaler.transform(X_all)
            self.model.partial_fit(X_scaled, y_all)

            mae = mean_absolute_error(y_all, self.model.predict(X_scaled))
            self._trained = True
            self.stats.update({
                "train_samples": len(y_all),
                "val_samples":   0,
                "val_mae":       round(mae, 2),
                "retrain_count": self.stats["retrain_count"] + 1,
            })
            self._save()

        return {"status": "ok", "samples": len(y_all), "train_mae": round(mae, 2)}

    # ── Incremental ingest ────────────────────────────────────────────────────

    def ingest(self, doc):
        """
        Add a document to the rolling buffer and trigger retraining
        if the counter threshold is reached.

        Returns a dict describing what happened.
        """
        result = {"buffered": True, "retrained": False}

        # Ensure we have some form of ID for the doc if passed as dict
        # (Change stream provides this, API post might need to add it)
        with self._lock:
            self._buffer.append(doc)
            self._counter += 1
            should_train = (
                self._counter % self.retrain_every == 0
                or (not self._trained and len(self._buffer) >= self.min_train_size)
            )

        if should_train:
            retrain_result = self._retrain()
            result["retrained"]     = True
            result["retrain_stats"] = retrain_result

        return result

    def eject(self, doc_id):
        """
        Remove a document from the buffer by its MongoDB ID (as string)
         and trigger an immediate retrain.
        """
        doc_id = str(doc_id)
        found = False
        with self._lock:
            # We search for the doc with the matching id
            new_buffer = deque(maxlen=self._buffer.maxlen)
            for d in self._buffer:
                if str(d.get("_id")) == doc_id:
                    found = True
                    continue
                new_buffer.append(d)
            self._buffer = new_buffer

        if found:
            retrain_result = self._retrain()
            return {"status": "ok", "ejected": True, "retrain_stats": retrain_result}
        
        return {"status": "skipped", "reason": "document not in buffer", "ejected": False}

    # ── Retraining ────────────────────────────────────────────────────────────

    def _retrain(self):
        """
        Internal retrain — called while NOT holding _lock (it re-acquires it).
        80 % oldest docs → train | 20 % newest docs → validation.
        """
        with self._lock:
            docs = list(self._buffer)

        if len(docs) < self.min_train_size:
            return {"status": "skipped", "reason": f"need {self.min_train_size} docs"}

        split_idx  = max(1, int(len(docs) * 0.8))
        train_docs = docs[:split_idx]
        val_docs   = docs[split_idx:]

        X_train, y_train = self._build_arrays(train_docs)
        X_val,   y_val   = self._build_arrays(val_docs)

        if len(X_train) == 0:
            return {"status": "skipped", "reason": "no valid training samples"}

        with self._lock:
            self.scaler.fit(X_train)
            X_train_scaled = self.scaler.transform(X_train)
            self.model.partial_fit(X_train_scaled, y_train)

            val_mae = None
            if len(X_val) > 0:
                X_val_scaled = self.scaler.transform(X_val)
                val_mae = round(mean_absolute_error(y_val, self.model.predict(X_val_scaled)), 2)

            self._trained = True
            self.stats.update({
                "train_samples": len(y_train),
                "val_samples":   len(y_val),
                "val_mae":       val_mae,
                "retrain_count": self.stats["retrain_count"] + 1,
            })
            self._save()

        return {
            "status":        "ok",
            "train_samples": len(y_train),
            "val_samples":   len(y_val),
            "val_mae":       val_mae,
        }

    def force_retrain(self):
        """Public method to trigger an immediate retrain (e.g. via API endpoint)."""
        return self._retrain()

    # ── Prediction ────────────────────────────────────────────────────────────

    def predict(self, doc):
        """
        Predict house price.

        Returns
        -------
        {"predicted_price": float} on success
        {"error": str}             on failure
        """
        if not self._trained:
            return {"error": "Model has not been trained yet."}

        X, err = preprocess_doc(doc, require_price=False)
        if X is None:
            return {"error": f"Invalid input: {err}"}

        with self._lock:
            X_scaled = self.scaler.transform(X)
            price    = self.model.predict(X_scaled)[0]

        return {"predicted_price": round(float(price), 2)}

    # ── Status ────────────────────────────────────────────────────────────────

    def status(self):
        with self._lock:
            return {
                "trained":        self._trained,
                "buffer_size":    len(self._buffer),
                "docs_ingested":  self._counter,
                **self.stats,
            }


# Module-level singleton — populated by apps.py at startup
engine: MLEngine | None = None