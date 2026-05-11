"""
gateway_patch.py
================
Lines to ADD to final_project/gateway/main.py to support the dashboard.

Add the imports near the top (with existing imports):

    from fastapi.responses import FileResponse, JSONResponse

Then add these two routes anywhere after the existing routes (e.g. at the end of the file):
"""

# ── Paste these two routes into gateway/main.py ───────────────────────────────

_REPO_ROOT = Path(__file__).parent.parent   # final_project/

@app.get("/swarm/state")
async def swarm_state():
    """Return the swarm agent state JSON for the dashboard."""
    path = _REPO_ROOT / "swarm" / "state.json"
    if not path.exists():
        raise HTTPException(404, "swarm/state.json not found")
    return JSONResponse(content=json.loads(path.read_text()))


@app.get("/dashboard", include_in_schema=False)
async def dashboard():
    """Serve the monitoring dashboard HTML."""
    path = _REPO_ROOT / "dashboard" / "index.html"
    if not path.exists():
        raise HTTPException(404, "dashboard/index.html not found")
    return FileResponse(str(path), media_type="text/html")


# ── Summary of changes needed in gateway/main.py ─────────────────────────────
#
# 1. Add to imports (line ~40, with existing fastapi imports):
#       from fastapi.responses import FileResponse, JSONResponse
#
# 2. Add _REPO_ROOT near the existing _here definition (line ~58):
#       _REPO_ROOT = _here.parent   # points to final_project/
#
# 3. Paste the two routes above into main.py (anywhere after app = FastAPI(...))
#
# After patching, restart the gateway:
#       uvicorn gateway.main:app --host 127.0.0.1 --port 8080 --reload
#
# Then open:  http://localhost:8080/dashboard
# ─────────────────────────────────────────────────────────────────────────────
