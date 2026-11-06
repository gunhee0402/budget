# CLI 기반 파일 영구 저장 가계부 서비스 (`budget_app`)

Python 3.10 이상의 표준 라이브러리만을 활용하여 구축한 콘솔 기반 가계부 서비스입니다.  
단순한 스크립트 작성을 넘어 **모듈화 책임 분리, `yield` 기반 스트리밍 처리, 임시 파일 교체 기반의 원자적(Atomic) 쓰기, 데코레이터를 통한 횡단 관심사 분리, 타입 힌트 계약**을 적용하여 예외 상황에서도 데이터 정합성을 보장하도록 설계되었습니다.

---

## 1. 실행 환경 및 실행 방법

### 개발 및 실행 환경
- **Python 버전**: Python 3.10 이상
- **외부 종속성**: 없음 (Python 표준 라이브러리 `json`, `csv`, `os`, `tempfile`, `argparse`, `dataclasses`, `datetime` 등만 사용)

### 실행 방법
프로젝트 루트 디렉터리(`budget_project`)에서 실행합니다.

```bash
# 전체 명령어 도움말 확인
python -m budget_app --help

# 특정 명령어 세부 옵션 확인
python -m budget_app <command> --help
```

---

## 2. 저장 파일 위치 및 데이터 스키마

기본 저장 경로는 `./data`이며, 실행 시 3개의 독립된 JSONL 파일로 분리 관리됩니다 (`--data-dir` 옵션으로 변경 가능).

- `data/transactions.jsonl`: 거래 내역 데이터 (개행 구분 JSON)
- `data/categories.jsonl`: 카테고리 목록 (최초 실행 시 `food`, `transport`, `rent`, `salary`, `culture`, `etc` 기본 시딩)
- `data/budgets.jsonl`: 월별 예산 데이터

### Import / Export CSV 스키마
- **인코딩**: UTF-8 (헤더 라인 포함)

| Column | Required | Type / Format | Description |
|---|---|---|---|
| `date` | Y | YYYY-MM-DD | 거래 일자 |
| `type` | Y | String | `income` 또는 `expense` |
| `category` | Y | String | 시스템에 기등록된 카테고리 |
| `amount` | Y | Integer | 0보다 큰 양의 정수 |
| `memo` | N | String | 거래 메모 |
| `tags` | N | String | 쉼표(`,`)로 구분된 태그 목록 |

---

## 3. 평가 항목별 상세 설명 및 검증

### [항목 1] 기능 요구사항 및 신뢰성 검증

1. **명령어 동작 (`add`, `list`, `search`, `summary`, `budget`, `category`, `update`, `delete`, `export`, `import`)**
   - **`add` (대화형)**: 날짜, 타입, 카테고리, 금액, 메모, 태그를 순차 입력받아 검증 후 신규 ID(`TX-000001` 형태)를 발급하여 저장합니다.
   - **`list` (스트리밍)**: `--limit` 옵션을 지원하며, 최신순(날짜 및 ID 내림차순)으로 내역을 정렬하여 출력합니다.
   - **`search` (조건 검색)**: `--from`, `--to`, `--category`, `--type`, `--q`(메모 검색어), `--tag` 조건을 결합해 스트리밍 필터링합니다.
   - **`summary` & `budget` (월별 요약 및 예산 경고)**:
     ```bash
     $ python -m budget_app budget set --month 2024-01 --amount 500000
     [저장 완료] 2024-01 예산 500000원

     $ python -m budget_app summary --month 2024-01 --top 3
     총 수입: 3,000,000원
     총 지출: 550,000원
     잔액: 2,450,000원
     예산: 500,000원 (사용률 110.0%)
     [경고] 예산을 50,000원 초과했습니다!

     지출 TOP 2
     1) rent 500,000원
     2) food 50,000원
     ```
   - **`category` (카테고리 무결성)**:
     - `category add`: 대화형으로 새 카테고리를 등록합니다.
     - `category list`: 등록된 카테고리 목록을 조회합니다.
     - `category remove`: 해당 카테고리를 사용 중인 거래 내역이 존재하면 삭제를 차단하며, `--replace-with <대체카테고리>` 옵션을 강제하여 기존 거래 데이터의 카테고리를 일괄 치환한 뒤 삭제합니다.
   - **`update` (옵션 기반 확정)**: `--id`를 필수로 받아 변경이 명시된 필드만 검증 후 갱신합니다. 없는 ID 입력 시 에러를 반환합니다.
   - **`delete`**: `--id`를 받아 대상을 제거합니다. 존재하지 않는 ID는 삭제 실패 메시지를 반환합니다.
   - **`export` / `import`**:
     - `export --out <파일명> --month YYYY-MM`: 지정 월 데이터를 CSV 규격으로 추출합니다.
     - `import --from <파일명>`: CSV 행을 파싱하여 등록하며, 완료 시 `[완료] imported=N, skipped=M` 결과를 출력합니다.

2. **영구 저장 보장 (3개 분리 파일)**
   - 프로세스가 완전히 종료된 후 재실행하더라도 `data/transactions.jsonl`, `data/categories.jsonl`, `data/budgets.jsonl`에 저장된 상태가 영구 보존됩니다.

3. **스택트레이스 차단 및 비정상 종료 코드 반환**
   - 시스템 전역에 `@handle_cli_error` 데코레이터를 적용하여 처리되지 않은 파이썬 트레이스백 노출을 원천 차단했습니다.
   - 잘못된 형식(유효하지 않은 날짜, 음수 금액, 등록되지 않은 카테고리 등)이나 누락된 파일 접근 시 `[오류]` 원인과 `[힌트]` 해결 가이드를 출력합니다.
   - 정상 완료 시 `exit code 0`, 검증 실패 및 런타임 오류 시 `sys.exit(1)`, 사용자 중단(`Ctrl+C`) 시 `sys.exit(130)`을 명시적으로 반환합니다 (터미널에서 `echo $?`로 확인 가능).

---

### [항목 2] 아키텍처 및 계층별 책임 경계

#### 1. 모듈 분리 구조 및 책임 (4계층)
단일 파일 구성을 지양하고 단일 책임 원칙(SRP)에 따라 4개 계층으로 분리하였습니다.
- `budget_app/models.py` (**Domain Model**): 순수 데이터 구조(`dataclass`) 및 도메인 자체의 유효성 검증 규칙(`validate()`) 담당.
- `budget_app/repository.py` (**Data Persistence**): 디렉터리 초기화, JSONL 파일 읽기/쓰기, 제너레이터 스트리밍, 임시 파일 교체 원자적 I/O 전담.
- `budget_app/services.py` (**Business Logic**): 카테고리 존재 검증, ID 자동 생성, 통계 집계, 예산 초과율 계산, CSV 파싱 및 매핑 처리.
- `budget_app/cli.py` (**Interface / Presentation**): `argparse` 파싱, 대화형(`input()`) 인터랙션, 터미널 문자열 포맷팅, 데코레이터 적용.
- `budget_app/decorators.py` (**Cross-Cutting Concerns**): 예외 가로채기 및 실행 시간 측정 등 공통 관심사 분리.

#### 2. 클래스 책임 경계 설계
- **`Transaction`, `Budget`, `Category`**:
  - 각 엔티티의 필드 구조를 정의하고, 객체 스스로 데이터 유효성(`amount > 0`, 날짜 정규식 검증 등)을 입증하는 책임을 집니다.
- **`FileRepository`**:
  - 물리 디스크 파일과의 통신만 담당합니다. 비즈니스 규칙(예: 예산 초과 여부 등)을 알지 못하며, 오직 포맷 직렬화/역직렬화 및 파일 무결성 보장에만 집중합니다.
- **`BudgetService`**:
  - `FileRepository`를 주입받아 비즈니스 플로우를 제어합니다. 카테고리 삭제 시 트랜잭션의 참조 무결성을 확인하거나 요약 리포트를 가공하는 핵심 계산을 담당합니다.

#### 3. 파일 기반 `update` / `delete`의 안전한 처리 방식 (원자적 교체)
파일을 직접 수정(`r+`, `w`)할 때 프로세스가 강제 종료되면 파일이 빈 채로 남거나 손상(Corruption)될 위험이 있습니다.  
이를 방지하기 위해 `FileRepository._atomic_write()` 메서드를 구축하였습니다:
1. 대상 파일이 위치한 디렉터리에 `tempfile.NamedTemporaryFile`을 생성하여 새 데이터를 완전히 기록합니다.
2. 디스크 플러시가 완료된 후, 운영체제 커널 수준의 원자적 시스템 콜인 `os.replace(temp_name, target_path)`를 호출합니다.
3. 이로 인해 쓰기 도중 에러가 나더라도 기존 원본 파일은 손상되지 않고 보존됩니다.

---

### [항목 3] 기술적 의사결정 및 고급 문법 적용

#### 1. `yield` 제너레이터 스트리밍 구현과 선택 이유
- **구현 방식 (`FileRepository.stream_transactions`)**:
  ```python
  def stream_transactions(self) -> Generator[Transaction, None, None]:
      if not os.path.exists(self.tx_file):
          return
      with open(self.tx_file, "r", encoding="utf-8") as f:
          for line in f:
              line = line.strip()
              if line:
                  data = json.loads(line)
                  yield Transaction(...)
  ```
- **선택 이유 ($O(1)$ 공간 복잡도)**:
  - 파일 전체를 `f.readlines()`나 `json.load()`로 한 번에 메모리(RAM)에 적재하면, 레코드 수가 급증할 때 메모리 사용량이 선형적으로 증가합니다($O(N)$).
  - `yield`를 사용하면 파일 포인터에서 한 줄씩 읽어 역직렬화한 뒤 즉시 이터레이터로 반환하므로, 메모리 점유율을 일정하게($O(1)$) 유지할 수 있습니다. `search` 작업 시 일치하지 않는 데이터는 즉각 가비지 컬렉션 대상이 되어 시스템 부하를 최소화합니다.

#### 2. 데코레이터 분리 이유 (`decorators.py`)
- **분리 대상**: CLI 진입점의 공통 예외 처리(`@handle_cli_error`)
- **분리 이유**:
  - 모든 CLI 분기점마다 `try-except` 블록을 중복 작성하면 핵심 인터랙션 로직이 가려지고 코드 가독성이 급격히 저하됩니다.
  - 횡단 관심사(AOP)인 **스택트레이스 은닉**, **통일된 [오류]/[힌트] 포맷팅**, **표준 종료 코드 반환(`sys.exit(1)`)**을 데코레이터 단일 지점으로 격리하여 유지보수성을 극대화했습니다.

#### 3. 타입 힌트(Type Hints)의 이점
- **적용 예시**:
  ```python
  TransactionType = Literal["income", "expense"]

  def search_transactions(
      self,
      date_from: Optional[str] = None,
      category: Optional[str] = None,
      ...
  ) -> list[Transaction]:
  ```
- **이점**:
  - 함수 호출부와 구현부 간의 파라미터 및 반환값에 대한 **인터페이스 계약(Contract)**을 코드로 명시합니다.
  - `Literal`을 통해 허용되지 않은 임의의 문자열 입력을 IDE 정적 분석(Pylance/MyPy) 단계에서 사전 차단하며, 누락 가능한 `None` 처리 경로를 명확히 인지할 수 있습니다.

---

### [항목 4] 확장성 및 데이터 무결성 고려

#### 1. 저장 포맷 비교: JSONL vs CSV
본 프로젝트는 메인 저장 포맷으로 **JSONL (JSON Lines)**을 채택했습니다.
- **장점 비교**:
  - **스키마 유연성**: `tags`와 같은 가변 길이 리스트 필드나 `memo` 내의 줄바꿈/특수문자가 포함되어도 JSON 직렬화 규격에 의해 한 줄 단위 파싱이 엄격히 보장됩니다. 반면 CSV는 필드 내부 개행(`\n`)이나 쉼표(`,`) 이스케이프 처리가 복잡해 파싱 오류를 유발하기 쉽습니다.
  - **단일 행 추가 성능**: 레코드 추가 시 파일 끝에 `\n`과 함께 JSON 문자열을 단순 `append`하면 되므로 쓰기 속도가 $O(1)$로 매우 빠릅니다.
- **단점 및 보완**:
  - CSV 대비 파일 용량이 다소 커질 수 있으나, 가계부 텍스트 데이터 특성상 크기 차이가 미미하며 스트리밍 읽기를 통해 단점을 상쇄했습니다.

#### 2. 10만 건 데이터 확장 시 병목 지점 및 개선 방안
- **현재 구조의 병목 지점**:
  1. `list` 및 `search` 시 최신순 정렬을 위해 전체 스트림을 `list()`로 감싸 메모리에 모은 뒤 `sort()`를 수행하는 지점 ($O(N \log N)$ 시간 및 $O(N)$ 메모리 소모).
  2. 단일 건 `update`/`delete` 시 파일 전체를 읽고 다시 쓰는 전체 재작성 방식 ($O(N)$ 디스크 I/O).
  3. `get_next_transaction_id()`가 매번 전체 레코드를 순회하여 최댓값을 탐색하는 지점.
- **개선 방안**:
  1. **인덱스 파일 분리**: ID 역방향 매핑 및 `date -> file offset`을 기록하는 경량 인덱스 테이블을 구축하여 $O(1)$ 랜덤 액세스 지원.
  2. **Append-Only 로그 + 컴팩션**: 수정/삭제 시 즉시 재작성하지 않고 `Tombstone`(삭제 플래그) 및 최신 상태를 파일 끝에 덧붙인 뒤, 백그라운드 주기적 컴팩션(Compaction) 수행.
  3. **ID 시퀀스 캐싱**: 메타데이터 파일에 마지막 발급 ID 번호를 별도 저장하여 즉시 발급.

#### 3. CSV Import 중 손상된 행(Corrupted Row) 처리 정책
외부 데이터 입력 시 신뢰성을 보장하기 위해 **부분 성공 + 상세 리포트(Partial Success with Reporting)** 정책을 채택했습니다:
- **처리 메커니즘**:
  - 스트림 파싱 중 특정 행의 컬럼 누락, 날짜 형식 오류, 금액 음수, 미등록 카테고리 참조 등의 예외가 발생하면 해당 트랜잭션만 `skipped` 카운트를 올리고 다음 행 처리를 지속합니다.
  - 성공한 행은 즉시 안전하게 등록됩니다.
  - 작업 완료 후 `[완료] imported=N, skipped=M` 형태로 사용자에게 명확히 보고하여 유실된 데이터 건수를 즉각 파악할 수 있도록 신뢰성을 확보했습니다.