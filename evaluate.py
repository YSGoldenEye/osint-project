"""
탐지 성능 평가 모듈
가상 데이터의 라벨(0=정상/1=의심/2=고위험)을 기준으로
분류 성능을 측정합니다.
"""

import json
import time
import sqlite3
import pandas as pd
from pathlib import Path
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    accuracy_score,
    precision_recall_fscore_support,
)

DB_PATH = "osint_research.db"

# 분류 기준: final_score → 예측 라벨 변환
def score_to_pred_label(score: float) -> int:
    if score >= 70:
        return 2   # 고위험
    elif score >= 20:   # text_analyzer.classify_risk 와 동일한 임계값
        return 1   # 의심
    return 0       # 정상

def load_results(db_path: str = DB_PATH) -> pd.DataFrame:
    con = sqlite3.connect(db_path)
    df = pd.read_sql(
        "SELECT post_id, label, rule_score, ai_score, final_score, risk_level, text_clean FROM posts",
        con,
    )
    con.close()
    df["pred_label"] = df["final_score"].apply(score_to_pred_label)
    return df

def evaluate(df: pd.DataFrame) -> dict:
    y_true = df["label"].tolist()
    y_pred = df["pred_label"].tolist()

    target_names = ["정상(0)", "의심(1)", "고위험(2)"]

    acc = accuracy_score(y_true, y_pred)
    p, r, f1, support = precision_recall_fscore_support(
        y_true, y_pred, labels=[0, 1, 2], zero_division=0
    )
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1, 2])

    report = classification_report(
        y_true, y_pred, target_names=target_names, zero_division=0
    )

    # 오탐(FP): 정상을 의심/고위험으로 분류
    fp_df = df[(df["label"] == 0) & (df["pred_label"] >= 1)]
    # 미탐(FN): 의심/고위험을 정상으로 분류
    fn_df = df[(df["label"] >= 1) & (df["pred_label"] == 0)]

    return {
        "accuracy": round(acc, 4),
        "precision_per_class": {target_names[i]: round(p[i], 4) for i in range(3)},
        "recall_per_class":    {target_names[i]: round(r[i], 4) for i in range(3)},
        "f1_per_class":        {target_names[i]: round(f1[i], 4) for i in range(3)},
        "confusion_matrix": cm.tolist(),
        "class_report_text": report,
        "false_positive_count": len(fp_df),
        "false_negative_count": len(fn_df),
        "false_positive_rate":  round(len(fp_df) / max((df["label"] == 0).sum(), 1), 4),
        "false_negative_rate":  round(len(fn_df) / max((df["label"] >= 1).sum(), 1), 4),
        "fp_examples": fp_df[["post_id","text_clean","final_score"]].head(5).to_dict("records"),
        "fn_examples": fn_df[["post_id","text_clean","final_score"]].head(5).to_dict("records"),
    }

def benchmark_speed(posts: list, n: int = 1000) -> dict:
    """게시글 n건 처리 속도 측정"""
    import sys
    sys.path.insert(0, ".")
    from modules.text_analyzer import analyze_batch

    sample = (posts * ((n // len(posts)) + 1))[:n]
    start = time.perf_counter()
    analyze_batch(sample)
    elapsed = time.perf_counter() - start
    return {
        "n_posts": n,
        "elapsed_sec": round(elapsed, 3),
        "posts_per_sec": round(n / elapsed, 1),
    }

def print_report(results: dict):
    print("\n" + "=" * 55)
    print("  탐지 성능 평가 보고서")
    print("=" * 55)
    print(f"  전체 정확도 (Accuracy) : {results['accuracy']*100:.2f}%")
    print(f"  오탐 건수 (FP)        : {results['false_positive_count']}건  "
          f"(오탐률 {results['false_positive_rate']*100:.1f}%)")
    print(f"  미탐 건수 (FN)        : {results['false_negative_count']}건  "
          f"(미탐률 {results['false_negative_rate']*100:.1f}%)")
    print()
    print("  클래스별 성능")
    print(f"  {'클래스':<12} {'정밀도':>8} {'재현율':>8} {'F1':>8}")
    print("  " + "-" * 40)
    for cls in ["정상(0)", "의심(1)", "고위험(2)"]:
        p = results["precision_per_class"][cls]
        r = results["recall_per_class"][cls]
        f = results["f1_per_class"][cls]
        print(f"  {cls:<12} {p:>8.4f} {r:>8.4f} {f:>8.4f}")
    print()
    print("  혼동 행렬 (행=실제, 열=예측)")
    print("           예측:정상  예측:의심  예측:고위험")
    labels = ["실제:정상 ", "실제:의심 ", "실제:고위험"]
    for i, row in enumerate(results["confusion_matrix"]):
        print(f"  {labels[i]}  {row[0]:>8}  {row[1]:>8}  {row[2]:>10}")
    print()
    if results["fp_examples"]:
        print("  오탐 사례 (정상→의심/고위험 오분류)")
        for ex in results["fp_examples"][:3]:
            print(f"    [{ex['post_id']}] 점수={ex['final_score']:.1f}  {ex['text_clean'][:40]}")
    if results["fn_examples"]:
        print("  미탐 사례 (의심/고위험→정상 오분류)")
        for ex in results["fn_examples"][:3]:
            print(f"    [{ex['post_id']}] 점수={ex['final_score']:.1f}  {ex['text_clean'][:40]}")
    print("=" * 55)

def save_report(results: dict, path: str = "output/evaluation_report.json"):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"  평가 보고서 저장: {path}")

if __name__ == "__main__":
    import sys
    sys.path.insert(0, ".")

    print("성능 평가 시작...")
    df = load_results()
    if df.empty:
        print("데이터 없음. run_pipeline.py 먼저 실행하세요.")
        sys.exit(1)

    results = evaluate(df)
    print_report(results)
    save_report(results)

    # 처리 속도 측정
    from data.generate_sample_data import generate_dataset
    posts = generate_dataset(100)
    speed = benchmark_speed(posts, n=1000)
    print(f"\n  처리 속도: {speed['posts_per_sec']:.0f}건/초  "
          f"({speed['n_posts']}건 → {speed['elapsed_sec']}초)")
