# Euler Cluster Usage Guide

Euler is a compute cluster running Slurm, managed by the University of Wisconsin-Madison. Following these rules is critical to avoid account violations from CAE (the IT department).

## Table of Contents

- [Connecting to Euler](#connecting-to-euler)
- [SSH ControlMaster Setup](#ssh-controlmaster-setup)
- [Critical Rules](#critical-rules)
- [Slurm Basics](#slurm-basics)
- [Slurm Script Examples](#slurm-script-examples)
- [Job Configuration](#job-configuration)
- [Useful Slurm Commands](#useful-slurm-commands)
- [File Transfer](#file-transfer)
- [Command Line Arguments](#command-line-arguments)
- [Interactive Debugging](#interactive-debugging)
- [Best Practices](#best-practices)
- [Module System](#module-system)
- [Software Versions](#software-versions)
- [Timing Code](#timing-code)
- [Typical Assignment Workflow](#typical-assignment-workflow)
- [Quick Reference](#quick-reference)

---

## Connecting to Euler

```bash
ssh username@euler.engr.wisc.edu
```

- `username` is your CAE username
- Password is your CAE account password
- If you cannot connect, ensure the university VPN is active

> **Note:** CAE does not allow VS Code or Cursor due to indexing conflicts with Euler.

### First-Time Connection

On first connection, you'll see a host key verification prompt:

```
The authenticity of host 'euler.engr.wisc.edu (128.104.203.35)' can't be established.
ED25519 key fingerprint is SHA256:BmG+H66bDeskJecbLRZjqXENTrjac97MQ9Cco4FZ8bc.
Are you sure you want to continue connecting (yes/no/[fingerprint])? yes
```

Type `yes` to add Euler to your known hosts. You'll then enter your password and complete Duo 2FA.

---

## SSH ControlMaster Setup

SSH ControlMaster allows you to authenticate once and reuse that connection for multiple commands. This is especially useful for:
- Running multiple commands without re-authenticating
- Allowing automated tools (like Claude Code) to execute commands on Euler after you've authenticated

### Initial Setup (One-Time)

**1. Create the sockets directory:**
```bash
mkdir -p ~/.ssh/sockets
chmod 700 ~/.ssh/sockets
```

**2. Create the SSH config file:**
```bash
touch ~/.ssh/config
chmod 600 ~/.ssh/config
```

**3. Add the configuration (edit `~/.ssh/config`):**

```
# Euler HPC Cluster - UW Madison
Host euler
    HostName euler.engr.wisc.edu
    User your_username
    ControlMaster auto
    ControlPath ~/.ssh/sockets/%r@%h-%p
    ControlPersist 4h
    ServerAliveInterval 60
    ServerAliveCountMax 3
```

**What each option does:**
| Option | Purpose |
|--------|---------|
| `ControlMaster auto` | Automatically create/reuse master connection |
| `ControlPath` | Socket file location for the persistent connection |
| `ControlPersist 4h` | Keep connection alive for 4 hours after last use |
| `ServerAliveInterval 60` | Send keepalive every 60 seconds |
| `ServerAliveCountMax 3` | Disconnect after 3 missed keepalives |

### Usage

**1. Establish the master connection (you do this manually):**
```bash
ssh euler
```
Complete password + Duo 2FA authentication.

**2. Run commands through the connection:**
```bash
ssh euler "ls -la"
ssh euler "squeue -u your_username"
ssh euler "cat slurm-12345.out"
```

These commands piggyback on your authenticated session - no password needed.

**3. Check connection status:**
```bash
ssh -O check euler
```

**4. Manually close the connection:**
```bash
ssh -O exit euler
```

### Working with Claude Code

Once you've established the master connection, Claude Code can run commands on Euler:
```bash
ssh euler "sbatch myscript.sh"
ssh euler "squeue -u your_username"
ssh euler "cat slurm-12345.out"
ssh euler "ls -la ~/myproject/"
```

**What Claude Code CAN do (after you authenticate):**
- List files and check directory contents
- Submit jobs with `sbatch`
- Check job queue with `squeue`
- Read output files
- Transfer files with `scp`
- Run any non-interactive command

**What Claude Code CANNOT do:**
- Enter passwords or complete Duo 2FA (you must do this)
- Run interactive programs (like `vim` or `gdb` directly)
- Keep the connection alive if it times out (you re-authenticate)

### Troubleshooting

**Check if connection is alive:**
```bash
ssh -O check euler
# Expected: "Master running (pid=XXXXX)"
```

**Connection dropped? Re-establish it:**
```bash
ssh euler
# Complete password + Duo auth again
```

**Force close a stuck connection:**
```bash
ssh -O exit euler
```

**Socket file issues:**
```bash
rm ~/.ssh/sockets/*
ssh euler  # Re-establish fresh connection
```

### Euler Account Details

| Property | Value |
|----------|-------|
| Username | `your_username` |
| Home directory | `/srv/home/your_username` |
| Host | `euler.engr.wisc.edu` |
| Login node | `euler-login-1.engr.wisc.edu` |

---

## Critical Rules

**These violations will get your account suspended:**

| DO NOT | Consequence |
|--------|-------------|
| Run custom code on the head node | 95% of suspensions are caused by this |
| Try to install anything | Account suspension |
| Use `sudo` or attempt admin access | Account suspension |
| Run programs without Slurm | Account suspension |

**General rule:** If you wrote it, don't run it on the login node!

---

## Slurm Basics

### Terminology

| Term | Description |
|------|-------------|
| **Partitions** | Separate queues with distinct priority rules, hardware, and time limits. Students must use the `instruction` partition. |
| **Tasks** | Single invocations of scripts or commands. MPI jobs may have multiple tasks running in parallel. |
| **Threads** | Concurrent execution paths on CPUs. Slurm allocates one hardware thread per requested CPU. |

### Shell Scripts

Shell scripts are sequences of commands executed as if typed directly into the terminal:

- Begin with a shebang: `#!/usr/bin/env bash`
- Made executable with `chmod +x`
- Use `echo` for output, `read` for user input

### Batch Scripts

Batch scripts are submitted to Slurm using `sbatch`:

```bash
#!/usr/bin/env bash
#SBATCH --job-name=my_job
#SBATCH -p instruction
#SBATCH --output=output_%j.txt
#SBATCH --time=00:10:00

./my_program
```

- `#SBATCH` directives specify job parameters
- Slurm sets environment variables and executes from the submission directory
- **Always use `sbatch myscript.sh`** - never run `bash myscript.sh` (runs on login node!)

---

## Slurm Script Examples

### Basic C++ Job

```bash
#!/usr/bin/env zsh
#SBATCH --job-name=HelloScript
#SBATCH --partition=instruction
#SBATCH --ntasks=1 --cpus-per-task=1
#SBATCH --time=0-00:00:10
#SBATCH --output=hello_output-%j.txt

cd $SLURM_SUBMIT_DIR

g++ hello.cxx
./a.out
```

### CUDA GPU Job

```bash
#!/usr/bin/env zsh
#SBATCH --job-name=CudaHello
#SBATCH --partition=instruction
#SBATCH --time=00-00:03:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --gres=gpu:1
#SBATCH --output=cuda_hello-%j.out

module load nvidia/cuda/11.8.0
nvcc cudaHello.cu -Xcompiler -O3 -Xcompiler -Wall -Xptxas -O3 -std c++17 -o cudaHello
./cudaHello
```

### Required vs Optional Flags

| Flag | Required | Description |
|------|----------|-------------|
| `-p instruction` | **Yes** | Select the instruction partition |
| `-t d-hh:mm:ss` | Recommended | Time limit (e.g., `0-00:30:00`) |
| `-J JobName` | Recommended | Job name for identification |
| `-o file-%j.out` | Recommended | Output file (`%j` = job ID) |
| `-e file-%j.err` | Optional | Separate error file |
| `--gres=gpu:1` | For GPU jobs | Request GPU resources |
| `-c n` | For multi-core | Request n CPU cores |

---

## Job Configuration

### Time Limits

- Default maximum: 60 minutes on the `instruction` partition
- Add 50% buffer if uncertain about runtime
- Excessively long time limits can delay job scheduling
- Try to go with short time limits / test cases at first.

### CPU Cores

| Use Case | Flag |
|----------|------|
| Multithreaded jobs | `--cpus-per-task` or `-c` |
| MPI jobs | `--ntasks` or `--nodes` with `--ntasks-per-node` |

Only request cores your program will actually use.

### GPUs and Special Hardware

Request GPUs using the `--gres` flag:

```bash
#SBATCH --gres=gpu:1
```

Format: `--gres=type[:model]:N`

Constraints can limit jobs to nodes with particular features (hint to scheduler, not guaranteed).

### Script Execution

- Slurm executes scripts from the user's home directory
- Use absolute paths or `cd $SLURM_SUBMIT_DIR` to navigate to submission directory
- Multiple commands can be captured in a single job
- Standard bash features work: control flow, variable substitution, arguments

### Memory Allocation

Request additional memory when needed:

```bash
#SBATCH --mem=4G        # Request 4 GB of RAM
#SBATCH --mem=8000      # Request 8000 MB of RAM
```

---

## Useful Slurm Commands

| Command | Description |
|---------|-------------|
| `sbatch script.sh` | Submit a job script |
| `squeue -u $USER` | Check status of your jobs |
| `scancel <job_id>` | Cancel a job |
| `scontrol show job <job_id>` | Show detailed job info |

---

## File Transfer

We use **SCP** to transfer files to/from Euler. There is no git repo clone on Euler — only the source files and scripts needed for the current task.

### Directory Convention on Euler

Each assignment (or project) gets its own flat directory under `~/`:

```
~/HW01/    ~/HW02/    ~/HW03/    ~/my-project/
```

Never scatter files in the `~/` root directory.

### Using `scp` (Secure Copy)

With ControlMaster configured, use the `euler` alias for simpler commands:

**Upload source files to Euler:**
```bash
ssh euler "mkdir -p ~/HW04"
scp HW04/task1.cu HW04/task1.sh euler:~/HW04/
# Or multiple files:
scp HW04/*.cu HW04/*.cuh HW04/*.sh euler:~/HW04/
```

**Download results from Euler:**
```bash
scp euler:~/HW04/TaskOutput.out HW04/
# Or multiple:
scp euler:~/HW04/*.out HW04/
```

**Copy entire directory (use sparingly):**
```bash
scp -r myfolder/ euler:~/destination/
```

### Storage Hygiene

- Keep only source files, scripts, and current outputs on Euler
- Clean up compiled binaries after downloading results: `ssh euler "rm ~/HW04/task1"`
- Download output files to your local repo before cleaning

---

## Command Line Arguments

**Do NOT use interactive input (`std::cin`) in your programs.** Jobs running on compute nodes cannot receive keyboard input and will stall until the time limit is reached.

### Bad (will stall on Euler):
```cpp
int N;
std::cin >> N;  // Program waits forever for input
```

### Good (use command line arguments):
```cpp
int main(int argc, char *argv[]) {
    int N = std::atoi(argv[1]);      // Integer argument
    double x = std::stod(argv[2]);   // Double argument
    std::string s(argv[3]);          // String argument
    // ...
}
```

Run your program with:
```bash
./myprogram 1000 3.14 hello
```

---

## Interactive Debugging

Interactive jobs are **generally forbidden** on Euler due to limited resources. However, students without local debugging hardware may use these specific commands:

### `gdb` (CPU debugging)
```bash
srun -p instruction -t 30 -s --pty -u gdb ./myprogram
```

### `cuda-gdb` (GPU debugging)
```bash
srun -p instruction -t 30 -s --pty -u -G 1 cuda-gdb ./myprogram
```

### `lldb`
```bash
srun -p instruction -t 30 -s --pty -u lldb ./myprogram
```

**Flag explanations:**
- `-p instruction`: Use instruction partition
- `-t 30`: 30 minute time limit
- `-s`: Allow resource sharing
- `--pty -u`: Allocate pseudo-terminal for interactive use
- `-G 1`: Request 1 GPU (cuda-gdb only)

> **Important:** Use these commands exactly as shown. Do not modify the flags before the debugger name.

---

## Best Practices

### DO

- Use Slurm via `sbatch` for all programs
- Use `-p instruction` partition for ME759
- Provide input via command line arguments or files
- Request only what your program needs
- Clean up unused data files
- Log out when not using Euler
- Contact Euler Support for missing programs/libraries
- Contact TAs for help

### DO NOT

- Run programs on the login node
- Run interactive jobs
- Attempt to gain administrative access
- Request unnecessary resources (e.g., GPUs when not using CUDA)
- Use Euler as personal storage
- Leave idle sessions running

---

## Module System

The `module` command manages software environments and multiple versions of tools.

| Command | Description |
|---------|-------------|
| `module load <name>` | Load a module |
| `module unload <name>` | Unload a module |
| `module list` | Show loaded modules |
| `module avail` | List available modules |

### Common Module Commands

```bash
module load nvidia/cuda/11.8.0    # Load CUDA
module load gcc/13.1.0            # Load specific GCC version
module list                        # See what's loaded
module purge                       # Unload all modules
```

---

## Software Versions

The following software is available on Euler:

| Software | Version |
|----------|---------|
| Bash | 5.2 |
| Slurm | 22.05 |
| Git | 2.40+ |
| GCC | 13.1 |
| CUDA | 12.2 |
| NVIDIA HPC SDK | 23.7 |
| MPICH | 4.0.2 |

---

## Timing Code

### CPU Programs (C++ chrono)

```cpp
#include <chrono>

using std::chrono::high_resolution_clock;
using std::chrono::duration;

int main() {
    high_resolution_clock::time_point start = high_resolution_clock::now();

    // Code to time

    high_resolution_clock::time_point end = high_resolution_clock::now();

    duration<double, std::milli> elapsed = std::chrono::duration_cast<
        duration<double, std::milli>>(end - start);

    std::cout << elapsed.count() << " ms\n";
}
```

### GPU Programs (CUDA Events)

```cpp
cudaEvent_t start, stop;
cudaEventCreate(&start);
cudaEventCreate(&stop);

cudaEventRecord(start);

// Code to time (kernel launch, etc.)

cudaEventRecord(stop);
cudaEventSynchronize(stop);

float ms;
cudaEventElapsedTime(&ms, start, stop);
```

---

## Typical Assignment Workflow

1. **Write** solution locally in `HWXX/` (flat, no subdirs)
2. **Write** Slurm sbatch scripts (compile + run in one script)
3. **Upload** source files and scripts to Euler: `scp HWXX/*.cu HWXX/*.sh euler:~/HWXX/`
4. **Submit** job: `ssh euler "cd ~/HWXX && sbatch taskN.sh"`
5. **Check** job status: `ssh euler "squeue -u your_username"`
6. **Examine** output: `ssh euler "cat ~/HWXX/Output.out"`
7. **Download** results: `scp euler:~/HWXX/*.out HWXX/`
8. **Iterate** — fix code locally, re-upload changed files, resubmit
9. **Commit** final solution to git repo locally

> **Important:** Grading is based on Euler performance, not your local machine. The sbatch scripts typically compile AND run, so compilation happens on compute nodes via Slurm.

### Key Skills to Master

- SSH connection: `ssh euler` (with ControlMaster)
- File transfer: `scp`
- File management: `cp`, `mv`, `ls`, `cd`, `pwd`
- Terminal editing: `vim` or `nano`
- Job submission: `sbatch`, `squeue -u $USER`

---

## CAE Monitoring

- CAE monitors Euler activity and can suspend accounts for violations
- Account suspensions prevent file access and job submission
- Reactivation takes time - be mindful of homework deadlines
- **Tip:** Work on your own machine first and push to Euler, so you can submit homework even if your account gets blocked

---

## Quick Reference

### Common Commands (with ControlMaster)

```bash
# Connect / establish master
ssh euler

# Check connection status
ssh -O check euler

# Run command on Euler
ssh euler "command here"

# Copy file to Euler
scp localfile.cpp euler:~/

# Copy file from Euler
scp euler:~/remotefile.cpp ./

# Submit a job
ssh euler "cd ~/project && sbatch script.sh"

# Check job queue
ssh euler "squeue -u your_username"

# View job output
ssh euler "cat ~/project/slurm-12345.out"
```

---

## Contact

- For missing programs/libraries: Contact Euler Support
- For homework help: Contact TAs
