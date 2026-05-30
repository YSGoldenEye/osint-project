"""
AI 기반 문맥 분류 모듈
Claude API를 사용해 규칙 기반 분석 후 2차 문맥 분류를 수행합니다.
"""

import json
import anthropic
from modules.text_analyzer import AnalysisResult

CLIENT = anthropic.Anthropic()

SYSTEM_PROMPT = """당신은 공개 게시글을 분석하는 텍스트 분류 보조 시스템입니다.
아래 게시글이 다음 중 어떤 유형인지 분류하고, 의심도 점수를 0~100으로 산정하세요.

유형:
- normal: 일반 대화, 일상 게시글
- ad: 광고성 게시글 (합법적 상품)
- suspicious: 불법거래 의심 게시글 (맥락상 의심스러운 표현)
- high_risk: 불법약물 거래 고위험 게시글 (은어, 연락수단, 수량 등 복합 요소)

반드시 아래 JSON 형식으로만 답변하세요:
{"category": "...", "ai_score": 0~100, "reason": "한 문장 이유"}"""

def classify_with_ai(result: AnalysisResult) -> AnalysisResult:
    """규칙 기반 점수가 20점 이상인 게시글만 AI 2차 분류 수행 (비용 절약)"""
    if result.rule_score < 20:
        result.ai_score = result.rule_score * 0.5
        result.final_score = result.rule_score
        return result

    try:
        response = CLIENT.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=256,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": f"게시글: {result.text_clean}"}],
        )
        raw = response.content[0].text.strip()
        data = json.loads(raw)
        result.ai_score = float(data.get("ai_score", result.rule_score))
        # 규칙 점수 60% + AI 점수 40% 가중 평균
        result.final_score = round(result.rule_score * 0.6 + result.ai_score * 0.4, 1)
    except Exception as e:
        print(f"[AI 분류 오류] {result.post_id}: {e}")
        result.ai_score = None
        result.final_score = float(result.rule_score)

    from modules.text_analyzer import classify_risk
    result.risk_level = classify_risk(result.final_score)
    return result


def classify_batch(results: list, use_ai: bool = True) -> list:
    if not use_ai:
        return results
    return [classify_with_ai(r) for r in results]
