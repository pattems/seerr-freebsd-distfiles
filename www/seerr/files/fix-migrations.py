#!/usr/bin/env python3
"""
Fixes broken Seerr SQLite migrations where INSERT...SELECT statements
try to copy columns that don't yet exist in the source table.

Two patterns handled:
1. Empty string placeholder ("") in SELECT
2. Named column that is NEW in this migration - exists in temporary_x
   but not in the old version of the table (found in down() method)

Fix: remove new columns from both INSERT and SELECT lists,
letting DEFAULT values populate them automatically.
"""

import os
import re
import glob
import sys

MIGRATION_DIR = sys.argv[1] if len(sys.argv) > 1 else "/opt/seerr/dist/migration/sqlite/"

def parse_columns(col_str):
    cols = []
    current = ''
    depth = 0
    for ch in col_str:
        if ch == '(':
            depth += 1
            current += ch
        elif ch == ')':
            depth -= 1
            current += ch
        elif ch == ',' and depth == 0:
            cols.append(current.strip())
            current = ''
        else:
            current += ch
    if current.strip():
        cols.append(current.strip())
    return cols

def extract_col_names(col_defs_str):
    """Extract column names from a CREATE TABLE column definition string."""
    cols = set()
    current = ''
    depth = 0
    defs = []
    for ch in col_defs_str:
        if ch == '(':
            depth += 1
            current += ch
        elif ch == ')':
            depth -= 1
            current += ch
        elif ch == ',' and depth == 0:
            defs.append(current.strip())
            current = ''
        else:
            current += ch
    if current.strip():
        defs.append(current.strip())

    for defn in defs:
        upper = defn.upper().lstrip()
        if upper.startswith('CONSTRAINT') or upper.startswith('PRIMARY'):
            continue
        m = re.match(r'"([^"]+)"', defn)
        if m:
            cols.add(f'"{m.group(1)}"')
    return cols

def get_cols_from_create(sql_text, table_name):
    """
    Find CREATE TABLE "table_name" (...) in sql_text and return column names.
    Handles nested parens in DEFAULT values.
    """
    # Find the start of the CREATE TABLE statement
    search = f'CREATE TABLE "{table_name}" ('
    idx = sql_text.find(search)
    if idx == -1:
        search = f"CREATE TABLE \"{table_name}\"("
        idx = sql_text.find(search)
    if idx == -1:
        return set()

    # Find the matching closing paren
    start = sql_text.index('(', idx)
    depth = 0
    for i, ch in enumerate(sql_text[start:]):
        if ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
            if depth == 0:
                col_defs = sql_text[start+1:start+i]
                return extract_col_names(col_defs)
    return set()

def find_new_columns(content, temp_table, src_table):
    """
    Find columns that are in temporary_x (up method) but not in the
    old version of src_table (down method).
    """
    # Split into up and down sections
    up_match = re.search(r'async up\(queryRunner\)\s*\{', content)
    down_match = re.search(r'async down\(queryRunner\)\s*\{', content)

    if not up_match or not down_match:
        return set()

    up_content = content[up_match.start():down_match.start()]
    down_content = content[down_match.start():]

    new_cols = get_cols_from_create(up_content, temp_table)
    old_cols = get_cols_from_create(down_content, src_table)

    if not new_cols or not old_cols:
        return set()

    return new_cols - old_cols

def fix_insert_select(sql, truly_new_cols):
    pattern = re.compile(
        r'INSERT INTO "([^"]+)"\(([^)]+)\)\s*SELECT\s+(.+?)\s+FROM\s+"([^"]+)"',
        re.DOTALL
    )
    match = pattern.search(sql)
    if not match:
        return None

    table = match.group(1)
    insert_cols = parse_columns(match.group(2))
    select_vals = parse_columns(match.group(3))
    src_table = match.group(4)

    if len(insert_cols) != len(select_vals):
        print(f"  WARNING: column count mismatch in INSERT into {table}")
        return None

    bad_indices = set()
    for i, (col, val) in enumerate(zip(insert_cols, select_vals)):
        if val == '""':
            bad_indices.add(i)
        elif col in truly_new_cols and val == col:
            bad_indices.add(i)

    if not bad_indices:
        return None

    new_insert_cols = [c for i, c in enumerate(insert_cols) if i not in bad_indices]
    new_select_vals = [v for i, v in enumerate(select_vals) if i not in bad_indices]
    removed = [insert_cols[i] for i in sorted(bad_indices)]

    new_sql = (
        f'INSERT INTO "{table}"({", ".join(new_insert_cols)}) '
        f'SELECT {", ".join(new_select_vals)} FROM "{src_table}"'
    )

    fixed = sql[:match.start()] + new_sql + sql[match.end():]
    return fixed, removed

def fix_file(filepath):
    with open(filepath, 'r') as f:
        content = f.read()

    original = content
    changes = []

    for m in re.finditer(r'`(INSERT INTO "([^"]+)"\([^)]+\) SELECT .+? FROM "([^"]+)")`', content, re.DOTALL):
        sql = m.group(1)
        dest_table = m.group(2).strip('"')
        src_table = m.group(3).strip('"')

        if not dest_table.startswith('temporary_'):
            continue

        truly_new = find_new_columns(content, dest_table, src_table)
        result = fix_insert_select(sql, truly_new)
        if result:
            fixed_sql, removed = result
            content = content[:m.start(1)] + fixed_sql + content[m.end(1):]
            changes.append(removed)

    if content != original:
        with open(filepath, 'w') as f:
            f.write(content)
        return changes
    return []

def main():
    files = sorted(glob.glob(os.path.join(MIGRATION_DIR, '*.js')))
    total_fixed = 0

    for filepath in files:
        name = os.path.basename(filepath)
        changes = fix_file(filepath)
        if changes:
            print(f"FIXED: {name}")
            for removed_cols in changes:
                print(f"  Removed new column(s): {removed_cols}")
            total_fixed += 1

    print(f"\nDone. Fixed {total_fixed} migration file(s).")

if __name__ == '__main__':
    main()
