from sqlalchemy import select

from ..models import Machine
from .common import paginate


def get(session, machine_id, include_deleted=False, for_update=False):
    query = select(Machine).where(Machine.id == machine_id)
    if not include_deleted:
        query = query.where(Machine.deleted_at.is_(None))
    if for_update:                      # serialises writes for one machine (alert de-duplication)
        query = query.with_for_update()
    return session.scalar(query)


def search(session, limit, offset, status=None, machine_type=None, include_deleted=False):
    query = select(Machine)
    if not include_deleted:
        query = query.where(Machine.deleted_at.is_(None))
    if status:
        query = query.where(Machine.status == status)
    if machine_type:
        query = query.where(Machine.machine_type == machine_type)
    return paginate(session, query, [Machine.id], limit, offset)
