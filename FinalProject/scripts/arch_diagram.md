# Architecture Diagram — Mermaid.js

```mermaid
flowchart TD
    subgraph LOCAL["🖥️ Local Host (WSL2)"]
        direction TB
        DEV["**Developer**\nmerge gatekeeper"]
        SWARM["Swarm Manager\nmanager.py"]
        AGENT["**Optimization Agent**\nClaude API · tool-use"]
        GW["FastAPI Gateway\nlocalhost : 8080"]

        DEV -->|"spawn / approve"| SWARM
        SWARM -->|"spawn agent"| AGENT
        AGENT -->|"upload source"| GW
    end

    subgraph EULER["⚙️ Euler HPC Cluster (Euler)"]
        direction TB
        SSH["SSH ControlMaster\n2FA (user only)"]
        SLURM["Slurm Queue\nsbatch / squeue"]
        BUILD["Build Node\nnvcc · cmake · GCC 13"]
        GPU["**GPU Node**\nRTX 4000 Ada (SM 8.9)"]
        RESULTS["Results / JSON\ngate2 · bench · gate4"]

        SSH -->|"sbatch"| SLURM
        SLURM -->|"allocate"| BUILD
        BUILD -->|"compile + run"| GPU
        GPU -->|"write results"| RESULTS
    end

    GW <-->|"submit jobs · poll results"| SSH

    style DEV    fill:#fff3e0,stroke:#bf360c,stroke-width:2px
    style SWARM  fill:#e8eaf6,stroke:#283593,stroke-width:1.5px
    style AGENT  fill:#e3f2fd,stroke:#0d47a1,stroke-width:2px
    style GW     fill:#f3e5f5,stroke:#4a148c,stroke-width:1.5px
    style SSH    fill:#fffde7,stroke:#f57f17,stroke-width:2px
    style SLURM  fill:#e8f5e9,stroke:#1b5e20,stroke-width:1.5px
    style BUILD  fill:#e8f5e9,stroke:#1b5e20,stroke-width:1.5px
    style GPU    fill:#c8e6c9,stroke:#1b5e20,stroke-width:2.5px
    style RESULTS fill:#e0f7fa,stroke:#006064,stroke-width:1.5px
    style LOCAL  fill:#dce8f555,stroke:#1565c0,stroke-width:2px
    style EULER  fill:#d5ecd455,stroke:#2e7d32,stroke-width:2px
```
