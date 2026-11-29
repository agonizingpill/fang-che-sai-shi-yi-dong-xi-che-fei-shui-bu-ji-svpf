from sqlalchemy import CheckConstraint, Column, String, Table

from core.db import metadata


# 浊度计台账：标准表不参与轮借，借表在工位间流转
turbidity_meters = Table('turbidity_meters', metadata,
    Column('code', String(64), primary_key=True),
    Column('kind', String(16), nullable=False),          # standard 标准表 / loan 借表
    Column('state', String(16), nullable=False),         # available 在库 / on_loan 借出
    Column('station', String(64), nullable=True),        # 当前所在工位（借出时）
    CheckConstraint("kind IN ('standard','loan')"),
    CheckConstraint("state IN ('available','on_loan')"),
)

# 借表工位
turbidity_stations = Table('turbidity_stations', metadata,
    Column('code', String(64), primary_key=True),
    Column('name', String(160), nullable=False),
)
