"""
관계망 분석 모듈
계정, 게시글, 연락수단 간의 연결관계를 그래프로 분석합니다.
"""

import json
import networkx as nx
from collections import defaultdict

def build_graph(analyzed_posts: list) -> nx.Graph:
    """
    노드:
      - account:{hash}  → 게시자 계정
      - post:{id}       → 게시글
      - contact:{id}    → 연락수단
    엣지:
      - account → post  (posted_by)
      - post → contact  (contains)
      - account → contact (used_by) — 동일 계정이 여러 게시글에서 같은 연락수단 사용
    """
    G = nx.Graph()

    for p in analyzed_posts:
        post_node   = f"post:{p['post_id']}"
        account_node = f"account:{p['account_hash']}"

        G.add_node(post_node, type="post",
                   risk_level=p.get("risk_level","low"),
                   score=p.get("final_score",0),
                   text=p.get("text_clean","")[:60])

        G.add_node(account_node, type="account")
        G.add_edge(account_node, post_node, relation="posted_by")

        for c in p.get("contacts_found", []):
            contact_node = f"contact:{c}"
            G.add_node(contact_node, type="contact", contact_id=c)
            G.add_edge(post_node, contact_node, relation="contains")
            G.add_edge(account_node, contact_node, relation="used_by")

    return G

def find_repeated_contacts(G: nx.Graph) -> list:
    """2개 이상 게시글에서 반복 등장하는 연락수단 탐지"""
    results = []
    for node, data in G.nodes(data=True):
        if data.get("type") != "contact":
            continue
        connected_posts = [n for n in G.neighbors(node)
                           if G.nodes[n].get("type") == "post"]
        if len(connected_posts) >= 2:
            results.append({
                "contact": data.get("contact_id", node),
                "post_count": len(connected_posts),
                "post_ids": [n.replace("post:","") for n in connected_posts],
            })
    return sorted(results, key=lambda x: -x["post_count"])

def find_high_risk_clusters(G: nx.Graph) -> list:
    """고위험 게시글끼리 연결된 클러스터 탐지"""
    high_nodes = [n for n,d in G.nodes(data=True)
                  if d.get("type")=="post" and d.get("risk_level")=="high"]
    clusters = []
    visited = set()
    for node in high_nodes:
        if node in visited:
            continue
        # 2-hop 이내에 다른 고위험 게시글이 있으면 같은 클러스터
        cluster = {node}
        for nb in G.neighbors(node):
            for nb2 in G.neighbors(nb):
                if G.nodes[nb2].get("risk_level") == "high":
                    cluster.add(nb2)
        if len(cluster) > 1:
            clusters.append(list(cluster))
            visited.update(cluster)
    return clusters

def graph_summary(G: nx.Graph) -> dict:
    return {
        "total_nodes": G.number_of_nodes(),
        "total_edges": G.number_of_edges(),
        "account_nodes": sum(1 for _,d in G.nodes(data=True) if d.get("type")=="account"),
        "post_nodes":    sum(1 for _,d in G.nodes(data=True) if d.get("type")=="post"),
        "contact_nodes": sum(1 for _,d in G.nodes(data=True) if d.get("type")=="contact"),
        "high_risk_posts": sum(1 for _,d in G.nodes(data=True)
                               if d.get("type")=="post" and d.get("risk_level")=="high"),
    }

def export_graph_json(G: nx.Graph, path: str = "output/graph.json"):
    """D3.js / Streamlit 시각화용 JSON 내보내기"""
    nodes = [{"id": n, **d} for n, d in G.nodes(data=True)]
    edges = [{"source": u, "target": v, **d} for u,v,d in G.edges(data=True)]
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"nodes": nodes, "edges": edges}, f, ensure_ascii=False, indent=2)
    print(f"그래프 저장: {path}")

if __name__ == "__main__":
    sample = [
        {"post_id":"P001","account_hash":"user_aaa","risk_level":"high","final_score":92,
         "text_clean":"아이스 2봉 배송","contacts_found":["@kk_deal99"]},
        {"post_id":"P002","account_hash":"user_bbb","risk_level":"high","final_score":88,
         "text_clean":"스피드 1봉 직거래","contacts_found":["@kk_deal99","t.me/deal_x"]},
        {"post_id":"P003","account_hash":"user_aaa","risk_level":"medium","final_score":55,
         "text_clean":"문의주세요 @fast_q","contacts_found":["@fast_q"]},
    ]
    G = build_graph(sample)
    print("그래프 요약:", graph_summary(G))
    print("반복 연락수단:", find_repeated_contacts(G))
