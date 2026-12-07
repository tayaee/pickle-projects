# halo-2026-grpo

A working starter for the White Circle **Halo Post-Training Competition** (GRPO track):
a dataset builder, a verifiable reward stack you can test without a GPU, a local dry
run, Halo training configs, and the submission scaffold the judges parse.

The competition runs Dec 1-13, 2026. The cutoff is **Dec 13, 11:59 PM PT** (Dec 14,
7:59 AM UTC); judging is Dec 14-20 and winners are announced Dec 21. A submission is the
last commit your public fork of `whitecircle/halo` holds at the cutoff, so what counts is
code that runs, not a running job.

## Why GRPO

GRPO (Group Relative Policy Optimization) needs no critic or value model. For one prompt
it samples `num_generations` completions, scores each with a reward, and turns the scores
into advantages relative to the group's own mean. That makes it the cheapest way to
teach a model something a program can check: a number in `\boxed{}`, a JSON object that
validates, a schema that holds. It also means the reward *is* the objective, and a reward
that cannot tell right from wrong produces flat groups that train nothing. Most of this
repository exists to catch that before a GPU hour is spent.

## Layout

```
halo-2026-grpo/
├── README.md
├── configs/
│   ├── grpo_qwen3_4b_template.yaml              online GRPO, Qwen3-4B, accuracy reward
│   ├── grpo_gemma_template.yaml                 online GRPO, Gemma 4 26B-A4B, EP=2
│   ├── grpo_qwen3_4b_structured_judge.yaml      online GRPO with a judge term (JSON task)
│   └── grpo_qwen3_4b_smoke.yaml                 3-step plumbing check
├── src/
│   ├── build_dataset.py      generates the train/test data, or checks what is on disk
│   ├── rewards.py            mirrors of Halo's accuracy/format terms plus JSON schema checks
│   ├── eval_local.py         reward probes, completion scoring, dataset summary
│   └── dashboard.py          one local page showing all of the above
├── tests/                    unittest suite (rewards, dataset, configs, English-only)
├── competition/
│   ├── submission.yaml       the judges' manifest, scaffold only
│   └── SUBMISSION.md         the one-page description that goes with it
└── start.sh / stop.sh / status.sh / restart.sh    local dashboard control
```

`data/` is generated and not committed.

## Quick start

Requires Python 3.9 or newer. Standard library only, no GPU, no Docker, no Halo.

```bash
python3 src/build_dataset.py          # writes data/arithmetic and data/structured
python3 src/eval_local.py             # reward probes: every check must pass
python3 -m unittest discover -s tests -v
./start.sh                            # http://127.0.0.1:4112
./status.sh
./stop.sh
```

Two dataset families are built:

| Family | Task | Answer | Reward that fits |
| --- | --- | --- | --- |
| `arithmetic` | short word problems | one number, in `\boxed{}` | Halo `accuracy` (this repository's `exact_match_score`) |
| `structured` | a messy invoice message | one canonical JSON object | Halo `judge` term, plus this repository's schema check |

Every row carries only `prompt` and `answer`: the two columns Halo's online GRPO loader
reads. The schema, the row counts, the file hashes and the validation result live in
`data/<family>/manifest.json`, which is what `./status.sh` and the dashboard read.

## What the local checks prove

`python3 src/eval_local.py` runs a probe per sampled row and fails loudly if the reward
cannot separate the cases:

* the gold answer scores 1.0, and a changed number, a missing `\boxed{}`, an empty
  `\boxed{}` and a wrong trailing value all score 0.0;
* a well-formed `<think>...</think><answer>...</answer>` scores 1.0 on the format term and
  a missing think block scores 0.0;
* a valid invoice scores 1.0 on the schema term, while a missing key, an added key, a
  wrong date format, broken JSON and plain prose all score 0.0, and the field-accuracy
  term drops to the exact share of fields still right;
* a uniformly failed group has advantage 0 on every row instead of a division by zero,
  and the composite pricing reproduces `weight * score ** exponent`.

`python3 src/build_dataset.py --check` re-validates what is on disk: required columns,
numeric or schema-valid answers, no duplicate prompt inside a split, no prompt shared
between train and test, and hashes that still match the manifest.

Scoring saved completions:

```bash
python3 src/eval_local.py --mode score --predictions runtime/completions.jsonl
```

Each line is `{"id": "<row id>", "completion": "<text>"}`. Several lines may share an id
(one GRPO group); the report then includes the group size and the degenerate-group
fraction, which is the single number that predicts whether training will move.

## Running on Halo

Halo trains on **x86_64 Linux with NVIDIA Hopper (H100, H200) or Blackwell (B200, B300,
RTX PRO 6000) GPUs**. It does not run on ARM. The image is pulled by `whitehalo`:

```bash
pip install whitehalo==1.3.0
whitehalo doctor                 # Docker, driver R580+, GPU type, disk
whitehalo setup --with-vllm      # online GRPO needs the vLLM server image
```

Start the rollout server, then the trainer. By the compose default vLLM takes GPU 7 and
the trainer the other seven:

```bash
VLLM_MODEL=Qwen/Qwen3-4B-Instruct-2507 \
  docker compose -f docker-compose.vllm.yml up vllm-server

whitehalo probe-server http://127.0.0.1:8000     # only answers when the weights are right

whitehalo launch grpo/online configs/grpo_qwen3_4b_template.yaml -n 7 -- --report_to=none
```

Inside a Halo container the same launch is `halo launch grpo/online <config> ...`.
Always run from the root of your Halo checkout: that is what mounts your code at
`/workspace`. From anywhere else `whitehalo` runs the image's own Halo and none of your
changes are in it.

Order of work worth keeping:

1. `configs/grpo_qwen3_4b_smoke.yaml`: 3 steps. It proves the sync, the dataset and the
   chat template in a few minutes.
2. The template config for a short real run: watch `rewards/accuracy/mean`,
   `frac_reward_zero_std`, `completions/clipped_ratio` and
   `sampling/importance_sampling_ratio/mean`.
3. Longer runs, more generations, or the structured config with a judge.
4. `save_completions: true` when you want to read what the policy actually wrote.

Metrics that mean trouble:

| Symptom | Likely cause | What to change |
| --- | --- | --- |
| `rewards/accuracy/mean` stays 0 | the model never emits `\boxed{}` | say so in `system_prompt`, raise `max_completion_length` |
| `frac_reward_zero_std` near 1 | every group is all-pass or all-fail | harder or easier data, or more `num_generations` |
| `completions/clipped_ratio` near 1 | completions cut at the budget | raise `max_completion_length` |
| `sampling/importance_sampling_ratio/mean` far from 1 | server and trainer disagree (template, sinks, dropout) | serve the same model, check the chat template |
| loss spikes, entropy collapse | learning rate too high, `beta` too low | lower the learning rate, set `beta: 0.04` |
| OOM | full-vocab logits on long completions | `use_chunked_grpo_logprobs: true`, smaller batch |

Batch geometry is checked by Halo, not by you: `per_device_train_batch_size *
gradient_accumulation_steps * data_parallel_size` must divide by `num_generations`. Each
config's header comment shows its arithmetic for the GPU count it expects.

## Submitting

`competition/submission.yaml` is the manifest the judges parse, field for field in
`whitecircle/halo`'s format. `competition/SUBMISSION.md` is the one page that has to say
the same thing in words.

1. Create your private copy and public fork with the competition's own script:
   `curl -fsSL https://raw.githubusercontent.com/whitecircle/halo/competition/competition/setup.sh -o setup.sh && bash setup.sh`
   It writes `base_commit` for you and installs the competition GitHub App.
2. Move this project's configs and code into your Halo checkout.
3. Run the smoke config, then a real run. Keep the logs.
4. Fill `track` (`ft-hf` for Qwen3-4B, `ft-gemma` for Gemma 4), `title`, `description`,
   `base_commit`, `run.*`, `result.*` and `finetune.*`. Measure the base model and yours
   with the same `eval_command`, at least 3 repeats per side.
5. Publish the checkpoint and the full dataset on HuggingFace, write the writeup on a
   HuggingFace Space or Lovable, and post on X for a post-training track.
6. Set `final_review: true` in the commit you hand in, push it to the `competition`
   branch your public fork tracks, and push nothing after the cutoff.

Checklist before you stop:

- [ ] `python3 -m unittest discover -s tests` passes
- [ ] `python3 src/eval_local.py` passes, and `--mode summary` shows both families
- [ ] the smoke config ran and `frac_reward_zero_std` was below 1
- [ ] `base_commit` is 40 lowercase hex characters from `whitecircle/halo`
- [ ] `run.command` is one command, and it ran in under 30 minutes on the stated GPU
- [ ] `result.repeats` is at least 3, and `result.points` matches `SUBMISSION.md`
- [ ] the dataset has no overlap with the eval data
- [ ] no key or token in any committed file: `.env` stays local, `.env.example` holds names only

## Notes and limits

* The rewards in `src/rewards.py` follow the rules Halo documents for its `accuracy` and
  `format` terms, and add JSON schema checking. They are a local mirror, not the judge:
  Halo's own grader decides the run. The smoke run is how you confirm the last mile.
* `structured` answers cannot be scored by Halo's `accuracy` term (that term only reads a
  number inside `\boxed{}`), which is why that config uses a `judge` term. A judge costs
  tokens per graded completion, so watch its cost metrics.
* The generated data is synthetic and small on purpose: it makes the checks fast and the
  leakage obvious. A real submission should use its own task, its own data, and a reward
  whose failure modes it has written down.
* Halo is licensed Apache-2.0. The competition terms are the binding rules and are linked
  from the competition branch's README.
