# Short URL Service & Click Analytics
🔗 **Live Demo:** https://sovkre-link.onrender.com
*(무료 서버 특성상 15분 이상 미사용 시 잠들며, 첫 접속 시 깨어나는 데 약 30~50초가 소요될 수 있습니다.)*

긴 URL을 Base62 기반의 짧은 코드로 변환하고, 인메모리 캐싱과 비동기 클릭 로깅을 적용한 단축 URL 서비스 및 대시보드입니다.

## 1. 문제 정의 (Problem)
- 긴 URL은 공유·관리에 불편하며, 링크 클릭 수와 같은 기본적인 유입 지표를 확인하기 어렵습니다.
- 단순 구현 시 매 요청마다 DB를 조회하게 되어 읽기 성능이 저하되고, 클릭 수 업데이트(`UPDATE`)가 리다이렉트 응답을 지연시킵니다.

## 2. 분석 및 설계 (Architecture & Trade-offs)

### ① 단축 코드 생성: UUID vs Base62 인코딩
- **고려한 대안:** 랜덤 UUID(충돌 가능성 및 긴 길이) vs DB Auto Increment PK 기반 **Base62 인코딩**
- **선택 이유:** 10진수 정수 PK에 오프셋(`+100000`)을 더해 62진수(`0-9`, `a-z`, `A-Z`)로 변환함으로써 **해시 충돌 가능성 0%**와 **짧고 예측 가능한 코드 길이**를 동시에 확보했습니다.

### ② 조회 성능 최적화: 매번 DB 조회 vs 인메모리 캐싱
- **고려한 대안:** 매 리다이렉트마다 SQLite `SELECT` 실행 vs **Hash Map(Python `dict`) 기반 인메모리 캐시** 도입
- **선택 이유:** 자주 요청되는 단축 URL은 $O(1)$ 시간 복잡도로 메모리에서 즉시 반환(`Cache Hit`)하고, 캐시에 없는 경우에만 DB 조회 후 캐시에 적재(`Cache Miss`)하여 디스크 I/O를 줄였습니다.
- **Trade-off:** 서버 재시작 시 인메모리 캐시가 초기화되는 한계가 있으나, 원본 데이터는 SQLite에 영구 저장되므로 첫 요청 시 자동 복구됩니다.

### ③ 클릭 로그 기록: 동기 처리 vs 비동기 백그라운드 처리
- **고려한 대안:** 리다이렉트 전 DB `UPDATE` 완료 대기 vs FastAPI **`BackgroundTasks`**로 분리
- **선택 이유:** 사용자는 원래 주소로 빠르게 이동(`HTTP 302 Redirect`)하는 것이 최우선이므로, 클릭 수 증가 로직을 백그라운드 태스크로 분리해 체감 응답 속도를 개선했습니다.

## 3. 기술 스택 (Tech Stack)
- **Backend:** Python 3, FastAPI
- **Database:** SQLite
- **Frontend:** HTML, CSS, Vanilla JavaScript (Apple-inspired Minimal UI)

## 4. 주요 기능 및 API
| Method | Endpoint | 설명 |
| :--- | :--- | :--- |
| `GET` | `/` | 단축 URL 생성 및 클릭 분석 대시보드 UI |
| `POST` | `/shorten` | 긴 URL을 Base62 단축 코드로 변환 및 저장 |
| `GET` | `/{short_code}` | `HTTP 302` 리다이렉트 (캐시 조회 + 비동기 클릭 수 증가) |
| `GET` | `/api/urls` | 전체 단축 URL 목록 및 클릭 수 조회 |

## 5. 실행 방법 (Run Locally)
```bash
python3 -m venv venv
source venv/bin/activate
pip install "fastapi[standard]"
fastapi dev main.py
