
import pandas as pd

def _canon_cell(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "∅"
    if isinstance(v, bool):
        return f"str:{v}"
    if isinstance(v, (int, float)):
        f = float(v)
        return f"num:{int(f)}" if f.is_integer() else f"num:{round(f, 4)}"
    s = str(v).strip()
    try:
        f = float(s)
        return f"num:{int(f)}" if f.is_integer() else f"num:{round(f, 4)}"
    except ValueError:
        return f"str:{s}"
    
    
def _rows_as_tuples(df, order_sensitive):
    rows = [tuple(_canon_cell(v) for v in row) for row in df.values.tolist()]
    return rows if order_sensitive else sorted(rows)

def compare_dataframes(gold_df, generated_df, order_sensitive=False):
    if len(gold_df) != len(generated_df):
        return False

    gold_cols = gold_df.shape[1]
    generated_cols = generated_df.shape[1]

    if generated_cols == gold_cols:
        return (
            _rows_as_tuples(gold_df, order_sensitive)
            == _rows_as_tuples(generated_df, order_sensitive)
        )

    # For name-and-value answers, also accept a generated name-only answer.
    if gold_cols == 2 and generated_cols == 1:
        expected_names = _rows_as_tuples(gold_df.iloc[:, :1], order_sensitive)
        generated_names = _rows_as_tuples(generated_df, order_sensitive)
        return expected_names == generated_names

    return False


def evaluate_one(gold_df, generated_df, order_sensitive=False):
    if generated_df is None:
        return {"correct": False, "reason": "sql_error"}
    try:
        ok = compare_dataframes(gold_df, generated_df, order_sensitive)
        return {"correct": ok, "reason": "match" if ok else "mismatch"}
    except Exception as e:
        return {"correct": False, "reason": f"compare_error: {e}"}