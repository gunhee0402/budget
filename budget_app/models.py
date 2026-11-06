from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

TransactionType = Literal["income", "expense"]

@dataclass
class Transaction:
    id: str
    type: TransactionType
    date: str  # YYYY-MM-DD
    amount: int
    category: str
    memo: str = ""
    tags: list[str] = field(default_factory=list)

    def validate(self) -> None:
        try:
            datetime.strptime(self.date, "%Y-%m-%d")
        except ValueError:
            raise ValueError(f"날짜 형식이 올바르지 않습니다 (YYYY-MM-DD): {self.date}")
        
        if self.type not in ("income", "expense"):
            raise ValueError(f"타입은 'income' 또는 'expense'여야 합니다: {self.type}")
        
        if not isinstance(self.amount, int) or self.amount <= 0:
            raise ValueError("금액은 0보다 큰 양의 정수여야 합니다.")
        
        if not self.category or not self.category.strip():
            raise ValueError("카테고리는 비어 있을 수 없습니다.")

@dataclass
class Budget:
    month: str  # YYYY-MM
    amount: int

    def validate(self) -> None:
        try:
            datetime.strptime(self.month, "%Y-%m")
        except ValueError:
            raise ValueError(f"월 형식이 올바르지 않습니다 (YYYY-MM): {self.month}")
        if self.amount < 0:
            raise ValueError("예산은 0 이상이어야 합니다.")

@dataclass
class Category:
    name: str

    def validate(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("카테고리명은 비어 있을 수 없습니다.")