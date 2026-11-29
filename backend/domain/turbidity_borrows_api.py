from fastapi import APIRouter, Depends

from core.auth import actor, allow
from core.audit import record
from core.db import transaction
from core.records import scan
from domain import turbidity_borrows_service as service
from domain.turbidity_borrows_model import turbidity_borrow_requests, turbidity_loan_tickets
from domain.turbidity_borrows_schemas import BorrowMeter, ReturnMeter

router = APIRouter()


@router.get('/turbidity_borrow_requests')
def list_requests(user=Depends(actor)):
    with transaction() as conn:
        return scan(conn, turbidity_borrow_requests)


@router.get('/turbidity_loan_tickets')
def list_tickets(user=Depends(actor)):
    with transaction() as conn:
        return scan(conn, turbidity_loan_tickets)


@router.post('/turbidity_borrows/borrow')
def borrow_meter(data: BorrowMeter, user=Depends(actor)):
    allow(user, ('operator', 'reviewer'))
    with transaction() as conn:
        output = service.borrow_meter(conn, user, data)
        record(conn, user, 'turbidity_borrows.borrow')
        return output


@router.post('/turbidity_borrows/return')
def return_meter(data: ReturnMeter, user=Depends(actor)):
    allow(user, ('operator', 'reviewer'))
    with transaction() as conn:
        output = service.return_meter(conn, user, data)
        record(conn, user, 'turbidity_borrows.return')
        return output
