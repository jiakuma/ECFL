"""Stable public references, independent from hospital identifiers and filenames."""
def install_number(c, table, column, prefix, digits):
    # Local PKs are immutable. Use a reserved namespace for non-numeric site names.
    site = """CASE WHEN org GLOB 'H[0-9][0-9]' THEN '0'||substr(org,2)
              ELSE 'X'||hex(org) END"""
    day = "replace(substr(created,1,10),'-','')||'-'||" if prefix=='B' else ''
    c.execute(f"""ALTER TABLE {table} ADD COLUMN {column} TEXT GENERATED ALWAYS AS
        ('{prefix}-'||({site})||'-'||{day}printf('%0{digits}d',id)) VIRTUAL""")
    c.execute(f'CREATE UNIQUE INDEX {table}_number ON {table}({column})')
