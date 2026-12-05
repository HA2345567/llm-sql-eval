
"""
main.py - controls the entire eval flow (ChatNVIDIA version).

For each model:
  1. Load the model via NVIDIA NIM
  2. Run the golden dataset
  3. Generate SQL for each question
  4. Execute generated SQL on the database
  5. Evaluate against the gold result
  6. Log scores and execution accuracy

Dependencies:
  - db/schema.sql
  - golden_dataset.csv
  - model_nvidia_slug.py
  - evaluator.py

Setup:
  uv add langchain-nvidia-ai-endpoints python-dotenv pandas

Environment:
  NVIDIA_API_KEY=nvapi-...
"""

import os
import re
import json
import sqlite3
from pathlib import Path
import pandas as pd

from dotenv import load_dotenv
from langchain_nvidia_ai_endpoints import ChatNVIDIA
from langchain_core.messages import SystemMessage, HumanMessage

from model_nvdia_slug import MODELS
from evaluator import evaluate_one


# ---------- CONFIG ----------

load_dotenv()

API_KEY = os.getenv("NVIDIA_API_KEY")

DB_PATH = "ipl_2021_2024.db"
SCHEMA_PATH = Path(__file__).resolve().parent / "db" / "schema.sql"
GOLDEN_PATH = "golden_dataset.csv"
RESULTS_PATH = "eval_results.csv"

# ----------------------------


# ---------- HELPERS ----------

def load_schema():
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        return f.read().strip()


def load_golden():
    return pd.read_csv(GOLDEN_PATH)


def make_llm(model_id):
    """Create a ChatNVIDIA model for one NVIDIA model ID."""

    return ChatNVIDIA(
        model=model_id,
        nvidia_api_key=API_KEY,
        temperature=0,
    )


def clean_sql(raw):
    """Strip markdown fences and prose, return runnable SQL."""

    if not raw:
        return ""

    text = raw.strip()

    # Remove reasoning blocks if present
    text = re.sub(
        r"<think>.*?</think>",
        "",
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )

    # Extract SQL from markdown fences
    fence = re.search(
        r"```(?:sql)?\s*(.*?)```",
        text,
        re.DOTALL | re.IGNORECASE,
    )

    if fence:
        text = fence.group(1).strip()

    text = re.sub(
        r"^\s*sql\s*\n",
        "",
        text,
        flags=re.IGNORECASE,
    )

    # Find the beginning of the SQL query
    m = re.search(r"\b(SELECT|WITH)\b", text, re.IGNORECASE)

    if m:
        text = text[m.start():]

    return text.strip().strip("`").rstrip(";").strip("`").strip()


def generate_sql(question, schema, llm):
    """Ask one NVIDIA model for SQL. Returns cleaned SQL."""

    system_msg = (
        "You are a text-to-SQL generator. "
        "Given a database schema and a question, "
        "return a single SQL query that answers it. "
        "Use SQLite syntax. "
        "Return only the SQL query. "
        "Do not include explanations or markdown."
    )

    user_msg = (
        f"Schema:\n{schema}\n\n"
        f"Question: {question}\n\n"
        "SQL:"
    )

    response = llm.invoke([
        SystemMessage(content=system_msg),
        HumanMessage(content=user_msg),
    ])

    raw = response.content

    # Handle structured content if returned by the model
    if isinstance(raw, list):
        raw = "\n".join(
            block.get("text", "")
            if isinstance(block, dict)
            else str(block)
            for block in raw
        )

    cleaned = clean_sql(raw)

    if not cleaned:
        print(f"  RAW (uncleaned): {repr(raw)[:300]}")

    return cleaned


def run_sql(conn, sql):
    """Run SQL on the DB. Returns a DataFrame or None."""

    if not sql:
        return None

    try:
        return pd.read_sql_query(sql, conn)

    except Exception:
        return None


def gold_result_to_df(gold_result_json):
    """Rebuild gold result DataFrame from stored JSON."""

    obj = json.loads(gold_result_json)

    return pd.DataFrame(
        obj["rows"],
        columns=obj["columns"],
    )


# ---------- MAIN EVALUATION FLOW ----------

def run_eval():

    schema = load_schema()
    golden = load_golden()

    # Open the database in read-only mode
    conn = sqlite3.connect(
        f"file:{DB_PATH}?mode=ro",
        uri=True,
    )

    conn.execute("PRAGMA query_only = ON")

    all_rows = []
    scoreboard = {}

    total = len(golden)

    if total == 0:
        conn.close()
        print("Golden dataset is empty.")
        return

    for name, model_id in MODELS:

        print(
            f"\n{'=' * 60}\n"
            f"MODEL: {name} ({model_id})\n"
            f"{'=' * 60}"
        )

        # 1. Load the NVIDIA model
        try:
            llm = make_llm(model_id)

        except Exception as e:
            print(f"MODEL LOAD ERROR: {e}")
            scoreboard[name] = None
            continue

        correct = 0

        for _, g in golden.iterrows():

            qid = g["id"]
            question = g["question"]

            order_sensitive = (
                str(g["order_sensitive"]).upper() == "TRUE"
            )

            gold_df = gold_result_to_df(
                g["gold_result_json"]
            )

            # 2. Generate SQL
            try:
                sql = generate_sql(
                    question,
                    schema,
                    llm,
                )

            except Exception as e:

                print(
                    f"  #{qid:2} "
                    f"[{g['difficulty']:6}] "
                    f"GEN-ERROR: {e}"
                )

                all_rows.append(dict(
                    model=name,
                    id=qid,
                    difficulty=g["difficulty"],
                    correct=False,
                    reason="gen_error",
                    sql="",
                ))

                continue

            # 3. Execute generated SQL
            gen_df = run_sql(conn, sql)

            # 4. Evaluate result
            verdict = evaluate_one(
                gold_df,
                gen_df,
                order_sensitive,
            )

            if verdict["correct"]:
                correct += 1

            mark = "OK " if verdict["correct"] else "XX "

            print(
                f"  #{qid:2} "
                f"[{g['difficulty']:6}] "
                f"{mark} {verdict['reason']}"
            )

            all_rows.append(dict(
                model=name,
                id=qid,
                difficulty=g["difficulty"],
                correct=verdict["correct"],
                reason=verdict["reason"],
                sql=sql,
            ))

        scoreboard[name] = correct

        print(
            f"\n  SCORE: {correct}/{total} "
            f"= {100 * correct / total:.1f}%"
        )

    conn.close()

    # 5. Final scoreboard

    print(
        f"\n{'=' * 60}\n"
        "FINAL SCOREBOARD (execution accuracy)\n"
        f"{'=' * 60}"
    )

    for name, _ in MODELS:

        c = scoreboard[name]

        if c is None:
            print(f"  {name:25s} MODEL LOAD FAILED")
            continue

        print(
            f"  {name:25s} "
            f"{c:2}/{total} "
            f"= {100 * c / total:5.1f}%"
        )

    # 6. Save detailed results

    pd.DataFrame(
        all_rows,
        columns=[
            "model",
            "id",
            "difficulty",
            "correct",
            "reason",
            "sql",
        ],
    ).to_csv(
        RESULTS_PATH,
        index=False,
    )

    print(f"\nDetailed results saved -> {RESULTS_PATH}")


if __name__ == "__main__":

    if not API_KEY:
        print(
            "Missing NVIDIA_API_KEY "
            "- add it to your .env file"
        )

    else:
        run_eval()
