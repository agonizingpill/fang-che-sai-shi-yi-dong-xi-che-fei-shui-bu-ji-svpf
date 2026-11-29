from fastapi import APIRouter, Depends

from core.auth import actor, allow
from core.audit import record
from core.db import transaction
from core.records import scan
from domain import turbidity_calibrations_service as service
from domain.turbidity_meters_model import turbidity_meters
from domain.turbidity_calibrations_model import turbidity_calibrations
from domain.turbidity_calibrations_schemas import FitCalibration, IssueCalibration, SetErrorLimit

router = APIRouter()


@router.get('/turbidity_meters')
def list_meters(user=Depends(actor)):
    with transaction() as conn:
        return scan(conn, turbidity_meters)


@router.get('/turbidity_calibrations')
def list_calibrations(user=Depends(actor)):
    with transaction() as conn:
        return scan(conn, turbidity_calibrations)


@router.post('/turbidity_calibrations/fit')
def fit_calibration(data: FitCalibration, user=Depends(actor)):
    allow(user, ('operator', 'reviewer'))
    with transaction() as conn:
        output = service.fit_calibration(conn, user, data)
        record(conn, user, 'turbidity_calibrations.fit')
        return output


@router.post('/turbidity_calibrations/issue')
def issue_calibration(data: IssueCalibration, user=Depends(actor)):
    allow(user, ('operator', 'reviewer'))
    with transaction() as conn:
        output = service.issue_calibration(conn, user, data)
        record(conn, user, 'turbidity_calibrations.issue')
        return output


@router.post('/turbidity_calibrations/set-error-limit')
def set_error_limit(data: SetErrorLimit, user=Depends(actor)):
    allow(user, ('reviewer',))
    with transaction() as conn:
        output = service.set_error_limit(conn, user, data)
        record(conn, user, 'turbidity_calibrations.set_error_limit')
        return output
