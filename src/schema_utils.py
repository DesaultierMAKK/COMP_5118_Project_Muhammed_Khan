import json
from typing import List, Dict, Any, Optional

class Table:
    def __init__(self, name: str, original_name: str, columns: List[str], original_columns: List[str], column_types: List[str], primary_keys: List[int]):
        self.name = name
        self.original_name = original_name
        self.columns = columns
        self.original_columns = original_columns
        self.column_types = column_types
        self.primary_keys = primary_keys
        # Foreign keys will be populated at the Schema level or handled separately
        self.foreign_keys = [] 

    def __repr__(self):
        return f"<Table {self.name} (cols={len(self.columns)})>"

    def to_ddl(self, table_description: Optional[str] = None, column_descriptions: Optional[Dict[str, str]] = None) -> str:
        """
        Returns a CREATE TABLE string representation.
        """
        cols = []
        for i, col in enumerate(self.columns):
            # Use ORIGINAL column name for the DDL so it's valid SQL (no spaces)
            original_col = self.original_columns[i]
            typ = self.column_types[i]
            col_def = f"{original_col} {typ}"
            
            # Use original name to lookup description if needed, or assume caller passed map keyed by current name?
            # User requirement: "keyed by db_id/table/column". 
            # If we are obfuscated, the caller likely passes a map keyed by ORIGINAL name if that's what the descriptions file has.
            # However, here we just take `column_descriptions` dict. 
            # I will assume the caller resolves the keying. 
            # If I pass a dict {col_name: desc}, I can use it.
            
            if column_descriptions and col in column_descriptions:
                 col_def += f" -- {column_descriptions[col]}"
            elif column_descriptions and self.original_columns[i] in column_descriptions:
                 col_def += f" -- {column_descriptions[self.original_columns[i]]}"
            
            cols.append(col_def)
            
        pk_str = ""
        # (PK logic omitted as before)
            
        ddl = f"CREATE TABLE {self.original_name} (\n  " + ",\n  ".join(cols) + "\n);"
        if table_description:
            ddl += f" -- {table_description}"
        return ddl

class Schema:
    def __init__(self, db_id: str, tables: List[Table], foreign_keys: List[List[int]], column_names_original: List[List[Any]]):
        self.db_id = db_id
        self.tables = tables
        self.foreign_keys = foreign_keys
        self.column_names_original = column_names_original # Global original column list
        self._table_map = {t.name: t for t in tables}

    def get_table(self, name: str) -> Optional[Table]:
        return self._table_map.get(name)

    def __repr__(self):
        return f"<Schema {self.db_id} (tables={len(self.tables)})>"

    def to_ddl(self) -> str:
        ddls = [t.to_ddl() for t in self.tables]
        
        # Add Foreign Keys
        if self.foreign_keys:
            ddls.append("\n-- Foreign Keys")
            for fk in self.foreign_keys:
                source_idx, target_idx = fk
                # Map global index to table.col
                try:
                    src_table_idx, src_col_name = self.column_names_original[source_idx]
                    tgt_table_idx, tgt_col_name = self.column_names_original[target_idx]
                    
                    # src_table_idx matches self.tables order
                    src_table = self.tables[src_table_idx].original_name # Use original table name
                    tgt_table = self.tables[tgt_table_idx].original_name
                    
                    ddls.append(f"-- {src_table}.{src_col_name} -> {tgt_table}.{tgt_col_name}")
                except IndexError:
                    continue
                    
        return "\n".join(ddls)

def load_tables(json_file_path: str) -> Dict[str, Schema]:
    """
    Loads schemas from the Spider tables.json file.
    Returns a dictionary mapping db_id to Schema objects.
    """
    with open(json_file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    schemas = {}
    for db_data in data:
        db_id = db_data['db_id']
        table_names = db_data['table_names']
        table_names_original = db_data['table_names_original']
        column_names = db_data['column_names']
        column_names_original = db_data['column_names_original']
        column_types = db_data['column_types']
        primary_keys = db_data.get('primary_keys', [])
        foreign_keys = db_data.get('foreign_keys', [])

        # Map PKs to tables
        # ... (same)
        
        tables_cols = [ [] for _ in range(len(table_names)) ]
        tables_cols_orig = [ [] for _ in range(len(table_names)) ]
        tables_types = [ [] for _ in range(len(table_names)) ]
        tables_pks = [ [] for _ in range(len(table_names)) ]

        for col_idx, (t_idx, col_name) in enumerate(column_names):
            if t_idx == -1: continue # * column
            
            tables_cols[t_idx].append(col_name)
            tables_cols_orig[t_idx].append(column_names_original[col_idx][1])
            tables_types[t_idx].append(column_types[col_idx])
            
            if col_idx in primary_keys:
                local_idx = len(tables_cols[t_idx]) - 1
                tables_pks[t_idx].append(local_idx)

        tables = []
        for i, t_name in enumerate(table_names):
             tables.append(Table(t_name, table_names_original[i], tables_cols[i], tables_cols_orig[i], tables_types[i], tables_pks[i]))

        schemas[db_id] = Schema(db_id, tables, foreign_keys, column_names_original)
        
        # We might want to store raw data as well if we are just modifying names in place
        schemas[db_id].raw = db_data

    return schemas

def save_tables(schemas: Dict[str, Schema], output_path: str):
    """
    Saves the list of Schema objects back to a JSON file.
    Note: if we modified the objects, we need to reconstruct the dictionary structure.
    For simple obfuscation, it might be easier to operate on the raw dictionary.
    """
    output_data = []
    for db_id, schema in schemas.items():
        if hasattr(schema, 'raw'):
           output_data.append(schema.raw)
        else:
            # Reconstruct not implemented yet
            pass
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=4)
