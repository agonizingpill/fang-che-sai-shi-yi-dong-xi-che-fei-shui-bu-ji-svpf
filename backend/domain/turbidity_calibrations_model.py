from sqlalchemy import CheckConstraint, Column, Float, ForeignKey, JSON, String, Table

from core.db import metadata


# 换算凭证：同桶双测稳健拟合借表到标准表，留出桶误差不超复核员上限才有效
turbidity_calibrations = Table('turbidity_calibrations', metadata,
    Column('code', String(64), primary_key=True),
    Column('meter', String(64), ForeignKey('turbidity_meters.code'), nullable=False),
    Column('pairs', JSON, nullable=False),               # 同桶双测样本 [{standard, loan}]
    Column('fit', JSON, nullable=False),                 # 拟合快照 {slope, intercept}
    Column('max_holdout_error', Float, nullable=False),  # 留出桶最大换算误差
    Column('error_limit', Float, nullable=False),        # 复核员定的上限
    Column('holdout', String(16), nullable=False),       # 留出桶数
    Column('state', String(16), nullable=False),         # active 有效 / inactive 停用
    Column('token', String(64), nullable=False, unique=True),
    CheckConstraint('error_limit >= 0'),
    CheckConstraint('max_holdout_error >= 0'),
    CheckConstraint("state IN ('active','inactive')"),
)
