import sys
import time
from functools import wraps
from typing import Callable, Any

def handle_cli_error(func: Callable[..., Any]) -> Callable[..., Any]:
    """예외 발생 시 스택트레이스를 숨기고 사용자 친화적 메시지와 힌트를 출력한 뒤 비정상 종료합니다."""
    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return func(*args, **kwargs)
        except KeyboardInterrupt:
            print("\n[알림] 작업이 취소되었습니다.")
            sys.exit(130)
        except ValueError as e:
            print(f"[오류] {e}")
            print("[힌트] 입력값의 형식 및 필수 조건을 다시 확인하세요.")
            sys.exit(1)
        except FileNotFoundError as e:
            print(f"[오류] 파일을 찾을 수 없습니다: {e.filename}")
            print("[힌트] 파일 경로가 정확한지 확인하세요.")
            sys.exit(1)
        except Exception as e:
            print(f"[시스템 오류] {e}")
            print("[힌트] 예상치 못한 오류가 발생했습니다. 입력 인자를 검토해 주세요.")
            sys.exit(1)
    return wrapper

def timed_execution(func: Callable[..., Any]) -> Callable[..., Any]:
    """함수의 실행 시간을 측정해 디버그/로깅용으로 출력합니다."""
    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        start_time = time.perf_counter()
        result = func(*args, **kwargs)
        elapsed = time.perf_counter() - start_time
        # 필요시 화면에 노출하거나 조용히 반환
        return result
    return wrapper