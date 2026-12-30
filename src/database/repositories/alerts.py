from sqlalchemy import select

from ..models import MaintenanceAlert as Alert
from .common import paginate


def get(session, alert_id, for_update=False):
    query = select(Alert).where(Alert.id == alert_id)
    if for_update:
        query = query.with_for_update()
    return session.scalar(query)


def get_active(session, machine_id, alert_type):
    return session.scalar(select(Alert).where(Alert.machine_id == machine_id, Alert.alert_type == alert_type,
                                              Alert.status != "resolved").with_for_update())


def search(session, limit, offset, status=None, machine_id=None, severity=None):
    query = select(Alert)
    if status:
        query = query.where(Alert.status == status)
    if machine_id is not None:
        query = query.where(Alert.machine_id == machine_id)
    if severity:
        query = query.where(Alert.severity == severity)
    return paginate(session, query, [Alert.created_at.desc(), Alert.id.desc()], limit, offset)
