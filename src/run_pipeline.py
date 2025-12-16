import json
import os
import argparse
from llm_client import MockLLM, OpenAIClient
from evaluator import evaluate


# Define paths relative to this script (src/run_pipeline.py)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data", "spider")
OUTPUT_DIR = os.path.join(BASE_DIR, "results")
OBFUSCATED_DIR = os.path.join(BASE_DIR, "data", "spider_obfuscated")



def load_dataset(json_path):
    with open(json_path, 'r', encoding='utf-8') as f:
        return json.load(f)

def format_prediction_file(predictions, output_path):
    with open(output_path, 'w', encoding='utf-8') as f:
        for sql in predictions:
            # Sanitize: remove newlines and markdown code blocks
            sql = sql.replace('\n', ' ').replace('\r', '')
            sql = sql.replace('```sql', '').replace('```', '').strip()
            f.write(f"{sql}\n")

def format_gold_file(dataset, output_path):
    """
    Format dataset into gold standard file for evaluation:
    sql \t db_id
    """
    with open(output_path, 'w', encoding='utf-8') as f:
        for entry in dataset:
            sql = entry['query']
            db_id = entry['db_id']
            f.write(f"{sql}\t{db_id}\n")

def run_experiment(dataset_path: str, 
                   tables_base_path: str, # path to clean tables.json
                   model_type: str = 'mock', 
                   name_quality: str = 'clean',
                   use_descriptions: int = 0,
                   descriptions_path: str = None,
                   accuracy: float = 0.5,
                   db_dir: str = None,
                   limit: int = None):
    
    # Determine paths based on name_quality
    if name_quality == 'clean':
        context_tables_path = tables_base_path
        mapping_path = None
    elif name_quality == 'obfuscated':
        context_tables_path = os.path.join(OBFUSCATED_DIR, "tables_random.json")
        mapping_path = os.path.join(OBFUSCATED_DIR, "mapping_random.json")
    elif name_quality == 'ambiguous':
        context_tables_path = os.path.join(OBFUSCATED_DIR, "tables_ambiguous.json")
        mapping_path = os.path.join(OBFUSCATED_DIR, "mapping_ambiguous.json")
    else:
        raise ValueError(f"Unknown name_quality: {name_quality}")

    # Check for existence? 
    if not os.path.exists(context_tables_path):
        print(f"Warning: {context_tables_path} not found. Ensure you ran generate_data.py")
        return

    # Load Descriptions if enabled
    descriptions = {}
    if use_descriptions and descriptions_path:
        print(f"Loading descriptions from {descriptions_path}...")
        if os.path.exists(descriptions_path):
            with open(descriptions_path, 'r', encoding='utf-8') as f:
                descriptions = json.load(f)
        else:
            print(f"Warning: Descriptions file {descriptions_path} not found.")

    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)
        
    print(f"--- Experiment: Model={model_type}, Quality={name_quality}, Desc={use_descriptions} ---")
    print(f"Loading dataset from {dataset_path}...")
    dataset = load_dataset(dataset_path)
    
    print(f"Loading context tables from {context_tables_path}...")
    from schema_utils import load_tables
    context_schemas = load_tables(context_tables_path)

    deobfuscator = None
    if mapping_path:
        print(f"Loading mapping from {mapping_path}...")
        from obfuscator import DeObfuscator
        deobfuscator = DeObfuscator(mapping_path)

    print(f"Initializing LLM ({model_type})...")
    if model_type == 'mock':
        llm = MockLLM()
    elif model_type == 'openai':
        llm = OpenAIClient()
    elif model_type == 'simulated':
        from llm_client import SimulatedLLM
        # Adjust accuracy?
        # Maybe simulate lower accuracy for obfuscated?
        # For now keep constant.
        llm = SimulatedLLM(accuracy=accuracy)
    else:
        raise ValueError("Unknown model type")

    predictions = []
    print(f"Running inference on {len(dataset)} examples...")
    print(f"Running inference on {len(dataset)} examples...")
    if limit:
        dataset = dataset[:limit]
        print(f"Limiting to first {limit} examples.")

    for i, entry in enumerate(dataset):
        question = entry['question']
        db_id = entry['db_id']
        gold_sql = entry['query']
        
        schema = context_schemas.get(db_id)
        if schema:
            # Prepare descriptions for this DB
            # descriptions dict expected to be keyed by db_id -> table -> desc
            # or db_id -> columns -> table.col -> desc ?
            # User guideline: "JSON keyed by db_id/table/column"
            # I will assume structure: {db_id: {tables: {tname: desc}, columns: {tname.cname: desc}}}
            # Or simpler: {db_id: {"table_name": "desc", "table.col": "desc"}}?
            # Let's assume a nested structure or flat keys?
            # Standard Spider descriptions usually come in a specific format.
            # I'll try to support a generic structure: db_id -> { "tables": {name: desc}, "columns": {name: desc} }
            
            db_desc = descriptions.get(db_id, {})
            # If plain dict, maybe it's just name->desc
            
            # Construct DDL with descriptions
            ddls = []
            for t in schema.tables:
                # Resolve descriptions
                # If quality is obfuscated, t.name is "s83kd". t.original_name is "Student".
                # Descriptions are likely keyed by ORIGINAL name.
                
                t_desc = ""
                c_descs = {}
                
                if use_descriptions and isinstance(db_desc, dict):
                     # Try 'tables' key first
                     if 'tables' in db_desc:
                         t_desc = db_desc['tables'].get(t.original_name, "")
                     else:
                         t_desc = db_desc.get(t.original_name, "")
                         
                     # Try 'columns' key
                     if 'columns' in db_desc:
                         for idx, col_orig in enumerate(t.original_columns):
                             key = f"{t.original_name}.{col_orig}"
                             if key in db_desc['columns']:
                                 c_descs[t.columns[idx]] = db_desc['columns'][key]

                ddls.append(t.to_ddl(table_description=t_desc, column_descriptions=c_descs))
                
            # Add Foreign Keys
            if schema.foreign_keys:
                ddls.append("\n-- Foreign Keys")
                for fk in schema.foreign_keys:
                    source_idx, target_idx = fk
                    try:
                        src_table_idx, src_col_name = schema.column_names_original[source_idx]
                        tgt_table_idx, tgt_col_name = schema.column_names_original[target_idx]
                        src_table = schema.tables[src_table_idx].original_name
                        tgt_table = schema.tables[tgt_table_idx].original_name
                        ddls.append(f"-- {src_table}.{src_col_name} -> {tgt_table}.{tgt_col_name}")
                    except (IndexError, AttributeError):
                         pass

            schema_context = "\n".join(ddls)
        else:
            schema_context = f"Schema for {db_id} not found."
        
        sql = llm.generate_sql(question, schema_context, gold_sql=gold_sql)
        
        if deobfuscator:
            sql = deobfuscator.deobfuscate_sql(sql, db_id)
            
        predictions.append(sql)
        
        if i % 100 == 0:
            print(f"Processed {i}...")

    # pred_openai_clean_desc0.txt
    filename = f"pred_{model_type}_{name_quality}_desc{use_descriptions}.txt"
    pred_file = os.path.join(OUTPUT_DIR, filename)
    format_prediction_file(predictions, pred_file)
    
    # We only need one gold file really, but ok
    gold_file = os.path.join(OUTPUT_DIR, "gold.txt")
    format_gold_file(dataset, gold_file)
    
    print(f"Running evaluation for {filename}...")
    # Evaluate using the CLEAN tables path
    evaluate(gold_file, pred_file, tables_base_path, db_dir=db_dir)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('--dataset', default=os.path.join(DATA_DIR, 'dev.json'))
    parser.add_argument('--tables', default=os.path.join(DATA_DIR, 'tables.json'))
    parser.add_argument('--model', default='mock')
    
    parser.add_argument('--name_quality', default=None, help="clean, obfuscated, ambiguous, or 'all'")
    parser.add_argument('--use_descriptions', default=None, help="0, 1, or 'all'")
    parser.add_argument('--descriptions_path', default=os.path.join(BASE_DIR, 'data', 'descriptions.json'))
    
    parser.add_argument('--accuracy', type=float, default=0.5, help="Accuracy for simulated model")
    
    # Default db_dir for execution accuracy
    parser.add_argument('--db_dir', default=os.path.join(DATA_DIR, 'database'), help="Path to database folder")
    parser.add_argument('--limit', type=int, default=None, help="Limit number of examples")

    args = parser.parse_args()
    
    # Determine what to run
    qualities = []
    if args.name_quality == 'all':
        qualities = ['clean', 'obfuscated', 'ambiguous']
    elif args.name_quality:
        qualities = [args.name_quality]
    else:
        qualities = ['clean'] # Default
        
    use_descs = []
    if args.use_descriptions == 'all':
        use_descs = [0, 1]
    elif args.use_descriptions is not None:
        use_descs = [int(args.use_descriptions)]
    else:
        use_descs = [0] # Default
        
    for q in qualities:
        for d in use_descs:
            run_experiment(
                dataset_path=args.dataset,
                tables_base_path=args.tables,
                model_type=args.model,
                name_quality=q,
                use_descriptions=d,
                descriptions_path=args.descriptions_path,
                accuracy=args.accuracy,
                db_dir=args.db_dir,
                limit=args.limit
            )

