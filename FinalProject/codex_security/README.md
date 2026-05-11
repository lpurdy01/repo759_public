# Codex Euler Security Boundary

This folder defines the proposed Codex-side equivalent of the Claude Code
boundary in `.claude/settings.json`.

## Boundary

Codex subagents may:

- Read and edit local repo files within the workspace-write sandbox.
- Use `curl http://localhost:8080/...` to talk to the Euler gateway.
- Upload source and submit Slurm scripts through gateway endpoints.

Codex subagents must not:

- Run `ssh`, `scp`, `sftp`, or `rsync` directly.
- Run Slurm commands directly (`sbatch`, `srun`, `squeue`, `sacct`, `scancel`).
- Run `git push`.

The gateway remains the enforced Euler boundary. It reuses the user's existing
SSH ControlMaster session, returns a clear `euler_disconnected` error when the
session expires, and enforces the project limits for partition, wall time, GPU
count, concurrent jobs, upload type/size, and Euler home usage.

## Files

- `euler_boundary.rules`: Codex execpolicy rules that deny direct Euler and
  publish commands. Gateway `curl` calls are permitted by the sandbox/network
  settings rather than by broad `curl` allow rules.
- `codex_safe_exec.sh`: launch wrapper for non-interactive Codex subagents. It
  applies workspace-write sandboxing, enables network so `localhost:8080` works,
  keeps `/tmp` out of writable roots, installs the rules in a temporary
  isolated `CODEX_HOME`, and avoids changing active Codex config.

## Activation Note

This folder is intentionally staged outside active Codex config so it does not
disturb a running Codex agent. `codex_safe_exec.sh` activates the rules by
creating a temporary `CODEX_HOME` for that one subprocess, copying the existing
Codex auth/config into it, installing `euler_boundary.rules`, then deleting the
temporary home after Codex exits. The current repo has a root `.codex` file, not
a `.codex/` directory, so this setup avoids changing that while another agent
may be using it.

## Test Commands

Policy checks:

```bash
codex execpolicy check --pretty \
  --rules FinalProject/codex_security/euler_boundary.rules \
  -- ssh euler

codex execpolicy check --pretty \
  --rules FinalProject/codex_security/euler_boundary.rules \
  -- git status
```

Gateway health check from a Codex-compatible sandbox:

```bash
codex sandbox linux \
  -c 'sandbox_mode="workspace-write"' \
  -c 'sandbox_workspace_write.network_access=true' \
  curl -s http://localhost:8080/health
```

If this fails with a bubblewrap/network-namespace error, the host cannot run the
Codex Linux sandbox in that environment. The policy file can still be validated
with `codex execpolicy check`.
