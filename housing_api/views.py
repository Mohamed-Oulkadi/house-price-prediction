"""
views.py
--------
Endpoint          Method   Description
/api/houses/      GET      List all houses from MongoDB
/api/houses/      POST     Insert a house, ingest into ML buffer
/api/predict/     POST     Predict price from house features
/api/model/status GET      Model stats & health
/api/model/retrain POST    Force an immediate retrain
"""

import logging
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from bson import ObjectId
from . import ml_engine as eng
from .serializer import HouseSerializer, PredictSerializer

logger = logging.getLogger(__name__)


def _engine():
    if eng.engine is None:
        raise RuntimeError("ML engine not initialised.")
    return eng.engine


# ── /api/houses/ ──────────────────────────────────────────────────────────────

class HouseListView(APIView):

    def get(self, request):
        """Return all house documents stored in MongoDB."""
        engine = _engine()
        if engine.collection is None:
            return Response(
                {"error": "MongoDB is not available."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        page  = int(request.query_params.get("page",  1))
        limit = int(request.query_params.get("limit", 50))
        skip  = (page - 1) * limit

        docs  = list(
            engine.collection.find({}, {"_id": 0}).skip(skip).limit(limit)
        )
        total = engine.collection.count_documents({})

        return Response({
            "total": total,
            "page":  page,
            "limit": limit,
            "results": docs,
        })

    def post(self, request):
        """
        Insert a new house into MongoDB and feed it to the ML buffer.
        Retraining is triggered automatically every N inserts.
        """
        serializer = HouseSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        doc    = serializer.validated_data
        engine = _engine()

        # Persist to MongoDB (if available)
        mongo_id = None
        if engine.collection is not None:
            result   = engine.collection.insert_one({**doc})
            mongo_id = str(result.inserted_id)

        # Ingest into rolling buffer (may trigger retrain)
        # We need the mongo_id in the doc if we want to be able to eject it later
        doc_with_id = {**doc, "_id": mongo_id}
        ingest_result = engine.ingest(doc_with_id)

        return Response(
            {
                "inserted": True,
                "mongo_id": mongo_id,
                **ingest_result,
            },
            status=status.HTTP_201_CREATED,
        )


class HouseDetailView(APIView):
    """
    Handle individual house operations.
    """

    def delete(self, request, pk):
        """
        Delete a house from MongoDB and eject it from the ML engine buffer.
        """
        engine = _engine()
        logger.info("Delete request for pk=%s", pk)
        
        # 1. Delete from MongoDB
        if engine.collection is not None:
            try:
                obj_id = ObjectId(pk)
                result = engine.collection.delete_one({"_id": obj_id})
                logger.info("Mongo delete result: acknowledged=%s deleted_count=%s", result.acknowledged, result.deleted_count)
                if result.deleted_count == 0:
                    return Response({"error": f"House with id {pk} not found in database."}, status=status.HTTP_404_NOT_FOUND)
            except Exception as exc:
                logger.error("Mongo delete error: %s", exc)
                return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        # 2. Eject from ML buffer and retrain
        eject_result = engine.eject(pk)
        logger.info("Engine eject result: %s", eject_result)

        return Response({
            "deleted": True,
            **eject_result
        }, status=status.HTTP_200_OK)


# ── /api/predict/ ─────────────────────────────────────────────────────────────

class PredictView(APIView):

    def post(self, request):
        """Predict the price of a house from its features."""
        serializer = PredictSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        result = _engine().predict(serializer.validated_data)

        if "error" in result:
            return Response(result, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        return Response(result)


# ── /api/model/status/ ────────────────────────────────────────────────────────

class ModelStatusView(APIView):

    def get(self, request):
        """Return current model statistics."""
        return Response(_engine().status())


# ── /api/model/retrain/ ───────────────────────────────────────────────────────

class ModelRetrainView(APIView):

    def post(self, request):
        """Force an immediate retrain on the current buffer."""
        result = _engine().force_retrain()
        http_status = (
            status.HTTP_200_OK
            if result.get("status") == "ok"
            else status.HTTP_400_BAD_REQUEST
        )
        return Response(result, status=http_status)