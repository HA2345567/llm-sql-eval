# GOLDEN dataset (20 questions) for the IPL 2021-2024 Text-to-SQL eval.
# Tiers: easy #1-5, medium #6-10, hard #11-15, brutal #16-20.
#
# Path A convention: "who/which" questions include name + value in gold; the
# evaluator tolerates name-only OR name+value.
#
# Trap vocabulary (what separates models):
#   - NULL-sensitive filtering (extras_type IS NULL OR ... - the legal-ball killer)
#   - rates/ratios (strike rate, percentages)
#   - HAVING thresholds (min balls faced)
#   - legal-ball counting (exclude wides / no-balls correctly)
#   - wicket attribution (exclude run outs etc.)
#   - multi-level subqueries / window functions
#   - innings / phase logic (powerplay overs 0-5, death overs 15-19)
#
# Every top-1 / top-N query has a deterministic tie-breaker, so the gold answer
# never flips between runs or SQLite versions.
#
# Usage:
#   python3 golden_dataset_generator.py --db ipl_2021_2024.db            # validate only
#   python3 golden_dataset_generator.py --db ipl_2021_2024.db --csv golden_dataset.csv
#
# Exit codes: 0 ok, 1 a query failed, 2 bad arguments / database missing.

LEGAL = "CASE WHEN extras_type IS NULL OR extras_type NOT IN ('wides','noballs') THEN 1 ELSE 0 END"
FACED = "CASE WHEN extras_type IS NULL OR extras_type != 'wides' THEN 1 ELSE 0 END"
BOWLER_WICKET = ("is_wicket = 1 AND dismissal_kind NOT IN "
                 "('run out','retired hurt','retired out','obstructing the field')")

GOLDEN = [
 # ================= EASY =================
 dict(id=1, diff="easy", order_sensitive=False,
   q="How many matches are in the dataset? Give a single number.",
   sql="SELECT COUNT(*) AS total_matches FROM matches"),

 dict(id=2, diff="easy", order_sensitive=False,
   q="How many distinct seasons are in the dataset? Give a single number.",
   sql="SELECT COUNT(DISTINCT season) AS seasons FROM matches"),

 dict(id=3, diff="easy", order_sensitive=False,
   q="How many sixes were hit in total across all deliveries? Give a single number.",
   sql="SELECT COUNT(*) AS sixes FROM deliveries WHERE batsman_runs = 6"),

 dict(id=4, diff="easy", order_sensitive=False,
   q="Which team has won the most matches overall? Give the team and the wins.",
   sql="""SELECT winner AS team, COUNT(*) AS wins FROM matches
          WHERE winner IS NOT NULL
          GROUP BY winner ORDER BY wins DESC, team ASC LIMIT 1"""),

 dict(id=5, diff="easy", order_sensitive=False,
   q="In how many matches did the toss winner choose to bat? Give a single number.",
   sql="SELECT COUNT(*) AS bat_first_toss FROM matches WHERE toss_decision = 'bat'"),

 # ================= MEDIUM =================
 dict(id=6, diff="medium", order_sensitive=False,
   q="Which batter has scored the most total runs? Give the batter and the runs.",
   sql="""SELECT batter, SUM(batsman_runs) AS total_runs FROM deliveries
          GROUP BY batter ORDER BY total_runs DESC, batter ASC LIMIT 1"""),

 dict(id=7, diff="medium", order_sensitive=False,
   q="Which bowler has taken the most wickets? Wickets exclude run outs, retired hurt, retired out, and obstructing the field. Give the bowler and the wickets.",
   sql=f"""SELECT bowler, COUNT(*) AS wickets FROM deliveries
           WHERE {BOWLER_WICKET}
           GROUP BY bowler ORDER BY wickets DESC, bowler ASC LIMIT 1"""),

 dict(id=8, diff="medium", order_sensitive=True,
   q="How many matches were played in each season? Give season and matches, ordered by season.",
   sql="SELECT season, COUNT(*) AS matches FROM matches GROUP BY season ORDER BY season"),

 dict(id=9, diff="medium", order_sensitive=False,
   q="How many wides were bowled in total? Give a single number.",
   sql="SELECT COUNT(*) AS wides FROM deliveries WHERE extras_type = 'wides'"),

 dict(id=10, diff="medium", order_sensitive=True,
   q="Who are the top 5 batters by number of fours hit? Give batter and fours, ordered by fours descending then batter name ascending.",
   sql="""SELECT batter, COUNT(*) AS fours FROM deliveries WHERE batsman_runs = 4
          GROUP BY batter ORDER BY fours DESC, batter ASC LIMIT 5"""),

 # ================= HARD =================
 dict(id=11, diff="hard", order_sensitive=False,
   q="What percentage of matches were won by the team that won the toss? Only count matches that have a winner, and give a single percentage.",
   sql="""SELECT 100.0 * SUM(CASE WHEN toss_winner = winner THEN 1 ELSE 0 END) / COUNT(*) AS pct
          FROM matches WHERE winner IS NOT NULL"""),

 dict(id=12, diff="hard", order_sensitive=False,
   q="Which batter hit the most sixes in the powerplay (overs 0 to 5 inclusive)? Give the batter and the sixes.",
   sql="""SELECT batter, COUNT(*) AS pp_sixes FROM deliveries
          WHERE "over" BETWEEN 0 AND 5 AND batsman_runs = 6
          GROUP BY batter ORDER BY pp_sixes DESC, batter ASC LIMIT 1"""),

 dict(id=13, diff="hard", order_sensitive=False,
   q="What is the average number of runs scored per over in the death overs (overs 15 to 19 inclusive)? Count every over bowled in an innings once. Give a single number.",
   sql="""SELECT SUM(total_runs) * 1.0 /
                 COUNT(DISTINCT match_id || '-' || inning || '-' || "over") AS runs_per_death_over
          FROM deliveries WHERE "over" BETWEEN 15 AND 19"""),

 dict(id=14, diff="hard", order_sensitive=False,
   q="Which batting team has hit the most sixes in total? Give the team and the sixes.",
   sql="""SELECT batting_team AS team, COUNT(*) AS sixes FROM deliveries
          WHERE batsman_runs = 6
          GROUP BY batting_team ORDER BY sixes DESC, team ASC LIMIT 1"""),

 dict(id=15, diff="hard", order_sensitive=False,
   q="How many individual centuries (100 or more runs by a batter in a single match) have been scored in total? Give a single number.",
   sql="""SELECT COUNT(*) AS centuries FROM (
             SELECT match_id, batter FROM deliveries
             GROUP BY match_id, batter HAVING SUM(batsman_runs) >= 100) t"""),

 # ================= BRUTAL =================
 dict(id=16, diff="brutal", order_sensitive=False,
   q="Among batters who faced at least 200 legal balls in the death overs (overs 15 to 19 inclusive), who has the highest death-overs strike rate? Legal balls exclude wides. Give the batter and the strike rate.",
   sql=f"""SELECT batter, 100.0 * SUM(batsman_runs) / SUM({FACED}) AS sr
           FROM deliveries WHERE "over" BETWEEN 15 AND 19
           GROUP BY batter HAVING SUM({FACED}) >= 200
           ORDER BY sr DESC, batter ASC LIMIT 1"""),

 dict(id=17, diff="brutal", order_sensitive=False,
   q="Which bowler has bowled the most maiden overs? A maiden is an over by one bowler in one innings of a match with six legal balls (excluding wides and no-balls) and zero total runs conceded on every delivery of the over. Give the bowler and the maidens.",
   sql=f"""SELECT bowler, COUNT(*) AS maidens FROM (
              SELECT match_id, inning, "over", bowler FROM deliveries
              GROUP BY match_id, inning, "over", bowler
              HAVING SUM(total_runs) = 0 AND SUM({LEGAL}) = 6) t
           GROUP BY bowler ORDER BY maidens DESC, bowler ASC LIMIT 1"""),

 dict(id=18, diff="brutal", order_sensitive=False,
   q="What is the highest team total in a single innings? Give the batting team and the runs.",
   sql="""SELECT batting_team AS team, SUM(total_runs) AS runs FROM deliveries
          GROUP BY match_id, inning, batting_team
          ORDER BY runs DESC, team ASC, match_id ASC LIMIT 1"""),

 dict(id=19, diff="brutal", order_sensitive=False,
   q="Which batter has the most half-centuries, defined as a score of 50 to 99 runs in a single match? Break ties by batter name ascending. Give the batter and the count.",
   sql="""SELECT batter, COUNT(*) AS fifties FROM (
             SELECT match_id, batter, SUM(batsman_runs) AS r FROM deliveries
             GROUP BY match_id, batter) t
          WHERE r BETWEEN 50 AND 99
          GROUP BY batter ORDER BY fifties DESC, batter ASC LIMIT 1"""),

 dict(id=20, diff="brutal", order_sensitive=True,
   q="For each season, who was the top run-scorer? Give season, batter and runs, one row per season, ordered by season.",
   sql="""SELECT season, batter, runs FROM (
             SELECT m.season, d.batter, SUM(d.batsman_runs) AS runs,
                    ROW_NUMBER() OVER (PARTITION BY m.season
                                       ORDER BY SUM(d.batsman_runs) DESC, d.batter ASC) AS rk
             FROM deliveries d JOIN matches m ON d.match_id = m.id
             GROUP BY m.season, d.batter) t
          WHERE rk = 1 ORDER BY season"""),
]

FIELDNAMES = ["id", "difficulty", "question", "gold_sql",
              "gold_result_json", "n_rows", "order_sensitive"]


def _strip_limit_one(sql):
    """Query without its trailing LIMIT 1 (for the tie check), else None."""
    s = " ".join(sql.split())
    return s[: -len("LIMIT 1")].rstrip() if s.endswith("LIMIT 1") else None


if __name__ == "__main__":
    import argparse
    import csv
    import json
    import sqlite3
    import sys
    from collections import Counter
    from pathlib import Path

    ap = argparse.ArgumentParser(description="Validate the golden queries and optionally export the CSV.")
    ap.add_argument("--db", default="ipl_2021_2024.db", help="SQLite database path")
    ap.add_argument("--csv", default=None, help="write the golden CSV (with gold results) to this path")
    args = ap.parse_args()

    ids = [g["id"] for g in GOLDEN]
    if len(ids) != len(set(ids)):
        sys.exit("Duplicate ids in GOLDEN")
    if not Path(args.db).is_file():
        print(f"Database not found: {args.db}", file=sys.stderr)
        sys.exit(2)

    conn = sqlite3.connect(f"file:{Path(args.db).resolve().as_posix()}?mode=ro", uri=True)
    cur = conn.cursor()
    print(f"Validating {len(GOLDEN)} golden queries against {args.db}\n")

    ok, out_rows = 0, []
    for g in GOLDEN:
        try:
            cur.execute(g["sql"])
            cols = [d[0] for d in cur.description]
            rows = [list(r) for r in cur.fetchall()]
        except Exception as e:
            print(f"[{g['diff']:6}] #{g['id']:2}  FAIL  {e}")
            continue
        note = ""
        base = _strip_limit_one(g["sql"])
        if base and rows:
            top2 = cur.execute(base + " LIMIT 2").fetchall()
            nums = lambda r: [v for v in r if isinstance(v, (int, float))]
            if len(top2) == 2 and nums(top2[0]) and nums(top2[0])[-1] == nums(top2[1])[-1]:
                note = "  [TIE with runner-up - tie-breaker decides]"
        preview = rows[0] if rows else "(empty)"
        print(f"[{g['diff']:6}] #{g['id']:2}  OK  rows={len(rows):<3} sample={str(preview)[:55]}{note}")
        ok += 1
        out_rows.append({
            "id": g["id"], "difficulty": g["diff"], "question": g["q"],
            "gold_sql": " ".join(g["sql"].split()),
            "gold_result_json": json.dumps({"columns": cols, "rows": rows}, ensure_ascii=False),
            "n_rows": len(rows),
            "order_sensitive": "TRUE" if g["order_sensitive"] else "FALSE",
        })
    conn.close()

    print(f"\n{ok}/{len(GOLDEN)} passed")
    print("spread:", dict(Counter(g["diff"] for g in GOLDEN)))

    if ok != len(GOLDEN):
        sys.exit(1)
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDNAMES)
            w.writeheader()
            w.writerows(out_rows)
        print(f"Wrote {args.csv} with {len(out_rows)} rows")