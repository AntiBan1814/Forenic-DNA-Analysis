from fastapi import APIRouter, HTTPException, Query
from ..db import get_conn

router = APIRouter(prefix="/matches", tags=["matches"])

@router.get("/exact/{evidence_id}", summary="Find candidate profiles for an evidence sample")
def exact_match(evidence_id: str, top: int = Query(20, ge=1, le=200)):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("""
           SELECT l.locus, eg.allele1, eg.allele2
           FROM evidence_genotypes eg
           JOIN str_loci l ON l.id = eg.locus_id
           WHERE eg.evidence_id = %s
        """, (evidence_id,))
        ev_loci = cur.fetchall()
        if not ev_loci:
            raise HTTPException(404, "Evidence not found or has no genotypes")

        loci = [r[0] for r in ev_loci]
        # flatten alleles to use in ANY()
        alleles = [a for _, a1, a2 in ev_loci for a in (a1, a2)]

        cur.execute("""
            SELECT p.id, p.sample_id,
                   SUM(
                     CASE WHEN (pg.allele1 = ANY(%s) OR pg.allele2 = ANY(%s)) THEN 1 ELSE 0 END
                   ) AS matched_loci,
                   COUNT(*) AS total_loci
            FROM profiles p
            JOIN profile_genotypes pg ON pg.profile_id = p.id
            JOIN str_loci l ON l.id = pg.locus_id
            WHERE l.locus = ANY(%s)
            GROUP BY p.id, p.sample_id
            ORDER BY matched_loci DESC, p.sample_id
            LIMIT %s
        """, (alleles, alleles, loci, top))
        rows = []
        for r in cur.fetchall():
            rows.append({"profile_id": r[0], "sample_id": r[1], "matched_loci": int(r[2]), "total_loci": int(r[3])})
        return {"evidence_id": evidence_id, "candidates": rows}
