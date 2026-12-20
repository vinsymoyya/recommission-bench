# Reproducing the Python study

## Check the public evidence

Use the repository root and Python 3.11 or later. No provider credentials are needed for these commands.

```sh
python -m unittest -v
python audit_tools.py --check
python audit_district.py
python verify_release.py --full
```

The first audit loads the actual Kaggle decisions in `evaluation/plans.jsonl`. It checks the model and run IDs against `evaluation/tools.csv`, replays every control and compares each report and both costs. The second solves all public districts independently. The release verifier regenerates all 156 public optima.

## Reconstruct the hosted table

Building the Kaggle source uses only the public files. The hosted interpreter requires x86-64 Linux with a working syscall filter. Run model code only on an isolated, disposable worker. Use a read-only local copy of the published source. A Python subprocess on its own is insufficient isolation.

```sh
python tooltask.py
kaggle b t status recommissionbench-district-python
kaggle b t download recommissionbench-district-python -o runs/raw
kaggle b t logs recommissionbench-district-python > runs/host.log
python host_report.py runs/raw/recommissionbench-district-python/3 runs/host.log --out runs/verified
python audit_tools.py --check --out runs/verified
```

The task owner may need to export the logs. Use UTF-8. If the stream closes early, use the CLI's model filter and pass multiple log paths to `host_report.py`. Preserve the run headings and the lines beginning with `TOOL_AUDIT`. The model source fingerprints use UTF-8 after stripping the optional outer code fence and whitespace. The reported model usage fields come from the individual API requests. Kaggle's URL version and CLI download directory are 3. The nested run definition uses its own version field.

## Transfer without more prompts

The model export and Docker with a local `python:3.12-slim` image are required. The outer container has no network and only a read-only mount of the interpreter adapter. The executor gives each new child the program and a project. Keep private inputs, credentials and targets outside its filesystem. Review the worker configuration before processing any new third-party source.

```sh
python audit_tools.py --runs runs/raw/recommissionbench-district-python/3 --out runs/replay
```

The replay selects the last complete program and checks agreement with the hosted grade before applying it to the three other public stress districts. The maintainer can append `--vault private/frozen/district_vault.jsonl` to include the original four held-out stress districts. The audit checks the project and target commitments before execution. Split labels are necessary because private and public IDs overlap. All replays use fresh Python child processes and no conversation. Results include counts of runtime and incomplete outputs even when both are zero.

The following maintainer-only commands isolate the cost objective. The diagnostic modification is restricted to the recorded source fingerprint. It changes only the purchase sum for the revised contract. The unmodified program alone contributes to `transfer.csv`.

```sh
python cost_audit.py runs/raw/recommissionbench-district-python/3 claude-sonnet-5-5-default --split held_out --vault private/frozen/district_vault.jsonl --out runs/original.csv
python cost_audit.py runs/raw/recommissionbench-district-python/3 claude-sonnet-5-5-default --split held_out --vault private/frozen/district_vault.jsonl --changed-only --out runs/control.csv
```

## Paired pilot

The local experiment used Google's [PLE development files](https://huggingface.co/datasets/google/physical-engineerings-last-exam/tree/9ca4de831267dd81750f958c6c6c58df6407104b) and [PLE repository](https://github.com/google-research/ple). Obtain them separately under their own terms. The local volume must contain `tasks/wind-diaphragm-shear/instruction.md` and the adjacent `tests` directory. Set `PLE_VOLUME` to the Docker volume name and `PLE_WIND_IMAGE` to the corresponding built task image. The task image contains the project filesystem and pinned Python dependencies. The grader gets a clean container with only the original tests mounted and the artifact copied in. The agent container has no test mount and no proxy credentials.

The local runner uses an environment file produced by Kaggle's benchmark CLI. Keep it outside the checkout. The `rc` and `ple` commands use the account's model allowance. The smoke test and packaging control make no model requests.

```sh
python pair_worker.py smoke
python pair_worker.py rc --model openai/gpt-oss-120b --config /path/to/kaggle.env --out runs/matched/oss-rc
python pair_worker.py ple --model openai/gpt-oss-120b --config /path/to/kaggle.env --out runs/matched/oss-ple
python pair_worker.py package --out runs/matched/oss-ple
python paired_report.py runs --out runs/tables
```

Use distinct output directories for each trial. The second budget uses `--extended` on both model commands and `runs/extended` in the paths. Use the package control on each saved wind submission. The table exporter checks artifact fingerprints before producing the CSVs. Missing submissions can receive a script reward of zero. See [the study](TOOLS.md) for adjudication and the interrupted run.

The original private vault, model transcripts, raw PLE submissions and Kaggle proxy credentials are omitted. Outsiders can replay the public decisions and regenerate projects. They cannot independently reconstruct the hidden transfer counts from the commitments alone.
