"""
OSINT 분석 파이프라인 메인 실행 스크립트
사용법: python run_pipeline.py [--no-ai]
"""

import json
import argparse
from pathlib import Path
from dataclasses import asdict

from data.generate_sample_data import generate_dataset
from modules.text_analyzer import analyze_batch
from modules.db_manager import init_db, insert_posts, get_summary, export_csv
from modules.network_analyzer import build_graph, export_graph_json, find_repeated_contacts, graph_summary

def run(use_ai: bool = False):
    print("=" * 50)
    print("OSINT 분석 파이프라인 시작")
    print("=" * 50)

    # 1단계: 가상 데이터 생성
    print("\n[1/5] 샘플 데이터 생성 중...")
    posts = generate_dataset(300)
    print(f"  → {len(posts)}건 생성 완료")

    # 2단계: 텍스트 전처리 + 규칙 기반 분석
    print("\n[2/5] 텍스트 전처리 및 규칙 기반 분석 중...")
    results = analyze_batch(posts)
    print(f"  → {len(results)}건 분석 완료")

    # 3단계: AI 분류 (선택적)
    if use_ai:
        print("\n[3/5] AI 2차 분류 중... (Claude API 호출)")
        from modules.ai_classifier import classify_batch
        results = classify_batch(results, use_ai=True)
        print("  → AI 분류 완료")
    else:
        print("\n[3/5] AI 분류 건너뜀 (--no-ai 모드)")

    # 분석 결과를 dict로 변환 후 원본 메타데이터 병합
    post_meta = {p["post_id"]: p for p in posts}
    enriched = []
    for r in results:
        d = asdict(r)
        meta = post_meta.get(r.post_id, {})
        d.update({
            "timestamp":    meta.get("timestamp"),
            "channel_id":   meta.get("channel_id"),
            "account_hash": meta.get("account_hash"),
            "label":        meta.get("label", 0),
        })
        enriched.append(d)

    # 4단계: DB 저장
    print("\n[4/5] 데이터베이스 저장 중...")
    init_db()
    insert_posts(enriched)
    summary = get_summary()
    print(f"  → 저장 완료: 정상={summary['low']}, 의심={summary['medium']}, 고위험={summary['high']}")

    # 5단계: 관계망 분석 + 결과 내보내기
    print("\n[5/5] 관계망 분석 및 결과 내보내기...")
    Path("output").mkdir(exist_ok=True)
    G = build_graph(enriched)
    print("  그래프:", graph_summary(G))
    repeated = find_repeated_contacts(G)
    if repeated:
        print(f"  반복 연락수단 {len(repeated)}개 탐지:")
        for r in repeated[:5]:
            print(f"    {r['contact']}  게시글 {r['post_count']}건")
    export_graph_json(G, "output/graph.json")
    export_csv(out_path="output/results.csv")

    print("\n" + "=" * 50)
    print("파이프라인 완료!")
    print("  대시보드 실행: streamlit run dashboard.py")
    print("=" * 50)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="OSINT 분석 파이프라인")
    parser.add_argument("--no-ai", action="store_false", dest="use_ai",
                        help="AI 분류 없이 규칙 기반만 실행")
    args = parser.parse_args()
    run(use_ai=args.use_ai)


def run_with_eval(use_ai: bool = False):
    run(use_ai=use_ai)
    print("\n[6/6] 탐지 성능 평가 중...")
    from evaluate import load_results, evaluate, print_report, save_report, benchmark_speed
    from data.generate_sample_data import generate_dataset
    df = load_results()
    eval_results = evaluate(df)
    print_report(eval_results)
    save_report(eval_results)
    posts_bench = generate_dataset(100)
    speed = benchmark_speed(posts_bench, n=1000)
    print(f"  처리 속도: {speed['posts_per_sec']:.0f}건/초  ({speed['n_posts']}건 → {speed['elapsed_sec']}초)")
    print("\n대시보드 실행: streamlit run dashboard.py")
