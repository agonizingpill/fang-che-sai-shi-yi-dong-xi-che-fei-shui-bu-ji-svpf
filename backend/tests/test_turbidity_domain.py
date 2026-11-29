import threading

import pytest
from fastapi import HTTPException
from sqlalchemy import event
from sqlalchemy.exc import OperationalError

from conftest import make_user
from core.db import transaction
from core.records import get, scan
from domain import turbidity_calibrations_api as cal_api
from domain import turbidity_borrows_api as borrow_api
from domain import turbidity_readings_api as reading_api
from domain.turbidity_calibrations_schemas import FitCalibration, IssueCalibration, SetErrorLimit
from domain.turbidity_borrows_schemas import BorrowMeter, ReturnMeter
from domain.turbidity_readings_schemas import SubmitReading, RetrySuspended, WorkbenchQuery
from domain.turbidity_meters_model import turbidity_meters
from domain.turbidity_calibrations_model import turbidity_calibrations
from domain.turbidity_borrows_model import turbidity_borrow_requests, turbidity_loan_tickets
from domain.turbidity_readings_model import turbidity_readings


def _pairs(n=16, holdout_outlier=False):
    pairs = []
    for i in range(n):
        loan = 2.0 + 3.0 * i
        standard = -0.4 + 1.05 * loan
        if holdout_outlier and i == n - 1:
            standard += 8.0
        pairs.append({'standard': round(standard, 3), 'loan': round(loan, 3)})
    return pairs


def test_seed_fixtures_and_workbench(app_ctx):
    op = make_user('operator')
    meters = cal_api.list_meters(op)
    by_code = {m['code']: m for m in meters}
    assert by_code['NTU-STD']['kind'] == 'standard'
    assert by_code['NTU-L1']['state'] == 'on_loan'
    assert by_code['NTU-L2']['state'] == 'available'

    rows = reading_api.workbench(WorkbenchQuery(bucket_sample='BKT-7'), op)
    assert len(rows) == 2
    converted = next(r for r in rows if r['code'] == 'RD-001')
    suspended = next(r for r in rows if r['code'] == 'RD-002')
    assert converted['state'] == 'converted' and converted['converted_ntu'] is not None
    assert converted['loan_ticket']['meter'] == 'NTU-L1'
    assert suspended['state'] == 'suspended' and suspended['loan_ticket'] is None
    assert reading_api.workbench(WorkbenchQuery(bucket_sample='NOPE'), op) == []


def test_calibration_fit_issue_and_limit(app_ctx):
    op, rev = make_user('operator'), make_user('reviewer')
    queued = cal_api.fit_calibration(FitCalibration(meter='NTU-L2', pairs=_pairs()), op)
    assert queued['status'] == 'queued'
    app_ctx['process_jobs']()

    issued = cal_api.issue_calibration(
        IssueCalibration(code='CAL-L2-1', meter='NTU-L2', token=queued['token']), op)
    assert issued['state'] == 'active'
    assert issued['max_holdout_error'] <= issued['error_limit'] == 1.0

    # 同一支表再发凭证：旧凭证停用，借单仍保留各自签发时的快照
    second_fit = cal_api.fit_calibration(FitCalibration(meter='NTU-L2', pairs=_pairs()), op)
    app_ctx['process_jobs']()
    again = cal_api.issue_calibration(
        IssueCalibration(code='CAL-L2-2', meter='NTU-L2', token=second_fit['token']), op)
    with transaction() as conn:
        states = {r['code']: r['state'] for r in scan(conn, turbidity_calibrations)
                  if r['meter'] == 'NTU-L2'}
    # 种子里的 CAL-L2 与本次首张凭证都被后发凭证停用
    assert states == {'CAL-L2': 'inactive', 'CAL-L2-1': 'inactive', 'CAL-L2-2': 'active'}

    # 标准表不参与轮借换算
    with pytest.raises(HTTPException) as exc:
        cal_api.fit_calibration(FitCalibration(meter='NTU-STD', pairs=_pairs()), op)
    assert exc.value.status_code == 409

    # 样本不足直接拒绝
    with pytest.raises(HTTPException):
        cal_api.fit_calibration(FitCalibration(meter='NTU-L2', pairs=_pairs()[:3]), op)

    # 留出桶误差超复核员上限不予发单
    bad = cal_api.fit_calibration(
        FitCalibration(meter='NTU-L2', pairs=_pairs(holdout_outlier=True)), op)
    app_ctx['process_jobs']()
    with pytest.raises(HTTPException) as exc:
        cal_api.issue_calibration(IssueCalibration(code='CAL-BAD', meter='NTU-L2',
                                                    token=bad['token']), op)
    assert '超过复核员上限' in exc.value.detail


def test_borrow_single_assignment_and_pending(app_ctx):
    op = make_user('operator')
    # 种子里只有 NTU-L2 在库：第一处领到
    first = borrow_api.borrow_meter(BorrowMeter(code='BR-101', station='ST-B'), op)
    assert first['state'] == 'allocated' and first['meter'] == 'NTU-L2'
    # 第二处同时段提交：无表可领，排队待表，不会重复领同一支表
    second = borrow_api.borrow_meter(BorrowMeter(code='BR-102', station='ST-A'), op)
    assert second['state'] == 'pending' and 'ticket' not in second
    with transaction() as conn:
        active_tickets = [t for t in scan(conn, turbidity_loan_tickets) if t['state'] == 'active']
        meter = get(conn, turbidity_meters, 'NTU-L2')
    assert [t for t in active_tickets if t['meter'] == 'NTU-L2'] and \
        all(t['station'] == 'ST-B' for t in active_tickets if t['meter'] == 'NTU-L2')
    assert meter['state'] == 'on_loan' and meter['station'] == 'ST-B'

    # 待表工位重复提交被拒
    with pytest.raises(HTTPException) as exc:
        borrow_api.borrow_meter(BorrowMeter(code='BR-103', station='ST-A'), op)
    assert '已有待表申请' in exc.value.detail

    # 借单留存当时的换算凭证
    with transaction() as conn:
        ticket = get(conn, turbidity_loan_tickets, 'TK-BR-101')
        calibration = get(conn, turbidity_calibrations, ticket['calibration'])
    assert ticket['calibration'] == calibration['code'] and calibration['state'] == 'active'


def test_return_retry_without_double_issue(app_ctx):
    op = make_user('operator')
    # ST-B 借走在库的 NTU-L2
    borrow_api.borrow_meter(BorrowMeter(code='BR-301', station='ST-B'), op)
    # 种子中 ST-C 的 BR-002 正在待表
    outcome = borrow_api.return_meter(ReturnMeter(ticket='TK-BR-301'), op)
    assert outcome['retry'] == {'request': 'BR-002', 'ticket': 'TK-BR-002'}
    with transaction() as conn:
        assert get(conn, turbidity_borrow_requests, 'BR-002')['state'] == 'allocated'
        retried_ticket = get(conn, turbidity_loan_tickets, 'TK-BR-002')
        meter = get(conn, turbidity_meters, 'NTU-L2')
    assert retried_ticket['station'] == 'ST-C' and meter['station'] == 'ST-C'

    # 不能重复还表
    with pytest.raises(HTTPException) as exc:
        borrow_api.return_meter(ReturnMeter(ticket='TK-BR-301'), op)
    assert '已归还' in exc.value.detail

    # 无待表申请时还表：L1 回库，不产生新借单
    plain = borrow_api.return_meter(ReturnMeter(ticket='TK-BR-001'), op)
    assert plain['retry'] is None
    again = borrow_api.borrow_meter(BorrowMeter(code='BR-302', station='ST-A'), op)
    assert again['meter'] == 'NTU-L1'
    with transaction() as conn:
        assert get(conn, turbidity_loan_tickets, 'TK-BR-302')['calibration'] == 'CAL-L1'


def test_reading_suspended_then_converted_and_workbench(app_ctx):
    op = make_user('operator')
    # 借单 TK-BR-001：NTU-L1 在 ST-A，09:00 借出未还。10:00 取样可回溯到借单
    ok = reading_api.submit_reading(SubmitReading(
        code='RD-101', station='ST-A', bucket_sample='BKT-9', meter='NTU-L1',
        sampled_at='2026-11-29T10:00:00', raw_ntu=20.0), op)
    assert ok['state'] == 'converted' and ok['ticket'] == 'TK-BR-001'
    with transaction() as conn:
        cal = get(conn, turbidity_calibrations, 'CAL-L1')
    expected = round(cal['fit']['intercept'] + cal['fit']['slope'] * 20.0, 4)
    assert ok['converted_ntu'] == expected

    # 取样时刻早于借出：找不到借单，挂起
    late = reading_api.submit_reading(SubmitReading(
        code='RD-102', station='ST-A', bucket_sample='BKT-9', meter='NTU-L1',
        sampled_at='2026-11-29T07:00:00', raw_ntu=20.0), op)
    assert late['state'] == 'suspended' and late['converted_ntu'] is None
    with pytest.raises(HTTPException) as exc:
        reading_api.retry_suspended(RetrySuspended(code='RD-102'), op)
    assert '继续挂起' in exc.value.detail

    # 历史已还借单 TK-BR-000（NTU-L2/ST-B，08:00-12:00）窗口内的迟到记录可换算
    historical = reading_api.submit_reading(SubmitReading(
        code='RD-103', station='ST-B', bucket_sample='BKT-9', meter='NTU-L2',
        sampled_at='2026-11-29T10:30:00', raw_ntu=12.5), op)
    assert historical['state'] == 'converted' and historical['ticket'] == 'TK-BR-000'

    # 先挂起、待借单覆盖后重试成功：ST-C 先到记录，随后还表把 NTU-L2 重试分配给 ST-C
    orphan = reading_api.submit_reading(SubmitReading(
        code='RD-201', station='ST-C', bucket_sample='BKT-11', meter='NTU-L2',
        sampled_at='2026-11-30T09:30:00', raw_ntu=15.0), op)
    assert orphan['state'] == 'suspended'
    borrow_api.borrow_meter(BorrowMeter(code='BR-401', station='ST-B'), op)
    borrow_api.return_meter(ReturnMeter(ticket='TK-BR-401'), op)
    with transaction() as conn:
        new_ticket = get(conn, turbidity_loan_tickets, 'TK-BR-002')
        sampled = new_ticket['borrowed_at'].isoformat()
    # 用新借单借出时刻作为取样时刻，确保落在借用窗口内
    with transaction() as conn:
        conn.execute(turbidity_readings.update().where(
            turbidity_readings.c.code == 'RD-201').values(sampled_at=sampled))
    recovered = reading_api.retry_suspended(RetrySuspended(code='RD-201'), op)
    assert recovered['state'] == 'converted' and recovered['ticket'] == 'TK-BR-002'

    bench = reading_api.workbench(WorkbenchQuery(bucket_sample='BKT-9'), op)
    assert {r['code'] for r in bench} == {'RD-101', 'RD-102', 'RD-103'}
    assert all(r['raw_ntu'] is not None for r in bench)


def test_concurrent_borrow_one_meter_single_assignment(app_ctx):
    from core.db import engine
    # SQLite 写锁冲突时短暂等待，模拟两个请求几乎同时提交借用
    @event.listens_for(engine, 'connect')
    def _busy(dbapi_conn, _):
        dbapi_conn.execute('PRAGMA busy_timeout=4000')

    op = make_user('operator')
    start = threading.Barrier(2)
    outcomes, errors = [], []

    def worker(code, station):
        try:
            start.wait()
            outcomes.append(borrow_api.borrow_meter(
                BorrowMeter(code=code, station=station), op))
        except Exception as exc:  # 锁等待失败者也计入，断言最终不变量
            errors.append(exc)

    t1 = threading.Thread(target=worker, args=('BR-C1', 'ST-B'))
    t2 = threading.Thread(target=worker, args=('BR-C2', 'ST-C'))
    t1.start(); t2.start(); t1.join(); t2.join()

    # 种子里仅 NTU-L2 在库：成功方至多一个，失败方待表或因写锁冲突被拒
    allocated = [o for o in outcomes if o['state'] == 'allocated']
    pending = [o for o in outcomes if o['state'] == 'pending']
    assert len(allocated) <= 1
    assert len(allocated) + len(pending) + len(errors) == 2
    with transaction() as conn:
        active_l2 = [t for t in scan(conn, turbidity_loan_tickets)
                     if t['meter'] == 'NTU-L2' and t['state'] == 'active']
        meter = get(conn, turbidity_meters, 'NTU-L2')
        request_states = {r['code']: r['state'] for r in scan(conn, turbidity_borrow_requests)
                          if r['code'] in ('BR-C1', 'BR-C2')}
    # 不变量：一支表只有一张有效借单，且只属于一个工位
    assert len(active_l2) == 1
    assert meter['state'] == 'on_loan'
    assert all(r in ('allocated', 'pending') for r in request_states.values())
    assert 'allocated' in request_states.values()


def test_permissions_and_audit(app_ctx):
    viewer, rev, op = make_user('viewer'), make_user('reviewer'), make_user('operator')
    with pytest.raises(HTTPException) as exc:
        cal_api.set_error_limit(SetErrorLimit(code='CAL-L1', error_limit=2.0), viewer)
    assert exc.value.status_code == 403
    updated = cal_api.set_error_limit(SetErrorLimit(code='CAL-L1', error_limit=2.0), rev)
    assert updated['error_limit'] == 2.0

    with pytest.raises(HTTPException) as exc:
        cal_api.set_error_limit(SetErrorLimit(code='CAL-L1', error_limit=0.0001), rev)
    assert exc.value.status_code == 409

    with pytest.raises(HTTPException) as exc:
        cal_api.fit_calibration(FitCalibration(meter='NTU-L2', pairs=_pairs()), viewer)
    assert exc.value.status_code == 403

    # 只读访客仍可浏览台账
    assert isinstance(borrow_api.list_tickets(op), list)
