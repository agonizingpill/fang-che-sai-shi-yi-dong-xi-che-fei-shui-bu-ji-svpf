from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, String, Table

from core.db import metadata


# 借用申请：一支表同一工位只保留一条未完成申请；还表后重试原申请、不重复领表
turbidity_borrow_requests = Table('turbidity_borrow_requests', metadata,
    Column('code', String(64), primary_key=True),
    Column('station', String(64), ForeignKey('turbidity_stations.code'), nullable=False),
    Column('state', String(16), nullable=False),         # pending 待表 / allocated 已发借单
    CheckConstraint("state IN ('pending','allocated')"),
)

# 借单：留存当时的换算凭证，记录借出/归还时刻用于迟到记录回溯
turbidity_loan_tickets = Table('turbidity_loan_tickets', metadata,
    Column('code', String(64), primary_key=True),
    Column('request', String(64), ForeignKey('turbidity_borrow_requests.code'), nullable=False),
    Column('station', String(64), ForeignKey('turbidity_stations.code'), nullable=False),
    Column('meter', String(64), ForeignKey('turbidity_meters.code'), nullable=False),
    Column('calibration', String(64), ForeignKey('turbidity_calibrations.code'), nullable=False),
    Column('borrowed_at', DateTime, nullable=False),
    Column('returned_at', DateTime, nullable=True),
    Column('state', String(16), nullable=False),         # active 借出中 / returned 已还
    CheckConstraint("state IN ('active','returned')"),
)
