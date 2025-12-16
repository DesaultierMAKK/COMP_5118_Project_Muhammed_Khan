import json
import os
import sys

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), "src"))
from obfuscator import Obfuscator

def main():
    tables_path = "data/spider/tables.json"
    output_dir = "data/spider"
    
    with open(tables_path, 'r', encoding='utf-8') as f:
        tables = json.load(f)
        
    print(f"Loaded {len(tables)} schemas from {tables_path}")
    
    # 1. Obfuscated
    print("Generating Obfuscated variants (random strings)...")
    obfuscator = Obfuscator(seed=42)
    obf_tables = []
    obf_mappings = {}
    
    for db in tables:
        new_schema, mapping = obfuscator.obfuscate_schema(db, strategy='random')
        obf_tables.append(new_schema)
        obf_mappings[db['db_id']] = mapping
        
    with open(os.path.join(output_dir, "tables_obfuscated.json"), 'w') as f:
        json.dump(obf_tables, f, indent=4)
    with open(os.path.join(output_dir, "obfuscation_mapping.json"), 'w') as f:
        json.dump(obf_mappings, f, indent=4)
        
    # 2. Ambiguous
    print("Generating Ambiguous variants (generic names)...")
    obfuscator_amb = Obfuscator(seed=42)
    amb_tables = []
    amb_mappings = {}
    
    for db in tables:
        new_schema, mapping = obfuscator_amb.obfuscate_schema(db, strategy='ambiguous')
        amb_tables.append(new_schema)
        amb_mappings[db['db_id']] = mapping
        
    with open(os.path.join(output_dir, "tables_ambiguous.json"), 'w') as f:
        json.dump(amb_tables, f, indent=4)
    with open(os.path.join(output_dir, "ambiguous_mapping.json"), 'w') as f:
        json.dump(amb_mappings, f, indent=4)
        
    print("Done generating variants.")

if __name__ == "__main__":
    main()
