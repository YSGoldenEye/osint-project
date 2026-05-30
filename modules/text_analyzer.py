"""
텍스트 전처리 및 규칙 기반 의심도 분석 모듈
"""

import re
import json
from dataclasses import dataclass, field
from typing import Optional

# 은어/의심 표현 사전 (연구용 가상 단어 포함)
SLANG_DICT = {
    "tier2": ["아이스","작대기","떨","스피드","크리스탈","버디","캔디","허브"],
    "tier1": ["소분","직거래","빠른배송","바로배송","정품보장","ㅂㅅ포함"],
    "quantity": [r"\d+[gG봉개]", r"[한두세]\s*[봉개]"],
    "price":    [r"\d+만", r"\d+천원", r"가격협의", r"가격 협의", r"저렴"],
    "contact":  [r"@[\w가-힣]{2,}", r"t\.me/\S+", r"텔레로\s*연락", r"dm\s*주세요"],
    "lure":     ["연락주세요","문의주세요","아시는분","구하시는분","급처"],
}

@dataclass
class AnalysisResult:
    post_id: str
    text_clean: str
    rule_score: int           = 0
    matched_slang: list       = field(default_factory=list)
    matched_price: bool       = False
    matched_quantity: bool    = False
    contacts_found: list      = field(default_factory=list)
    lure_found: bool          = False
    ai_score: Optional[float] = None
    final_score: float        = 0.0
    risk_level: str           = "low"   # low / medium / high

def clean_text(text: str) -> str:
    text = re.sub(r'[^\w\s@./가-힣]', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def extract_contacts(text: str) -> list:
    contacts = []
    for pat in SLANG_DICT["contact"]:
        contacts += re.findall(pat, text, flags=re.IGNORECASE)
    return list(set(contacts))

def rule_score(text: str) -> dict:
    score = 0
    matched = {"slang": [], "price": False, "quantity": False,
               "contacts": [], "lure": False}

    for word in SLANG_DICT["tier2"]:
        if word in text:
            matched["slang"].append(word)
            score += 35

    for word in SLANG_DICT["tier1"]:
        if word in text:
            matched["slang"].append(word)
            score += 15

    for pat in SLANG_DICT["quantity"]:
        if re.search(pat, text):
            matched["quantity"] = True
            score += 10
            break

    for pat in SLANG_DICT["price"]:
        if re.search(pat, text, re.IGNORECASE):
            matched["price"] = True
            score += 10
            break

    contacts = extract_contacts(text)
    if contacts:
        matched["contacts"] = contacts
        score += 15

    for word in SLANG_DICT["lure"]:
        if word in text:
            matched["lure"] = True
            score += 8
            break

    score = min(score, 100)
    return {"score": score, **matched}

def classify_risk(score: float) -> str:
    if score >= 70:
        return "high"
    elif score >= 20:   # 의심 클래스 점수 분포(15~38) 반영하여 임계값 하향
        return "medium"
    return "low"

def analyze_post(post_id: str, text: str) -> AnalysisResult:
    clean = clean_text(text)
    r = rule_score(clean)
    result = AnalysisResult(
        post_id=post_id,
        text_clean=clean,
        rule_score=r["score"],
        matched_slang=r["slang"],
        matched_price=r["price"],
        matched_quantity=r["quantity"],
        contacts_found=r["contacts"],
        lure_found=r["lure"],
        final_score=float(r["score"]),
    )
    result.risk_level = classify_risk(result.final_score)
    return result

def analyze_batch(posts: list) -> list:
    return [analyze_post(p["post_id"], p["text"]) for p in posts]

if __name__ == "__main__":
    tests = [
        ("T001", "오늘 날씨 좋다 산책 다녀왔어요"),
        ("T002", "문의주세요 소분 가능합니다 @fast_q"),
        ("T003", "아이스 2봉 빠른배송 @kk_deal99 직거래"),
    ]
    for pid, text in tests:
        r = analyze_post(pid, text)
        print(f"[{pid}] 점수={r.final_score:.0f} 위험={r.risk_level} 은어={r.matched_slang} 연락={r.contacts_found}")
