from sqlalchemy import select

from core.records import get, insert, need, scan
from domain.turbidity_meters_model import turbidity_meters, turbidity_stations
from domain.turbidity_calibrations_model import turbidity_calibrations
from domain.turbidity_borrows_model import turbidity_loan_tickets
from domain.turbidity_readings_model import turbidity_readings


def submit_reading(conn, user, data):
    get(conn, turbidity_stations, data.station)
    get(conn, turbidity_meters, data.meter)
    payload = data.model_dump()
    ticket = _find_ticket(conn, data.meter, data.station, data.sampled_at)
    if ticket is None:
        # 迟到记录找不到借单：先挂起，不进入下游判漏
        return insert(conn, turbidity_readings, **payload, converted_ntu=None,
                      state='suspended', ticket=None, calibration=None)
    return _convert(conn, payload, ticket)


def retry_suspended(conn, user, data):
    """挂起记录补到借单后重试；仍无借单则保持挂起。"""
    row = get(conn, turbidity_readings, data.code, lock=True)
    need(row['state'] == 'suspended', '该记录不是挂起状态，无需重试')
    ticket = _find_ticket(conn, row['meter'], row['station'], row['sampled_at'])
    if ticket is None:
        need(False, '仍找不到覆盖该表号、工位和取样时刻的借单，继续挂起')
    payload = {k: row[k] for k in
               ('code', 'station', 'bucket_sample', 'meter', 'sampled_at', 'raw_ntu')}
    return _convert(conn, payload, ticket, update=True)


def workbench(conn, bucket_sample):
    """按桶样查原读数、换算值和借单。"""
    rows = [dict(r) for r in conn.execute(
        select(turbidity_readings).where(
            turbidity_readings.c.bucket_sample == bucket_sample
        ).order_by(turbidity_readings.c.code)
    ).mappings()]
    for row in rows:
        if row['ticket']:
            ticket = get(conn, turbidity_loan_tickets, row['ticket'])
            row['loan_ticket'] = {k: ticket[k] for k in
                                  ('code', 'station', 'meter', 'calibration', 'state')}
        else:
            row['loan_ticket'] = None
    return rows


def _find_ticket(conn, meter, station, sampled_at):
    """按表号、工位、取样时刻落在借出与归还之间定位借单（迟到记录回溯）。"""
    candidates = conn.execute(
        select(turbidity_loan_tickets).where(
            turbidity_loan_tickets.c.meter == meter,
            turbidity_loan_tickets.c.station == station,
        ).with_for_update()
    ).mappings().all()
    for ticket in candidates:
        ticket = dict(ticket)
        if ticket['borrowed_at'].isoformat() > sampled_at:
            continue
        if ticket['returned_at'] is not None and ticket['returned_at'].isoformat() < sampled_at:
            continue
        return ticket
    return None


def _convert(conn, payload, ticket, update=False):
    calibration = get(conn, turbidity_calibrations, ticket['calibration'])
    slope = calibration['fit']['slope']
    intercept = calibration['fit']['intercept']
    converted = round(intercept + slope * payload['raw_ntu'], 4)
    values = dict(**payload, converted_ntu=converted, state='converted',
                  ticket=ticket['code'], calibration=calibration['code'])
    if update:
        # 重试挂起记录：原地补齐换算值与借单，不新增读数
        conn.execute(turbidity_readings.update().where(
            turbidity_readings.c.code == payload['code']
        ).values(converted_ntu=converted, state='converted',
                 ticket=ticket['code'], calibration=calibration['code']))
        return get(conn, turbidity_readings, payload['code'])
    # 换算后才进入判漏：状态置为 converted，并锁定借单与其换算凭证
    return insert(conn, turbidity_readings, **values)
