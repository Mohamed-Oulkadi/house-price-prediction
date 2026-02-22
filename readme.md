# Housing Price Prediction API

Django REST API that wraps the SGDRegressor house-price model with real-time
MongoDB change-stream retraining.

## Setup

```bash
pip install -r requirements.txt
python manage.py runserver
```

MongoDB must be running on `localhost:27017` with replica-set mode enabled
(required for change streams):

```bash
mongod --replSet rs0
# then once: mongosh --eval "rs.initiate()"
```

## Endpoints

| Method | URL | Description |
|--------|-----|-------------|
| GET | `/api/houses/` | List all houses (paginated) |
| POST | `/api/houses/` | Insert a house & feed to ML buffer |
| POST | `/api/predict/` | Predict price from features |
| GET | `/api/model/status/` | Model stats & health |
| POST | `/api/model/retrain/` | Force immediate retrain |

---

### POST `/api/houses/`

Insert a labelled house (with known price). Automatically triggers retraining
every `RETRAIN_EVERY` (default 20) inserts.

**Request body**
```json
{
  "area": 7420,
  "bedrooms": 4,
  "bathrooms": 2,
  "stories": 3,
  "parking": 2,
  "mainroad": "yes",
  "guestroom": "no",
  "basement": "no",
  "hotwaterheating": "no",
  "airconditioning": "yes",
  "prefarea": "yes",
  "furnishingstatus": "furnished",
  "price": 13300000
}
```

**Response `201`**
```json
{
  "inserted": true,
  "mongo_id": "664abc...",
  "buffered": true,
  "retrained": false
}
```

---

### POST `/api/predict/`

Predict price without needing a known label.

**Request body** — same fields as above, without `price`.

**Response `200`**
```json
{
  "predicted_price": 12845000.0
}
```

---

### GET `/api/model/status/`

**Response `200`**
```json
{
  "trained": true,
  "buffer_size": 100,
  "docs_ingested": 40,
  "train_samples": 80,
  "val_samples": 20,
  "val_mae": 541230.0,
  "retrain_count": 3
}
```

---

### POST `/api/model/retrain/`

Force retrain on the current in-memory buffer.

**Response `200`**
```json
{
  "status": "ok",
  "train_samples": 80,
  "val_samples": 20,
  "val_mae": 530000.0
}
```

---

### GET `/api/houses/?page=1&limit=50`

**Response `200`**
```json
{
  "total": 545,
  "page": 1,
  "limit": 50,
  "results": [...]
}
```

## Configuration

Edit `housing_api/settings.py`:

| Setting | Default | Description |
|---------|---------|-------------|
| `MONGO_URI` | `mongodb://localhost:27017/` | MongoDB connection string |
| `MONGO_DB` | `housing` | Database name |
| `MONGO_COLLECTION` | `houses` | Collection name |
| `MODEL_PATH` | `house_price_model.pkl` | Where the model is saved |
| `SCALER_PATH` | `house_price_scaler.pkl` | Where the scaler is saved |
| `BUFFER_SIZE` | `1000` | Rolling window of documents kept in memory |
| `RETRAIN_EVERY` | `20` | Retrain after every N new documents |
| `MIN_TRAIN_SIZE` | `10` | Minimum docs required before first train |