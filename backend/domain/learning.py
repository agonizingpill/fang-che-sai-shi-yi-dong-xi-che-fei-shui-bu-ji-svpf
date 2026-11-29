import numpy as np
from sklearn.covariance import MinCovDet
from sklearn.linear_model import HuberRegressor


def features(row):
    return [row['expected_l']-row['actual_l'], row['cloud_ntu']]


def calculate(data):
    if 'job' in data and data['job'] == 'calibration_fit':
        return fit_calibration(data)
    return score_leak(data)


def score_leak(data):
    rows = data['reference']
    base, verify = rows[:-9], rows[-9:]
    fit = MinCovDet(random_state=24, support_fraction=.8).fit([features(x) for x in base])
    cutoff = float(np.quantile(fit.mahalanobis([features(x) for x in verify]), .95))
    score = float(fit.mahalanobis([features(data['candidate'])])[0])
    return {'distance': round(score, 5), 'cutoff': round(cutoff, 5),
            'holdout': len(verify), 'train': len(base)}


def fit_calibration(data):
    """同桶双测稳健拟合借表读数 -> 标准表读数，末段桶留作留出验证。"""
    pairs = data['pairs']
    if len(pairs) < 8:
        raise ValueError('同桶双测样本不足，至少需要 8 组')
    holdout_n = max(3, len(pairs) // 4)
    base, verify = pairs[:-holdout_n], pairs[-holdout_n:]
    x = np.array([[float(p['loan'])] for p in base])
    y = np.array([float(p['standard']) for p in base])
    regressor = HuberRegressor(epsilon=1.35, max_iter=300).fit(x, y)
    slope = float(regressor.coef_[0])
    intercept = float(regressor.intercept_)
    errors = [abs((intercept + slope * float(p['loan'])) - float(p['standard'])) for p in verify]
    return {
        'fit': {'slope': round(slope, 6), 'intercept': round(intercept, 6)},
        'max_holdout_error': round(float(max(errors)), 5),
        'holdout': len(verify),
        'train': len(base),
    }
