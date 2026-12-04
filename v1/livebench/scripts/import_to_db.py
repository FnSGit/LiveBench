#!/usr/bin/env python3
"""把 LiveBench 评测结果导入 livebench.db（本地评分体系的事实源）。

库位置: results/livebench.db（随本仓库 results/ 管理）
表:
  questions      题目快照（自包含，仓库目录丢失也能复算）
  runs           跑次记录（每模型一次）
  judgments      逐题判分（(model,task,question_id) 去重，含 valid 标记）
  answer_costs   逐题 token/耗时 + 答案 JSON 原文
视图:
  v_task_scores  per-model × per-task 均分
  v_total_scores per-model 总分（含失败计 0，与帕累托灌库口径一致）

用法: python scripts/import_to_db.py [--db results/livebench.db]
幂等：重复执行按主键 upsert。
"""
import argparse
import glob
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone

SUB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "livebench") if False else "data/live_bench_eval_subset"

SCHEMA = """
CREATE TABLE IF NOT EXISTS questions (
  question_id  TEXT PRIMARY KEY,
  task         TEXT NOT NULL,
  category     TEXT,
  question_json TEXT NOT NULL,
  ground_truth TEXT
);
CREATE TABLE IF NOT EXISTS runs (
  model        TEXT NOT NULL,
  max_tokens   INTEGER,
  questions    INTEGER,
  valid_count  INTEGER,
  first_seen   TEXT NOT NULL,
  last_import  TEXT NOT NULL,
  PRIMARY KEY (model)
);
CREATE TABLE IF NOT EXISTS judgments (
  model        TEXT NOT NULL,
  task         TEXT NOT NULL,
  question_id  TEXT NOT NULL,
  score        REAL,
  valid        INTEGER NOT NULL,
  judged_at    TEXT NOT NULL,
  PRIMARY KEY (model, task, question_id)
);
CREATE TABLE IF NOT EXISTS answer_costs (
  model         TEXT NOT NULL,
  task          TEXT NOT NULL,
  question_id   TEXT NOT NULL,
  input_tokens  INTEGER,
  output_tokens INTEGER,
  total_time_s  REAL,
  answer_json   TEXT NOT NULL,
  PRIMARY KEY (model, task, question_id)
);
CREATE VIEW IF NOT EXISTS v_task_scores AS
SELECT model, task, COUNT(*) AS n, AVG(score) AS avg_score,
       SUM(valid) AS n_valid
FROM judgments GROUP BY model, task;
CREATE VIEW IF NOT EXISTS v_total_scores AS
SELECT model, COUNT(*) AS n, AVG(score) AS avg_score, SUM(valid) AS n_valid
FROM judgments GROUP BY model;
CREATE INDEX IF NOT EXISTS idx_judgments_task ON judgments(task);
"""


def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="results/livebench.db")
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.db) or ".", exist_ok=True)
    con = sqlite3.connect(args.db)
    con.executescript(SCHEMA)
    now = utcnow()

    # 1) 题目快照
    nq = 0
    for f in glob.glob(f"{SUB}/*/*/question.jsonl"):
        task = f[len(SUB) + 1:].split("/question.jsonl")[0]
        for l in open(f):
            if not l.strip():
                continue
            q = json.loads(l)
            con.execute(
                "INSERT OR REPLACE INTO questions VALUES (?,?,?,?,?)",
                (q["question_id"], task, q.get("category"),
                 json.dumps(q, ensure_ascii=False),
                 json.dumps(q.get("ground_truth"), ensure_ascii=False) if q.get("ground_truth") is not None else None))
            nq += 1

    # 2) 答案（成本 + 原文 + valid 标记）与判分
    nj = na = 0
    models = set()
    for af in glob.glob(f"{SUB}/*/*/model_answer/*.jsonl"):
        task = af[len(SUB) + 1:].split("/model_answer")[0]
        model = os.path.basename(af)[:-6]
        models.add(model)
        for l in open(af):
            if not l.strip():
                continue
            d = json.loads(l)
            qid = d["question_id"]
            answer_text = (d.get("choices") or [{}])[0].get("turns", [""])[0]
            v = 0 if answer_text in ("$ERROR$", "") else 1
            ai = d.get("api_info") or {}
            con.execute(
                "INSERT OR REPLACE INTO answer_costs VALUES (?,?,?,?,?,?,?)",
                (model, task, qid, d.get("total_input_tokens"),
                 d.get("total_output_tokens"), d.get("total_time_s"),
                 json.dumps(d, ensure_ascii=False)))
            na += 1
            con.execute(
                # valid 必须可更新：失败题重跑成功后会写上新答案行，旧的 valid=0 不能钉死
                "INSERT OR REPLACE INTO judgments(model,task,question_id,score,valid,judged_at) "
                "VALUES (?,?,?,?,?,?) ON CONFLICT(model,task,question_id) DO UPDATE SET "
                "valid=excluded.valid WHERE excluded.valid > judgments.valid",
                (model, task, qid, None, v, now))
        # 跑次
        rows = con.execute("SELECT COUNT(*), SUM(valid) FROM judgments WHERE model=?", (model,)).fetchone()
        con.execute(
            "INSERT INTO runs VALUES (?,?,?,?,?,?) ON CONFLICT(model) DO UPDATE SET "
            "questions=excluded.questions, valid_count=excluded.valid_count, last_import=excluded.last_import",
            (model, None, rows[0], rows[1] or 0, now, now))

    # 3) 判分文件 → score（仅覆盖 valid=0 保持 0 / 有分数的覆盖）
    for jf in glob.glob(f"{SUB}/*/*/model_judgment/ground_truth_judgment.jsonl"):
        task = jf[len(SUB) + 1:].split("/model_judgment")[0]
        for l in open(jf):
            if not l.strip():
                continue
            d = json.loads(l)
            key = (d.get("model"), task, d["question_id"])
            if key[0] is None:
                continue
            con.execute(
                "UPDATE judgments SET score=?, judged_at=? WHERE model=? AND task=? AND question_id=?",
                (d["score"], now, key[0], task, d["question_id"]))
            nj += 1

    con.commit()
    n_j = con.execute("SELECT COUNT(*) FROM judgments").fetchone()[0]
    n_scored = con.execute("SELECT COUNT(*) FROM judgments WHERE score IS NOT NULL").fetchone()[0]
    print(f"导入完成: 题目 {nq} | 答案 {na} | 判分文件行 {nj} | 模型 {len(models)}")
    print(f"judgments {n_j} 条（已判分 {n_scored}，其余为失败题 score=NULL）")
    for r in con.execute("SELECT model, n, avg_score, n_valid FROM v_total_scores ORDER BY avg_score DESC"):
        print(f"  {r[0]:<28} n={r[1]:>3} avg={r[2]:.3f} valid={r[3]}")


if __name__ == "__main__":
    main()
