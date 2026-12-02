# Changelog

## 0.3.1 — unreleased

- Add codex-cli and claude-cli structured writing transports using existing CLI authentication.
- Isolated temporary working directories, subprocess timeout/cancellation, response caching and sanitized failures.
- Native CLI dollar caps rejected; token ceilings are not enforced inside the underlying CLI.
- Protocol tests do not establish working account access. See docs/NATIVE_CLI.md.

## 0.3.0 — unreleased

- Terminal setup wizard and self-contained synthetic demo; configure, doctor,
  run, status and latest-run resume/export.
- Bounded JSON/CSV scanning and atomic explicit evidence import.
- Read-only trace, impact and questions; recorded researcher answers as new context.
- Exported provenance and question reports; PDF integrity/rendering verification
  and HTML/image fallback.
- Isolated four-arm evaluation runner and opaque, unrated reviewer packets.
- Model-specific strict schemas, response caching and bounded refinement from v0.2.

Built locally; not published to PyPI and not a scientifically validated release.
See docs/VALIDATION.md for observed checks and docs/IMPLEMENTATION_REPORT.md for
remaining work. An open-source license has not yet been selected by the owner.
