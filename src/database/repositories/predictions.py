from sqlalchemy import select

from ..models import Prediction
from .common import date_range, paginate


def get(session, prediction_id):
    return session.get(Prediction, prediction_id)


def get_for_reading(session, reading_id):
    return session.scalar(select(Prediction).where(Prediction.sensor_reading_id == reading_id))


def search(session, limit, offset, machine_id=None, risk_level=None, start=None, end=None):
    query = select(Prediction)
    if machine_id is not None:
        query = query.where(Prediction.machine_id == machine_id)
    if risk_level is not None:
        query = query.where(Prediction.risk_level == risk_level)
    query = date_range(query, Prediction.created_at, start, end)
    return paginate(session, query, [Prediction.created_at.desc(), Prediction.id], limit, offset)
