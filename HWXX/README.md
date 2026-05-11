# Representative Homework Directory

The private repository had one flat directory per assignment, named `HW01/`,
`HW02/`, and so on.

This public placeholder shows the structure without publishing homework
solutions or assignment-specific outputs.

To initialize the blank workflow files for this example assignment, run:

```bash
python3 scripts/cache_session.py HWXX --init
```

That command creates the homework directory, `transcripts/HWXX/`,
`attribution/HWXX_ATTRIBUTION.md`, and `submissions/HWXX_submission.md` from
the public templates.

Private contents typically included:

- `task1.cu`, `task2.cpp`, etc. — assignment solution source files;
- `task1.sh`, `task2.sh` — Slurm scripts for Euler;
- `plot_task1.py` — plotting or analysis scripts;
- `Task1Output.out` — downloaded Slurm output;
- generated `.png` or `.pdf` figures used in the submission.

The real homework code and results are omitted because they could distribute
course solution material.
