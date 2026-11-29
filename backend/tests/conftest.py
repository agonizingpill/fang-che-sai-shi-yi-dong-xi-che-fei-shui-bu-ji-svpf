import json
import os
import tempfile

import pytest

_tmp = tempfile.mkdtemp(prefix='turbidity_test_')
os.environ.setdefault('DATABASE_URL', 'sqlite:///' + os.path.join(_tmp, 'test.db'))
os.environ.setdefault('REDIS_URL', 'redis://unused:6379/0')
os.environ.setdefault('JWT_SECRET', 'test-secret')
os.environ.setdefault('SEED_DEMO', 'false')


class FakePipe:
    def __init__(self, broker):
        self.broker = broker
        self.ops = []

    def set(self, key, value, ex=None):
        self.ops.append(('set', key, value))

    def rpush(self, key, value):
        self.ops.append(('rpush', key, value))

    def lrem(self, key, count, value):
        self.ops.append(('lrem', key, value))

    def execute(self):
        for op in self.ops:
            if op[0] == 'set':
                self.broker.kv[op[1]] = op[2]
            elif op[0] == 'rpush':
                self.broker.lists.setdefault(op[1], []).append(op[2])
            elif op[0] == 'lrem' and op[2] in self.broker.lists.get(op[1], []):
                self.broker.lists[op[1]].remove(op[2])

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeRedis:
    def __init__(self):
        self.kv = {}
        self.lists = {}

    def ping(self):
        return True

    def set(self, key, value, ex=None):
        self.kv[key] = value

    def get(self, key):
        return self.kv.get(key)

    def rpush(self, key, value):
        self.lists.setdefault(key, []).append(value)

    def lpush(self, key, value):
        self.lists.setdefault(key, []).insert(0, value)

    def lpop(self, key):
        return self.lists.get(key, []).pop(0) if self.lists.get(key) else None

    def lrange(self, key, start, end):
        return list(self.lists.get(key, []))[start:end + 1 if end >= 0 else None]

    def lrem(self, key, count, value):
        if value in self.lists.get(key, []):
            self.lists[key].remove(value)

    def pipeline(self):
        return FakePipe(self)


@pytest.fixture()
def app_ctx():
    from core import queueing
    from core.db import engine, metadata
    from domain.learning import calculate
    from scripts.seed_demo import seed

    queueing.broker = FakeRedis()
    metadata.drop_all(engine)
    metadata.create_all(engine)
    seed()

    def process_jobs():
        from core.queueing import QUEUE
        results = []
        while True:
            raw = queueing.broker.lpop(QUEUE)
            if raw is None:
                break
            job = json.loads(raw)
            status = {'owner': job['owner'], 'input': job['input'],
                      'status': 'ready', 'result': calculate(job['input'])}
            queueing.broker.set(f"compute:{job['token']}", json.dumps(status))
            results.append(job['token'])
        return results

    return {'process_jobs': process_jobs}


def make_user(role):
    return {'sub': f'{role}@demo.test', 'role': role, 'exp': 0}
