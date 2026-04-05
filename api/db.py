import os
import psycopg

DNA_DB_URI = os.getenv("DNA_DB_URI", "postgresql://dna_admin:dna_pass@localhost:5432/dna_forensics")

def get_conn():
    # returns a context-manager connection object: `with get_conn() as conn:`
    return psycopg.connect(DNA_DB_URI)
