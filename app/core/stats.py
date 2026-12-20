import json
from datetime import date, timedelta

from ..config import app_data_dir


class Stats:
    def __init__(self):
        self.path = app_data_dir() / "stats.json"
        self.data = {}
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            self.data = {}

    def _save(self):
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")

    def count(self, day=None):
        return int(self.data.get((day or date.today()).isoformat(), 0))

    def increment(self):
        key = date.today().isoformat()
        self.data[key] = self.data.get(key, 0) + 1
        self._save()
        return self.data[key]

    def last_days(self, n=7):
        out = []
        for i in range(n - 1, -1, -1):
            d = date.today() - timedelta(days=i)
            out.append((d, self.count(d)))
        return out
