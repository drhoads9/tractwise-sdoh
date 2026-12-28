# Pivot triage (Doc 1, section 5 step 0): proposal awaiting owner approval

Prepared 2026-12-28 on branch `paper-a-adi` (from `main` at `deb5404`, after PR #3). **Nothing below has been done.** No file has been moved, removed or
rewritten; no tag has been created. Doc 1 classes are kept (KEEP, FREEZE, ARCHIVE/REMOVE); rows where the evidence argues for a change are marked **DEVIATION**.

## Evidence summary (commands run on 2026-12-28)

- `git status`: clean except the untracked `docs/paper_dev_instructions/`. No tags exist. `main` = `deb5404` (PR #3 merged).
- `rg "tractwise.construct"` outside `construct/` and `cli.py`: only `tests/test_construct.py`, `test_factor.py`, `test_housing3b.py`.
- `rg "tractwise.(derive|exclusions|legacy|inventory)"` outside `construct/`: `inventory.py` (derive, exclusions, **legacy**), `pipeline.py` (derive, exclusions), `exclusions.py` (derive), `cli.py`.
- Import chain of KEEP code: `uncertainty/stage.py -> pipeline.py -> derive.py, exclusions.py` (both FREEZE in Doc 1).
- `rg "tractwise.legacy"`: `inventory.py` and `tests/test_legacy_fetch.py` only. (The "legacy" hits in `geo/ct.py`, `pipeline.py`, `tests/test_ct.py` are the Connecticut legacy GEOID and are unrelated.)
- `.gitignore` already lists `*.egg-info/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `.DS_Store`; none is tracked. `src/sdoh_tract.egg-info` (28 KB) and `src/tractwise.egg-info` (24 KB) exist locally only.
- `scripts/pilot_vre_delaware.py` is the only tracked file under `scripts/`; referenced only by `docs/open_questions.md`, Doc 1 and itself. Its output `data/interim/pilot_vre_delaware.csv` is local.
- `data/interim/backup_pre3b/`: 47 MB. Its pre-Phase-3b values and SEs were verified identical to the re-derived 2024 products at the time of Phase 3b, so it is redundant.
- ADI file: 242,297 block groups; 236,165 scored; 2,469 of 2,555 PR block groups scored (so the national rank universe very likely includes PR); Connecticut uses planning-region codes (091xx).
- `README.md` has the four `housing3b-*` command lines twice (my error in the Phase 3b commit).

## Proposed actions

### KEEP and extend (Paper A assets)

| Path | Action | Evidence / note |
|---|---|---|
| `src/tractwise/acs/` | Keep; extend `fetch` to block groups | Imports only `paths`, `provenance`. |
| `src/tractwise/registry.py`, `config/variables.yaml` | Keep; add a separate ADI registry (17 inputs) | `registry.py` imports nothing from `construct/`. |
| `src/tractwise/uncertainty/` | Keep; extend (block groups, multi-table statistics, ADI scorer, cutoff reducers) | Depends on `pipeline.py` (see below). `vre.py` handles single-table proportions only. |
| `src/tractwise/benchmarks.py`, `geo/`, `provenance.py`, `paths.py`, `flags.py` | Keep | `geo/ct.py` and `attach_legacy_geoid` stay (Connecticut), unrelated to `legacy.py`. |
| `src/tractwise/construct/adi.py` | **DEVIATION:** keep, but `git mv` to a new package `src/tractwise/adi/` (re-export `load_adi_tracts` for the SVI/SDI convergence checks) | Doc 1 step 5.4 forbids Paper A code importing from `construct/`, yet this file lives there. Importers today: `cli.py` (two places). |
| `src/tractwise/pipeline.py` | **DEVIATION (unclassified in Doc 1):** keep as a dependency | `uncertainty/stage.py` imports it; it imports `derive.py`, `exclusions.py`, `geo.ct`. |
| `src/tractwise/derive.py`, `exclusions.py` | **DEVIATION:** treat as FREEZE-but-importable (do not delete, do not extend) | Required by `pipeline.py`, hence by `uncertainty/stage.py`. |
| `tests/` for the above (`test_uncertainty_*`, `test_vre`, `test_montecarlo`, `test_registry`, `test_sentinel`, `test_ct`) | Keep; extend for block groups | |
| `docs/data_manifest.md`, `design_notes.md`, `open_questions.md` | Keep and update | |
| `data/raw/*`, `data/interim/acs20xx_*` | Keep (local only) | |

### FREEZE (leave untouched; tag first)

| Path | Action | Evidence / note |
|---|---|---|
| `src/tractwise/construct/` (all except `adi.py`) | Freeze | Importers: `cli.py`, `tests/test_construct.py`, `test_factor.py`, `test_housing3b.py`. |
| `config/experiments.yaml`, `housing_3b.yaml`, `housing_3b_decisions.yaml` | Freeze | |
| `tests/test_construct.py`, `test_factor.py`, `test_derive.py` | Keep passing | |
| `tests/test_housing3b.py` | **DEVIATION:** keep passing; note that about half its tests cover KEEP code (`derive` derived ops, `derive_se`, `detect_coded_median`, `impute_coded_se`, `variable_bounds`) | They protect the median-SE imputation reused for block groups. |
| `src/tractwise/inventory.py` (+ `tractwise inventory`) | Freeze | Imports `derive`, `exclusions`, **`legacy`**. |
| `reports/A_*, B_*, B2_*` and their figures | Keep intact | |
| `data/interim/`, `data/processed/` | Keep | |

### ARCHIVE or REMOVE (needs your approval row by row)

| Path | Doc 1 action | My proposal | Evidence |
|---|---|---|---|
| `sdoh_index_agent_spec.md`, `docs/addenda/sdoh_phase3b_addendum.md` | Move to `docs/archive/` | Agree (`git mv`). "Addendum 2" named in Doc 1 is not in the repo, so there is nothing to archive for it. | Docs reference these paths in prose only. |
| `src/tractwise/legacy.py`, `config/legacy_definitions.yaml` | Remove | **DEVIATION:** keep, or remove together with its sole consumer. Removing alone breaks `inventory.py`; removing both makes `tractwise inventory` and Report A unreproducible. Proposal: **keep** (8 KB each, frozen). | `inventory.py:29` imports `diff_against_registry`. |
| `tests/test_legacy_fetch.py` | Remove | **DEVIATION:** do not delete. Four of its five tests cover KEEP code (`acs.fetch` batching, `redact_url`, `replace_auto_block`, `five_year_available`). Rename to `tests/test_fetch_provenance.py` and drop only `test_legacy_selector_reproduces_silent_failures` if `legacy.py` is removed. | File read in full. |
| `scripts/pilot_vre_delaware.py` | Remove | Agree (`git rm`). Its local output `data/interim/pilot_vre_delaware.csv` can go too. | No code imports it; superseded by `tractwise validate-vre`. |
| `src/sdoh_tract.egg-info/`, caches, `.DS_Store` | Remove | Agree; local deletion only. Already ignored, so there is no repository diff. | `.gitignore` lines 12-28; `git ls-files` empty. |
| `README.md` | Fix duplicate lines; rewrite status and layout | Agree. | Duplicate block confirmed. |
| `data/interim/backup_pre3b/` (47 MB) | Ask | Delete. Contents were verified identical to the re-derived products. | Phase 3b verification. |
| CLI `construct-*`, `housing3b-*`, `fetch-replication`, `inventory` | Hide behind a group | Move under `tractwise legacy <command>` (keep names after the group, same functions). `derive`, `fetch`, `uncertainty`, `verify-labels`, `check-release`, `validate-vre`, `mc-trial` stay top-level. | `cli.py` subcommand list. |
| Name `tractwise` | Keep | | |

## Proposed order after approval

1. Commit `docs/paper_dev_instructions/`, this triage and the decision log on `paper-a-adi` (done locally; not pushed).
2. Tag `pre-pivot-index-construction` on `main` (`deb5404`). The tag is created only after your written approval of this table.
3. Apply approved rows; run `pytest`; fix imports.
4. Update `README.md` and `docs/design_notes.md` ("Pivot 2026-12-16").
5. Start Doc 2 phase A0. No Paper A code imports from `construct/`.

## Questions that remain for you

1. Approve each DEVIATION above, or choose Doc 1's original action.
2. Delete `data/interim/backup_pre3b/`?
3. Confirm the new package name `tractwise/adi/` (alternative: `tractwise/paper_a/`).


## Owner reply (2026-12-28) and what was applied

Approved: deviations 1 (move `adi.py`), 2 (keep `pipeline.py`/`derive.py`/`exclusions.py` importable), 4 (rename the fetch test file), 5 (local cleanup);
delete `backup_pre3b/`. On deviation 3 the owner asked whether the Report A generator is needed for Paper A and was open to removing it. It is not: nothing in Paper A
depends on it, and `reports/A_data_inventory.md` stays as evidence. **Removed** `inventory.py`, `legacy.py`, `config/legacy_definitions.yaml` and the `inventory` command
(recoverable from the tag). New package name: `tractwise/adi/`. Tag `pre-pivot-index-construction` created on `main` (`deb5404`), local only.
