"""
Euler Gateway Service
=====================
The single enforced path from agents to Euler.

SSH model: reuses the existing ControlMaster socket established when the user
runs `ssh euler`. The gateway does NOT manage its own SSH credentials.
Euler requires 2FA that only the user can complete.

If the ControlMaster socket is dead (session timed out), the gateway returns
HTTP 503 with {"error": "euler_disconnected"} so agents can surface a clear
message asking the user to re-authenticate.

Run as a host process (not in Docker) so it shares the user's SSH socket:
    cd gateway
    pip install -r requirements.txt
    uvicorn main:app --host 127.0.0.1 --port 8080

Safety constraints (hard limits):
  MAX_CONCURRENT_JOBS  = 5   (global, all agents)
  MAX_JOB_TIME         = 30 min
  PARTITION            = instruction only
  GPU_PER_JOB          = 1
"""

import asyncio
import hashlib
import json
import logging
import os
import re
import sqlite3
import time
import uuid
import getpass
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, BackgroundTasks, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, field_validator

# ---------------------------------------------------------------------------
# Configuration — all paths relative to the user's environment
# ---------------------------------------------------------------------------

EULER_HOST        = "euler"                        # SSH alias from ~/.ssh/config
EULER_USER        = os.environ.get("EULER_USER", getpass.getuser())
EULER_WORKDIR     = f"/srv/home/{EULER_USER}/openems_cuda_project/agents"

MAX_CONCURRENT_JOBS = int(os.environ.get("MAX_CONCURRENT_JOBS", "5"))
MAX_JOB_TIME        = "00:30:00"
PARTITION           = os.environ.get("SLURM_PARTITION", "instruction")
GPU_PER_JOB         = 1
HOME_WARN_GB        = 50.0
HOME_BLOCK_GB       = 60.0

_here      = Path(__file__).parent
_repo_root = _here.parent           # 
DB_PATH    = _here / "gateway.db"
LOG_PATH   = _here / "gateway.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_PATH, mode="a"),
    ],
)
log = logging.getLogger("gateway")

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id           TEXT PRIMARY KEY,
                agent_id     TEXT NOT NULL,
                slurm_id     TEXT,
                status       TEXT NOT NULL DEFAULT 'pending',
                script_hash  TEXT,
                submitted_at TEXT,
                started_at   TEXT,
                finished_at  TEXT,
                node         TEXT,
                exit_code    INTEGER,
                output_path  TEXT,
                notes        TEXT
            )
        """)
        conn.commit()

# ---------------------------------------------------------------------------
# SSH helpers — use existing ControlMaster, no dedicated key
# ---------------------------------------------------------------------------

async def euler_check_connection() -> bool:
    """Return True if the SSH ControlMaster socket to Euler is alive."""
    proc = await asyncio.create_subprocess_exec(
        "ssh", "-O", "check", EULER_HOST,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    await proc.wait()
    return proc.returncode == 0


def _euler_disconnected():
    """Raise a clear 503 telling the agent to ask the user to re-authenticate."""
    raise HTTPException(
        503,
        detail={
            "error": "euler_disconnected",
            "message": (
                "SSH connection to Euler has timed out. "
                "Ask the user to run `ssh euler` in a terminal to re-establish "
                "the ControlMaster session, then retry."
            ),
        }
    )


async def euler_run(cmd: str, timeout: int = 30) -> tuple[int, str, str]:
    """Run a command on Euler via the existing SSH ControlMaster."""
    if not await euler_check_connection():
        _euler_disconnected()

    proc = await asyncio.create_subprocess_exec(
        "ssh", EULER_HOST, cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        raise HTTPException(504, f"SSH command timed out ({timeout}s): {cmd[:80]}")
    return proc.returncode, stdout.decode(), stderr.decode()


async def euler_scp_to(local_path: str, remote_path: str, timeout: int = 60):
    """SCP a file to Euler using the existing ControlMaster."""
    if not await euler_check_connection():
        _euler_disconnected()

    # -o ControlPath reuses the existing master socket
    proc = await asyncio.create_subprocess_exec(
        "scp",
        "-o", "ControlPath=~/.ssh/sockets/%r@%h-%p",
        local_path, f"{EULER_HOST}:{remote_path}",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        _, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        raise HTTPException(504, "SCP upload timed out")
    if proc.returncode != 0:
        raise HTTPException(502, f"SCP failed: {stderr.decode()}")

# ---------------------------------------------------------------------------
# Safety validators
# ---------------------------------------------------------------------------

_MAX_JOB_SECONDS = sum(
    int(p) * s for p, s in zip(MAX_JOB_TIME.split(":"), [3600, 60, 1])
)


def validate_script(script: str, requested_time: str) -> str:
    """
    Validate and sanitize a Slurm script for gateway policy.
    Injects enforced directives (partition, time, gpu), strips conflicting ones.
    Raises HTTPException on policy violations.
    """
    # Block partitions not matching the configured PARTITION
    if re.search(r"#SBATCH\s+--partition=(?!" + re.escape(PARTITION) + ")", script):
        raise HTTPException(400, f"Policy: only '{PARTITION}' partition allowed")

    # Check requested time
    parts = requested_time.split(":")
    req_seconds = int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    if req_seconds > _MAX_JOB_SECONDS:
        raise HTTPException(
            400,
            f"Policy: requested time {requested_time} exceeds max {MAX_JOB_TIME}"
        )

    # Block multi-GPU requests
    for g in re.findall(r"--gres=gpu[^\s]*:(\d+)", script):
        if int(g) > GPU_PER_JOB:
            raise HTTPException(400, f"Policy: max {GPU_PER_JOB} GPU per job")

    # Block interactive sessions
    if re.search(r"\bsrun\b", script):
        raise HTTPException(400, "Policy: srun not allowed — sbatch scripts only")

    # Rebuild script with gateway-enforced directives
    lines = script.splitlines()
    shebang = lines[0] if lines[0].startswith("#!") else "#!/bin/bash"
    sbatch_lines = [
        l for l in lines
        if l.startswith("#SBATCH") and not re.search(r"--partition|--time|--gres=gpu|--output", l)
    ]
    body_lines = [
        l for l in lines
        if not l.startswith("#SBATCH") and not l.startswith("#!")
    ]
    return "\n".join([shebang,
        f"#SBATCH --partition={PARTITION}",
        f"#SBATCH --time={requested_time}",
        f"#SBATCH --gres=gpu:rtx4000ada:{GPU_PER_JOB}",
    ] + sbatch_lines + body_lines)


async def check_concurrent_limit():
    with get_db() as conn:
        n = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE status IN ('pending','running')"
        ).fetchone()[0]
    if n >= MAX_CONCURRENT_JOBS:
        raise HTTPException(429, detail={
            "error": "at_job_limit",
            "active": n,
            "max": MAX_CONCURRENT_JOBS,
            "retry_after": 60,
        })


async def check_home_usage():
    rc, out, _ = await euler_run("du -sb ~/ 2>/dev/null | awk '{print $1}'", timeout=15)
    if rc == 0 and out.strip().isdigit():
        gb = int(out.strip()) / 1e9
        if gb > HOME_BLOCK_GB:
            raise HTTPException(507, f"Euler home at {gb:.1f} GB — clean up before submitting")
        if gb > HOME_WARN_GB:
            log.warning(f"Euler home at {gb:.1f} GB — approaching {HOME_BLOCK_GB} GB limit")

# ---------------------------------------------------------------------------
# Background: poll Euler for job completion
# ---------------------------------------------------------------------------

async def poll_loop():
    while True:
        await asyncio.sleep(30)
        try:
            if not await euler_check_connection():
                log.warning("poll_loop: Euler SSH disconnected — skipping poll")
                continue

            with get_db() as conn:
                active = conn.execute(
                    "SELECT id, slurm_id, agent_id FROM jobs WHERE status IN ('pending','running')"
                ).fetchall()

            if not active:
                continue

            ids = ",".join(r["slurm_id"] for r in active if r["slurm_id"])
            if not ids:
                continue

            rc, out, _ = await euler_run(
                f"sacct -j {ids} --format=JobID,State,NodeList,ExitCode --noheader --parsable2",
                timeout=20,
            )
            if rc != 0:
                continue

            updates = {}
            for line in out.strip().splitlines():
                parts = line.split("|")
                if len(parts) < 4 or "." in parts[0]:
                    continue
                updates[parts[0]] = (parts[1], parts[2], parts[3])

            with get_db() as conn:
                for row in active:
                    if not row["slurm_id"] or row["slurm_id"] not in updates:
                        continue
                    state, node, exitcode = updates[row["slurm_id"]]
                    now = datetime.now(timezone.utc).isoformat()
                    if state in ("RUNNING", "COMPLETING"):
                        conn.execute(
                            "UPDATE jobs SET status='running', node=?, started_at=COALESCE(started_at,?) WHERE id=?",
                            (node, now, row["id"])
                        )
                    elif state in ("COMPLETED", "FAILED", "CANCELLED", "TIMEOUT", "OUT_OF_MEMORY"):
                        ec = int(exitcode.split(":")[0]) if exitcode else -1
                        conn.execute(
                            "UPDATE jobs SET status='finished', node=?, exit_code=?, finished_at=? WHERE id=?",
                            (node, ec, now, row["id"])
                        )
                        log.info(f"Job {row['id']} slurm={row['slurm_id']} state={state} ec={ec}")
                conn.commit()

        except HTTPException:
            pass  # euler_disconnected — expected, already logged
        except Exception as e:
            log.error(f"poll_loop: {e}")

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    log.info(f"Euler Gateway starting — DB: {DB_PATH}")
    asyncio.create_task(poll_loop())
    yield
    log.info("Euler Gateway shutting down")

app = FastAPI(title="Euler Gateway", lifespan=lifespan)

# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class JobSubmitRequest(BaseModel):
    agent_id: str
    script: str
    max_time: str = "00:10:00"
    notes: Optional[str] = None

    @field_validator("agent_id")
    @classmethod
    def validate_agent_id(cls, v):
        if not re.match(r"^[a-z0-9_-]{3,32}$", v):
            raise ValueError("agent_id: 3-32 lowercase alphanumeric/dash/underscore")
        return v

    @field_validator("max_time")
    @classmethod
    def validate_time(cls, v):
        if not re.match(r"^\d{2}:\d{2}:\d{2}$", v):
            raise ValueError("max_time must be HH:MM:SS")
        return v

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/health")
async def health():
    """Is the gateway running and can it reach Euler?"""
    connected = await euler_check_connection()
    return {
        "gateway": "ok",
        "euler_connected": connected,
        "message": None if connected else (
            "SSH session to Euler is down. Run `ssh euler` to re-authenticate."
        ),
    }


@app.get("/status")
async def status():
    connected = await euler_check_connection()
    with get_db() as conn:
        rows = conn.execute(
            "SELECT agent_id, status, COUNT(*) as n FROM jobs GROUP BY agent_id, status"
        ).fetchall()
    by_agent: dict = {}
    total_active = 0
    for r in rows:
        by_agent.setdefault(r["agent_id"], {})[r["status"]] = r["n"]
        if r["status"] in ("pending", "running"):
            total_active += r["n"]
    return {
        "euler_connected": connected,
        "active_jobs": total_active,
        "max_concurrent": MAX_CONCURRENT_JOBS,
        "slots_free": MAX_CONCURRENT_JOBS - total_active,
        "partition": PARTITION,
        "max_job_time": MAX_JOB_TIME,
        "by_agent": by_agent,
    }


@app.post("/jobs")
async def submit_job(req: JobSubmitRequest):
    await check_concurrent_limit()
    await check_home_usage()

    validated = validate_script(req.script, req.max_time)
    job_id = uuid.uuid4().hex[:12]
    agent_dir = f"{EULER_WORKDIR}/{req.agent_id}"
    output_path = f"{agent_dir}/job_{job_id}.out"

    # Inject namespaced output path
    validated = validated.replace(
        "#!/bin/bash",
        f"#!/bin/bash\n#SBATCH --output={output_path}",
        1,
    )

    # Create agent workspace and upload script
    rc, _, err = await euler_run(f"mkdir -p {agent_dir}", timeout=15)
    if rc != 0:
        raise HTTPException(502, f"Failed to create agent workspace: {err}")

    remote_script = f"{agent_dir}/job_{job_id}.slurm"
    tmp = Path(f"/tmp/gw_{job_id}.slurm")
    tmp.write_text(validated)
    await euler_scp_to(str(tmp), remote_script)
    tmp.unlink(missing_ok=True)

    rc, out, err = await euler_run(f"sbatch {remote_script}", timeout=20)
    if rc != 0:
        raise HTTPException(502, f"sbatch failed: {err.strip()}")

    m = re.search(r"Submitted batch job (\d+)", out)
    slurm_id = m.group(1) if m else None
    submitted_at = datetime.now(timezone.utc).isoformat()

    with get_db() as conn:
        conn.execute(
            """INSERT INTO jobs (id, agent_id, slurm_id, status, script_hash,
               submitted_at, output_path, notes)
               VALUES (?, ?, ?, 'pending', ?, ?, ?, ?)""",
            (job_id, req.agent_id, slurm_id,
             hashlib.sha256(validated.encode()).hexdigest()[:16],
             submitted_at, output_path, req.notes)
        )
        conn.commit()

    log.info(f"Submitted job {job_id} for agent {req.agent_id}: slurm={slurm_id}")
    return {"id": job_id, "slurm_id": slurm_id, "status": "pending",
            "submitted_at": submitted_at}


@app.get("/jobs/{job_id}")
async def get_job(job_id: str):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not row:
        raise HTTPException(404, f"Job {job_id} not found")
    return dict(row)


@app.get("/jobs/{job_id}/output")
async def get_job_output(job_id: str):
    with get_db() as conn:
        row = conn.execute(
            "SELECT status, output_path, slurm_id, exit_code FROM jobs WHERE id=?",
            (job_id,)
        ).fetchone()
    if not row:
        raise HTTPException(404, f"Job {job_id} not found")
    if row["status"] != "finished":
        raise HTTPException(409, f"Job not finished (status={row['status']})")
    rc, out, err = await euler_run(f"cat {row['output_path']} 2>/dev/null", timeout=20)
    if rc != 0:
        raise HTTPException(502, f"Could not retrieve output: {err}")
    return {"job_id": job_id, "slurm_id": row["slurm_id"],
            "exit_code": row["exit_code"], "stdout": out}


@app.get("/agents/{agent_id}/jobs")
async def get_agent_jobs(agent_id: str, status: Optional[str] = None):
    with get_db() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM jobs WHERE agent_id=? AND status=? ORDER BY submitted_at DESC",
                (agent_id, status)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM jobs WHERE agent_id=? ORDER BY submitted_at DESC",
                (agent_id,)
            ).fetchall()
    return [dict(r) for r in rows]


@app.delete("/jobs/{job_id}")
async def cancel_job(job_id: str):
    """Cancel a pending or running job via scancel, then mark it cancelled in DB."""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not row:
        raise HTTPException(404, f"Job {job_id} not found")
    if row["status"] not in ("pending", "running"):
        raise HTTPException(409, f"Job {job_id} is already {row['status']}")
    if row["slurm_id"]:
        rc, _, err = await euler_run(f"scancel {row['slurm_id']}", timeout=15)
        if rc != 0:
            log.warning(f"scancel {row['slurm_id']} failed: {err.strip()} (continuing anyway)")
    with get_db() as conn:
        conn.execute(
            "UPDATE jobs SET status='finished', exit_code=-99, finished_at=? WHERE id=?",
            (datetime.now(timezone.utc).isoformat(), job_id)
        )
        conn.commit()
    log.info(f"Cancelled job {job_id} slurm={row['slurm_id']}")
    return {"job_id": job_id, "slurm_id": row["slurm_id"], "status": "cancelled"}


@app.delete("/agents/{agent_id}/workspace")
async def cleanup_agent(agent_id: str):
    with get_db() as conn:
        n = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE agent_id=? AND status IN ('pending','running')",
            (agent_id,)
        ).fetchone()[0]
    if n > 0:
        raise HTTPException(409, f"Agent {agent_id} has {n} active jobs — wait for completion")
    rc, _, err = await euler_run(f"rm -rf {EULER_WORKDIR}/{agent_id}", timeout=30)
    if rc != 0:
        raise HTTPException(502, f"Cleanup failed: {err}")
    log.info(f"Cleaned up Euler workspace for agent {agent_id}")
    return {"deleted": f"{EULER_WORKDIR}/{agent_id}"}


@app.post("/agents/{agent_id}/source")
async def upload_source(agent_id: str, file: UploadFile):
    """
    Upload a source file to the agent's workspace on Euler.
    Agents use this to push their modified engine_cuda.cu before submitting a job.

    Example (from client.py or raw HTTP):
        POST /agents/a1b2c3/source
        Content-Type: multipart/form-data
        file: engine_cuda.cu (binary content)

    The file is saved as {EULER_WORKDIR}/{agent_id}/{filename}.
    The Slurm job then copies it into the openEMS source tree before building.
    """
    if not re.match(r"^[a-z0-9_-]{3,32}$", agent_id):
        raise HTTPException(400, "Invalid agent_id")

    # Restrict to source files only (no binaries or scripts)
    allowed_extensions = {".cu", ".cpp", ".h", ".hpp", ".c"}
    suffix = Path(file.filename).suffix if file.filename else ""
    if suffix not in allowed_extensions:
        raise HTTPException(400, f"Only {allowed_extensions} files allowed; got '{suffix}'")

    content = await file.read()
    if len(content) > 2 * 1024 * 1024:  # 2 MB max
        raise HTTPException(413, "File too large (max 2 MB)")

    agent_dir = f"{EULER_WORKDIR}/{agent_id}"
    remote_path = f"{agent_dir}/{file.filename}"

    # Ensure agent workspace exists on Euler
    rc, _, err = await euler_run(f"mkdir -p {agent_dir}", timeout=15)
    if rc != 0:
        raise HTTPException(502, f"Failed to create agent workspace: {err}")

    # Write locally and SCP to Euler
    tmp = Path(f"/tmp/gw_src_{agent_id}_{file.filename}")
    tmp.write_bytes(content)
    try:
        await euler_scp_to(str(tmp), remote_path)
    finally:
        tmp.unlink(missing_ok=True)

    log.info(f"Uploaded {file.filename} ({len(content)} bytes) for agent {agent_id}")
    return {
        "agent_id": agent_id,
        "filename": file.filename,
        "bytes": len(content),
        "remote_path": remote_path,
    }


class PatchRequest(BaseModel):
    """Place a file at an exact Euler path via SCP — no code runs on the login node."""
    remote_path: str
    content: str   # UTF-8 text content

    @field_validator("remote_path")
    @classmethod
    def validate_remote_path(cls, v):
        # Must be an absolute path under the user's home dir; no shell metacharacters
        if not v.startswith(f"/srv/home/{EULER_USER}/"):
            raise ValueError(f"remote_path must be under /srv/home/{EULER_USER}/")
        if any(c in v for c in (";", "&", "|", "$", "`", "\n", "\r")):
            raise ValueError("remote_path contains disallowed characters")
        return v


@app.post("/euler/patch")
async def euler_patch(req: PatchRequest):
    """
    Place a text file at an exact path on Euler via SCP.
    Use for one-time setup patches to openEMS source files.

    The gateway SCPs the file — no code executes on the Euler login node.
    Restricted to paths under /srv/home/{EULER_USER}/.

    Example:
        POST /euler/patch
        {"remote_path": "/srv/home/$USER/repos/.../dispatcher.h", "content": "..."}
    """
    content_bytes = req.content.encode("utf-8")
    if len(content_bytes) > 2 * 1024 * 1024:
        raise HTTPException(413, "Content too large (max 2 MB)")

    # Ensure parent directory exists (mkdir -p is login-node safe)
    parent = str(Path(req.remote_path).parent)
    rc, _, err = await euler_run(f"mkdir -p {parent}", timeout=15)
    if rc != 0:
        raise HTTPException(502, f"Failed to create parent dir: {err}")

    tmp = Path(f"/tmp/gw_patch_{abs(hash(req.remote_path))}.tmp")
    tmp.write_bytes(content_bytes)
    try:
        await euler_scp_to(str(tmp), req.remote_path)
    finally:
        tmp.unlink(missing_ok=True)

    log.info(f"Patched {req.remote_path} ({len(content_bytes)} bytes)")
    return {"remote_path": req.remote_path, "bytes": len(content_bytes)}


# ── Dashboard endpoints ──────────────────────────────────────────────────────

@app.get("/swarm/state")
async def swarm_state():
    """Return agent swarm state JSON for the dashboard."""
    path = _repo_root / "swarm" / "state.json"
    if not path.exists():
        raise HTTPException(404, "swarm/state.json not found")
    return JSONResponse(content=json.loads(path.read_text()))


@app.get("/dashboard", include_in_schema=False)
async def dashboard():
    """Serve the monitoring dashboard HTML."""
    path = _repo_root / "dashboard" / "index.html"
    if not path.exists():
        raise HTTPException(404, "dashboard/index.html not found")
    return FileResponse(str(path), media_type="text/html")
