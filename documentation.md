# Housing Price Prediction — `script.py` Documentation

## Overview

`script.py` is a **real-time, self-updating machine learning pipeline** for predicting house prices. It connects to a local MongoDB database, trains a regression model on existing housing data, and **continuously retrains** as new documents are inserted or updated — using MongoDB Change Streams to detect changes in real time.

---

## Architecture

```mermaid
flowchart TD
    A[MongoDB Collection: housing.houses] -->|Initial bulk load| B[Initial Training]
    B --> C[SGDRegressor Model + StandardScaler]
    C -->|Saved| D[house_price_model.pkl / house_price_scaler.pkl]
    A -->|Change Stream watch| E[listen_for_changes]
    E -->|New insert/update| F[Buffer deque max=1000]
    F -->|Every 20 docs| G[Retrain Thread]
    G --> C
    C -->|predict| H[predict_price]
```

---

## Key Components

### Configuration (`CONFIG` block)

| Variable | Value | Purpose |
|---|---|---|
| `MONGO_URI` | `mongodb://localhost:27017/` | MongoDB connection string |
| `DB_NAME` | `housing` | Database name |
| `COLLECTION_NAME` | `houses` | Collection name |
| `MODEL_PATH` | `house_price_model.pkl` | Saved model file |
| `SCALER_PATH` | `house_price_scaler.pkl` | Saved scaler file |
| `BUFFER_SIZE` | `1000` | Max records held in memory |
| `RETRAIN_EVERY` | `20` | Retrain every N new documents |
| `MIN_TRAIN_SIZE` | `10` | Minimum docs required before first train |

---

### Features Used

| Feature | Type | Encoding |
|---|---|---|
| `area` | Numeric | Raw float |
| `bedrooms` | Numeric | Raw float |
| `bathrooms` | Numeric | Raw float |
| `stories` | Numeric | Raw float |
| `parking` | Numeric | Raw float |
| `mainroad` | Binary yes/no | 1.0 / 0.0 |
| `guestroom` | Binary yes/no | 1.0 / 0.0 |
| `basement` | Binary yes/no | 1.0 / 0.0 |
| `hotwaterheating` | Binary yes/no | 1.0 / 0.0 |
| `airconditioning` | Binary yes/no | 1.0 / 0.0 |
| `prefarea` | Binary yes/no | 1.0 / 0.0 |
| `furnishingstatus` | Categorical | furnished=2, semi=1, unfurnished=0 |

**Target:** `price` (float)

---

### Functions

#### `preprocess_doc(doc)`
Converts a raw MongoDB document into a feature vector `(X, y)`. Returns `(None, None)` on invalid/missing fields.

#### `load_or_create_model()`
Loads `SGDRegressor` + `StandardScaler` from `.pkl` files if they exist; otherwise creates fresh instances.

#### `initial_train(collection, model, scaler)`
Fetches all existing documents from MongoDB and trains the model before entering the change stream loop.

#### `retrain(model, scaler, buffer, is_first_train)`
Called on a background thread every `RETRAIN_EVERY` new documents. Retrains on the full in-memory buffer, evaluates MAE, and saves updated `.pkl` files.

#### `listen_for_changes(collection, model, scaler)`
Opens a MongoDB **Change Stream** (`collection.watch()`) and listens indefinitely for `insert`, `update`, and `replace` operations. Each new document is added to a rolling buffer. Triggers retraining in a background thread when the counter threshold is hit.

#### `predict_price(model, scaler, sample_doc)`
Preprocesses a sample doc and returns the model's predicted price.

---

## How to Recreate From Scratch

### 1. Prerequisites

- **Python 3.13** (or compatible 3.x)
- **MongoDB 8.x** installed as a Windows service
- `mongosh` shell (downloaded separately from MongoDB)

### 2. Install Python Dependencies

```powershell
pip install pymongo scikit-learn joblib numpy pandas
```

### 3. Configure MongoDB as a Replica Set

> [!IMPORTANT]
> MongoDB **Change Streams require a Replica Set**. A standalone MongoDB instance will throw `OperationFailure`. This is the most critical setup step.

**Step 3a — Edit `mongod.cfg`** (requires admin/elevated access):

Located at: `C:\Program Files\MongoDB\Server\8.2\bin\mongod.cfg`

```yaml
# mongod.conf
storage:
  dbPath: C:\Program Files\MongoDB\Server\8.2\data
systemLog:
  destination: file
  logAppend: true
  path: C:\Program Files\MongoDB\Server\8.2\log\mongod.log
net:
  port: 27017
  bindIp: 127.0.0.1
replication:
  replSetName: rs0
```

> [!WARNING]
> The `replication:` block must be YAML-indented correctly and lowercase. Incorrect casing (`Storage:` instead of `storage:`) or double backslashes in paths will prevent MongoDB from starting.

**Step 3b — Restart MongoDB service** (must run as Administrator):

```powershell
# Run this in an elevated (Admin) PowerShell:
Stop-Service MongoDB -Force
Start-Sleep 3
Start-Service MongoDB
```

**Step 3c — Initiate the Replica Set** (one-time only):

```powershell
& "C:\Users\<YourName>\Documents\Programs\mongosh-2.6.0-win32-x64\bin\mongosh.exe" --eval "rs.initiate({_id: 'rs0', members: [{_id: 0, host: 'localhost:27017'}]})"
```

Expected output: `{ ok: 1 }`

---

### 4. Seed the Database (Optional)

Insert some test documents into `housing.houses`:

```javascript
// In mongosh:
use housing
db.houses.insertMany([
  { area: 7420, bedrooms: 4, bathrooms: 2, stories: 3, mainroad: "yes",
    guestroom: "no", basement: "no", hotwaterheating: "no",
    airconditioning: "yes", parking: 2, prefarea: "yes",
    furnishingstatus: "furnished", price: 13300000 },
  { area: 8960, bedrooms: 4, bathrooms: 4, stories: 4, mainroad: "yes",
    guestroom: "no", basement: "no", hotwaterheating: "no",
    airconditioning: "yes", parking: 3, prefarea: "no",
    furnishingstatus: "furnished", price: 12250000 }
])
```

### 5. Run the Script

```powershell
python script.py
```

Expected output:
```
[INFO] Created new model.        ← or "Loaded existing model" on subsequent runs
[INFO] Loading existing data from MongoDB for initial training...
[MODEL] Initial training done | Samples: N | MAE: X
[PREDICT] Sample house predicted price: X,XXX,XXX
[INFO] Buffer pre-filled with N existing documents.
[INFO] Listening for new inserts on 'houses'...
```

The script runs **indefinitely**. Press `Ctrl+C` to stop.

---

## Errors Encountered & Fixes

### ❌ Error 1 — `pymongo.errors.OperationFailure`

```
pymongo.errors.OperationFailure: ... not running with --replSet
```

**Cause:** `collection.watch()` (Change Streams) requires MongoDB to run as a **Replica Set**, not as a standalone node.

**Fix:** Add `replication: replSetName: rs0` to `mongod.cfg`, restart MongoDB with admin privileges, and run `rs.initiate()` in `mongosh`. *(See Setup Step 3 above.)*

---

### ❌ Error 2 — `ModuleNotFoundError: No module named 'pymongo'`

```
ModuleNotFoundError: No module named 'pymongo'
```

**Cause:** `pymongo` was not installed for the Python 3.13 interpreter being used.

**Fix:**
```powershell
& "C:\Users\Mohamed\AppData\Local\Programs\Python\Python313\python.exe" -m pip install pymongo
```

---

### ❌ Error 3 — `Access is denied` when restarting MongoDB service

```
System error 5 has occurred. Access is denied.
```

**Cause:** Restarting a Windows service via `net stop` or `Stop-Service` requires Administrator privileges, and the terminal was not elevated.

**Fix:** Use `Start-Process powershell -Verb RunAs` to launch an elevated shell:

```powershell
Start-Process powershell -Verb RunAs -ArgumentList "-Command", "Stop-Service MongoDB -Force; Start-Sleep 3; Start-Service MongoDB" -Wait
```

---

### ❌ Error 4 — MongoDB fails to start after config edit

**Cause:** The config file written via PowerShell here-strings had two problems:
1. `Storage:` was capitalized (should be `storage:`)
2. Path backslashes were doubled (`C:\\Program Files\\...` instead of `C:\Program Files\...`)

MongoDB's YAML parser rejected the malformed config silently, and the service stopped immediately.

**Fix:** Write the config manually with correct lowercase YAML keys and single backslashes (see the config template in Step 3a above), using an elevated PowerShell session.

---

### ❌ Error 5 — `mongosh` not found in MongoDB bin directory

**Cause:** Since MongoDB 6.x, `mongosh` is a **separate download** from the MongoDB Server. It is not included in the `Server\bin\` folder.

**Fix:** Download `mongosh` from [mongodb.com/try/download/shell](https://www.mongodb.com/try/download/shell) and use its full path when running commands:

```powershell
& "C:\Users\<YourName>\Documents\Programs\mongosh-2.6.0-win32-x64\bin\mongosh.exe" ...
```

---

## File Outputs

| File | Description |
|---|---|
| `house_price_model.pkl` | Serialized `SGDRegressor` model (updated on each retrain) |
| `house_price_scaler.pkl` | Serialized `StandardScaler` (fit on buffer data) |

---

## Notes & Limitations

- **Same-buffer evaluation:** MAE is computed on training data itself (no separate test set), so it's an optimistic estimate.
- **Thread safety:** The `retrain()` function is spawned on a background thread but shares `model` and `scaler` references without deep locking — suitable for demo use.
- **No authentication:** The MongoDB URI uses no credentials. For production, add `username:password@` to the URI and configure MongoDB security.
- **Change Streams persistence:** If the script crashes and restarts, it will retrain on all existing data from scratch but will miss any changes that happened while it was down (no resume token saved).
