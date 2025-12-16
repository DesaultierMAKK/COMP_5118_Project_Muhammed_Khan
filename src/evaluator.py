import os
import sys
import json
import argparse
from typing import Dict, List, Any


# Add spider-master to path to import evaluation modules
# Define paths relative to this script (src/evaluator.py)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPIDER_DATA_DIR = os.path.join(BASE_DIR, "data", "spider")
spider_master_path = os.path.join(SPIDER_DATA_DIR, 'spider-master')
sys.path.append(spider_master_path)

# print(f"Added to path: {spider_master_path}") # Debug

try:
    from evaluation import Evaluator, build_valid_col_units, rebuild_sql_val, rebuild_sql_col, eval_exec_match
    # process_sql is inside spider-master, so if we added spider-master to path, we can import it directly
    from process_sql import Schema as ProcessSqlSchema, get_sql, get_schema
except ImportError as e:
    print(f"Error: Could not import evaluation modules. Path added: {spider_master_path}")
    print(f"Import Error details: {e}")
    sys.exit(1)



# Import our own schema utils
from schema_utils import load_tables, Schema as MySchema

def convert_to_process_sql_schema_dict(my_schema: MySchema) -> Dict[str, List[str]]:
    """
    Converts our Schema object to the dictionary format expected by process_sql.Schema
    Format: {table_name: [col_name_1, col_name_2, ...]}
    All names should be lowercase.
    """
    schema_dict = {}
    for table in my_schema.tables:
        # Use original_name for table key to match SQL tokens (underscores)
        t_name = table.original_name.lower()
        # process_sql expects just the column names, not full path
        # Use original_columns which correspond to DB naming (underscores)
        cols = [c.lower() for c in table.original_columns]
        schema_dict[t_name] = cols
    return schema_dict


def evaluate(gold_file: str, pred_file: str, tables_file: str, etype: str = "match", db_dir: str = None):
    """
    Evaluating exact match accuracy without needing SQLite files.
    If db_dir is provided and exists, also evaluates execution accuracy.
    """
    print(f"Loading tables from {tables_file}...")
    my_schemas = load_tables(tables_file)
    
    # Pre-convert schemas
    process_sql_schemas = {}
    for db_id, schema in my_schemas.items():
        s_dict = convert_to_process_sql_schema_dict(schema)
        process_sql_schemas[db_id] = ProcessSqlSchema(s_dict)
    
    print(f"Reading gold from {gold_file}...")
    with open(gold_file, 'r', encoding='utf-8') as f:
        glist = [l.strip().split('\t') for l in f.readlines() if len(l.strip()) > 0]

    print(f"Reading pred from {pred_file}...")
    with open(pred_file, 'r', encoding='utf-8') as f:
        plist = [l.strip().split('\t') for l in f.readlines() if len(l.strip()) > 0]

    if len(plist) != len(glist):
        print(f"Warning: Prediction count ({len(plist)}) does not match Gold count ({len(glist)})")

    evaluator = Evaluator()
    scores = {
        'count': 0,
        'exact_match': 0.0,
        'exec_match': 0.0
    }
    
    check_exec = False
    if db_dir and os.path.exists(db_dir):
        check_exec = True
        print(f"Database directory found at {db_dir}. Execution accuracy will be evaluated.")
    elif db_dir:
        print(f"Warning: Database directory {db_dir} not found. Skipping execution accuracy.")

    print("Starting evaluation...")
    for i, (p, g) in enumerate(zip(plist, glist)):
        p_str = p[0]
        # Gold format often: sql \t db_id
        if len(g) < 2:
            print(f"Skipping line {i}: Invalid gold format '{g}'")
            continue
            
        g_str, db_id = g
        
        if db_id not in process_sql_schemas:
            # Fallback or error?
            # print(f"Schema for {db_id} not found, skipping.")
            continue

        schema = process_sql_schemas[db_id]
        
        # Parse SQLs
        # Note: get_sql uses schema to resolve paths
        g_sql = get_sql(schema, g_str)
        try:
            p_sql = get_sql(schema, p_str)
        except Exception as e:
            # parsing error
            p_sql = {
                "except": None, "from": {"conds": [], "table_units": []}, "groupBy": [],
                "having": [], "intersect": None, "limit": None, "orderBy": [],
                "select": [False, []], "union": None, "where": []
            }

        import copy
        # eval_exact_match mutates the arguments! Pass copies so we can use them for execution check later.
        exact_score = evaluator.eval_exact_match(copy.deepcopy(p_sql), copy.deepcopy(g_sql))
        scores['count'] += 1
        scores['exact_match'] += exact_score
        
        if check_exec:
            db_path = os.path.join(db_dir, db_id, f"{db_id}.sqlite")
            if os.path.exists(db_path):
                try:
                    exec_score = eval_exec_match(db_path, p_str, g_str, p_sql, g_sql)
                    if exec_score:
                        scores['exec_match'] += 1
                except Exception as e:
                    # print(f"Exec eval failed for {db_id}: {e}")
                    pass
            # else:
            #     print(f"DB file not found: {db_path}")  

    print("====================================")
    print(f"Evaluated {scores['count']} examples.")
    if scores['count'] > 0:
        print(f"Exact Match Accuracy: {scores['exact_match'] / scores['count']:.3f}")
        if check_exec:
             print(f"Execution Accuracy: {scores['exec_match'] / scores['count']:.3f}")

    else:
        print("No examples evaluated.")

def evaluate_wrapper(gold, pred, tables, db_dir):
    evaluate(gold, pred, tables, db_dir=db_dir)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('--gold', required=True)
    parser.add_argument('--pred', required=True)
    parser.add_argument('--tables', required=True)
    parser.add_argument('--db_dir', default=None, help="Path to database folder for execution accuracy")
    args = parser.parse_args()
    
    evaluate(args.gold, args.pred, args.tables, db_dir=args.db_dir)

