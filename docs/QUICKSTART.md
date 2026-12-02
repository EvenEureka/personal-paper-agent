# Your first paper from the terminal

Personal Paper Agent turns completed experiments into a traceable, editable paper
working draft. Bring your own model API credentials. The agent does not run new
experiments or establish that a paper is scientifically correct.

## Install from this repository

Python 3.11+ and Linux/macOS are currently supported (Windows users need WSL).
Install TeX Live with latexmk, LaTeX extra packages and recommended fonts first.
On Ubuntu/Debian:

```sh
sudo apt-get install latexmk texlive-latex-extra texlive-fonts-recommended
python -m venv .venv
. .venv/bin/activate
pip install -e .
```

There is no published PyPI release yet. Run these commands in a checked-out
repository; do not assume `pip install personal-paper-agent` is available.

## Try the complete workflow without an API key

```sh
paperagent init ./my-demo --demo
paperagent doctor ./my-demo
paperagent run ./my-demo
paperagent status ./my-demo
paperagent export --project ./my-demo --output ./my-paper
```

`--demo` creates explicitly synthetic temperature readings and uses mock models.
The PDF is for trying the software, not a research result. Export includes
`paper.pdf`, editable source, evidence, revision history and `preview.html` plus
page images. Open the image gallery if your PDF viewer fails. Export never
replaces an existing directory.

Within a project directory, the project argument defaults to `.`:

```sh
cd my-demo
paperagent status
paperagent resume
```

## Set up your own experiment

```sh
paperagent init ./my-study --interactive
```

The wizard collects title, authors, research question, completed methods,
limitations, provider and model ID. It never asks for a secret. Interrupted input
before setup finishes does not write a configuration. For automation use plain
`init` and the explicit configuration commands; the wizard requires a TTY.

Place your completed result files inside the project. Add each measurement with
an explicit JSON pointer (CSV uses zero-based data row and column name):

```sh
paperagent add-evidence ./my-study \
  --id baseline_accuracy --source results.json --pointer /accuracy \
  --unit ratio --dataset held-out --metric accuracy --condition baseline
```

This reads an existing `results.json` containing a numeric `accuracy` field; it
does not invent that file. Invalid pointers and duplicate IDs are rejected.
Add all relevant metrics and conditions. Advanced split/aggregation/CI mappings,
BibTeX sources and context files currently still require editing `paperagent.json`.
The wizard does not automatically interpret arbitrary experiment repositories.

## Use your Claude / GPT API model

```sh
paperagent configure ./my-study --provider anthropic --model YOUR_CLAUDE_MODEL_ID
# Or:
paperagent configure ./my-study --provider openai --model YOUR_GPT_MODEL_ID
paperagent doctor ./my-study
paperagent run ./my-study
```

Configure `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` through your environment/secret
manager, not a CLI argument, repository file or chat. Gemini uses `GEMINI_API_KEY`.
These are direct API adapters; existing Claude Code/Codex logins or chat
subscriptions are not automatically reused. Native CLI backend integration is
not implemented yet.

`configure` changes writer and reviewer to the same specified model, preserving
evidence and budgets. It does not raise budgets or test model availability.
`doctor` checks local tools, evidence and credential presence without network
requests. A passing doctor result does not establish model access, account funds,
or availability of every LaTeX package. The first actual run may still fail.
Real model calls may incur charges. New projects use seven calls, a conservative
300,000-token ceiling, at most two revisions and no automatic network retry.
Inspect/adjust these limits in `paperagent.json` before live work. This is not a
fixed-dollar quote; unknown prices remain unknown.

## Follow progress and recover

`run` executes writing, build and configured review/revision; without a reviewer,
it executes writing and build. Stage progress goes to stderr; the final machine
result goes to stdout. Existing commands retain JSON output. `status --json` and
`doctor --json` are available for scripts.

`status` reads state without changing it or calling a model. It shows stages,
reported token/cost usage, pending draft questions, input changes and the PDF
path/hash result. A PDF hash match alone is not a full freshness or scientific
check. `needs_researcher` means a working draft exists but decisions remain.

On Ctrl-C or failure, use `resume --project ./my-study` for the latest run, or
supply an explicit run ID. No existing run means an error rather than silently
creating a new one. Successful stages/paid responses are retained. After changing
experiment inputs, `run` creates a new run and preserves the old one. Budget
exhaustion requires an explicit configuration change before resuming.

## Discover and import result fields

Avoid typing long JSON pointers by inspecting a specific result file first:

```sh
paperagent scan ./my-study --source results.json
paperagent import-evidence ./my-study --source results.json \
  --select /accuracy --select /f1 \
  --unit ratio --dataset held-out --condition baseline
```

`scan` is read-only and makes no model calls. It reports finite numeric fields,
including numeric strings, and their pointers. Seeds/hyperparameters may also
appear: discovery does not classify them as scientific evidence. Only explicitly
selected fields are imported. CSV pointers use `/ROW_INDEX/COLUMN_NAME`.

Units, dataset and condition are explicitly supplied; the metric label defaults
to the last pointer component (override with `--metric`). This lexical label is
not scientific interpretation. Import different conditions/units in separate
commands. If two fields describe the same metric/scope but disagree, the import
fails instead of silently picking a winner. More detailed scope and CI mapping
still use the project configuration.

Pass `--expected-sha256 HASH_FROM_SCAN` to refuse import if the file changed after
inspection. A failed selection or conflict leaves configuration unchanged. Existing
mappings are never overwritten. JSON with duplicate keys and CSV with duplicate
headers or mismatched row widths are rejected. Scanning supports one explicitly
selected JSON/CSV file, up to 10 MB, 1,000 candidates and 50 nested levels; it does
not recursively ingest an arbitrary repository, execute scripts or read secrets.
