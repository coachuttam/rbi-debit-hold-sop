# Notebooks

`gnn_mule_scores.ipynb` scores HI-Small with Project 4's PNA model on Google Colab (ADR-044). It writes GNN account scores to Drive; nothing here runs on the laptop. GNN testing has stopped (ADR-045), so the notebook is kept only to reproduce the scores in `outputs/gnn/`.

## Known limitation: unpinned downloads

The environment cell downloads and runs code that isn't pinned to an exact version or checksum:

- **micromamba** from `https://micro.mamba.pm/api/micromamba/linux-64/latest`, piped into `tar`. Whatever "latest" is on the day of the run.
- **aml-gnn-transfer** cloned from GitHub at its current `HEAD`, then its submodules. The notebook prints the commit it ran (`git log -1`), but it does not check out a fixed one.
- **PyG wheels** from `https://data.pyg.org/whl/torch-2.5.0+cu121.html` (fallback path). The versions are pinned; the files aren't hash-checked.

Risk: a compromised or changed upstream would run in the Colab session, which has the user's Drive mounted. Results can also drift between runs.

Before relying on a rerun:
1. Pin micromamba to a release URL and check its SHA-256.
2. Clone `aml-gnn-transfer` at a fixed commit (`git checkout <sha>`). No commit was recorded for the ADR-044 run, so record the one you use.
3. Install wheels with `--require-hashes` from a hashed requirements file.

Run the notebook only on Colab, in a session with nothing mounted except the folders it needs.
