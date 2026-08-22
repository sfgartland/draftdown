# `public/`

Everything in here is publishable. Everything outside it is not.

One rule, enforced by `scripts/tests/test_public_boundary.py`:

> A package under `public/` may import the standard library, the dependencies
> it declares in its own `pyproject.toml`, and other `public/` packages.
> Nothing else.
>
> Code outside `public/` may import from `public/` freely.

The asymmetry is the point. Private code depends on public code, never the
reverse, so any package in here can be extracted without dragging vault code
behind it.

The guard derives its allowlist from each package's declared dependencies
rather than a hand-written list, so the boundary and the packaging metadata
cannot drift apart.

## Publishing

```bash
./publish.sh draftdown
```

Splits `scripts/public/<package>` into its own history and pushes it. Note that
**commit messages travel** — anything touching `public/**` becomes public prose.

| Package | Public repo |
|---|---|
| `draftdown` | https://github.com/sfgartland/draftdown |
