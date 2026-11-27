# FLO 앱 리뷰 VOC 분석

Google Play 리뷰로 재현한 CX 분석입니다. FLO 리뷰 944건을 훑다 **2026년 3분기 별점 급락**을 발견했고, SQL로 원인을 **"첫달 100원" 프로모션 조건 안내**로 좁혀 CX 액션을 제안했습니다. 멜론, 스포티파이 리뷰 6,000건으로 원인을 교차 확인했고, AI(Claude) 분류 결과는 직접 라벨링한 150건으로 검증했습니다.

- **보고서**: [yrkyryk.github.io/flo-voc-analysis](https://yrkyryk.github.io/flo-voc-analysis/) (A4 보고서, 로그인 없이 열람)
- **인터랙티브 대시보드**: [claude.ai 공유 링크](https://claude.ai/artifact/1dL9R1qji3zHBuH8LVCNSo)

## 분석 흐름과 결과

| 단계 | 한 일 | 결과 |
|---|---|---|
| ① EDA | 불만 유형, 이탈 신호, 분기별 별점을 훑음 | 가장 많은 불만은 재생 오류(20%). 앱을 떠나겠다는 리뷰(해지 문의 제외)에서는 결제가 1위(21%), 결제 리뷰의 이탈률 14.9%로 평균(5.1%)의 3배 |
| ② 변화 발견 | 분기별 평균 별점과 결제 비중 비교 | 2026년 3분기만 별점 **2.15점**(다른 분기 2.91점), 같은 분기 결제 비중 최고 |
| ③ 심층 분석 | 결제 리뷰를 빼고 다시 계산, 결제 리뷰 본문과 CX 답변을 읽음 | 3분기 리뷰 48건 중 결제 불만 10건(모두 1점), **결제 리뷰만 빼면 2.45점**. 10건 중 7건이 100원 조건 오해 |
| ④ 가설 검증 | 예측 5개와 다른 원인 후보 5개, 순열 검정 · 유형별 기여도 분해 | 다른 원인 후보(품질 악화, 업계 전반, 특정 버전, 신규 유입, 우연) 모두 기각. 결제는 하락폭의 약 30 ~ 40%를 설명하는 **가장 큰 단일 원인**, 나머지는 여러 기능 불만에 흩어짐 ([analysis/hypothesis_verification.md](analysis/hypothesis_verification.md)) |
| ⑤ 액션 | 담당별 실행안과 추적 지표 | 조건은 FAQ와 프로모션 화면 하단 유의사항에 있지만 첫 화면엔 할인 금액과 결제 버튼만 큼 → 정가 자동결제 · 구글 결제 9,900원 · 재구매 불가를 결제 버튼 위로, 첫 정상가 결제 5일 전 알림, 프로모션 기간 결제 리뷰 비중 매주 추적(목표 10% 이하) |

**경쟁사 비교로 확인한 것** (멜론, 스포티파이와 같은 기간 2026-04-28 이후)
- 같은 분기 별점은 FLO만 떨어졌다(FLO -0.65점, 멜론 +0.08점, 스포티파이 +0.19점). 업계 전반의 문제가 아니다
- 결제 불만은 세 앱 공통(부정 리뷰 중 15 ~ 19%)이지만 시점이 다르다. FLO는 가입할 때(결제 리뷰의 53%가 프로모션 조건), 멜론은 떠날 때(26%가 해지 어려움). 고칠 곳은 결제 전체가 아니라 FLO의 프로모션 첫 화면이다 (FLO 결제 리뷰 15건, 방향성으로 해석)

## AI 분류를 믿을 수 있게 만든 과정

| 검증 | 표본 | 결과 |
|---|---|---|
| 이탈 신호 · 감성 | 직접 라벨링 100건 | 일치율 98% · 88% (카파 0.85 · 0.76) |
| 불만 유형 (12종) | 직접 라벨링 100건 | 72% (불일치는 주로 "기능 · UI" 경계) |
| 긴급도 | 직접 라벨링 100건 | 62% → 77% (AI의 체계적 과소평가를 규칙으로 보정) |
| 칭찬 · 불만 추출 | 직접 라벨링 50건 (앱별 16 ~ 17건) | 정밀도 81% · 재현율 89% |
| 근거 문구 | AI가 제시한 3,666개 전부 | 100% 원문에 그대로 존재 |

- 라벨링 중 흔들린 사람 기준 4가지를 **AI 결과를 보기 전에** 확정하고 34건을 다시 맞췄습니다.
- 분류는 Claude Code CLI(`claude -p`)에 JSON 스키마를 지정해 50건씩 처리하고, 묶음마다 저장해 중간에 끊겨도 이어서 돌립니다.

## SQL

`sql/flo/` (FLO 분석 19개), `sql/compare/` (경쟁사 비교 9개). CTE, 윈도 함수, `FILTER`, `MEDIAN` / `QUANTILE_CONT`, `REGEXP_EXTRACT`를 썼습니다.

```sql
-- 결제 리뷰를 뺐을 때 3분기 별점 (sql/flo/12_dip_without_billing.sql 일부)
SELECT '3분기, 결제 리뷰 빼면' AS label, ROUND(AVG(rating), 2) AS avg_rating
FROM t WHERE is_q3 AND NOT is_billing;

-- 대조군: 같은 분기 경쟁사 별점 변화 (sql/compare/c04_quarter_control.sql 일부)
SELECT app_name,
  MAX(rating) FILTER (WHERE quarter = '2026-Q3')
    - MAX(rating) FILTER (WHERE quarter = '2026-Q2') AS rating_change
FROM q GROUP BY app_name;
```

## 저장소 구성

| 경로 | 내용 |
|---|---|
| `src/` | 수집, 정제, 분류(`cli_classify.py`, `aspect_classify.py`), 검증(`evaluate*.py`, `urgency_rules.py`), SQL 실행 |
| `sql/` | 분석 쿼리 28개 |
| `output/` | 쿼리 결과 CSV (집계 값만, 리뷰 원문 없음) |
| `tests/` | pytest 91개 |
| `analysis/` | 작업 중 남긴 분석 노트 |

## 데이터와 재현 방법

리뷰 원문은 저장소에 넣지 않았습니다. 작성자 정보는 수집 단계에서 지웠지만, 리뷰 본문을 대량으로 재배포하지 않기 위해서입니다. 아래 순서로 직접 수집해 같은 분석을 재현할 수 있습니다. 수집 시점에 따라 리뷰 구성이 달라 수치는 조금 다를 수 있습니다.

```bash
pip install -r requirements.txt
python -m src.collect_reviews          # 리뷰 수집 → data/raw/
python -m src.load_db                  # 정제 후 data/flo_voc.duckdb 적재
python -m src.cli_classify             # 리뷰 분류 (Claude Code CLI 로그인 필요)
python -m src.aspect_classify          # 칭찬 · 불만 추출 (2026-04-28 이후)
python -m src.snapshot                 # 분석용 복사본 data/analysis.duckdb
python -m src.run_sql sql/flo          # 결과 CSV → output/flo/
python -m src.run_sql sql/compare
python -m src.urgency_rules            # 긴급도 보정
python -m pytest                       # 테스트
```

검증(`src.evaluate`, `src.evaluate_aspects`)은 직접 라벨링한 파일이 필요합니다. 라벨링 화면은 `src.make_validation_sample`, `src.make_aspect_sample`로 만들 수 있습니다.

## 한계

- Google Play 리뷰만 사용했고, 리뷰는 불만 고객이 더 많이 남깁니다. 실제 업무에서는 상담 기록, 해지 사유와 함께 봐야 합니다.
- 3분기 리뷰 48건, 프로모션 리뷰 21건처럼 작은 표본은 방향성으로 해석했습니다.
- 같은 데이터에서 패턴을 찾고 검증한 탐색적 분석이라, 다음 프로모션 기간에 같은 쿼리로 다시 확인해야 합니다.
- 리뷰 날짜는 작성일이 아니라 마지막 수정일로 보입니다.

## 사용한 도구

Python 3.13, pandas, DuckDB, pytest, google-play-scraper, matplotlib, Claude (리뷰 분류 · 추출, 코드 작성 보조, 대시보드 제작)
