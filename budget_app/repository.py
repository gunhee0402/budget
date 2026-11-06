import json
import os
import tempfile
from typing import Generator
from budget_app.models import Transaction, Budget, Category

class FileRepository:
    def __init__(self, data_dir: str = "./data"):
        self.data_dir = data_dir
        self.tx_file = os.path.join(data_dir, "transactions.jsonl")
        self.cat_file = os.path.join(data_dir, "categories.jsonl")
        self.budget_file = os.path.join(data_dir, "budgets.jsonl")
        self._init_storage()

    def _init_storage(self) -> None:
        os.makedirs(self.data_dir, exist_ok=True)
        # 기본 카테고리 자동 시딩 (안 A)
        if not os.path.exists(self.cat_file) or os.path.getsize(self.cat_file) == 0:
            defaults = ["food", "transport", "rent", "salary", "culture", "etc"]
            with open(self.cat_file, "w", encoding="utf-8") as f:
                for cat in defaults:
                    f.write(json.dumps({"name": cat}, ensure_ascii=False) + "\n")
        
        for file_path in [self.tx_file, self.budget_file]:
            if not os.path.exists(file_path):
                open(file_path, "a", encoding="utf-8").close()

    # --- 카테고리 영역 ---
    def get_all_categories(self) -> list[str]:
        categories: list[str] = []
        if not os.path.exists(self.cat_file):
            return categories
        with open(self.cat_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    categories.append(json.loads(line)["name"])
        return categories

    def save_category(self, category: Category) -> None:
        category.validate()
        cats = self.get_all_categories()
        if category.name in cats:
            raise ValueError(f"이미 존재하는 카테고리입니다: {category.name}")
        with open(self.cat_file, "a", encoding="utf-8") as f:
            f.write(json.dumps({"name": category.name}, ensure_ascii=False) + "\n")

    def overwrite_categories(self, categories: list[str]) -> None:
        self._atomic_write(self.cat_file, [{"name": c} for c in categories])

    # --- 거래 내역 스트리밍 및 쓰기 ---
    def stream_transactions(self) -> Generator[Transaction, None, None]:
        """메모리에 전체 로드하지 않고 한 행씩 yield 스트리밍합니다."""
        if not os.path.exists(self.tx_file):
            return
        with open(self.tx_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    data = json.loads(line)
                    yield Transaction(
                        id=data["id"],
                        type=data["type"],
                        date=data["date"],
                        amount=data["amount"],
                        category=data["category"],
                        memo=data.get("memo", ""),
                        tags=data.get("tags", [])
                    )

    def append_transaction(self, tx: Transaction) -> None:
        tx.validate()
        data = {
            "id": tx.id,
            "type": tx.type,
            "date": tx.date,
            "amount": tx.amount,
            "category": tx.category,
            "memo": tx.memo,
            "tags": tx.tags
        }
        with open(self.tx_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(data, ensure_ascii=False) + "\n")

    def get_next_transaction_id(self) -> str:
        max_num = 0
        for tx in self.stream_transactions():
            if tx.id.startswith("TX-"):
                try:
                    num = int(tx.id.split("-")[1])
                    if num > max_num:
                        max_num = num
                except ValueError:
                    continue
        return f"TX-{(max_num + 1):06d}"

    def overwrite_transactions(self, transactions: list[Transaction]) -> None:
        records = [
            {
                "id": t.id,
                "type": t.type,
                "date": t.date,
                "amount": t.amount,
                "category": t.category,
                "memo": t.memo,
                "tags": t.tags
            }
            for t in transactions
        ]
        self._atomic_write(self.tx_file, records)

    # --- 예산 관리 ---
    def get_budgets(self) -> dict[str, int]:
        budgets: dict[str, int] = {}
        if not os.path.exists(self.budget_file):
            return budgets
        with open(self.budget_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    data = json.loads(line)
                    budgets[data["month"]] = data["amount"]
        return budgets

    def save_budget(self, budget: Budget) -> None:
        budget.validate()
        budgets = self.get_budgets()
        budgets[budget.month] = budget.amount
        records = [{"month": m, "amount": a} for m, a in budgets.items()]
        self._atomic_write(self.budget_file, records)

    # --- 원자적 쓰기 (Atomic write using temp file rename) ---
    def _atomic_write(self, target_path: str, records: list[dict]) -> None:
        dir_name = os.path.dirname(target_path)
        with tempfile.NamedTemporaryFile("w", dir=dir_name, delete=False, encoding="utf-8") as tf:
            temp_name = tf.name
            for rec in records:
                tf.write(json.dumps(rec, ensure_ascii=False) + "\n")
        os.replace(temp_name, target_path)