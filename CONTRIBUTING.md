# contributing

## branches and pull requests

- branch from up-to-date `main` as `feat/<slug>`; never commit to `main` directly.
- pull requests are rebase-merged, so every commit lands on `main` as written.

## commit messages

one line, all lowercase, [conventional](https://www.conventionalcommits.org/) style, about 72 characters at most, no body:

```
type(scope): what and why
```

- types: `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `chore`, `build`, `ci`
- scopes: `core`, `graph`, `bench`, `api`, `web`, `infra`, `docs`
- example: `fix(cli): handle missing auth token`

pull request titles use the same format, and descriptions follow the template in lowercase.

## before you push

```
uv run ruff check
uv run pytest
```

never commit secrets (`.env`), datasets (`data/`) or model weights.
