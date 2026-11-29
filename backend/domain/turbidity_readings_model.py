from sqlalchemy import CheckConstraint, Column, Float, ForeignKey, Index, String, Table

from core.db import metadata


# 桶样浊度读数：借表原读数经换算凭证折成标准表 NTU；找不到借单的迟到记录先挂起
turbidity_readings = Table('turbidity_readings', metadata,
    Column('code', String(64), primary_key=True),
    Column('station', String(64), ForeignKey('turbidity_stations.code'), nullable=False),
    Column('bucket_sample', String(64), nullable=False),
    Column('meter', String(64), ForeignKey('turbidity_meters.code'), nullable=True),
    Column('sampled_at', String(40), nullable=False),    # 取样时刻 ISO-8601
    Column('raw_ntu', Float, nullable=False),
    Column('converted_ntu', Float, nullable=True),
    Column('state', String(16), nullable=False),         # converted 已换算 / suspended 挂起
    Column('ticket', String(64), ForeignKey('turbidity_loan_tickets.code'), nullable=True),
    Column('calibration', String(64), ForeignKey('turbidity_calibrations.code'), nullable=True),
    CheckConstraint('raw_ntu >= 0'),
    CheckConstraint("state IN ('converted','suspended')"),
)

Index('ix_readings_meter_sampled', turbidity_readings.c.meter, turbidity_readings.c.sampled_at)
Index('ix_readings_bucket', turbidity_readings.c.bucket_sample)
