# -*- coding: utf-8 -*-
"""
Export the public release dataset (no complaint text) from the local analysis outputs.

Produces, under RELEASE_DIR:
  complaints/complaint_flags_<year>.parquet   one row per detection-eligible complaint (2019-2024)
  clusters/seed_clusters.csv                  one row per seed cluster with >= 20 members (no text)
  validation/pair_validation.csv              400 coded complaint pairs (ids, method flags, similarities, label)
  validation/cluster_validation.csv           360 coded member-seed pairs (ids, cell, similarities, labels)
  RELEASE_MANIFEST.txt                        row counts and file sizes

No title, body, demand text or text sample is written. Run on the machine that holds the outputs:
  python export_release_data.py          requirements: pandas pyarrow numpy openpyxl
"""
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

BASE = Path(r"I:\黑猫投诉项目")
PARQUET_DIR = BASE / "parquet"
STEP2 = BASE / "复用检测_J020"
S3 = STEP2 / "第3步_种子聚类"
STAT = BASE / "分析_法条与结果" / "statute_flags.parquet"
GROUP = BASE / "集体投诉_定向" / "集体投诉标识_定向.parquet"
CODE = BASE / "验证_编码表"
RELEASE_DIR = BASE / "release"
YEARS = [2019, 2020, 2021, 2022, 2023, 2024]

STATUTE_EN = {"消法55条_欺诈三倍": "cpl_art55_treble", "食安法148条_十倍": "fsl_art148_tenfold",
              "民间借贷利率上限": "lending_rate_cap", "格式条款无效": "standard_form_terms",
              "七日无理由退货": "seven_day_return", "催收规范": "debt_collection_rules", "民法典": "civil_code",
              "个人信息保护法": "pipl", "预付费/预收款": "prepaid", "电子商务法": "ecommerce_law"}
KIND_EN = {"种子": "seed", "正文复用": "body_reuse", "仅标题相同": "title_only", "合计才够阈值": "combined_only"}
TIME_EN = {"集中爆发型": "burst", "长期持续型": "persistent", "中间型": "intermediate"}
FIRM_EN = {"单一公司": "single_firm", "多公司": "multi_firm"}
STATUS_EN = {2: "failed_review", 3: "awaiting_assignment", 4: "in_process", 6: "replied", 7: "completed"}
T0 = time.time()
M = []


def log(m):
    print(f"[{(time.time() - T0) / 60:5.1f} min] {m}", flush=True)


def cols_of(path):
    return pq.read_schema(path).names


def read_ids(path, cols):
    d = pd.read_parquet(path, columns=[c for c in cols if c in cols_of(path)])
    d["id"] = d["id"].astype(str)
    return d


def complaint_level():
    (RELEASE_DIR / "complaints").mkdir(parents=True, exist_ok=True)
    flags = {
        "seed": read_ids(S3 / "seed_flags.parquet", ["id", "lcluster_id", "lsize", "is_seed", "reuse20_L"]).rename(
            columns={"lcluster_id": "seed_cluster_id", "lsize": "seed_cluster_size_tb", "reuse20_L": "reuse_title_body"}),
        "body": read_ids(S3 / "正文复用_成员.parquet", ["id", "j_title", "kind"]),
        "final": read_ids(S3 / "平台固定文字" / "去掉声明后_复用标识.parquet", ["id", "j_body_new", "reuse20_new"]).rename(
            columns={"j_body_new": "j_body", "reuse20_new": "reuse"}),
        "stat": read_ids(STAT, ["id"] + [c for c in cols_of(STAT) if c in STATUTE_EN or c == "strict_citation"]),
    }
    flags["stat"] = flags["stat"].rename(columns=STATUTE_EN)
    if GROUP.exists():
        flags["group"] = read_ids(GROUP, ["id", "has_html", "gid", "role"]).rename(
            columns={"has_html": "has_detail_page", "gid": "collective_id", "role": "collective_role"})
        flags["group"]["collective_role"] = flags["group"]["collective_role"].map(
            {"参与集体投诉": "joined", "发起集体投诉": "initiated"})
    ct = pd.read_csv(S3 / "正文复用_群.csv", usecols=["lcluster_id", "time_type", "firm_type"], dtype={"lcluster_id": str})
    ct = ct.rename(columns={"lcluster_id": "seed_cluster_id", "time_type": "cluster_time_type", "firm_type": "cluster_firm_type"})
    ct["cluster_time_type"] = ct["cluster_time_type"].map(TIME_EN)
    ct["cluster_firm_type"] = ct["cluster_firm_type"].map(FIRM_EN)
    files = sorted(PARQUET_DIR.glob("*.parquet"))
    out = {y: [] for y in YEARS}
    for k, f in enumerate(files, 1):
        want = ["id", "couid", "co_title", "service_name", "status", "content_len", "pub_date_est", "pub_date_flag"]
        d = pd.read_parquet(f, columns=[c for c in want if c in cols_of(f)])
        d["pub_date_est"] = pd.to_datetime(d["pub_date_est"])
        d = d[d["pub_date_est"].dt.year.isin(YEARS)]
        d["id"] = d["id"].astype(str)
        for y, g in d.groupby(d["pub_date_est"].dt.year):
            out[y].append(g)
        if k % 20 == 0 or k == len(files):
            log(f"read parquet {k}/{len(files)}")
    for y in YEARS:
        if not out[y]:
            continue
        d = pd.concat(out[y], ignore_index=True).drop_duplicates("id")
        cc = read_ids(STEP2 / str(y) / "reuse_flags.parquet", ["id", "cluster_id", "cluster_size"]).rename(
            columns={"cluster_id": "cc_cluster_id", "cluster_size": "cc_cluster_size"})
        d = d.merge(cc, on="id", how="inner")                       # detection-eligible complaints only
        for name in ["seed", "body", "final", "stat"] + (["group"] if "group" in flags else []):
            d = d.merge(flags[name], on="id", how="left")
        d = d.merge(ct, on="seed_cluster_id", how="left")
        d["sim_source"] = d["kind"].map(KIND_EN)
        d = d.drop(columns=["kind"])
        d["status_label"] = pd.to_numeric(d["status"], errors="coerce").map(STATUS_EN).fillna("other")
        for c in ["reuse", "reuse_title_body", "is_seed", "strict_citation"] + list(STATUTE_EN.values()):
            if c in d.columns:
                d[c] = d[c].fillna(0).astype("int8")
        d = d.rename(columns={"co_title": "company", "service_name": "service", "content_len": "body_length",
                              "pub_date_est": "pub_date", "pub_date_flag": "pub_date_source"})
        p = RELEASE_DIR / "complaints" / f"complaint_flags_{y}.parquet"
        d.to_parquet(p, index=False)
        M.append(f"{p.relative_to(RELEASE_DIR)}: {len(d):,} rows, {p.stat().st_size / 1e6:.1f} MB, reuse {d['reuse'].mean():.4f}")
        log(f"wrote {y}: {len(d):,} rows")


def cluster_level():
    (RELEASE_DIR / "clusters").mkdir(parents=True, exist_ok=True)
    a = pd.read_csv(S3 / "正文复用_群.csv", dtype={"lcluster_id": str})
    b = pd.read_csv(S3 / "seed_clusters.csv", dtype={"lcluster_id": str})
    drop = [c for c in a.columns if c in ("seed_title",)] + [c for c in b.columns if "sample" in c or "title" in c]
    a, b = a.drop(columns=[c for c in drop if c in a.columns]), b.drop(columns=[c for c in drop if c in b.columns])
    keep_b = [c for c in ["lcluster_id", "top_company_share", "first_date", "last_date", "span_days", "max30_share",
                          "peak_month", "peak_month_share", "median_j_to_seed"] if c in b.columns]
    t = a.merge(b[keep_b], on="lcluster_id", how="left").rename(columns={"lcluster_id": "seed_cluster_id",
                                                                         "size": "size_title_body", "body_size": "size_body"})
    for c, mp in [("time_type", TIME_EN), ("firm_type", FIRM_EN)]:
        if c in t.columns:
            t[c] = t[c].map(mp)
    if "dominant" in t.columns:
        t["dominant"] = t["dominant"].map({"正文主导": "body", "标题主导": "title", "混合": "mixed"})
    t.to_csv(RELEASE_DIR / "clusters" / "seed_clusters.csv", index=False, encoding="utf-8-sig")
    M.append(f"clusters/seed_clusters.csv: {len(t):,} rows")


def to01(x):
    s = str(x).strip().replace(".0", "")
    return 1 if s in ("1", "是") else 0 if s in ("0", "否") else np.nan


def validation():
    (RELEASE_DIR / "validation").mkdir(parents=True, exist_ok=True)
    f = CODE / "答案_方法对比_勿给编码员.xlsx"
    if f.exists():
        key = pd.read_excel(f, dtype={"id_A": str, "id_B": str})
        lab = pd.read_excel(CODE / "验证结果表.xlsx", sheet_name="方法对比")
        cols = [c for c in ["编号", "A", "B", "final"] if c in lab.columns]
        v = key.merge(lab[cols], on="编号", how="left").rename(columns={"编号": "pair_id", "A": "coder_a", "B": "coder_b",
                                                                       "final": "label_final"})
        v.to_csv(RELEASE_DIR / "validation" / "pair_validation.csv", index=False, encoding="utf-8-sig")
        M.append(f"validation/pair_validation.csv: {len(v)} rows")
    f = CODE / "答案_复用群_勿给编码员.xlsx"
    if f.exists():
        key = pd.read_excel(f, dtype={"seed_id": str, "member_id": str, "lcluster_id": str})
        key = key.drop(columns=[c for c in key.columns if c in ("种子_公司", "成员_公司")])
        for who in "AB":
            p = CODE / f"5_复用群_成员编码表_{who}.xlsx"
            if p.exists():
                c = pd.read_excel(p)
                col = [x for x in c.columns if str(x).startswith("人工_")][0]
                key = key.merge(pd.DataFrame({"编号": c["编号"], f"coder_{who.lower()}": c[col].map(to01)}), on="编号", how="left")
        key["label_final"] = np.where(key.get("coder_a") == key.get("coder_b"), key.get("coder_a"), np.nan)
        adj = CODE / "复用群_分歧裁决表.xlsx"
        if adj.exists():
            a = pd.read_excel(adj)
            fc = [c for c in a.columns if "最终判断" in str(c)]
            if fc:
                m = dict(zip(a["编号"], a[fc[0]].map(to01)))
                key["label_final"] = [m.get(i, l) if pd.isna(l) else l for i, l in zip(key["编号"], key["label_final"])]
        key["cell"] = key["cell"].replace({k + "-" + f: TIME_EN[k] + "_" + FIRM_EN[f] for k in TIME_EN for f in FIRM_EN},
                                          regex=False) if "cell" in key.columns else None
        if "kind" in key.columns:
            key["kind"] = key["kind"].map(KIND_EN)
        key = key.rename(columns={"编号": "pair_id", "lcluster_id": "seed_cluster_id"})
        key.to_csv(RELEASE_DIR / "validation" / "cluster_validation.csv", index=False, encoding="utf-8-sig")
        M.append(f"validation/cluster_validation.csv: {len(key)} rows")


# summary outputs that contain no complaint text (files with text fragments or samples are deliberately left out)
SAFE_RESULTS = [
    "复用检测_J020/复用检测汇总.txt", "复用检测_J020/第3步_种子聚类/第3步汇总.txt",
    "复用检测_J020/第3步_种子聚类/第3b步_诊断.txt", "复用检测_J020/第3步_种子聚类/第3c步_汇总.txt",
    "复用检测_J020/第3步_种子聚类/链式群拆分诊断.csv",
    "复用检测_J020/第3步_种子聚类/平台固定文字/真实性声明_按月.csv",
    "验证_编码表/验证结果报告.txt", "验证_编码表/第0步_两步法评估.txt", "验证_编码表/复用群验证_报告.txt",
    "验证_编码表/第3g步_召回率检查.txt", "集体投诉_定向/集体投诉_定向汇总.txt",
    "分析_复用与法律化/第4步_汇总.txt", "分析_复用与法律化/第4b步_遮掉法条.txt",
    "分析_复用与法律化/1_各年复用与法条引用.csv", "分析_复用与法律化/2_各法条_来自复用的比例.csv",
    "分析_复用与法律化/3_同公司同月比较.csv", "分析_复用与法律化/4_增长分解.txt", "分析_复用与法律化/5_各类复用群_法条引用.csv",
    "分析_RQ3审核/第5步_RQ3汇总.txt", "分析_RQ3审核/回归系数.csv", "分析_RQ3审核/第5b步_稳健性.txt",
    "分析_RQ3审核/回归系数_稳健性.csv", "分析_附录检验/第6步_附录检验.txt", "分析_附录检验/B_各口径.csv",
    "分析_附录检验/A_有详情页.csv",
]


def copy_results():
    import shutil
    n = 0
    for rel in SAFE_RESULTS:
        src = BASE / rel
        if src.exists():
            dst = RELEASE_DIR / "results" / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            n += 1
        else:
            M.append(f"(missing, not copied) {rel}")
    M.append(f"results/: {n} summary files copied")


def main():
    RELEASE_DIR.mkdir(exist_ok=True)
    copy_results()
    complaint_level()
    cluster_level()
    validation()
    (RELEASE_DIR / "RELEASE_MANIFEST.txt").write_text("\n".join(M), encoding="utf-8")
    print("\n".join(M))


if __name__ == "__main__":
    main()
