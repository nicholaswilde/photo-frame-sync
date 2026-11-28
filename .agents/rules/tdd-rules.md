# Test-Driven Development (TDD)

## Rule

Follow strict Red-Green-Refactor TDD for all scripts, features, CLI flags, and bug fixes:

1. **Red**: Write or update failing test in `tests/` first. Run `task test` (`rtk test uv run pytest -v tests/`) and confirm failure before editing `scripts/`.
2. **Green**: Implement minimum code in `scripts/` to pass tests.
3. **Refactor**: Clean up while keeping tests green and coverage gate passing (`task test:coverage`, `fail_under = 90`).
4. **Bug Fixes**: Write failing regression test reproducing bug before fixing root cause.
5. **Synthetic Fixtures**: Use `tmp_path` and synthetic in-memory bytes only; never commit real photos or `zips/*.zip`.
