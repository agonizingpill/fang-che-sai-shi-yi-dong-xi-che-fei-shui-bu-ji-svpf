from datetime import datetime, timezone

from sqlalchemy import select

from core.records import get, insert, need, scan
from domain.turbidity_meters_model import turbidity_meters, turbidity_stations
from domain.turbidity_borrows_model import turbidity_borrow_requests, turbidity_loan_tickets
from domain.turbidity_calibrations_service import active_calibration


def get_station(conn, code):
    return get(conn, turbidity_stations, code)


def borrow_meter(conn, user, data):
    """工位提交借用；有在库借表立即发借单，两处同时借时一支表只分配给一处。"""
    get_station(conn, data.station)
    existing = [x for x in scan(conn, turbidity_borrow_requests)
                if x['station'] == data.station and x['state'] == 'pending']
    need(not existing, '该工位已有待表申请，请勿重复提交')

    request = insert(conn, turbidity_borrow_requests,
                     code=data.code, station=data.station, state='pending')
    ticket = _try_allocate(conn, request['code'], data.station)
    if ticket is None:
        # 无在库表，或候选表已被并发事务领走：申请保持待表，不重复领表
        return {'request': request['code'], 'state': 'pending', 'detail': '暂无在库借表，已排队待表'}
    return {'request': request['code'], 'ticket': ticket['code'],
            'state': 'allocated', 'meter': ticket['meter']}


def return_meter(conn, user, data):
    """还表：借单关闭、表回库，随后重试待表申请，不重复领表。"""
    ticket = get(conn, turbidity_loan_tickets, data.ticket, lock=True)
    need(ticket['state'] == 'active', '该借单已归还，不能重复还表')
    now = datetime.now(timezone.utc)
    conn.execute(turbidity_loan_tickets.update().where(
        turbidity_loan_tickets.c.code == data.ticket
    ).values(state='returned', returned_at=now))
    conn.execute(turbidity_meters.update().where(
        turbidity_meters.c.code == ticket['meter']
    ).values(state='available', station=None))

    # 还回的这支表优先重试仍在排队的申请；同工位的申请不会因还表重复发新单
    retry = [x for x in scan(conn, turbidity_borrow_requests)
             if x['state'] == 'pending' and x['station'] != ticket['station']]
    if not retry:
        return {'ticket': data.ticket, 'state': 'returned', 'retry': None}
    target = retry[0]
    new_ticket = _try_allocate(conn, target['code'], target['station'])
    if new_ticket is None:
        return {'ticket': data.ticket, 'state': 'returned', 'retry': None}
    return {'ticket': data.ticket, 'state': 'returned',
            'retry': {'request': target['code'], 'ticket': new_ticket['code']}}


def _try_allocate(conn, request_code, station):
    """原子占用一支在库借表并签发借单；无可用表返回 None。

    先取候选（MySQL 下行锁串行化），再用带状态条件的 UPDATE 抢占，
    以影响行数确认占用成功，避免两个事务在较弱隔离级别下重复领同一支表。
    """
    candidates = [r['code'] for r in conn.execute(
        select(turbidity_meters.c.code).where(
            turbidity_meters.c.kind == 'loan',
            turbidity_meters.c.state == 'available',
        ).with_for_update()
    ).mappings()]
    for meter_code in candidates:
        occupied = conn.execute(turbidity_meters.update().where(
            turbidity_meters.c.code == meter_code,
            turbidity_meters.c.state == 'available',
        ).values(state='on_loan', station=station))
        if occupied.rowcount != 1:
            continue  # 已被并发事务领走，尝试下一支
        calibration = active_calibration(conn, meter_code)  # 借单留存当时的换算凭证
        ticket = insert(conn, turbidity_loan_tickets,
                        code=f'TK-{request_code}', request=request_code, station=station,
                        meter=meter_code, calibration=calibration['code'],
                        borrowed_at=datetime.now(timezone.utc), returned_at=None, state='active')
        conn.execute(turbidity_borrow_requests.update().where(
            turbidity_borrow_requests.c.code == request_code
        ).values(state='allocated'))
        return ticket
    return None
