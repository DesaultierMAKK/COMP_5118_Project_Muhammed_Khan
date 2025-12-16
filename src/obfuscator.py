import hashlib
import random
import string
from typing import Dict, Any, Tuple
import copy

class Obfuscator:
    def __init__(self, seed: int = 42):
        self.seed = seed
        self.rng = random.Random(seed)

    def _generate_random_string(self, length: int = 8) -> str:
        letters = string.ascii_lowercase
        return ''.join(self.rng.choice(letters) for i in range(length))

    def _hash_name(self, name: str) -> str:
        return hashlib.md5(name.encode()).hexdigest()[:8]

    def obfuscate_schema(self, schema_raw: Dict[str, Any], strategy: str = 'random') -> Tuple[Dict[str, Any], Dict[str, str]]:
        """
        Obfuscates a single schema dictionary (from tables.json).
        Returns the modified schema and a mapping dict {original_name: new_name}.
        """
        new_schema = copy.deepcopy(schema_raw)
        mapping = {}
        
        # Ambiguous terms pool
        ambiguous_terms = [
            'data', 'info', 'value', 'list', 'item', 'entry', 'record', 'content', 
            'details', 'meta', 'object', 'type', 'name', 'code', 'category', 
            'log', 'config', 'group', 'member', 'status', 'source', 'ref', 'map'
        ]
        
        def get_ambiguous_name(original_name: str, used: list) -> str:
            # Deterministic selection based on original name
            idx = int(hashlib.md5(original_name.encode()).hexdigest(), 16)
            base = ambiguous_terms[idx % len(ambiguous_terms)]
            
            # Ensure uniqueness
            candidate = base
            counter = 1
            while candidate in used:
                counter += 1
                candidate = f"{base}_{counter}"
            return candidate
        
        # Obfuscate Table Names
        table_names = new_schema['table_names']
        original_table_names = new_schema['table_names_original']
        
        new_table_names = []
        for i, name in enumerate(table_names):
            original_name = original_table_names[i]
            if strategy == 'random':
                new_name = self._generate_random_string()
            elif strategy == 'hash':
                new_name = self._hash_name(name)
            elif strategy == 'ambiguous':
                new_name = get_ambiguous_name(original_name, new_table_names)
            else:
                 new_name = name # No change
            
            # Ensure uniqueness? simple random might collide but unlikely for small schemas
            while new_name in new_table_names:
                 new_name = self._generate_random_string()

            new_table_names.append(new_name)
            mapping[f"table:{name}"] = new_name
            mapping[f"table_original:{original_name}"] = new_name

        new_schema['table_names'] = new_table_names
        
        # Obfuscate Column Names
        column_names = new_schema['column_names'] 
        # format: [[table_id, name], ...]
        original_column_names = new_schema['column_names_original']

        new_column_names = []
        for i, (table_id, col_name) in enumerate(column_names):
             # Skip special marker * if present, though typically it is just a column named "*"
             if table_id == -1:
                 new_column_names.append([-1, "*"])
                 continue
             
             original_col_name = original_column_names[i][1]
             
             if strategy == 'random':
                 new_col_name = self._generate_random_string()
             elif strategy == 'hash':
                 new_col_name = self._hash_name(col_name)
             elif strategy == 'ambiguous':
                 # Retrieve existing names for this table to avoid collision
                 # But we are flattening column_names list.
                 # Need to check against new_column_names for THIS table.
                 current_table_cols = [n[1] for n in new_column_names if n[0] == table_id]
                 new_col_name = get_ambiguous_name(original_col_name, current_table_cols)
             else:
                 new_col_name = col_name

             new_column_names.append([table_id, new_col_name])
             
             # Mapping key needs context (table) to be useful, but global mapping is also good
             # We can store: "table_name.col_name" -> "new_table.new_col"
             # But here we only have indices.
             # Let's map "table_idx.col_name" -> new_name
             mapping[f"col:{table_id}.{col_name}"] = new_col_name
             mapping[f"col_original:{table_id}.{original_col_name}"] = new_col_name

        new_schema['column_names'] = new_column_names

        return new_schema, mapping


class DeObfuscator:
    def __init__(self, mapping_file: str):
        import json
        with open(mapping_file, 'r') as f:
            self.mappings = json.load(f)
        
        # Pre-process inverted mappings per DB
        # {db_id: {random_str: original_name}}
        self.inverted_mappings = {}
        for db_id, map_data in self.mappings.items():
            inv_map = {}
            for key, val in map_data.items():
                # We want to map random_str (val) -> original_name
                # keys are "table:name", "table_original:name", "col:idx.name", "col_original:idx.name"
                # We prefer "table_original" and "col_original" for SQL restoration.
                
                # If multiple keys map to same val (e.g. table:x and table_original:x map to y),
                # we overwrite. But we should prioritize table_original and col_original.
                
                if key.startswith("table_original:") or key.startswith("col_original:"):
                    # Extract name
                    if key.startswith("table_original:"):
                        orig_name = key.split(":", 1)[1]
                        inv_map[val] = orig_name
                    elif key.startswith("col_original:"):
                        # key is col_original:table_idx.col_name
                        # We want just col_name.
                        # format: col_original:0.id
                        parts = key.split(":", 1)[1] # 0.id
                        # handle split by first dot? 
                        # Spider table indices are numbers.
                        # finding first dot is safer.
                        idx_dot = parts.find('.')
                        if idx_dot != -1:
                            orig_name = parts[idx_dot+1:]
                            inv_map[val] = orig_name
            
            self.inverted_mappings[db_id] = inv_map

    def deobfuscate_sql(self, sql: str, db_id: str) -> str:
        """
        Replaces random identifiers in SQL with original names.
        Uses process_sql.tokenize to respect word boundaries.
        """
        if db_id not in self.inverted_mappings:
            return sql
            
        inv_map = self.inverted_mappings[db_id]
        
        # Tokenize (using simple whitespace or logic similar to process_sql)
        # Assuming sql is a string.
        # We can try strict token replacement.
        # Limitations: if obfuscated str is inside a string literal? Unlikely for checking logic.
        
        # Simple tokenization by splitting on non-alphanumeric?
        # Better: use regex or custom split.
        # "SELECT krkwhfan FROM bicynidb" -> "SELECT perpetrator id FROM perpetrator"
        # Wait, "perpetrator id" has space. SQL needs "perpetrator id" or Perpetrator_ID.
        # My map captured "perpetrator id" from column_names[idx].
        # Did I verify if column_names_original has underscore?
        # Snippet showed: "Perpetrator_ID". 
        # In my obfuscator, I added `col_original:` mapping.
        # So I should get "Perpetrator_ID".
        
        import re
        
        # Simple tokenizer that splits but keeps delimiters could be safer.
        # Or just replace largest matches first?
        # given unique random strings, overlapping is not an issue if lengths are uniform.
        # My generic random string is 8 chars.
        
        tokens = re.split(r'([^\w])', sql) # split by non-word chars, keeping delimiters
        
        new_tokens = []
        for token in tokens:
            if token in inv_map:
                new_tokens.append(inv_map[token])
            else:
                new_tokens.append(token)
                
        return "".join(new_tokens)

