from fastapi import FastAPI
from .routers import populations, loci, profiles, evidence, matches

app = FastAPI(title="Privacy-Aware Forensic DNA API")

app.include_router(populations.router)
app.include_router(loci.router)
app.include_router(profiles.router)
app.include_router(evidence.router)
app.include_router(matches.router)

@app.get("/")
def root():
    return {"ok": True, "service": "dna-api"}
