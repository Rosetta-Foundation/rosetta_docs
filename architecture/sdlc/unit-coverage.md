# Foundation unit coverage

This is the Foundation policy for adopting the
[SDLC coverage command](sdlc-contracts.md#sdlccoveragejson). Each consumer
chooses its own policy under [ADR-0009](../ADR-0009-platform-boundary-mechanism-vs-policy.md).
The engine supplies the comparison and reporting logic.

## Standard

| Scope | Statements | Branches | Functions | Lines |
| --- | ---: | ---: | ---: | ---: |
| Production | 85% | 85% | 85% | 85% |
| Critical logic | 95% | 95% | 95% | 95% |
| New or changed code | 90% | 90% | 90% | 90% |

Apply these minimums independently to every suite. Preserve stricter package
and per-file checks. The SDLC engine, run list, CLI, Bridge and merge webhook
use a 90% overall adoption target. Team setup keeps 85%. Chronicle retains
its per-file evidence-backup checks. Compare exact ratios before rounding.
Block any overall regression against the PR merge base, even above a floor.

Include never-imported runtime code with zero hits. Review critical paths and
exclusions alongside features. Record a reason for each exclusion. Treat
new paths and renames as entirely changed. An empty changed metric has no
percentage. Missing production files, missing reports and empty baseline,
overall or critical metrics block approval in an enrolled suite. Run live,
deployment and browser checks separately.

New repositories should declare a policy with their first executable unit
suite. Establish the baseline on the first measured revision. For existing
projects, measure first, record gaps, add tests and make a passing job
required. Keep targets fixed throughout adoption.

## PR and approval integration

[Tooling PR 198](https://github.com/Rosetta-Foundation/rosetta_dev-scripts/pull/198)
adds the first four suites inside the existing required `test` job. It
checks the merged tree as before, then measures the exact head and merge
base in separate worktrees. Each uses its own frozen dependencies. CI uploads
the count report. A breach fails the job. Human approval and required
checks remain independent. No changes to remote branch rules are implicit.

For another project, pin the [tooling revision](https://github.com/Rosetta-Foundation/rosetta_dev-scripts/tree/19d42df32dd66bc31c3601fc27b77dd0d9cebb8b)
and follow the [integration guide](https://github.com/Rosetta-Foundation/rosetta_dev-scripts/blob/19d42df32dd66bc31c3601fc27b77dd0d9cebb8b/sdlc-workflow/docs/coverage.md).
Review the inventory against what actually ships. Preserve nonzero exits.
Verify that the hosting service requires the job on the exact revision
being approved. Treat policy, workflow and instrumentation changes as
review-sensitive.

## Foundation audit, 2026-12-27

This snapshot covers all six repositories visible in the organization.
Figures below are **branch percentages** for the surveyed runtime scopes.
[Raw evidence](unit-coverage-2026-12-27.json) includes every metric, exact
counts, comparison revisions, sampled critical paths, failures and the
separate tooling pilot. A dash means no changed branch denominator.
Only the tooling pilot has a checked-in contract in this rollout.
The other critical sets are audit candidates awaiting owner review.

| Repository and suite | Main revision | Previous | Overall | Critical | Changed |
| --- | --- | ---: | ---: | ---: | ---: |
| Dev scripts · SDLC | af85412 | 90.91 | 90.91 | 90.00 | — |
| Dev scripts · team setup | af85412 | 91.32 | 91.32 | 100.00 | — |
| Dev scripts · run list | af85412 | 94.27 | 94.27 | 97.14 | — |
| Dev scripts · merge webhook | af85412 | 90.00 | 90.00 | 100.00 | — |
| Chronicle | a3da2d9 | 84.30 | 84.36 | 91.73 | 87.13 |
| CLI | 78d28d0 | 97.54 | 97.48 | 97.31 | 96.97 |
| CLI · Bridge | 78d28d0 | 97.32 | 97.32 | 96.34 | — |
| Wayfinder | 995158d | 54.59 | 81.91 | 80.24 | 83.92 |
| Ready Room · emitted JS diagnostic | 75414ff | 34.61 | 34.61 | 81.71 | — |
| Docs · Python validator | 70c6dc8 | Unknown | Unknown | Unknown | Unknown |

### Findings and follow-up

- **Dev scripts.** The old CI, reviewer and envelope checks covered 72 of
  80 critical branches. The pilot adds tests for existing decision paths and
  includes the new coverage logic. At `19d42df`, SDLC covers 191 of 193
  critical branches and all 113 changed branches. All four suites pass.
  Review Python and shell support tools separately before claiming full
  repository coverage.
- **Chronicle.** Increase branch tests around evidence backup, private
  file handling and turn provenance. All three branch thresholds are missed.
  Preserve individual protected modules. CLI wiring and Python utilities
  need separate evidence.
- **CLI.** The last merge cleared the floors but moved from 754/773 to
  850/872 branches. Exercise untested archive and host paths. The Bridge
  suite meets the sampled targets. Python prototypes and Windows launchers
  require separate verification.
- **Wayfinder.** Branch coverage improved substantially. Overall and changed
  branches still fall short. All four critical metrics miss 95% in the
  sampled document and path-handling code. Include the application entry
  point and inventory Rust and Swift before enrollment.
- **Ready Room.** The 31 Node unit tests pass. All overall metrics and three
  critical metrics fall short in the JavaScript diagnostic. Instrument TS
  at source and add browser-module unit tests. Generated helper code affects
  these counts. The previous change touched delivery files outside this
  diagnostic. No source-level changed-code verdict is available.
- **Docs.** All five digest-validator tests pass. Classify prose separately
  from executable tooling and collect the missing Python counters before
  claiming compliance. No percentage is assigned.

### Reproduction and limits

Use Node 24.19.0 and Bun 1.3.14. Check out each recorded head and its first
parent separately. Install with `bun install --frozen-lockfile` in each package
root, including the independent webhook and Bridge. Build Chronicle and CLI
first. Run Jest in band with `--coverage --coverageReporters=json` using the
package test scripts. Use `bun run test` for Bridge, whose script builds and
includes coverage. For Wayfinder explicitly collect `src/**/*.{ts,tsx}`,
excluding `__tests__` and declarations. Exclude test fixtures from the
production totals. This explains small differences from Jest's global
display, including Chronicle's 84.33% raw branch result.

Apply the version 1 counting rules to the report entries, filtering by the
recorded paths. The survey uses the head's first parent as its historical
comparison. Inspect missing inventory manually. The reports retain existing
runner exclusions including type declarations and composition roots.
Survey calculations describe measured files only. Review gaps before using
them as an enforcement baseline.

For Ready Room, build and instrument each top-level `dist/*.js` and
`public/*.js` with Istanbul 6.0.3 in ES module mode. Seed all 19 maps with
zero hits before loading modules. Use a Node module load hook to supply the
instrumented source to `node --test --test-isolation=none test/*.test.mjs`
and merge the resulting hit map at exit. Exclude duplicate bundles under
`dist/api` and `dist/site`. For Docs run `python3 -B -m unittest test_check_digest`
in `process/source-digest`.

To repeat the enforcement pilot in the tooling checkout run
`bash scripts/verify-coverage.sh af85412 19d42df`. The wrapper computes
the merge base, runs both sets of tests and prints counts and failures.
