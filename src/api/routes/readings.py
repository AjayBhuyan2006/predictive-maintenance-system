from fastapi import APIRouter, Depends

from database.repositories import predictions, readings

from ..dependencies import DbId, get_session, viewer
from ..schemas.common import error_responses
from ..schemas.reading import ReadingDetail
from ..services.errors import NotFoundError

router = APIRouter(prefix="/readings", tags=["readings"])


@router.get("/{reading_id}", response_model=ReadingDetail, summary="Get a reading and its prediction",
            responses=error_responses(401, 404, 422, 503), dependencies=[Depends(viewer)])
def get_reading(reading_id: DbId, session=Depends(get_session)):
    reading = readings.get(session, reading_id)
    if reading is None:
        raise NotFoundError("Reading not found.")
    return {"reading": reading, "prediction": predictions.get_for_reading(session, reading_id)}
