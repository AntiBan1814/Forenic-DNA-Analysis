from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import List, Optional, Any, Dict
from ..db import get_conn
import json, uuid, datetime

router = APIRouter(prefix="/evidence", tags=["evidence"])

# -------------------------------
# Data Models
# -------------------------------
class GenotypeIn(BaseModel):
    locus: str
    allele1: str
    allele2: str

class EvidenceIn(BaseModel):
    sample_id: Optional[str] = None
    population: Optional[str] = None
    notes: Optional[str] = None
    genotypes: List[GenotypeIn]

# -------------------------------
# POST: Submit new evidence
# -------------------------------
@router.post("", summary="Submit evidence sample with genotypes")
def submit_evidence(body: EvidenceIn):
    evidence_id = str(uuid.uuid4())

    metadata = {
        "sample_id": body.sample_id,
        "population": body.population,
        "notes": body.notes,
        "genotypes": [g.dict() for g in body.genotypes],
        "submitted_at": datetime.datetime.utcnow().isoformat()
    }

    with get_conn() as conn, conn.cursor() as cur:
        # Insert evidence
        cur.execute("""
            INSERT INTO evidence (id, evidence_code, submitted_by, metadata)
            VALUES (%s, %s, NULL, %s)
        """, (evidence_id, body.sample_id or evidence_id, json.dumps(metadata)))

        # Insert genotypes
        for g in body.genotypes:
            cur.execute("""
                INSERT INTO evidence_genotypes (evidence_id, locus_id, allele1, allele2)
                SELECT %s, l.id, %s, %s FROM str_loci l WHERE l.locus = %s
            """, (evidence_id, g.allele1, g.allele2, g.locus))

        conn.commit()

    return {"evidence_id": evidence_id, "status": "stored"}

# -------------------------------
# GET: List recent evidence
# -------------------------------
@router.get("", summary="List recent evidence")
def list_evidence(limit: int = Query(10, ge=1, le=100), offset: int = 0):
    """Return recent evidence entries."""
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("""
            SELECT id, evidence_code, received_at, metadata
            FROM evidence
            ORDER BY received_at DESC
            LIMIT %s OFFSET %s
        """, (limit, offset))
        rows = cur.fetchall()

        results = []
        for row in rows:
            results.append({
                "id": str(row[0]),
                "evidence_code": row[1],
                "received_at": row[2].isoformat() if row[2] else None,
                "metadata": row[3] if isinstance(row[3], dict)
                else (json.loads(row[3]) if row[3] else None)
            })

        return {"count": len(results), "items": results}

# -------------------------------
# GET: Single evidence by ID
# -------------------------------
@router.get("/{evidence_id}", summary="Get single evidence record with genotypes")
def get_evidence(evidence_id: str):
    """Return one evidence record and its genotypes."""
    with get_conn() as conn, conn.cursor() as cur:
        # Fetch main evidence info
        cur.execute("""
            SELECT id, evidence_code, submitted_by, received_at, metadata
            FROM evidence
            WHERE id = %s
        """, (evidence_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Evidence not found")

        evidence = {
            "id": str(row[0]),
            "evidence_code": row[1],
            "submitted_by": str(row[2]) if row[2] else None,
            "received_at": row[3].isoformat() if row[3] else None,
            "metadata": row[4] if isinstance(row[4], dict)
            else (json.loads(row[4]) if row[4] else None)
        }

        # Fetch genotype details
        cur.execute("""
            SELECT l.locus, eg.allele1, eg.allele2
            FROM evidence_genotypes eg
            JOIN str_loci l ON eg.locus_id = l.id
            WHERE eg.evidence_id = %s
            ORDER BY l.locus
        """, (evidence_id,))
        genos = [{"locus": r[0], "allele1": r[1], "allele2": r[2]} for r in cur.fetchall()]
        evidence["genotypes"] = genos

        return evidence

# -------------------------------
# GET: Stored matches for an evidence
# -------------------------------
@router.get("/{evidence_id}/matches", summary="Get stored matches for an evidence")
def get_evidence_matches(evidence_id: str):
    """Return rows from evidence_matches for a given evidence id."""
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("""
            SELECT id, profile_id, score, matched_at
            FROM evidence_matches
            WHERE evidence_id = %s
            ORDER BY score DESC NULLS LAST
        """, (evidence_id,))
        rows = cur.fetchall()

        items = []
        for r in rows:
            items.append({
                "id": str(r[0]),
                "profile_id": str(r[1]) if r[1] else None,
                "score": float(r[2]) if r[2] is not None else None,
                "matched_at": r[3].isoformat() if r[3] else None
            })

        return {"count": len(items), "items": items}

