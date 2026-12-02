# Contributing

Read README.md, AGENTS.md and docs/ARCHITECTURE.md. Work on a branch and open a
pull request. Keep changes scoped and explain the observed problem, final
behavior, tests and remaining limitations. CI and human review are required before
merging. See docs/COLLABORATION.md for provider and cloud setup.

```sh
python -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m build
```

Use synthetic fixtures for tests. Do not commit credentials, runtime directories,
unpublished research data or model output containing someone else's private work.
Keep user-supplied observations unchanged. Mock tests prove software behavior,
not scientific validity or model writing quality. New providers need protocol
coverage; paid experiments must not run automatically in ordinary CI.

Useful contributions include reproducible failure reports, independently
licensed example projects, factual-quality annotations and accessibility or
installation fixes. The repository's licensing decision is pending; no software
license is granted by this guide. Do not assume an OSI license until LICENSE exists.
