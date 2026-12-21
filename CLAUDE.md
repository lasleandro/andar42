## Project Specific Instructions

1. Always use the conda env andar42 for this project, with python 3.11. If it doesnt exist yet, lets create it.
2. Do not perform any destructive actions on the AZURE REMOTE PG DB. Develop locally, and sync local to remote new data thereafter.
3. Code decoupled from the main app/API should be placed in the scripts folder.
4.  Always keep an updated requirements.txt file in the project root.
5. The local database, inside the running Docker container, is named "andar42db", if it already exists. If not, use this name when we create it.
6. Modularize the code, following software development best practices.
7. Always externalize server parametrization in .env. Also, always check .env for server and DB parameters.
8. Do not use emojis. Prefer professional icons / .svg, like we have in other projects.
9. Always get inspiration and reuse code/modules/functions of other projects pointed in this workspace (without modifying those other projects).
10. Andar42 is a multi-tenant SAAS platform, for workflow automation. Always have it in mind.
11. Include architectural/reference docs .md in docs folder, unless asked differently. Refer important docs in the main README.md in the project root. Please always add a date suffix to the filename, so that it is easy to developers to visually identify the file date.
12. Finished roadmaps should be moved to docs/FINISHED_ROADMAPS folder
13. We should keep a docs/PLATFORM_GUIDE with docs for the final user level, like we have in other projects like Kirya
14. Only reference/architectural docs should be referenced in the main docs/README.md, always contextualized, never a simple list/table of docs.
15. Les adopt a fancy, bright and happy visual style, to differentiate from the usual dark Claude projects we see around.
16. I always like a python script start_server.py that starts both front and backend, in the root of the repository. Pelase follow this pattern.

## General Instructions

### Think Before Coding
Don't assume. Don't hide confusion. Surface tradeoffs.

Before implementing:

- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them — don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

### Simplicity First
Minimum code that solves the problem. Nothing speculative.

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.
- Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### Surgical Changes
Touch only what you must. Clean up only your own mess.

When editing existing code:

- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it — don't delete it.

When your changes create orphans:

- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.
- The test: Every changed line should trace directly to the user's request.

### Goal-Driven Execution
Define success criteria. Loop until verified.

Transform tasks into verifiable goals:

- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:

1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]

### Step-by-Step Execution
Always split implementations into small, incremental steps. Never attempt to write an entire feature or document in a single pass.

- Break every task into a todo list of small, verifiable steps. Complete one step at a time.
- For code: implement one module, function, or logical unit per step. Verify it before moving to the next.
- For documents (.md files): write one section at a time. Never generate the entire document in a single response — create the file with the first section, then append subsequent sections one by one.
- This avoids "response too long" errors and ensures each step is correct before building on top of it.
- If a step is too large to complete in one pass, split it further. When in doubt, split.


## Code Patterns

### YAGNI and DRY
- **YAGNI**: Don't build for hypothetical future requirements. If it's not needed *now*, don't write it.
- **DRY with a rule of three**: Tolerate duplication once, extract on the third occurrence — never on the first.

### Structural Rules
- Prefer guard clauses / early returns over deep nesting. Max 3 levels of indentation.
- Functions do one thing. If you need "and" in the function name, split it.
- Name by *what* and *why*, not *how*. `get_active_tenants()` not `query_db_filter_status()`.
- Prefer composition over inheritance. Prefer flat module structure over deep package hierarchies.
- If a library solves it, use the library. Don't hand-roll what's already tested and maintained.

### Code Style and Conventions
- **Python**: PEP 8, type hints on all public function signatures, docstrings on public APIs.
- **JavaScript/Frontend**: Consistent with existing files. `camelCase` for variables, `PascalCase` for classes.
- [project specific] **Error responses**: Use the project's `error_codes.py` / `error_responses.py` — never invent ad-hoc error strings.


## Security Measures

### Never Trust User Input
- Validate and sanitize every API input. Use Pydantic models for request schemas.
- Never pass raw user input to SQL — always use parameterized queries / ORM methods.
- Never render unescaped user content in HTML (XSS prevention).

### Authentication and Authorization (RBAC)
- Every endpoint must have an explicit role check. No endpoint is "open by default."
- Principle of least privilege: grant the minimum role needed, never admin "for convenience."
- Tenant isolation: every data query must be scoped to the authenticated tenant. Never assume tenant from the request body — derive from the session/token.

### Secrets Management
- All secrets in .env. Never hardcode, never commit .env to git.
- Never log tokens, passwords, or PII. Redact before logging.
- Rotate secrets on a schedule; never share credentials between environments.

### OWASP Top 10 Awareness
- Design and review against the OWASP Top 10. Before merging a new endpoint, ask: "Which OWASP risks does this introduce, and how are they mitigated?"
- Key focus areas: injection, broken auth, sensitive data exposure, broken access control, CSRF, XSS.

### API Hardening
- Rate-limit auth and write endpoints.
- CSRF protection on all state-changing operations.
- Security headers on all responses (CSP, HSTS, X-Frame-Options, etc.).
- Return generic error messages to clients; log detailed errors server-side only. Never leak stack traces or internal state to the client.

### Audit and Accountability
- Log all state-changing operations with: who, what, when, from-where.
- Impersonation actions must be explicitly logged and reversible.


## Testing Standards

- Write tests alongside features, not after. A feature is not done until it has tests.
- Test naming: `test_<unit>_<scenario>_<expected_result>`.
- Test the happy path first, then edge cases, then error paths.
- Never test implementation details — test behavior and contracts.
- Integration tests for API endpoints; unit tests for business logic.

### Running tests (applies to people and agents)
The full suite is about 15,000 tests and freezes a laptop when run locally in parallel. It runs on GitHub Actions instead (`Tests` workflow: platform and Agent Studio suites, Vitest, translation check). Roadmap: `docs/ROADMAPS/ROADMAP_TEST_PROCESS_SPEED_AND_CI_2026-12-11.md`.

- While developing: run only the tests the change can affect, `conda run -n panopticon python scripts/select_tests.py --run -- -n 3 -q`, plus the test files you are writing. Add `--fetch-map` once a day to use the latest test map (more precise for shared files).
- Before pushing a change to shared code (the script says when it falls back to the quick slice): `conda run -n panopticon python -m pytest tests/ -m "unit and not slow" -n 3 -q`.
- Never run the whole suite locally to finish a task. The full run is the `Tests` workflow on the pull request (mark it ready for review, or start it from the Actions tab). A task is done when that run is green, including the `Tests (frontend)` job, which does not block `Tests result` yet. A failure there is fixed in the same branch, even when it was inherited.
- **Few `Tests` runs per pull request** (each is about 45 runner minutes): open the pull request as a draft and keep it a draft while the work and its review fixes are made; check each fix locally first (`select_tests.py --run`, the files you wrote, `npx tsc -b`); push fixes in batches, not one by one; mark it ready for review once, when the work is done. After that every push runs the workflow again, and a new push cancels the run in progress. A push that changes only `docs/PR/`, release notes or `NOTAS_*` does not run the tests; any other document does, because tests read them. Edit a pull request's description on GitHub rather than pushing a commit for it.
- Never more than `-n 3`, and never two pytest runs at once (`pgrep -af pytest` first).
- A test that fails in CI and passes on a rerun is a race, not bad luck: `conda run -n panopticon python scripts/flaky_tests.py --runs 30` lists the tests that failed and passed on the same commit. Fix the race (the cause, as in a missing mock or an effect not yet run); never add retries.
- Frontend: `npm run test:unit` in `frontend-next` for the whole Vitest suite (about 3 min), or `npx vitest run <file>` while developing; type-check with `npx tsc -b`.

### Writing tests that keep the suite fast
The suite grew from about 3,000 to 11,000 test functions between September and December 2026, and 2% of the tests (those of 0.5 s or more) take 57% of its time. Every new test is paid on every run, by everyone.

- **Budget: under 100 ms per test** (9 in 10 are; the median is 20 ms). A test over 0.5 s states why in its docstring, and a file whose tests add up to 12 s or more goes in `SLOW_FILES` (`tests/marker_rules.py`). The `Tests` run lists new tests over 0.5 s.
- **One behaviour, one test, at the lowest layer that shows it.** Rules and their variations go in unit tests of the service; an HTTP test (`TestClient`) per endpoint covers wiring, authorization and error mapping, not every variation of the rule again. Before adding a test, search `tests/` for the behaviour: a new case of an existing rule is a parametrized case of the existing test, not a new test.
- **Databases.** In-memory SQLite with `Base.metadata.create_all` (copied from a template, a few ms). PostgreSQL only for what SQLite cannot show (locks, concurrency, PostgreSQL SQL).
- **No real processes, waits or network.** Call a script's `main()` in the test process instead of starting Python in a subprocess (each start re-imports the app, about 4 s); a real `node`, `helm`, `tofu` or CLI run at most once per tool, as a smoke test. No `time.sleep` to wait for something: fake the clock or lower the timeout setting. Mock every request the code under test makes, including the ones of a panel rendered beside it.
- **Scans of the repository** (source or architecture checks) parse the code once per session (a session fixture or `functools.cache`), never once per test or per parametrized case.
- **The smallest data that shows the behaviour**: three rows, not three thousand, unless the volume is the behaviour (then the test is slow and says so).
- **Frontend tests wait for what the user would see** (a role, a text, the focus) before acting, never on the assumption that an effect has already run.


## API Design Conventions

- RESTful resource naming: plural nouns (`/tenants`, `/users`, `/reports`).
- Consistent response envelope: `{ "data": ..., "error": null }` or use the project's existing format.
- HTTP status codes: 200 success, 201 create, 204 delete, 400 client error, 401 unauth, 403 forbidden, 404 not found, 409 conflict, 500 server error.
- Pagination on list endpoints. Never return unbounded collections.


## Dependency Management

- Pin all versions in requirements.txt. No unpinned ranges.
- Before adding a new dependency: justify why existing deps can't solve it. Every dep is attack surface.
- Review transitive dependencies for known vulnerabilities (pip-audit / safety).
- Never install packages at runtime. All deps must be in requirements.txt and installed at build time.


## Error Handling Patterns

- [project specific] Use the project's `error_codes.py` for all error responses. No ad-hoc error strings.
- Fail fast: validate early, return early. Don't bury validation deep in the call stack.
- Log the full context server-side; return a generic, safe message to the client.
- Never swallow exceptions silently. If you catch, you must either handle, re-raise, or log — never all three absent.


---

When in doubt, ask.