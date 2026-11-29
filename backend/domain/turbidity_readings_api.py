from fastapi import APIRouter, Depends

from core.auth import actor, allow
from core.audit import record
from core.db import transaction
from core.records import scan
from domain import turbidity_readings_service as service
from domain.turbidity_readings_model import turbidity_readings
from domain.turbidity_readings_schemas import SubmitReading, RetrySuspended, WorkbenchQuery

router = APIRouter()


@router.get('/turbidity_readings')
def list_readings(user=Depends(actor)):
    with transaction() as conn:
        return scan(conn, turbidity_readings)


@router.post('/turbidity_readings/submit')
def submit_reading(data: SubmitReading, user=Depends(actor)):
    allow(user, ('operator', 'reviewer'))
    with transaction() as conn:
        output = service.submit_reading(conn, user, data)
        record(conn, user, 'turbidity_readings.submit')
        return output


@router.post('/turbidity_readings/retry-suspended')
def retry_suspended(data: RetrySuspended, user=Depends(actor)):
    allow(user, ('operator', 'reviewer'))
    with transaction() as conn:
        output = service.retry_suspended(conn, user, data)
        record(conn, user, 'turbidity_readings.retry_suspended')
        return output


@router.post('/turbidity_readings/workbench')
def workbench(data: WorkbenchQuery, user=Depends(actor)):
    with transaction() as conn:
        return service.workbench(conn, data.bucket_sample)
