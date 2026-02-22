"""
apps.py
-------
Django AppConfig that initialises the MongoDB connection and the ML engine
singleton when the server starts. The change-stream listener is launched
in a background daemon thread so it doesn't block the main process.
"""

import threading
import logging

from django.apps import AppConfig

logger = logging.getLogger(__name__)


class PredictorConfig(AppConfig):
    name = "housing_api"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        # Avoid double-initialisation in Django's auto-reloader
        import os
        if os.environ.get("RUN_MAIN") == "true" or not _is_dev_server():
            self._startup()

    def _startup(self):
        from django.conf import settings
        from pymongo import MongoClient
        from . import ml_engine as eng
        from .ml_engine import MLEngine

        # ── MongoDB ───────────────────────────────────────────────────────────
        try:
            client     = MongoClient(settings.MONGO_URI, serverSelectionTimeoutMS=3000)
            client.admin.command("ping")           # fail fast if Mongo is down
            db         = client[settings.MONGO_DB]
            collection = db[settings.MONGO_COLLECTION]
            logger.info("Connected to MongoDB at %s", settings.MONGO_URI)
        except Exception as exc:
            logger.warning("MongoDB unavailable (%s). API will start without DB.", exc)
            collection = None

        # ── ML engine singleton ───────────────────────────────────────────────
        eng.engine = MLEngine(
            model_path     = settings.MODEL_PATH,
            scaler_path    = settings.SCALER_PATH,
            buffer_size    = settings.BUFFER_SIZE,
            retrain_every  = settings.RETRAIN_EVERY,
            min_train_size = settings.MIN_TRAIN_SIZE,
        )

        # Store collection on the engine so views can reach it
        eng.engine.collection = collection

        if collection is not None:
            # Initial bulk train on existing docs
            existing = list(collection.find({}, {}))
            result   = eng.engine.initial_train(existing)
            logger.info("Initial training result: %s", result)

            # Start change-stream listener in background
            t = threading.Thread(
                target=_change_stream_listener,
                args=(collection, eng.engine),
                daemon=True,
                name="mongo-change-stream",
            )
            t.start()
            logger.info("Change-stream listener started.")


def _change_stream_listener(collection, engine):
    """Background thread: watches MongoDB for inserts/updates and ingests them."""
    import logging
    log = logging.getLogger(__name__)

    pipeline = [{"$match": {"operationType": {"$in": ["insert", "update", "replace", "delete"]}}}]

    try:
        with collection.watch(pipeline, full_document="updateLookup") as stream:
            for change in stream:
                op = change["operationType"]
                
                if op == "delete":
                    doc_id = change["documentKey"]["_id"]
                    result = engine.eject(doc_id)
                    log.info(
                        "Change-stream eject | op=%s id=%s ejected=%s",
                        op, doc_id, result.get("ejected"),
                    )
                    continue

                doc = change.get("fullDocument", {})
                if not doc or "price" not in doc:
                    continue

                result = engine.ingest(doc)
                log.info(
                    "Change-stream ingest | op=%s price=%s retrained=%s",
                    op, doc.get("price"), result.get("retrained"),
                )
    except Exception as exc:
        log.error("Change-stream listener crashed: %s", exc)


def _is_dev_server():
    """Return True when running under `manage.py runserver`."""
    import sys
    return "runserver" in sys.argv