import json
import os
from schema_utils import load_tables
from obfuscator import Obfuscator


# Define paths relative to this script (src/generate_data.py)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data", "spider")
OUTPUT_DIR = os.path.join(BASE_DIR, "data", "spider_obfuscated")


def main():
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

    tables_path = os.path.join(DATA_DIR, "tables.json")
    print(f"Loading tables from {tables_path}...")
    
    # We load raw json first because our schema_utils.load_tables returns Schema objects, 
    # but obfuscator.obfuscate_schema takes raw dictionary (as per my previous thought, 
    # though I can adapt it. The obfuscator I wrote takes 'schema_raw').
    # Let's just use json.load directly for the raw data to plug into obfuscator.
    
    with open(tables_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    obfuscator = Obfuscator(seed=123)
    
    obfuscated_data = []
    all_mappings = {}

    print("Obfuscating schemas...")
    for schema_raw in data:
        db_id = schema_raw['db_id']
        new_schema, mapping = obfuscator.obfuscate_schema(schema_raw, strategy='random')
        obfuscated_data.append(new_schema)
        all_mappings[db_id] = mapping

    output_tables_path = os.path.join(OUTPUT_DIR, "tables_random.json")
    output_mapping_path = os.path.join(OUTPUT_DIR, "mapping_random.json")

    print(f"Saving obfuscated tables to {output_tables_path}...")
    with open(output_tables_path, 'w', encoding='utf-8') as f:
        json.dump(obfuscated_data, f, indent=4)

    print(f"Saving mappings to {output_mapping_path}...")
    with open(output_mapping_path, 'w', encoding='utf-8') as f:
        json.dump(all_mappings, f, indent=4)

    # Generate Ambiguous
    print("Generating ambiguous schemas...")
    ambiguous_obfuscator = Obfuscator(seed=456) # New seed/instance
    ambiguous_data = []
    ambiguous_mappings = {}

    for schema_raw in data:
        db_id = schema_raw['db_id']
        new_schema, mapping = ambiguous_obfuscator.obfuscate_schema(schema_raw, strategy='ambiguous')
        ambiguous_data.append(new_schema)
        ambiguous_mappings[db_id] = mapping

    output_ambiguous_tables = os.path.join(OUTPUT_DIR, "tables_ambiguous.json")
    output_ambiguous_mapping = os.path.join(OUTPUT_DIR, "mapping_ambiguous.json")

    print(f"Saving ambiguous tables to {output_ambiguous_tables}...")
    with open(output_ambiguous_tables, 'w', encoding='utf-8') as f:
        json.dump(ambiguous_data, f, indent=4)
        
    print(f"Saving ambiguous mappings to {output_ambiguous_mapping}...")
    with open(output_ambiguous_mapping, 'w', encoding='utf-8') as f:
        json.dump(ambiguous_mappings, f, indent=4)

    print("Done.")

if __name__ == "__main__":
    main()
