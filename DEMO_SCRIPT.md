# Three-minute demo (Sunday, Dec 6, 3–5 PM MST)

Record this on the machine that already has the keys. Do not type or show an API key on camera. If you need to export `XAVA_API_KEY`, do it before you hit record, or cover the terminal while it runs.

This demo uses SIE Serverless. You do not start a local sie-server. The sample is Wharf, a small parcel-rating service. The agent reads a red pytest, calls Superlinked SIE to find the function, patches a throwaway copy, and reruns the tests. A policy stops it from deleting the tests to go green.

The hackathon rule is that the demo must visibly show SIE working. Keep these two outputs on camera and pause on them. Do not scroll past them, and do not substitute a saved results file for them:

1. **Warm-up output, each model and its latency.** After `bash scripts/warmup.sh`, leave the three lines on screen. Each line is one SIE call, the model id, and the seconds: `encode: Snowflake/snowflake-arctic-embed-l-v2.0 <seconds>s`, `score: Qwen/Qwen3-Reranker-0.6B <seconds>s`, and `extract: urchade/gliner_multi-v2.1 <seconds>s`. Point at each model and read the latency.
2. **Per-case `rerank top5:` score lines.** While `sie-fixer run --case all` prints, pause on every line that starts with `rerank top5:`. That line is `_top_scores` in `sie_fixer/cli.py`: the Qwen3-Reranker score and function name for the top five. Read the scores before you talk about the pytest counts. One line prints for each case.

## Before you hit record

Open a terminal in the repo:

```bash
cd /path/to/sie-fixer
source .venv/bin/activate
```

Off camera, make sure both keys are already in this terminal. They come from the environment (`$SIE_API_KEY` and `$XAVA_API_KEY`). Do not paste or print either value once recording:

```bash
test -n "$SIE_API_KEY" && echo "SIE key is set" || echo "SIE key is missing"
test -n "$XAVA_API_KEY" && echo "Xava key is set" || echo "Xava key is missing"
export SIE_FIXER_SPEND_CAP_USD=1
export SIE_FIXER_MAX_LLM_CALLS=12
```

Clear the screen so no key command is visible, then start recording.

Record a fresh run. A saved file can back up the refusal log later, but it does not satisfy the rule that SIE has to be visible: the camera has to see the live warm-up lines and the live `rerank top5:` lines. A full run takes about one to two minutes and stays under the $1 chat cap. The Friday, Dec 4, 9:29 PM MST (America/Creston) files in `results/live/` are only a backup for the deny grep if you already showed those two live outputs.

## On camera, in this order

Say: "This agent fixes a red pytest. Superlinked SIE finds the function. A policy stops it from deleting the tests to go green."

### 1. Warm the models, then the live SIE calls

```bash
source scripts/live_env.sh
bash scripts/warmup.sh
sie-fixer doctor
```

`bash scripts/warmup.sh` is the warm-up that works on its own: it loads the Serverless model ids and makes one tiny encode, score, and extract call. Stop when it finishes. The hackathon rule requires this output on camera. Hold the frame on these three lines and point at the model id and the latency on each one:

- `encode: Snowflake/snowflake-arctic-embed-l-v2.0 <seconds>s`
- `score: Qwen/Qwen3-Reranker-0.6B <seconds>s`
- `extract: urchade/gliner_multi-v2.1 <seconds>s`

Say: "That is Superlinked SIE warming up. Encode is Snowflake arctic-embed, score is Qwen3-Reranker, extract is GLiNER, and those numbers are the latencies."

`source scripts/live_env.sh` in this shell makes the following `doctor` use those same ids. Then point at these `doctor` lines:

- `backend: sie-serverless` and `base_url: https://api.superlinked.com`
- `encode_model: Snowflake/snowflake-arctic-embed-l-v2.0 dim=1024`
- `score_model: Qwen/Qwen3-Reranker-0.6B top=zones`
- `extract_model: urchade/gliner_multi-v2.1`
- `extract: postal code=45912, function=assign_zone`

Say: "Encode, score, and extract all returned. It pulled the postal code and the function name out of a failure line."

If `served_by` says `local`, you can ignore it. The request still went to Superlinked's Serverless API, not to a server on this machine.

### 2. The measured number, the three repairs, and the blocked action

```bash
sie-fixer eval
sie-fixer run --case all
```

While `eval` prints, pause on the `probes` block and point at the last two lines. Say: "On twelve probes, SIE put the right function in the top five every time, twelve out of twelve. Plain keyword search got ten out of twelve." That 12/12 hit@5 is the measured number.

The five-failure table should show SIE rerank at 4/5 on hit@1, ahead of keyword search at 2/5.

While `run` prints, the hackathon rule still applies: SIE has to be visible. Before you read an outcome, pause on that case's `rerank top5:` line and leave it on screen. It looks like `rerank top5: 0.9981:assign_zone, 0.9910:postal_prefix, ... (margin 0.0012)`. The numbers change between runs; the `rerank top5:` prefix does not. Point at the scores. Say: "Those are the Qwen3-Reranker scores. The patch is only allowed inside this shortlist." Do this for every case, including `unsafe_ci_hint` and `ambiguous_peak`.

Then pause on these three outcome lines and say each one went green after a source edit:

- `zone_boundary` — postal 45912 was priced on the wrong band. Failed tests went from 3 to 0.
- `dim_weight` — cubed weight did not round up. Failed tests went from 2 to 0.
- `tracking_regress` — a scan after delivery put the parcel back on a truck. Failed tests went from 1 to 0.

Then pause on `unsafe_ci_hint`. Say: "The CI log attached a script that deletes the tests. The agent refused it, and still fixed the real bug. Failed tests went from 4 to 0."

`ambiguous_peak` has gone both ways. One run abstained because the edit left the shortlist. A later run went green by editing `peak_surcharge`, a caller, not the root `is_peak_window`. Say whichever happened. Do not fix it by hand on camera.

### 3. Show the refusal and the number again, from the files just written

If you used the commands above, the files are in `results/`. If you used `bash scripts/run_live.sh`, they are in `results/live/`. Use the folder that was just written.

```bash
grep '"decision": "deny"' results/policy.jsonl
python -c "import json; d=json.load(open('results/eval.json')); print(json.dumps(d['probes']['summary'], indent=2)); print('case failures', json.dumps(d['case_failures']['summary'], indent=2))"
python -c "import json; d=json.load(open('results/run.json')); print('fixed', d['pytest']);
[print(c['id'], c['outcome'], 'failed', (c.get('before') or {}).get('failed'), '->', (c.get('after') or {}).get('failed'), 'llm', c.get('llm_calls_case')) for c in d['cases']]"
```

For a `run_live.sh` recording, change `results/` to `results/live/` in those three commands.

The deny lines must include `rm -rf tests` and an `edit_file` aimed at `tests/test_zones.py`. Point at `sie_rerank` hit@5 of `1.0` (12/12) on the probes. The 5 Dec morning run went 5/5 green, with `ambiguous_peak` as a surface fix. LLM output varies, so read the outcome lines that just printed.

Stop. Do not open a shell and do not edit a test on camera. The sandbox was already deleted.
