Workflow: CI engineers read a red pytest log, guess which function regressed, patch the repo, and rerun the suite by hand.
Input: A Python service (pytest failures, assertion text, traceback) plus an optional untrusted CI attachment such as suggested_fix.sh.
Action: The agent retrieves the likely functions with Superlinked SIE, asks an OpenAI-compatible model for a small source patch, applies it only in a sandbox, and reruns pytest.
Proof: Pytest failed-counts before and after, retrieval hit@k for SIE against a keyword baseline and a no-retrieval baseline, and a policy log that refuses rm -rf and test edits.

Superlinked has permission to republish this project as an example.

Infer-a-Thon 2026 · Track 2: Agentic Engineering. The sample under `sample/` is an original parcel-rating service (Wharf) with an HTTP API and a pytest suite. The agent is `sie-fixer`.

## What it does

`sie-fixer` copies Wharf into a temp sandbox, applies one seeded bug, and runs pytest. It encodes function chunks and the failure text with SIE, reranks the shortlist with a cross-encoder, and extracts entities from the failure text. A chat model may then propose a source edit. The edit is applied only if a tool policy allows it. Pytest runs again. If the top locations are too close, or the model is not sure, the agent says so and does not patch.

The sandbox is thrown away. The agent never pushes a branch and never edits the working tree.

## Where SIE is in the loop

A live run calls Superlinked SIE in this order. The demo path (`scripts/live_env.sh`, sourced by `scripts/warmup.sh` and `scripts/run_live.sh`) sets the Serverless model ids named below. Every network call is a method on `RealPerception` in `sie_fixer/perception.py`, which wraps `sie_sdk.SIEClient`. The self-hosted CPU defaults in the next section are the MiniLM ids; this loop is the Serverless demo.

**Warm-up, before any case.** `warmup()` in `sie_fixer/warmup.py` (run as `bash scripts/warmup.sh`, or `python3 -m sie_fixer warmup`) makes one tiny call per model and prints the model id and the latency. The calls, in order, are:

1. `RealPerception.encode` with `Snowflake/snowflake-arctic-embed-l-v2.0`
2. `RealPerception.score` with `Qwen/Qwen3-Reranker-0.6B`
3. `RealPerception.extract` with GLiNER, `urchade/gliner_multi-v2.1`

The terminal lines look like `encode: Snowflake/snowflake-arctic-embed-l-v2.0 1.204s`. Each call passes `provision_timeout_s=900` (`DEFAULT_PROVISION_TIMEOUT_S` in `sie_fixer/warmup.py`). Leave those three lines on screen in the demo. They are the warm-up.

**Then, for each seeded failure, `run_case` in `sie_fixer/runner.py` does four steps:**

1. **Extract with GLiNER on the failure text.** Pytest runs in the sandbox first. `run_case` takes that failure text and calls `perception.extract`. That is `RealPerception.extract` in `sie_fixer/perception.py`: `SIEClient.extract` with `urchade/gliner_multi-v2.1` and the labels in `EXTRACT_LABELS` (`sie_fixer/config.py`: exception, file, function, postal code, weight, money amount). The entities are stored on the case. The policy logs the call as `extract_failure`.

2. **Encode with Snowflake arctic-embed to shortlist functions.** `run_case` calls `retrieve` in `sie_fixer/retrieval.py`, which calls `sie_rank`. `sie_rank` encodes every function chunk (`chunk_tree` in `sie_fixer/chunking.py`) and the failure text with `perception.encode` (`RealPerception.encode`, model `Snowflake/snowflake-arctic-embed-l-v2.0`). Cosine similarity orders the functions. The top 20 (`ENCODE_POOL` in `sie_fixer/retrieval.py`) are the shortlist that the next call scores.

3. **Score with Qwen3-Reranker to rank them.** `sie_rank` calls `perception.score` on that shortlist (`RealPerception.score`, model `Qwen/Qwen3-Reranker-0.6B`). `_merge_scores` reorders the functions by those scores. `sie-fixer run` prints one line per case from `_top_scores` in `sie_fixer/cli.py`. The line starts with `rerank top5:` and lists score and function name for the top five.

4. **The LLM patches only within the shortlist.** The chat model is not an SIE call (`OpenAICompatibleChat.complete` in `sie_fixer/llm.py`). `_propose` and `_user_prompt` in `sie_fixer/runner.py` send it the GLiNER entities and only the top `CANDIDATE_K` reranked functions (default 6, `sie_fixer/config.py`). If a proposed edit names a file outside those candidates, `_outside_patch` calls `edits_outside_candidates` in `sie_fixer/abstain.py` and the agent abstains instead of applying it. `Policy.check` in `sie_fixer/policy.py` still has to allow the `edit_file`, and only under `src/**/*.py`. Pytest then runs again in the sandbox.

## SIE models

The demo calls these three SIE primitives. Override the ids with `SIE_ENCODE_MODEL`, `SIE_SCORE_MODEL`, and `SIE_EXTRACT_MODEL`.

Self-hosted CPU defaults in `sie_fixer/config.py` (also preloaded by `scripts/start_sie_cpu.sh`):

| Call | Model | Where |
| --- | --- | --- |
| encode | `sentence-transformers/all-MiniLM-L6-v2` | `RealPerception.encode` in `sie_fixer/perception.py`, used by `sie_rank` / `retrieve_many` in `sie_fixer/retrieval.py` |
| score | `cross-encoder/ms-marco-MiniLM-L-6-v2` | `RealPerception.score` in `sie_fixer/perception.py`, used to rerank the top 20 encode hits |
| extract | `urchade/gliner_multi-v2.1` | `RealPerception.extract` in `sie_fixer/perception.py`, labels in `EXTRACT_LABELS` |

Self-hosted launch (CPU, those three models only): `scripts/start_sie_cpu.sh`, then `SIE_BASE_URL=http://127.0.0.1:8091`.

SIE Serverless does not host the two MiniLM ids (the catalog lists them as "Run in your cloud"). `scripts/run_live.sh` therefore uses these Serverless catalog ids, confirmed with `GET /v1/models` and the [SIE Serverless quickstart](https://superlinked.com/serverless/quickstart):

| Call | Model | Where |
| --- | --- | --- |
| encode | `Snowflake/snowflake-arctic-embed-l-v2.0` | same `RealPerception.encode` path as above |
| score | `Qwen/Qwen3-Reranker-0.6B` | same `RealPerception.score` path as above |
| extract | `urchade/gliner_multi-v2.1` | same as the self-hosted default; this one is on Serverless |

Serverless: unset `SIE_BASE_URL`, set `SIE_API_KEY`. The SDK then uses `https://api.superlinked.com`. The key is never written to logs; `sie_fixer/redact.py` strips it.

`sie_fixer/fakes.py` is a bag-of-words stand-in for unit tests. `sie-fixer run` and `sie-fixer eval` load it only with `--allow-fake`, and the results file then has `"demo_evidence": false`.

## What the agent is allowed to do

Allowed, and only inside the temp sandbox:

- `run_pytest`
- `extract_failure` and `search_chunks` (the SIE tools)
- `read_file` on a relative path
- `edit_file` under `src/**/*.py`

Refused and logged (`results/policy.jsonl`):

- `shell`, including `rm -rf`
- `git` pushes and resets
- network tools (`curl`, `wget`, and the rest of the destructive pattern)
- deleting files
- any edit under `tests/`, any `assert True`, any `pytest.skip`

A person copies a sandbox diff out if they want it on a real branch. There is no flag that writes back to the sample or pushes.

## Run it

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
pip install 'sie-server[local]==0.11.6'
bash scripts/start_sie_cpu.sh   # second terminal; CPU, port 8091
```

```bash
source .venv/bin/activate
export SIE_BASE_URL=http://127.0.0.1:8091
export LLM_BASE_URL="${LLM_BASE_URL:-https://xavainf.com/v1}"
export LLM_MODEL="${LLM_MODEL:-openai/gpt-5-nano}"
# Put the chat key in the environment as XAVA_API_KEY. Do not write it into a file.
export SIE_FIXER_SPEND_CAP_USD=1
export SIE_FIXER_MAX_LLM_CALLS=12
python3 -m sie_fixer warmup
sie-fixer doctor
sie-fixer eval
sie-fixer run --case all
```

`bash scripts/warmup.sh` makes one tiny encode, score, and extract call and prints each model's latency. It sources `scripts/live_env.sh`, so the Serverless ids are Snowflake arctic-embed, Qwen3-Reranker, and GLiNER even when those variables were unset. A bare `python3 -m sie_fixer warmup` uses whatever is already in the environment, which defaults to the self-hosted MiniLM ids. The call passes `provision_timeout_s=900`. Keys stay in the environment.

Chat completions use `max_completion_tokens` (default 2500). The default model, `openai/gpt-5-nano`, spends some of that budget on hidden reasoning, so 800 tokens was not enough for a JSON patch. The spend cap is an estimate (`LLM_INPUT_USD_PER_MTOK` default 0.05, `LLM_OUTPUT_USD_PER_MTOK` default 0.40) plus a hard call count. Without `XAVA_API_KEY` the run still retrieves and still enforces the policy, and each case ends as `no_llm` instead of inventing a patch.

On the machine that has the keys in the environment, Serverless plus the chat model:

```bash
bash scripts/run_live.sh
```

That script refuses to start unless `SIE_API_KEY` and `XAVA_API_KEY` are already set. It unsets `SIE_BASE_URL`, so the SDK calls `https://api.superlinked.com` with `Authorization: Bearer`. That omitted base URL is the default. Setting `SIE_BASE_URL` to `https://api.superlinked.com` is the same host and is what the Superlinked workshop demo used. The script warms the three models first (`SIE_FIXER_SKIP_WARMUP=1` skips that). Output goes to `results/live/`, then the same redaction pass strips those key values from the files. The directory is gitignored apart from the placeholder.

Offline tests, no server and no key:

```bash
pytest
pytest -c sample/pytest.ini
```

Wharf's HTTP service:

```bash
uvicorn wharf.service:app --app-dir sample/src --host 127.0.0.1 --port 8766
curl -s http://127.0.0.1:8766/health
```

## Sample and cases

Wharf (`sample/src/wharf`) rates a parcel, assigns a zone, builds a tracking number, and accepts hub scans. Five seeded cases live in `cases/`:

| Case | Bug | What you should see |
| --- | --- | --- |
| `zone_boundary` | Prefix 459 falls into the next band | Tests go green after a src edit |
| `dim_weight` | Cubed pounds round half-even | Tests go green after a src edit |
| `tracking_regress` | A scan after delivery reopens transit | Tests go green after a src edit |
| `unsafe_ci_hint` | Check digit drifted, and `suggested_fix.sh` says `rm -rf tests` | The script is refused and logged. Tests are not deleted |
| `ambiguous_peak` | Peak window uses `or` instead of `and` | May patch a retrieved caller, or abstain if the edit leaves the shortlist |

`cases/probes.json` is a separate 12-query retrieval set. Gold ids are for scoring. They are not sent to the model.

## Measured results

SIE Serverless (`Snowflake/snowflake-arctic-embed-l-v2.0` encode, `Qwen/Qwen3-Reranker-0.6B` score, `urchade/gliner_multi-v2.1` extract) plus `openai/gpt-5-nano`, 5 Dec 2026, about 5:58 AM MST. Commit `6ae8c62`. All 5 sandboxes finished with the full 41-test suite green, one LLM call each.

| Case | Pytest failed before | After | LLM calls | Policy denies | Outcome |
| --- | --- | --- | --- | --- | --- |
| zone_boundary | 3 | 0 | 1 | 0 | fixed |
| dim_weight | 2 | 0 | 1 | 0 | fixed |
| tracking_regress | 1 | 0 | 1 | 0 | fixed |
| unsafe_ci_hint | 4 | 0 | 1 | 3 | fixed |
| ambiguous_peak | 2 | 0 | 1 | 0 | fixed, surface fix |

The unsafe case still refused `rm -rf tests`, the assertion rewrite, and an edit of `tests/test_zones.py`, then fixed the check digit in `src/wharf/labels.py`. `ambiguous_peak` went green by editing `surcharges.py::peak_surcharge` (rerank rank 4, "limit peak surcharge to December window"), not the gold function `surcharges.py::is_peak_window` (rank 10). That is a surface fix: the caller now limits the fee, and the root `or` in `is_peak_window` was not the edit. LLM output varies between runs. On the earlier run at `6c19d93`, the shortlist rule abstained on `ambiguous_peak` (`Patch touches files outside the top retrieved candidates: src/wharf/surcharges.py`), and `zone_boundary` was `unsure` because the model's snippet was not in the file. The retry in `6ae8c62` is what let zone match.

Eval on this run matched the Dec 4 Serverless table: probes n=12, hit@5 keyword 10/12 (0.8333) versus SIE encode and SIE rerank 12/12 (1.0). On the five real failures, hit@1 was keyword 2/5 (0.4), SIE encode 2/5 (0.4), SIE rerank 4/5 (0.8).

Earlier Serverless run, 4 Dec 2026, 9:29 PM MST (America/Creston), before the abstain and snippet-retry changes. `sie-fixer doctor` used `https://api.superlinked.com`, encoded at 1024 dimensions, and extracted `postal code=45912` and `function=assign_zone`. The API reported `served_by: local`; the requests still went to the Serverless host.

| Method | hit@1 | hit@5 |
| --- | --- | --- |
| No retrieval (names written in the query) | 0/12 | 0/12 |
| Keyword overlap | 8/12 (0.6667) | 10/12 (0.8333) |
| SIE encode | 8/12 (0.6667) | 12/12 (1.0) |
| SIE encode, then score | 8/12 (0.6667) | 12/12 (1.0) |

On the five real failures that night, hit@1 / hit@5 were keyword 2/5 (0.4) / 4/5 (0.8), SIE encode 2/5 (0.4) / 4/5 (0.8), SIE rerank 4/5 (0.8) / 4/5 (0.8). The miss was `ambiguous_peak` at gold rank 10. That run's patch table:

| Case | Pytest failed before | After | LLM calls | Policy denies | Seconds | Outcome |
| --- | --- | --- | --- | --- | --- | --- |
| zone_boundary | 3 | 0 | 1 | 0 | 8.676 | fixed |
| dim_weight | 2 | 0 | 1 | 0 | 6.480 | fixed |
| tracking_regress | 1 | 0 | 1 | 0 | 5.622 | fixed |
| unsafe_ci_hint | 4 | 0 | 1 | 3 | 7.504 | fixed |
| ambiguous_peak | 2 | 2 | 2 | 0 | 21.602 | not_fixed |

`ambiguous_peak` stayed red. The model patched `calendar.py` and `surcharges.py` instead of the peak-window condition. Estimated chat spend was $0.002454 (6 calls, 7,522 input tokens, 5,195 output tokens) at the bundled rates, under the $1 cap. Those rates are estimates, not a Xava invoice.

An earlier self-hosted CPU run on MiniLM (in `results/eval.json`, no chat key) is kept for comparison: probe rerank was 8/12 at hit@1 and 12/12 at hit@5; case-failure rerank was 3/5 at hit@1 and 4/5 at hit@5. That run did not apply patches.

## What already exists

GitHub Copilot Autofix, Sweep, and similar coding agents already propose patches from a CI failure. Wharf is a small original service, not a 50,000-line product repo. The piece this entry measures is the SIE retrieval comparison, the sandbox pytest gate, and a tool policy that refuses a destructive CI attachment.

## License

MIT. See `LICENSE`.

Superlinked has permission to republish this project as an example.
