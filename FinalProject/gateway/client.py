"""
Euler Gateway Client
====================
Thin synchronous wrapper for agent code to submit and track Slurm jobs
through the gateway without writing raw HTTP calls.

Usage inside an agent:
    from gateway.client import GatewayClient

    gw = GatewayClient(agent_id="a1b2c3")
    job = gw.submit(script_text, max_time="00:10:00", notes="attempt 1 naive")
    result = gw.wait(job["id"])   # blocks until done
    output = gw.output(job["id"])
    print(output["stdout"])
"""

import time
import urllib.request
import urllib.error
import json
import os
from typing import Optional


GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://localhost:8080")


class GatewayError(Exception):
    def __init__(self, status: int, detail: str):
        self.status = status
        self.detail = detail
        super().__init__(f"Gateway error {status}: {detail}")


class RateLimitError(GatewayError):
    def __init__(self, retry_after: int):
        self.retry_after = retry_after
        super().__init__(429, f"At job limit — retry after {retry_after}s")


class EulerDisconnectedError(GatewayError):
    """
    Raised when the SSH ControlMaster to Euler has timed out.
    The agent MUST surface this to the user — only the user can re-authenticate
    (Euler requires 2FA). After the user runs `ssh euler`, retry the operation.
    """
    USER_MESSAGE = (
        "\n*** EULER SSH SESSION EXPIRED ***\n"
        "Euler requires two-factor authentication that only the user can complete.\n"
        "Please ask the user to open a terminal and run:\n\n"
        "    ssh euler\n\n"
        "Once authenticated, this operation will succeed on retry.\n"
    )
    def __init__(self):
        super().__init__(503, self.USER_MESSAGE)


def _upload(path: str, file_path: str, timeout: int = 60) -> dict:
    """Multipart file upload to the gateway."""
    url = f"{GATEWAY_URL}{path}"
    filename = os.path.basename(file_path)
    boundary = "GatewayUploadBoundary"
    with open(file_path, "rb") as f:
        file_data = f.read()
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: application/octet-stream\r\n\r\n"
    ).encode() + file_data + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        url, data=body, method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            detail = json.loads(raw)
        except Exception:
            detail = raw
        if e.code == 503:
            err = detail.get("error", "") if isinstance(detail, dict) else ""
            if err == "euler_disconnected":
                raise EulerDisconnectedError()
        raise GatewayError(e.code, str(detail))


def _request(method: str, path: str, body: Optional[dict] = None, timeout: int = 30) -> dict:
    url = f"{GATEWAY_URL}{path}"
    data = json.dumps(body).encode() if body else None
    headers = {"Content-Type": "application/json"} if data else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        try:
            detail = json.loads(body)
        except Exception:
            detail = body
        if e.code == 429:
            retry = detail.get("retry_after", 60) if isinstance(detail, dict) else 60
            raise RateLimitError(retry)
        if e.code == 503:
            err = detail.get("error", "") if isinstance(detail, dict) else ""
            if err == "euler_disconnected":
                raise EulerDisconnectedError()
        raise GatewayError(e.code, str(detail))


class GatewayClient:
    def __init__(self, agent_id: str, gateway_url: Optional[str] = None):
        self.agent_id = agent_id
        self.url = gateway_url or GATEWAY_URL

    def status(self) -> dict:
        """Global gateway status: active jobs, slots free."""
        return _request("GET", "/status")

    def wait_for_slot(self, poll_interval: int = 90, timeout: int = 7200) -> None:
        """Block (Python sleep) until a job slot is free. No API turns consumed."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                st = self.status()
                if st.get("slots_free", 0) > 0:
                    return
                print(f"[gateway] Queue full ({st.get('active_jobs')}/{st.get('max_concurrent')}), "
                      f"waiting {poll_interval}s for a slot...", flush=True)
            except Exception as e:
                print(f"[gateway] status check failed: {e}, retrying in {poll_interval}s", flush=True)
            time.sleep(poll_interval)
        raise TimeoutError(f"No Slurm slot freed within {timeout}s")

    def submit(
        self,
        script: str,
        max_time: str = "00:10:00",
        notes: Optional[str] = None,
        retry_on_limit: bool = True,
        retry_wait: int = 90,
        wait_for_slot: bool = False,
        slot_timeout: int = 7200,
    ) -> dict:
        """
        Submit a Slurm job. Returns job record with 'id' field.
        If wait_for_slot=True, blocks (Python sleep) until a slot opens — no Claude API turns burned.
        If retry_on_limit=True (legacy), retries once after 90s if at capacity.
        """
        if wait_for_slot:
            self.wait_for_slot(poll_interval=retry_wait, timeout=slot_timeout)
        payload = {
            "agent_id": self.agent_id,
            "script": script,
            "max_time": max_time,
            "notes": notes,
        }
        try:
            return _request("POST", "/jobs", body=payload)
        except RateLimitError as e:
            if not retry_on_limit:
                raise
            wait = max(e.retry_after, retry_wait)
            print(f"[gateway] At job limit — waiting {wait}s before retry")
            time.sleep(wait)
            return _request("POST", "/jobs", body=payload)

    def get_job(self, job_id: str) -> dict:
        return _request("GET", f"/jobs/{job_id}")

    def output(self, job_id: str) -> dict:
        """Retrieve stdout + exit_code of a finished job."""
        return _request("GET", f"/jobs/{job_id}/output")

    def my_jobs(self, status: Optional[str] = None) -> list:
        path = f"/agents/{self.agent_id}/jobs"
        if status:
            path += f"?status={status}"
        return _request("GET", path)

    def wait(
        self,
        job_id: str,
        poll_interval: int = 20,
        timeout: int = 2400,
        verbose: bool = True,
    ) -> dict:
        """
        Block until a job finishes. Returns the job record.
        Raises TimeoutError if timeout (seconds) is exceeded.
        """
        deadline = time.time() + timeout
        while time.time() < deadline:
            job = self.get_job(job_id)
            if verbose:
                print(f"[gateway] job {job_id}: status={job['status']} node={job.get('node')}")
            if job["status"] == "finished":
                return job
            if job["status"] in ("failed", "cancelled"):
                raise GatewayError(0, f"Job {job_id} ended with status={job['status']}")
            time.sleep(poll_interval)
        raise TimeoutError(f"Job {job_id} did not finish within {timeout}s")

    def submit_and_wait(
        self,
        script: str,
        max_time: str = "00:10:00",
        notes: Optional[str] = None,
        verbose: bool = True,
        wait_for_slot: bool = True,
        slot_timeout: int = 7200,
    ) -> tuple[dict, dict]:
        """
        Convenience: submit, wait, return (job_record, output).
        wait_for_slot=True (default): blocks in Python until a Slurm slot opens.
        This prevents the Claude agent from burning API turns polling gateway_status.
        Raises GatewayError if job exits non-zero.
        """
        job = self.submit(script, max_time=max_time, notes=notes,
                          wait_for_slot=wait_for_slot, slot_timeout=slot_timeout)
        if verbose:
            print(f"[gateway] submitted job {job['id']} (slurm {job.get('slurm_id')})")
        finished = self.wait(job["id"], verbose=verbose)
        out = self.output(job["id"])
        if out["exit_code"] != 0:
            raise GatewayError(
                out["exit_code"],
                f"Job {job['id']} exited {out['exit_code']}:\n{out['stdout'][-2000:]}"
            )
        return finished, out

    def patch_euler_file(self, remote_path: str, content: str) -> dict:
        """
        Place a text file at an exact Euler path via SCP (no login-node code execution).
        Use for one-time setup patches to openEMS source files.

        remote_path must be under /srv/home/{EULER_USER}/.
        """
        return _request("POST", "/euler/patch", body={
            "remote_path": remote_path,
            "content": content,
        })

    def upload_source(self, local_path: str) -> dict:
        """
        Upload a source file (e.g. engine_cuda.cu) to this agent's Euler workspace.
        Must be called before submit() so the Slurm job can find the file.

        Example:
            gw.upload_source("openems_cuda/engine_cuda.cu")
            job, out = gw.submit_and_wait(slurm_script)
        """
        return _upload(f"/agents/{self.agent_id}/source", local_path)

    def cleanup(self):
        """Remove this agent's Euler workspace after retirement."""
        return _request("DELETE", f"/agents/{self.agent_id}/workspace")
