"""
가상 샘플 데이터 생성기
실제 텔레그램 데이터 대신 연구용 가상 데이터를 생성합니다.
라벨: 0=정상, 1=의심, 2=고위험
"""

import json
import random
import hashlib
from datetime import datetime, timedelta

random.seed(42)

NORMAL_POSTS = [
    ("오늘 날씨 너무 좋다 산책 다녀왔어요", None),
    ("맛집 추천해주세요 강남 근처", None),
    ("요즘 독서 뭐 읽으세요?", None),
    ("주말에 뭐 하세요?", None),
    ("중고 아이폰 팝니다 상태 좋아요 가격 협의", None),
    ("강아지 분양합니다 푸들 두 달", None),
    ("운동 루틴 공유해요!", None),
    ("스터디 모집합니다 파이썬 기초", None),
    ("오늘 영화 봤는데 재밌더라", None),
    ("게임 같이 하실 분 구해요", None),
    ("공지: 내일 오전 채널 점검 있습니다", None),
    ("질문 있어요 파이썬 리스트 어떻게 써요?", None),
]

SUSPICIOUS_POSTS = [
    ("문의주세요 수량 가능합니다 연락처 @{contact}", "@fast_q"),
    ("가격 협의 가능 배송 있음 텔레로 연락 @{contact}", "@quick99"),
    ("정품 보장 소분 가능 dm 주세요 @{contact}", "@deal_kr"),
    ("아시는 분만 연락 주세요 @{contact} 확인", "@anon_777"),
    ("구하시는 분 계세요? 있어요 {contact}", "t.me/order_k"),
    ("연락처 공유 좀 부탁드립니다 @{contact}", "@market_kr"),
    ("요즘 뭐 구하기 힘드네 아시는분 연락 @{contact}", "@bro_fast"),
    ("급처 정품 직거래만 {contact}", "t.me/deal_x"),
    ("가격표 올라왔어요 확인하세요 {contact}", "@홍보채널"),
    ("문의 주시면 안내해드립니다 @{contact}", "@info_kr"),
]

HIGH_RISK_POSTS = [
    ("아이스 {qty}봉 있어요 빠른배송 @{contact}", "@kk_deal99", "아이스"),
    ("작대기 {qty}개 급처 직거래 연락 @{contact}", "@ice_man", "작대기"),
    ("떨 {qty}g 소분 가능 @{contact} dm", "@dark_bro", "떨"),
    ("스피드 {qty}봉 지금 가능 @{contact}", "@kk_deal99", "스피드"),
    ("작 {qty}개 정품 보장 바로배송 @{contact}", "@ice_man", "작"),
    ("버디 {qty}g 있어요 믿을 수 있는 분만 @{contact}", "@quick99", "버디"),
    ("캔디 {qty}개 ㅂㅅ포함 {contact}", "t.me/deal_x", "캔디"),
    ("허브 {qty}봉 빠른배송 @{contact} 확인해주세요", "@dark_bro", "허브"),
]

SLANG_DICT = ["아이스","작대기","떨","스피드","작","버디","캔디","허브",
              "히로뽕","필로폰","빙두","빙","엠씨","엠","크리스탈"]

def hash_contact(contact: str) -> str:
    """연락수단 익명화"""
    return "@anon_" + hashlib.md5(contact.encode()).hexdigest()[:6]

def generate_dataset(n_samples=300):
    records = []
    now = datetime.now()
    contacts_pool = [c for _, c in SUSPICIOUS_POSTS] + [c for _, c, _ in HIGH_RISK_POSTS]

    for i in range(n_samples):
        ts = now - timedelta(minutes=random.randint(0, 60*24))
        r = random.random()

        if r < 0.60:
            text, contact = random.choice(NORMAL_POSTS)
            label = 0
            risk_kw = []
        elif r < 0.85:
            template, contact = random.choice(SUSPICIOUS_POSTS)
            text = template.format(contact=contact)
            label = 1
            risk_kw = [w for w in ["연락","배송","소분","구하","급처"] if w in text]
        else:
            template, contact, slang = random.choice(HIGH_RISK_POSTS)
            qty = random.choice(["1","2","3","한","두","세"])
            text = template.format(qty=qty, contact=contact)
            label = 2
            risk_kw = [slang] + [w for w in ["배송","소분","직거래"] if w in text]

        channel_id = f"channel_{random.randint(1,8):03d}"
        account_hash = hashlib.md5(f"user_{random.randint(1,50)}".encode()).hexdigest()[:8]
        contact_hash = hash_contact(contact) if contact else None

        records.append({
            "post_id": f"POST_{i+1:04d}",
            "timestamp": ts.isoformat(),
            "channel_id": channel_id,
            "account_hash": f"user_{account_hash}",
            "text": text,
            "contact": contact_hash,
            "label": label,
            "risk_keywords": risk_kw,
        })

    random.shuffle(records)
    return records

if __name__ == "__main__":
    dataset = generate_dataset(300)
    with open("sample_dataset.json", "w", encoding="utf-8") as f:
        json.dump(dataset, f, ensure_ascii=False, indent=2)
    counts = {0:0, 1:0, 2:0}
    for r in dataset:
        counts[r["label"]] += 1
    print(f"생성 완료: 정상={counts[0]}, 의심={counts[1]}, 고위험={counts[2]}")
