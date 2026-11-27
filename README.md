# 용돈 기입장 프로그램 만들기
(`budget_app`)

Python 3.10 이상의 표준 라이브러리만을 활용하여 구축한 콘솔 기반 가계부 서비스입니다.  
단순한 입출력 스크립트를 넘어 **계층별 모듈 분리, `yield` 기반 제너레이터 스트리밍, 임시 파일 교체를 통한 원자적(Atomic) 쓰기, 데코레이터 기반 횡단 관심사 분리, 타입 힌트 계약**을 적용해 예외 상황에서도 데이터 정합성을 보장하도록 설계되었습니다.

---

## 1. 실행 환경 및 실행 방법

### 실행 환경
- **Python 버전**: Python 3.10 이상
- **외부 라이브러리**: 없음 (Python 표준 라이브러리 `json`, `csv`, `os`, `tempfile`, `argparse`, `dataclasses`, `datetime`, `typing`만 사용)

### 기본 실행 방법
프로젝트 루트 디렉터리(`budget_project`)에서 모듈 형태로 실행합니다.

```bash
# 1. 저장소 클론 및 폴더 이동 (최초 환경 세팅 시)
git clone [https://github.com/gunhee0402/budget-app.git](https://github.com/gunhee0402/budget-app.git)
cd budget-app

# 2. 전체 명령어 및 옵션 도움말 확인
python -m budget_app --help

# 3. 개별 명령어 세부 사용법 확인
python -m budget_app <command> --help

# 4. 사용자 지정 데이터 저장 경로 사용 시 (--data-dir 옵션)
python -m budget_app --data-dir ./custom_data list
```

---

## 2. 과제 목표

- **영구 데이터 관리**: 파일 기반(JSONL)으로 거래, 카테고리, 예산 데이터를 3개 이상의 파일로 분리 저장하여 프로그램 재실행 후에도 데이터를 안전하게 보존합니다.
- **대용량 대응 스트리밍**: 전체 데이터를 메모리에 적재하지 않고 `yield` 제너레이터로 한 줄씩 스트리밍 처리하여 메모리 효율성을 확보합니다.
- **유지보수 가능한 계층화 설계**: 모델, 저장소, 비즈니스 로직, CLI, 데코레이터로 책임을 명확히 분리하고 타입 힌트로 입출력 계약을 명시합니다.
- **장애 복원력 및 사용자 경험**: 파일 수정/삭제 시 원자적 교체(Atomic Write)로 데이터 손상을 방지하고, 런타임 예외 발생 시 스택트레이스 대신 원인과 해결 힌트를 안내합니다.

---

## 3. 실행 명령어 정리 및 설명 (시연 가이드)

아래 순서대로 터미널에 입력하면 모든 핵심 기능과 데이터 영구 저장 상태를 처음부터 끝까지 바로 검증할 수 있습니다.

### Step 1. 초기 실행 및 영구 저장 파일 3개 생성 확인
최초 명령 실행 시 `./data` 디렉터리와 3개의 분리된 JSONL 파일이 자동 생성되며 기본 카테고리가 시딩됩니다.
```bash
# 카테고리 목록 조회 (초기 시딩 실행)
python -m budget_app category list

# 생성된 3개 저장 파일 확인 (transactions.jsonl, categories.jsonl, budgets.jsonl)
ls -l data
```
**실행 결과:**
```text
food
transport
rent
salary
culture
etc
```

### Step 2. 거래 추가 (`add`) — 대화형 입력
프롬프트 안내에 따라 날짜, 타입, 카테고리, 금액, 메모, 태그를 순차 입력합니다. (지출 1건, 수입 1건 등록 예시)
```bash
# 지출 내역 추가
python -m budget_app add
```
**입력 및 결과:**
```text
[거래 추가 - 대화형 입력]
날짜(YYYY-MM-DD): 2024-01-15
타입(income/expense): expense
카테고리: food
금액(양수): 15000
메모(선택): 점심 식사
태그(쉼표로 구분, 없으면 엔터): lunch,meal
[저장 완료] id=TX-000001
```

```bash
# 수입 내역 추가 (예산 초과 테스트를 위한 큰 지출 1건 추가 등록)
python -m budget_app add
```
**입력 및 결과:**
```text
[거래 추가 - 대화형 입력]
날짜(YYYY-MM-DD): 2024-01-20
타입(income/expense): expense
카테고리: rent
금액(양수): 500000
메모(선택): 1월 월세
태그(쉼표로 구분, 없으면 엔터): fixed
[저장 완료] id=TX-000002
```

### Step 3. 거래 목록 조회 (`list`) 및 조건 검색 (`search`)
스트리밍으로 읽어와 최신순(날짜 및 ID 내림차순)으로 출력하며, 다양한 조건 필터링을 지원합니다.
```bash
# 최신순 목록 조회 (--limit 옵션)
python -m budget_app list --limit 5

# 다중 조건 검색 (기간, 카테고리, 타입, 메모 키워드, 태그)
python -m budget_app search --from 2024-01-01 --to 2024-01-31 --category food --q 점심
python -m budget_app search --type expense --tag fixed
```
**실행 결과 (`list --limit 5`):**
```text
TX-000002 | 2024-01-20 | expense | rent       | 500000 | 1월 월세
TX-000001 | 2024-01-15 | expense | food       | 15000  | 점심 식사
```

### Step 4. 예산 설정 (`budget set`) 및 월별 요약 (`summary`)
월별 예산을 설정하고 요약을 조회하면 수입/지출/잔액, 예산 사용률(%), 초과 경고, 지출 상위 카테고리가 출력됩니다.
```bash
# 1) 2024-01 예산 50만 원 설정
python -m budget_app budget set --month 2024-01 --amount 500000

# 2) 월별 요약 및 지출 TOP 3 조회 (총 지출 515,000원으로 예산 초과 경고 확인)
python -m budget_app summary --month 2024-01 --top 3
```
**실행 결과:**
```text
[저장 완료] 2024-01 예산 500000원

총 수입: 0원
총 지출: 515,000원
잔액: -515,000원
예산: 500,000원 (사용률 103.0%)
[경고] 예산을 15,000원 초과했습니다!

지출 TOP 2
1) rent 500,000원
2) food 15,000원
```

### Step 5. 카테고리 관리 (`category add / list / remove`)
```bash
# 1) 새 카테고리 추가 (대화형)
python -m budget_app category add
# 프롬프트 입력 -> 카테고리명: health

# 2) 사용 중인 카테고리 삭제 시도 (차단 확인)
python -m budget_app category remove --name food

# 3) 대체 카테고리(--replace-with)를 지정하여 기존 거래 치환 후 안전 삭제
python -m budget_app category remove --name food --replace-with etc
```
**실행 결과 (2번 실행 시 차단 메시지):**
```text
[오류] 카테고리 'food'을(를) 사용하는 거래가 1건 존재합니다. 삭제하려면 대체 카테고리(--replace-with)를 지정하세요.
[힌트] 입력값의 형식 및 필수 조건을 다시 확인하세요.
```

### Step 6. 거래 수정 (`update`) 및 삭제 (`delete`)
수정 기능은 재현성과 명확성을 위해 **옵션 인자 기반**으로 고정 구현되어 있습니다.
```bash
# 1) 특정 거래 수정
python -m budget_app update --id TX-000001 --amount 18000 --memo "점심(특식)"

# 2) 수정 결과 및 데이터 영구 유지 확인 (새 터미널 재실행 시에도 동일)
python -m budget_app list --limit 2

# 3) 존재하지 않는 ID 삭제 시도 (실패 메시지 및 종료 코드 1 확인)
python -m budget_app delete --id TX-999999

# 4) 정상 삭제
python -m budget_app delete --id TX-000001
```
**실행 결과:**
```text
[수정 완료] id=TX-000001
[삭제 실패] 존재하지 않는 id입니다: TX-999999
[삭제 완료] id=TX-000001
```

### Step 7. CSV 내보내기 (`export`) 및 가져오기 (`import`)
```bash
# 1) 특정 월 데이터를 UTF-8 CSV로 내보내기 (--month 또는 --from/--to 필수)
python -m budget_app export --out export.csv --month 2024-01

# 2) 생성된 CSV 파일의 헤더 및 내용 확인
cat export.csv

# 3) CSV 파일 일괄 가져오기
python -m budget_app import --from export.csv
```
**실행 결과:**
```text
[완료] export.csv (1 records)
date,type,category,amount,memo,tags
2024-01-20,expense,rent,500000,1월 월세,fixed
[완료] imported=1, skipped=0
```

---

## 4. 기능 및 예외 처리 요구사항

- **입력값 검증 (`models.py` / `services.py`)**:
  - 날짜 형식 오류(`YYYY-MM-DD` 불일치), 0 이하의 금액, `income`/`expense` 외의 타입, 미등록 카테고리 입력 시 즉시 검증 예외를 발생시킵니다.
- **카테고리 참조 무결성 보호**:
  - 기존 거래 내역에서 참조 중인 카테고리를 `category remove`로 삭제하려 할 때 단순 삭제를 차단하고 `--replace-with`로 대체 카테고리를 지정하도록 강제하여 고아 데이터(Orphan Data) 발생을 방지합니다.
- **스택트레이스 차단 및 표준 종료 코드 (`decorators.py`)**:
  - 전역 예외 처리 데코레이터(`@handle_cli_error`)를 통해 파이썬 내부 트레이스백 노출을 원천 차단하고 `[오류]` 원인과 `[힌트]` 해결 가이드를 출력합니다.
  - 정상 실행 완료 시 종료 코드 `0`, 입력 오류 및 파일 누락 등 예외 발생 시 `sys.exit(1)`, 사용자 강제 중단(`Ctrl+C`) 시 `sys.exit(130)`을 반환합니다.

**예외 처리 및 비정상 종료 코드(`echo $?`) 검증 명령어:**
```bash
# 1) 잘못된 날짜 형식 입력 시 스택트레이스 없이 오류 및 힌트 출력 확인
python -m budget_app update --id TX-000002 --date 2024-99-99
echo $?   # 출력: 1 (0이 아닌 비정상 종료 코드)

# 2) 존재하지 않는 파일 import 시 처리 확인
python -m budget_app import --from not_exist.csv
echo $?   # 출력: 1
```

---

## 5. 파일 구조

```text
budget_project/
├── data/                        # 런타임 자동 생성 영구 저장소
│   ├── transactions.jsonl       # 거래 내역 데이터
│   ├── categories.jsonl         # 카테고리 목록 데이터
│   └── budgets.jsonl            # 월별 예산 데이터
├── budget_app/                  # 메인 애플리케이션 패키지
│   ├── __init__.py              # 패키지 초기화
│   ├── __main__.py              # python -m budget_app 실행 진입점
│   ├── models.py                # 데이터 모델(dataclass) 및 자체 검증 로직
│   ├── repository.py            # 파일 I/O, 제너레이터 스트리밍, 원자적 쓰기
│   ├── services.py              # 핵심 비즈니스 로직, 통계 집계, CSV 입출력
│   ├── decorators.py            # 공통 예외 처리 및 실행 시간 측정 데코레이터
│   └── cli.py                   # argparse 명령어 라우팅 및 대화형 입출력 UI
├── .gitignore                   # 캐시 및 임시 파일 제외 설정
└── README.md                    # 프로젝트 설계 및 사용 설명서
```

---

## 6. 주요 모듈 및 클래스 설계

단일 책임 원칙(SRP)에 따라 코드를 5개의 기능 모듈로 분리하고 각 클래스의 역할 경계를 명확히 설정했습니다.

| 모듈 | 주요 클래스 / 함수 | 책임 경계 (Responsibility) |
|---|---|---|
| `models.py` | `Transaction`, `Budget`, `Category` | 도메인 데이터 구조 정의(`dataclass`) 및 필드 단위 무결성 검증(`validate()`) 전담 |
| `repository.py` | `FileRepository` | 디스크 경로 초기화, JSONL 직렬화/역직렬화, 제너레이터 스트리밍, 임시 파일 기반 원자적 교체 I/O 전담 (비즈니스 규칙 미개입) |
| `services.py` | `BudgetService` | `FileRepository`를 주입받아 ID 자동 발급, 검색 필터링, 월별 통계·예산 초과 계산, 카테고리 치환 삭제, CSV 파싱 조율 |
| `decorators.py` | `handle_cli_error`, `timed_execution` | CLI 진입점의 예외 가로채기, 통일된 오류/힌트 메시지 포맷팅, 프로세스 종료 코드 제어 분리 |
| `cli.py` | `main`, `run_interactive_add` | `argparse` 기반 인자 파싱, 사용자 프롬프트(`input()`) 처리, 터미널 결과 출력 포맷팅 |

### 파일 수정/삭제 시 원자적 처리 (`_atomic_write`)
파일에 직접 덮어쓰기(`w`)를 수행하는 도중 프로세스가 비정상 종료되면 원본 데이터가 유실될 수 있습니다. 이를 방지하기 위해 `FileRepository._atomic_write()`는 같은 디렉터리에 임시 파일(`tempfile.NamedTemporaryFile`)을 생성해 전체 내용을 먼저 기록한 뒤, OS 커널 수준의 원자적 연산인 `os.replace(temp_name, target_path)`로 원본 파일을 한 번에 교체합니다.

---

## 7. 데이터 파일 및 CSV 스키마 설명

### 영구 저장 데이터 파일 (JSONL 형식)
최초 실행 시 `./data` 폴더가 없으면 자동 생성되며 3개의 JSONL 파일로 분리 저장됩니다.
1. **`transactions.jsonl`**: `{"id": "TX-000001", "type": "expense", "date": "2024-01-15", "amount": 15000, "category": "food", "memo": "점심 식사", "tags": ["lunch", "meal"]}` 형태로 한 줄에 한 건씩 저장됩니다.
2. **`categories.jsonl`**: 최초 실행 시 기본 카테고리(`food`, `transport`, `rent`, `salary`, `culture`, `etc`)가 자동 시딩되며 이후 추가/삭제 내역이 영구 반영됩니다.
3. **`budgets.jsonl`**: `{"month": "2024-01", "amount": 500000}` 형태로 월별 예산 설정값이 영구 저장됩니다.

### Import / Export CSV 스키마
- **인코딩**: UTF-8 (첫 줄 헤더 필수 포함)

| 컬럼명 | 필수 여부 | 형식 / 타입 | 설명 |
|---|---|---|---|
| `date` | Y | `YYYY-MM-DD` | 거래 발생 일자 |
| `type` | Y | `income` / `expense` | 수입 또는 지출 구분 |
| `category` | Y | 문자열 | `categories.jsonl`에 등록된 유효 카테고리 |
| `amount` | Y | 양의 정수 | 0보다 큰 거래 금액 |
| `memo` | N | 문자열 | 거래 상세 메모 (생략 가능) |
| `tags` | N | 쉼표(`,`) 구분 문자열 | 다중 태그 문자열 (예: `meal,lunch`) |

---

## 8. 과제 개념 정리

### ① `yield` 제너레이터 기반 스트리밍 처리
- **구현 방식**: `FileRepository.stream_transactions()`에서 `f.readlines()`로 전체 파일을 리스트로 읽지 않고, 파일 스트림을 순회하며 `yield Transaction(...)`으로 레코드를 하나씩 방출합니다.
- **이점**: 데이터 건수가 늘어나도 전체 파일을 RAM에 적재하지 않고 한 줄 단위로 소비하므로 **메모리 공간 복잡도를 $O(1)$로 일정하게 유지**할 수 있습니다.

### ② 데코레이터를 통한 공통 관심사 분리
- **구현 방식**: `@handle_cli_error` 데코레이터를 `cli.py`의 `main()` 함수에 적용하여 모든 하위 커맨드 실행 중 발생하는 `ValueError`, `FileNotFoundError`, `KeyboardInterrupt` 등을 중앙에서 일괄 처리합니다.
- **이점**: 각 명령어 핸들러마다 중복된 `try-except` 블록을 제거해 핵심 로직의 가독성을 높이고, 오류 메시지 출력 규칙과 종료 코드를 단일 지점에서 일관되게 관리할 수 있습니다.

### ③ 타입 힌트(Type Hints) 계약
- **구현 방식**: `TransactionType = Literal["income", "expense"]`, `Optional[str]`, `Generator[Transaction, None, None]` 등을 모든 모델과 함수 시그니처에 명시했습니다.
- **이점**: 입출력 데이터 타입에 대한 명확한 코드 계약을 제공하여, 실행 전 정적 분석 단계에서 잘못된 인자 전달이나 `None` 참조 오류를 조기에 차단할 수 있습니다.

---

## 9. 거래가 10만 건으로 늘어난다면? 병목 분석 및 개선 방안

거래 데이터가 10만 건 이상으로 증가할 경우 현재의 순차 파일 스캔 및 전체 재작성 구조에서 발생하는 병목 지점과 개선 아키텍처는 다음과 같습니다.

### 처리 구조 및 병목 비교 흐름

```text
[현재 구조: 10만 건 처리 시 병목 발생]
  요청 (update/delete/list)
   │
   ├─► (병목 1) 전체 파일 순차 읽기 O(N) ──► 메모리 적재 후 전체 정렬 O(N log N)
   ├─► (병목 2) 단건 수정/삭제 시 10만 줄 전체 임시파일 재작성 O(N) 디스크 I/O
   └─► (병목 3) 신규 ID 발급 시 매번 전체 순회하여 최댓값 탐색 O(N)

[개선 구조: 인덱스 + Append-Only 로그 + 시퀀스 분리]
  요청 (update/delete/list)
   │
   ├─► (개선 1) 인덱스 파일(index.json) 조회 O(1) ──► 파일 오프셋(seek) 점프 읽기
   ├─► (개선 2) 수정/삭제 이력을 파일 끝에 Append O(1) ──► 주기적 Compaction 수행
   └─► (개선 3) 메타 파일(seq.json)에서 마지막 ID 즉시 조회 및 증가 O(1)
```

### 세부 병목 지점 및 해결 전략
1. **단건 수정/삭제의 전체 재작성 병목 ($O(N)$ 디스크 I/O)**:
   - *원인*: 1건만 수정하거나 삭제해도 10만 줄 전체를 읽고 임시 파일에 다시 써야 합니다.
   - *개선*: Append-Only 로그 방식을 도입하여 삭제 시 `{"id": "TX-000100", "deleted": true}` 형태의 톰스톤(Tombstone) 레코드만 파일 끝에 $O(1)$로 추가하고, 유휴 시간에 주기적으로 유효 레코드만 압축(Compaction)합니다.
2. **전체 정렬 및 조회 병목 ($O(N \log N)$ 시간 / $O(N)$ 메모리)**:
   - *원인*: 최신순 정렬을 위해 전체 스트림을 메모리에 모은 뒤 `sort()`를 수행합니다.
   - *개선*: `date` 및 `id`별 파일 바이트 위치(Offset)를 저장하는 별도 경량 인덱스 파일을 유지하여, `file.seek(offset)`으로 필요한 페이지 범위만 즉시 읽어옵니다.
3. **신규 ID 채번 병목 ($O(N)$ 풀스캔)**:
   - *원인*: `get_next_transaction_id()` 호출 시 매번 전체 파일을 끝까지 읽어 최대 번호를 찾습니다.
   - *개선*: 마지막으로 발급된 시퀀스 번호를 별도 메타데이터 파일에 저장해 두고 즉시 $+1$ 하여 발급합니다.

---

## 10. 추가 개념 및 평가항목 정리

### ① 저장 포맷 선택 근거: JSONL vs CSV
- **JSONL 채택 이유**:
  - 거래 메모(`memo`) 내부에 쉼표(`,`)나 줄바꿈 문자가 포함되거나 다중 태그(`tags: list[str]`)를 저장할 때, CSV는 구분자 충돌 및 이스케이프 파싱 오류가 발생하기 쉽습니다.
  - 반면 JSONL은 각 행이 독립된 JSON 객체이므로 리스트·문자열 타입이 엄격히 보존되며, 신규 거래 추가 시 파일 끝에 한 줄만 덧붙이는(`append`) $O(1)$ 연산이 가능해 스트리밍 아키텍처에 가장 적합합니다.
  - 외부 스프레드시트 호환성이 필요한 경우에만 `export`/`import` 기능을 통해 표준 CSV 포맷으로 변환하도록 역할을 분리했습니다.

### ② CSV Import 시 손상된 행(Corrupted Row) 처리 및 신뢰성 보장
- **부분 성공 및 상세 리포트 전략 (`services.py`의 `import_csv`)**:
  - 외부 CSV 파일을 일괄 등록할 때 중간에 날짜 형식 오류, 음수 금액, 미등록 카테고리가 포함된 불량 행이 섞여 있더라도 전체 작업을 중단시키지 않습니다.
  - 행 단위로 개별 유효성 검증을 수행하여 정상 데이터는 즉시 안전하게 저장(`imported += 1`)하고, 오류가 있는 행만 건너뜁니다(`skipped += 1`).
  - 완료 시 `[완료] imported=N, skipped=M` 형태로 성공 및 누락 건수를 명확히 리포트하여 사용자가 유실된 행을 즉시 인지하고 보완할 수 있도록 데이터 신뢰성을 확보했습니다.