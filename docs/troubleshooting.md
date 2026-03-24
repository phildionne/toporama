# Troubleshooting

## Certificate or SSL issues

The NRCan print service has historically required a relaxed SSL context in this project. That behavior is still explicit in the client layer.

## Upstream service failures

`toporama render` and `toporama probe` depend on third-party services. If they fail intermittently:

- retry the command
- run `uv run toporama probe --json` to inspect current service metadata
- use `--dry-run` to confirm the local payload assembly is correct

## Tests

- Default offline suite:
  - `uv run pytest -m "not live"`
- Opt-in live suite:
  - `uv run pytest -m live`

## Generated outputs

This repository does not track generated runtime outputs. Regenerate them locally into your own output directory.
