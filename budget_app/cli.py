import argparse
import sys
from budget_app.decorators import handle_cli_error
from budget_app.repository import FileRepository
from budget_app.services import BudgetService

def format_currency(val: int) -> str:
    return f"{val:,}원"

def run_interactive_add(service: BudgetService) -> None:
    print("[거래 추가 - 대화형 입력]")
    date_str = input("날짜(YYYY-MM-DD): ").strip()
    tx_type = input("타입(income/expense): ").strip()
    category = input("카테고리: ").strip()
    amount_str = input("금액(양수): ").strip()
    try:
        amount = int(amount_str)
    except ValueError:
        raise ValueError(f"금액은 정수여야 합니다: {amount_str}")
    
    memo = input("메모(선택): ").strip()
    tags_str = input("태그(쉼표로 구분, 없으면 엔터): ").strip()
    tags = [t.strip() for t in tags_str.split(",") if t.strip()]

    tx_id = service.add_transaction(tx_type, date_str, amount, category, memo, tags)
    print(f"[저장 완료] id={tx_id}")

def run_interactive_category_add(service: BudgetService) -> None:
    cat_name = input("카테고리명: ").strip()
    service.add_category(cat_name)
    print(f"[저장 완료] category={cat_name}")

@handle_cli_error
def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m budget_app",
        description="콘솔 기반 스트리밍 가계부 프로그램"
    )
    parser.add_argument("--data-dir", default="./data", help="데이터 저장 디렉터리 (기본값: ./data)")
    subparsers = parser.add_subparsers(dest="command", help="사용 가능한 명령어")

    # 1. add
    subparsers.add_parser("add", help="거래 내역 추가 (대화형)")

    # 2. list
    list_p = subparsers.add_parser("list", help="거래 내역 목록 출력")
    list_p.add_argument("--limit", type=int, default=10, help="출력할 최대 건수")

    # 3. search
    search_p = subparsers.add_parser("search", help="거래 내역 조건 검색")
    search_p.add_argument("--from", dest="date_from", help="시작 날짜 (YYYY-MM-DD)")
    search_p.add_argument("--to", dest="date_to", help="종료 날짜 (YYYY-MM-DD)")
    search_p.add_argument("--category", help="카테고리")
    search_p.add_argument("--type", choices=["income", "expense"], help="거래 타입")
    search_p.add_argument("--q", dest="keyword", help="메모 검색어")
    search_p.add_argument("--tag", help="태그")

    # 4. summary
    sum_p = subparsers.add_parser("summary", help="월별 요약 및 예산 현황")
    sum_p.add_argument("--month", required=True, help="조회할 월 (YYYY-MM)")
    sum_p.add_argument("--top", type=int, default=3, help="카테고리 지출 TOP N")

    # 5. budget
    budget_p = subparsers.add_parser("budget", help="예산 설정")
    budget_sub = budget_p.add_subparsers(dest="budget_action")
    b_set = budget_sub.add_parser("set", help="예산 등록")
    b_set.add_argument("--month", required=True, help="월 (YYYY-MM)")
    b_set.add_argument("--amount", type=int, required=True, help="예산 금액")

    # 6. category
    cat_p = subparsers.add_parser("category", help="카테고리 관리")
    cat_sub = cat_p.add_subparsers(dest="category_action")
    cat_sub.add_parser("add", help="카테고리 추가")
    cat_sub.add_parser("list", help="카테고리 목록")
    c_rem = cat_sub.add_parser("remove", help="카테고리 삭제")
    c_rem.add_argument("--name", required=True, help="삭제할 카테고리명")
    c_rem.add_argument("--replace-with", help="사용 중인 거래에 대체 적용할 카테고리명")

    # 7. update (옵션 기반 확정 구현: 안 A)
    up_p = subparsers.add_parser("update", help="거래 내역 수정")
    up_p.add_argument("--id", required=True, help="수정할 거래 ID")
    up_p.add_argument("--date", help="새 날짜 (YYYY-MM-DD)")
    up_p.add_argument("--type", choices=["income", "expense"], help="새 타입")
    up_p.add_argument("--category", help="새 카테고리")
    up_p.add_argument("--amount", type=int, help="새 금액")
    up_p.add_argument("--memo", help="새 메모")
    up_p.add_argument("--tags", help="새 태그 (쉼표 구분)")

    # 8. delete
    del_p = subparsers.add_parser("delete", help="거래 내역 삭제")
    del_p.add_argument("--id", required=True, help="삭제할 거래 ID")

    # 9. import / export
    imp_p = subparsers.add_parser("import", help="CSV 데이터 가져오기")
    imp_p.add_argument("--from", dest="from_file", required=True, help="가져올 CSV 파일 경로")

    exp_p = subparsers.add_parser("export", help="CSV 데이터 내보내기")
    exp_p.add_argument("--out", required=True, help="저장할 CSV 파일 경로")
    exp_p.add_argument("--month", help="내보낼 월 (YYYY-MM)")
    exp_p.add_argument("--from", dest="date_from", help="시작 날짜 (YYYY-MM-DD)")
    exp_p.add_argument("--to", dest="date_to", help="종료 날짜 (YYYY-MM-DD)")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(0)

    repo = FileRepository(data_dir=args.data_dir)
    service = BudgetService(repo=repo)

    if args.command == "add":
        run_interactive_add(service)

    elif args.command == "list":
        txs = service.list_transactions(limit=args.limit)
        if not txs:
            print("[결과] 거래 내역이 없습니다.")
            return
        for tx in txs:
            memo_str = f" | {tx.memo}" if tx.memo else ""
            print(f"{tx.id} | {tx.date} | {tx.type:<7} | {tx.category:<10} | {tx.amount} {memo_str}")

    elif args.command == "search":
        txs = service.search_transactions(
            date_from=args.date_from,
            date_to=args.date_to,
            category=args.category,
            tx_type=args.type,
            keyword=args.keyword,
            tag=args.tag
        )
        if not txs:
            print("[결과] 일치하는 거래 내역이 없습니다.")
            return
        for tx in txs:
            print(f"{tx.id} | {tx.date} | {tx.type:<7} | {tx.category:<10} | {tx.amount} | {tx.memo}")

    elif args.command == "summary":
        summary = service.get_monthly_summary(month=args.month, top_n=args.top)
        if summary.get("empty"):
            print(f"[{args.month}] 데이터 없음")
            return
        print(f"총 수입: {format_currency(summary['income'])}")
        print(f"총 지출: {format_currency(summary['expense'])}")
        print(f"잔액: {format_currency(summary['balance'])}")

        if summary["budget"] is not None:
            b_val = summary["budget"]
            usage_rate = (summary["expense"] / b_val * 100) if b_val > 0 else 0.0
            print(f"예산: {format_currency(b_val)} (사용률 {usage_rate:.1f}%)")
            if summary["expense"] > b_val:
                print(f"[경고] 예산을 {format_currency(summary['expense'] - b_val)} 초과했습니다!")

        if summary["top_categories"]:
            print(f"\n지출 TOP {len(summary['top_categories'])}")
            for idx, (cat, amt) in enumerate(summary["top_categories"], 1):
                print(f"{idx}) {cat} {format_currency(amt)}")

    elif args.command == "budget":
        if args.budget_action == "set":
            service.set_budget(args.month, args.amount)
            print(f"[저장 완료] {args.month} 예산 {args.amount}원")
        else:
            budget_p.print_help()

    elif args.command == "category":
        if args.category_action == "add":
            run_interactive_category_add(service)
        elif args.category_action == "list":
            for cat in service.list_categories():
                print(cat)
        elif args.category_action == "remove":
            service.remove_category(args.name, args.replace_with)
            print(f"[삭제 완료] category={args.name}")
        else:
            cat_p.print_help()

    elif args.command == "update":
        tags = [t.strip() for t in args.tags.split(",")] if args.tags else None
        success = service.update_transaction(
            tx_id=args.id,
            date_str=args.date,
            tx_type=args.type,
            category=args.category,
            amount=args.amount,
            memo=args.memo,
            tags=tags
        )
        if success:
            print(f"[수정 완료] id={args.id}")
        else:
            print(f"[수정 실패] 존재하지 않는 id입니다: {args.id}")
            sys.exit(1)

    elif args.command == "delete":
        success = service.delete_transaction(args.id)
        if success:
            print(f"[삭제 완료] id={args.id}")
        else:
            print(f"[삭제 실패] 존재하지 않는 id입니다: {args.id}")
            sys.exit(1)

    elif args.command == "export":
        count = service.export_csv(
            out_path=args.out,
            month=args.month,
            date_from=args.date_from,
            date_to=args.date_to
        )
        print(f"[완료] {args.out} ({count} records)")

    elif args.command == "import":
        imported, skipped = service.import_csv(args.from_file)
        print(f"[완료] imported={imported}, skipped={skipped}")