from datetime import datetime, timedelta, timezone

import numpy as np
from sklearn.linear_model import HuberRegressor

from domain.turbidity_meters_model import turbidity_meters, turbidity_stations
from domain.turbidity_calibrations_model import turbidity_calibrations
from domain.turbidity_borrows_model import turbidity_borrow_requests, turbidity_loan_tickets
from domain.turbidity_readings_model import turbidity_readings


def _fit(pairs):
    holdout_n = max(3, len(pairs) // 4)
    base, verify = pairs[:-holdout_n], pairs[-holdout_n:]
    regressor = HuberRegressor(epsilon=1.35, max_iter=300).fit(
        np.array([[p['loan']] for p in base]),
        np.array([p['standard'] for p in base]))
    slope = float(regressor.coef_[0])
    intercept = float(regressor.intercept_)
    worst = max(abs((intercept + slope * p['loan']) - p['standard']) for p in verify)
    return {'slope': round(slope, 6), 'intercept': round(intercept, 6)}, round(float(worst), 5), holdout_n


def build_turbidity_fixtures():
    rng = np.random.default_rng(42)
    loan_values = np.round(np.linspace(2.0, 60.0, 22) + rng.normal(0, 0.4, 22), 3)
    pairs = []
    for i, loan in enumerate(loan_values):
        standard = round(-0.4 + 1.05 * float(loan) + rng.normal(0, 0.25), 3)
        if i in (5, 13):                       # 两个离群双测，检验 Huber 稳健性
            standard = round(standard + 4.0, 3)
        pairs.append({'standard': max(standard, 0.0), 'loan': float(loan)})
    fit, worst, holdout_n = _fit(pairs)

    base_time = datetime(2026, 11, 29, 8, 0, tzinfo=timezone.utc)
    borrowed = base_time + timedelta(hours=1)
    returned = base_time + timedelta(hours=4)
    sampling = (base_time + timedelta(hours=2)).isoformat()

    fixtures = [
        (turbidity_stations, [
            {'code': 'ST-A', 'name': '装配线 A 工位'},
            {'code': 'ST-B', 'name': '装配线 B 工位'},
            {'code': 'ST-C', 'name': '装配线 C 工位'},
        ]),
        (turbidity_meters, [
            {'code': 'NTU-STD', 'kind': 'standard', 'state': 'available', 'station': None},
            {'code': 'NTU-L1', 'kind': 'loan', 'state': 'on_loan', 'station': 'ST-A'},
            {'code': 'NTU-L2', 'kind': 'loan', 'state': 'available', 'station': None},
        ]),
        (turbidity_calibrations, [
            {'code': 'CAL-L1', 'meter': 'NTU-L1', 'pairs': pairs, 'fit': fit,
             'max_holdout_error': worst, 'error_limit': 1.0, 'holdout': holdout_n,
             'state': 'active', 'token': 'seed-cal-l1'},
            {'code': 'CAL-L2', 'meter': 'NTU-L2', 'pairs': pairs, 'fit': fit,
             'max_holdout_error': worst, 'error_limit': 1.0, 'holdout': holdout_n,
             'state': 'active', 'token': 'seed-cal-l2'},
        ]),
        (turbidity_borrow_requests, [
            {'code': 'BR-000', 'station': 'ST-B', 'state': 'allocated'},
            {'code': 'BR-001', 'station': 'ST-A', 'state': 'allocated'},
            {'code': 'BR-002', 'station': 'ST-C', 'state': 'pending'},
        ]),
        (turbidity_loan_tickets, [
            {'code': 'TK-BR-001', 'request': 'BR-001', 'station': 'ST-A', 'meter': 'NTU-L1',
             'calibration': 'CAL-L1', 'borrowed_at': borrowed, 'returned_at': None,
             'state': 'active'},
            {'code': 'TK-BR-000', 'request': 'BR-000', 'station': 'ST-B', 'meter': 'NTU-L2',
             'calibration': 'CAL-L2', 'borrowed_at': base_time, 'returned_at': returned,
             'state': 'returned'},
        ]),
        (turbidity_readings, [
            {'code': 'RD-001', 'station': 'ST-A', 'bucket_sample': 'BKT-7', 'meter': 'NTU-L1',
             'sampled_at': sampling, 'raw_ntu': 18.4,
             'converted_ntu': round(fit['intercept'] + fit['slope'] * 18.4, 4),
             'state': 'converted', 'ticket': 'TK-BR-001', 'calibration': 'CAL-L1'},
            {'code': 'RD-002', 'station': 'ST-A', 'bucket_sample': 'BKT-7', 'meter': 'NTU-L1',
             'sampled_at': (base_time - timedelta(days=2)).isoformat(), 'raw_ntu': 22.1,
             'converted_ntu': None, 'state': 'suspended', 'ticket': None, 'calibration': None},
        ]),
    ]
    return fixtures
