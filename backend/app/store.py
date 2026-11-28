"""内存数据仓库：给每个业务模块准备一份可筛选、可流转的示例数据。

真实项目里这里会换成数据库访问层；当前实现只依赖标准库，保证克隆下来就能起。
"""
from __future__ import annotations

import copy
import threading
from typing import Any

from app.seed import SEED_ROWS


class Store:
    """内存数据仓库。

    所有跨模块追溯都在同一把可重入锁内完成整段读取，写入也使用同一把锁，
    因此并发读者只会看到改绑前或改绑后的完整快照，不会读到改到一半的引用。
    """

    def __init__(self) -> None:
        self._tables: dict[str, list[dict[str, Any]]] = {
            name: [copy.deepcopy(row) for row in rows] for name, rows in SEED_ROWS.items()
        }
        self.lock = threading.RLock()
        # 追溯回执：一次性签发、只追加不覆盖。回执里的作品号/证书号在签发时冻结，
        # 之后的合法改绑不会改写已签发回执指向的对象。
        self._receipts: dict[str, dict[str, Any]] = {}
        self._receipt_seq = 0

    def module_names(self) -> list[str]:
        return sorted(self._tables)

    def rows(self, module: str) -> list[dict[str, Any]]:
        return self._tables.setdefault(module, [])

    def find(self, module: str, entry_id: int) -> dict[str, Any] | None:
        for row in self.rows(module):
            if int(row.get("id", 0)) == entry_id:
                return row
        return None

    def snapshot(self, module: str) -> list[dict[str, Any]]:
        """在锁内复制整个模块，供返回给调用方的数据使用，避免后续写入改写已读结果。"""
        with self.lock:
            return copy.deepcopy(self.rows(module))

    def add_receipt(self, receipt: dict[str, Any]) -> dict[str, Any]:
        """保存一张已签发的追溯回执，返回冻结后的副本。"""
        with self.lock:
            self._receipt_seq += 1
            receipt_id = f"TRC-{self._receipt_seq:06d}"
            stored = copy.deepcopy(receipt)
            stored["receipt_id"] = receipt_id
            self._receipts[receipt_id] = stored
            return copy.deepcopy(stored)

    def get_receipt(self, receipt_id: str) -> dict[str, Any] | None:
        with self.lock:
            receipt = self._receipts.get(receipt_id)
            return copy.deepcopy(receipt) if receipt is not None else None

    def overview(self) -> dict[str, object]:
        modules: list[dict[str, object]] = []
        for name in self.module_names():
            rows = self.rows(name)
            modules.append({
                "name": name,
                "created": len(rows),
                "pending": sum(1 for row in rows if row.get("pending")),
                "abnormal": sum(1 for row in rows if row.get("abnormal")),
            })
        cards = [
            {"label": "业务模块", "value": len(modules)},
            {"label": "今日新增", "value": sum(int(item["created"]) for item in modules)},
            {"label": "待处理", "value": sum(int(item["pending"]) for item in modules)},
            {"label": "异常量", "value": sum(int(item["abnormal"]) for item in modules)},
        ]
        return {"cards": cards, "modules": modules}


store = Store()
