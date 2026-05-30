# AI 기반 공개 메신저 채널 위험 게시물 탐지 시스템

> 캡스톤 프로젝트 | 공개 정보 기반 OSINT 분석 연구

---

## 연구 범위 및 윤리 원칙

- 공개 채널 및 공개 대화방 게시글만 분석 대상으로 함
- 비공개방 접근, 계정 우회, 자동 가입은 수행하지 않음
- 개인정보는 해시 처리하여 익명화
- AI 분류 결과는 범죄 확정 판단이 아닌 의심도 참고자료로만 활용
- 최종 판단은 반드시 사람이 수행
- **실험 데이터는 가상 데이터 또는 익명화 샘플만 사용**

---

## 프로젝트 구조

```
osint_project/
├── data/
│   └── generate_sample_data.py   # 가상 데이터셋 생성기
├── modules/
│   ├── text_analyzer.py          # 텍스트 전처리 + 규칙 기반 분석
│   ├── ai_classifier.py          # Claude API 기반 AI 분류
│   ├── network_analyzer.py       # NetworkX 관계망 분석
│   └── db_manager.py             # SQLite DB 관리
├── output/                       # 분석 결과 저장 디렉토리
├── dashboard.py                  # Streamlit 대시보드
├── run_pipeline.py               # 전체 파이프라인 실행
└── requirements.txt
```

---

## 시스템 파이프라인

```
[1] 데이터 생성/수집
      ↓
[2] 텍스트 전처리 (정제, 이모지 제거, URL 분리)
      ↓
[3] 규칙 기반 분석 (은어 사전, 가격/수량/연락수단 패턴)
      ↓
[4] AI 2차 분류 (Claude API - 문맥 기반 분류)
      ↓
[5] 의심도 점수 산정 (규칙 60% + AI 40% 가중 평균)
      ↓
[6] SQLite 저장 + 관계망 그래프 생성
      ↓
[7] Streamlit 대시보드 출력
```

---

## 설치 및 실행

```bash
# 1. 패키지 설치
pip install -r requirements.txt

# 2. 파이프라인 실행 (규칙 기반만)
python run_pipeline.py --no-ai

# 3. AI 분류 포함 실행 (ANTHROPIC_API_KEY 필요)
export ANTHROPIC_API_KEY=your_key_here
python run_pipeline.py

# 4. 대시보드 실행
streamlit run dashboard.py
```

---

## 의심도 점수 산정 기준

| 항목 | 점수 |
|------|------|
| 고위험 은어 포함 (tier2) | +35점/개 |
| 의심 표현 포함 (tier1) | +15점/개 |
| 수량 표현 포함 | +10점 |
| 가격 표현 포함 | +10점 |
| 연락수단 포함 | +15점 |
| 유도 표현 포함 | +8점 |
| AI 분류 가중 반영 | ×0.4 |

**위험도 분류**: 70점 이상 = 고위험 / 40~69점 = 의심 / 39점 이하 = 정상

---

## 평가 방법

| 항목 | 설명 |
|------|------|
| 정확도 (Accuracy) | 라벨 대비 분류 정확도 |
| 정밀도 (Precision) | 의심 판정 중 실제 의심 비율 |
| 재현율 (Recall) | 실제 의심 중 탐지 성공 비율 |
| F1-Score | 정밀도·재현율 조화 평균 |
| 처리 속도 | 게시글 1,000건 분석 소요 시간 |

---

## 기술 스택

- Python 3.11+
- SQLite (데이터 저장)
- NetworkX (관계망 분석)
- Claude API via Anthropic SDK (AI 분류)
- Streamlit + Plotly (대시보드)
