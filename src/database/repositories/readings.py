from sqlalchemy import select

from ..models import SensorReading
from .common import date_range, paginate


def get(session, reading_id):
    return session.get(SensorReading, reading_id)


def search(session, machine_id, limit, offset, start=None, end=None):
    query = date_range(select(SensorReading).where(SensorReading.machine_id == machine_id),
                       SensorReading.recorded_at, start, end)
    return paginate(session, query, [SensorReading.recorded_at.desc(), SensorReading.id.desc()], limit, offset)
