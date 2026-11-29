from core.queueing import submit, result
from core.records import get, insert, need, scan, update
from domain.turbidity_meters_model import turbidity_meters
from domain.turbidity_calibrations_model import turbidity_calibrations


def fit_calibration(conn, user, data):
    meter = get(conn, turbidity_meters, data.meter)
    need(meter['kind'] == 'loan', '标准表不参与轮借换算')
    pairs = [p.model_dump() for p in data.pairs]
    need(len(pairs) >= 8, '同桶双测样本不足，至少需要 8 组')
    need(len({(p['standard'], p['loan']) for p in pairs}) == len(pairs), '存在重复的同桶双测样本')
    need(all(p['standard'] >= 0 and p['loan'] >= 0 for p in pairs), '浊度读数不能为负')
    return submit(user, {'job': 'calibration_fit', 'meter': data.meter, 'pairs': pairs})


def issue_calibration(conn, user, data):
    meter = get(conn, turbidity_meters, data.meter)
    need(meter['kind'] == 'loan', '标准表不参与轮借换算')
    run = result(user, data.token)
    need(run['input'].get('job') == 'calibration_fit', '计算凭证不是换算拟合任务')
    need(run['input']['meter'] == data.meter, '计算凭证对应的表号不一致')
    limit = current_limit(conn)
    outcome = run['result']
    need(outcome['max_holdout_error'] <= limit,
         f"留出桶最大换算误差 {outcome['max_holdout_error']} 超过复核员上限 {limit}，不予发单")
    # 同一支表只保留一张有效凭证，旧凭证停用，借单仍留存其签发时的快照
    for older in scan(conn, turbidity_calibrations):
        if older['meter'] == data.meter and older['state'] == 'active':
            update(conn, turbidity_calibrations, older['code'], state='inactive')
    return insert(conn, turbidity_calibrations, code=data.code, meter=data.meter,
                  pairs=run['input']['pairs'], fit=outcome['fit'],
                  max_holdout_error=outcome['max_holdout_error'], error_limit=limit,
                  holdout=outcome['holdout'], state='active', token=data.token)


def set_error_limit(conn, user, data):
    need(data.error_limit > 0, '换算误差上限必须为正数')
    row = get(conn, turbidity_calibrations, data.code, lock=True)
    need(row['max_holdout_error'] <= data.error_limit,
         '新上限低于该凭证留出桶实测误差，不能放行')
    return update(conn, turbidity_calibrations, data.code, error_limit=data.error_limit)


def active_calibration(conn, meter):
    rows = [x for x in scan(conn, turbidity_calibrations)
            if x['meter'] == meter and x['state'] == 'active']
    need(bool(rows), '该借表没有有效换算凭证，不能发借单')
    return rows[0]


def current_limit(conn):
    # 复核员最近一次定的上限即台账通用上限；未单独设置时采用 1.0 NTU
    rows = scan(conn, turbidity_calibrations)
    return rows[-1]['error_limit'] if rows else 1.0
