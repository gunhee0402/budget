import csv
from datetime import datetime
from typing import Generator, Optional
from collections import defaultdict

from budget_app.models import Transaction, Budget, Category
from budget_app.repository import FileRepository

class BudgetService:
    def __init__(self, repo: FileRepository):
        self.repo = repo

    def add_transaction(self, tx_type: str, date_str: str, amount: int, category: str, memo: str, tags: list[str]) -> str:
        valid_cats = self.repo.get_all_categories()
        if category not in valid_cats:
            raise ValueError(f"존재하지 않는 카테고리입니다: '{category}'. 등록된 카테고리 목록: {', '.join(valid_cats)}")
        
        tx_id = self.repo.get_next_transaction_id()
        tx = Transaction(
            id=tx_id,
            type=tx_type,  # type: ignore
            date=date_str,
            amount=amount,
            category=category,
            memo=memo,
            tags=tags
        )
        self.repo.append_transaction(tx)
        return tx_id

    def list_transactions(self, limit: Optional[int] = None) -> list[Transaction]:
        """스트리밍으로 읽어와 최신순(날짜 내림차순, ID 내림차순)으로 정렬하여 반환합니다."""
        items = list(self.repo.stream_transactions())
        items.sort(key=lambda x: (x.date, x.id), reverse=True)
        if limit is not None and limit > 0:
            return items[:limit]
        return items

    def search_transactions(
        self,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        category: Optional[str] = None,
        tx_type: Optional[str] = None,
        keyword: Optional[str] = None,
        tag: Optional[str] = None
    ) -> list[Transaction]:
        """제너레이터를 순회하며 조건을 만족하는 거래를 필터링합니다."""
        results: list[Transaction] = []
        for tx in self.repo.stream_transactions():
            if date_from and tx.date < date_from:
                continue
            if date_to and tx.date > date_to:
                continue
            if category and tx.category.lower() != category.lower():
                continue
            if tx_type and tx.type != tx_type:
                continue
            if keyword and (keyword.lower() not in tx.memo.lower()):
                continue
            if tag and (tag.lower() not in [t.lower() for t in tx.tags]):
                continue
            results.append(tx)
        
        results.sort(key=lambda x: (x.date, x.id), reverse=True)
        return results

    def get_monthly_summary(self, month: str, top_n: int = 3) -> dict:
        total_income = 0
        total_expense = 0
        expense_by_cat: dict[str, int] = defaultdict(int)
        count = 0

        for tx in self.repo.stream_transactions():
            if tx.date.startswith(month):
                count += 1
                if tx.type == "income":
                    total_income += tx.amount
                elif tx.type == "expense":
                    total_expense += tx.amount
                    expense_by_cat[tx.category] += tx.amount

        if count == 0:
            return {"empty": True, "month": month}

        top_categories = sorted(expense_by_cat.items(), key=lambda x: x[1], reverse=True)[:top_n]
        budgets = self.repo.get_budgets()
        budget_amount = budgets.get(month)

        return {
            "empty": False,
            "month": month,
            "income": total_income,
            "expense": total_expense,
            "balance": total_income - total_expense,
            "top_categories": top_categories,
            "budget": budget_amount
        }

    def set_budget(self, month: str, amount: int) -> None:
        budget = Budget(month=month, amount=amount)
        self.repo.save_budget(budget)

    def add_category(self, name: str) -> None:
        self.repo.save_category(Category(name=name))

    def list_categories(self) -> list[str]:
        return self.repo.get_all_categories()

    def remove_category(self, name: str, replace_with: Optional[str] = None) -> None:
        cats = self.repo.get_all_categories()
        if name not in cats:
            raise ValueError(f"존재하지 않는 카테고리입니다: {name}")

        used_txs = [tx for tx in self.repo.stream_transactions() if tx.category == name]
        if used_txs:
            if not replace_with:
                raise ValueError(
                    f"카테고리 '{name}'을(를) 사용하는 거래가 {len(used_txs)}건 존재합니다. "
                    f"삭제하려면 대체 카테고리(--replace-with)를 지정하세요."
                )
            if replace_with not in cats:
                raise ValueError(f"대체 카테고리가 등록되어 있지 않습니다: {replace_with}")
            
            # 내역 카테고리 치환 후 원자적 업데이트
            all_txs = list(self.repo.stream_transactions())
            for tx in all_txs:
                if tx.category == name:
                    tx.category = replace_with
            self.repo.overwrite_transactions(all_txs)

        new_cats = [c for c in cats if c != name]
        self.repo.overwrite_categories(new_cats)

    def delete_transaction(self, tx_id: str) -> bool:
        all_txs = list(self.repo.stream_transactions())
        initial_len = len(all_txs)
        filtered = [t for t in all_txs if t.id != tx_id]
        if len(filtered) == initial_len:
            return False
        self.repo.overwrite_transactions(filtered)
        return True

    def update_transaction(
        self,
        tx_id: str,
        date_str: Optional[str] = None,
        tx_type: Optional[str] = None,
        category: Optional[str] = None,
        amount: Optional[int] = None,
        memo: Optional[str] = None,
        tags: Optional[list[str]] = None
    ) -> bool:
        all_txs = list(self.repo.stream_transactions())
        target = next((t for t in all_txs if t.id == tx_id), None)
        if not target:
            return False

        if category is not None:
            if category not in self.repo.get_all_categories():
                raise ValueError(f"등록되지 않은 카테고리입니다: {category}")
            target.category = category

        if date_str is not None:
            target.date = date_str
        if tx_type is not None:
            target.type = tx_type  # type: ignore
        if amount is not None:
            target.amount = amount
        if memo is not None:
            target.memo = memo
        if tags is not None:
            target.tags = tags

        target.validate()
        self.repo.overwrite_transactions(all_txs)
        return True

    def export_csv(self, out_path: str, month: Optional[str] = None, date_from: Optional[str] = None, date_to: Optional[str] = None) -> int:
        if not month and not (date_from and date_to):
            raise ValueError("--month 또는 (--from 및 --to) 기간 조건이 하나 이상 필요합니다.")

        txs = self.search_transactions(
            date_from=f"{month}-01" if month else date_from,
            date_to=f"{month}-31" if month else date_to
        )

        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["date", "type", "category", "amount", "memo", "tags"])
            for tx in txs:
                writer.writerow([tx.date, tx.type, tx.category, tx.amount, tx.memo, ",".join(tx.tags)])
        return len(txs)

    def import_csv(self, file_path: str) -> tuple[int, int]:
        imported = 0
        skipped = 0
        valid_cats = set(self.repo.get_all_categories())

        with open(file_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    r_date = row["date"].strip()
                    r_type = row["type"].strip()
                    r_cat = row["category"].strip()
                    r_amount = int(row["amount"].strip())
                    r_memo = row.get("memo", "").strip()
                    r_tags_str = row.get("tags", "").strip()
                    r_tags = [t.strip() for t in r_tags_str.split(",") if t.strip()]

                    if r_cat not in valid_cats:
                        skipped += 1
                        continue

                    self.add_transaction(r_type, r_date, r_amount, r_cat, r_memo, r_tags)
                    imported += 1
                except Exception:
                    skipped += 1

        return imported, skipped