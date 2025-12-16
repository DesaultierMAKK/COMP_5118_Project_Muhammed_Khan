from obfuscator import DeObfuscator
import json

import os

# Define paths relative to this script
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAPPING_FILE = os.path.join(BASE_DIR, "data", "spider_obfuscated", "mapping_random.json")

def test_deobfuscator():
    print(f"Loading mapping from {MAPPING_FILE}...")
    deob = DeObfuscator(MAPPING_FILE)
    
    # Pick a random DB to test
    with open(MAPPING_FILE, 'r') as f:
        data = json.load(f)
        
    db_id = "perpetrator" # Assuming this exists from previous checks
    if db_id not in data:
        print(f"{db_id} not found in mapping, picking first one.")
        db_id = list(data.keys())[0]

    print(f"Testing DB: {db_id}")
    mapping = data[db_id]
    
    # Find a table mapping
    random_table = None
    original_table = None
    for k, v in mapping.items():
        if k.startswith("table_original:"):
            original_table = k.split(":")[1]
            random_table = v
            break
            
    if random_table:
        print(f"Table: {original_table} -> {random_table}")
        sql_obfuscated = f"SELECT * FROM {random_table}"
        deobfuscated = deob.deobfuscate_sql(sql_obfuscated, db_id)
        print(f"Obfuscated: {sql_obfuscated}")
        print(f"Deobfuscated: {deobfuscated}")
        assert original_table in deobfuscated
        print("Table Test Passed")
        
    # Find a column mapping
    random_col = None
    original_col = None
    for k, v in mapping.items():
         if k.startswith("col_original:"):
            # col_original:0.id
            parts = k.split(":")[1]
            original_col = parts.split(".", 1)[1]
            random_col = v
            break
            
    if random_col:
        print(f"Column: {original_col} -> {random_col}")
        sql_obfuscated = f"SELECT {random_col} FROM {random_table}"
        deobfuscated = deob.deobfuscate_sql(sql_obfuscated, db_id)
        print(f"Obfuscated: {sql_obfuscated}")
        print(f"Deobfuscated: {deobfuscated}")
        assert original_col in deobfuscated
        print("Column Test Passed")

if __name__ == "__main__":
    test_deobfuscator()
