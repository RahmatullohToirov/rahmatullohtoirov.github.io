# Reproducing the open-source checks

Each check uses the exact revisions I tested. The links below show the proposals and review history. The separate [causal language modeling experiment](../loss) covers Course PR #1420.

Run from the repository root with Python 3.11. The TorchMetrics check uses a local checkout. For JiWER, FLEURS and the Course, use curl or select **Run workflow** in [Check the portfolio](https://github.com/RahmatullohToirov/rahmatullohtoirov.github.io/actions/workflows/checks.yml). Those scripts download public inputs into `.work/contributions` and verify their SHA-256 digests. No account, model weights or audio downloads are required.

## TorchEval weighted AUROC

[Issue #224](https://github.com/meta-pytorch/torcheval/issues/224) · [Proposed fix #252](https://github.com/meta-pytorch/torcheval/pull/252) · [Comparison code](weighted_auroc.py) · [CPU workflow](../../.github/workflows/auroc.yml)

I reproduced a device mismatch with predictions, labels and sample weights on an Apple GPU and a metric on the CPU. The original update moved the predictions and labels but left the weights on the GPU. The calculation then failed during the gather operation. [An earlier PR](https://github.com/meta-pytorch/torcheval/pull/239) suggested the same transfer. My patch focuses on BinaryAUROC and includes two regression tests.

For a four-example check, the two negatives score 0.1 and 0.4 with weights 1 and 3. The equally weighted positives score 0.35 and 0.8. The first positive beats a quarter of the negative weight and the second beats all of it. Their average is **0.625**. Dropping the weights would give **0.75**.

Run from the repository root with Git and Python 3.11. The [runner](auroc.sh) fetches the [proposed commit](https://github.com/RahmatullohToirov/torcheval/commit/bcf0849e5a919976f2d0e644eaf4ad1ceaf8fccb) and its [parent](https://github.com/meta-pytorch/torcheval/commit/81452287aee213f947675d300fc3e2083c966689) into separate worktrees under `.work/contributions`. The check verifies the three relevant source files by digest.

```sh
python3.11 -m venv .work/auroc-venv
. .work/auroc-venv/bin/activate
if [ "$(uname -s)" = Darwin ]; then
    python -m pip install torch==2.8.0
else
    python -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
fi
python -m pip install numpy==2.3.5 scipy==1.16.3 scikit-learn==1.5.2 pyre-extensions==0.0.32
sh studies/contributions/auroc.sh cpu
```

The CPU run checks state placement on PyTorch’s storage-free `meta` device. Only the original revision leaves the sample weights on the CPU. The numerical check runs separately with a CPU metric. On Apple silicon, use `sh studies/contributions/auroc.sh mps` to alternate GPU and CPU batches. The runner also accepts `cuda` with a CUDA-enabled PyTorch installation.

I tested 20 seeds with explicit weights, implicit unit weights and a mixture of both. Each seed and weight mode contributes one single-task result and three results from a multi-task call, each evaluated through sequential updates and merged states. All **480 scores** matched scikit-learn and a direct comparison of positive-negative pairs in both the CPU and mixed MPS/CPU runs. Ties receive half credit. The two runs reuse the same examples. I have not tested CUDA.

## TorchMetrics reciprocal rank

[Review on PR #3808](https://github.com/Lightning-AI/torchmetrics/pull/3808#discussion_r5074853672) · [Comparison on 1,152 rankings](https://github.com/RahmatullohToirov/uzbek-english-scholarship-retrieval/blob/e831b4b6267379e9fc3be70b3c0ac30b0d3ac858/experiments/torchmetrics.md) · [Timing and correctness check](tied_rank.py)

When documents tie, the first relevant result can fall at several ranks. Only the first score group containing a relevant document can contribute to reciprocal rank. My suggestion keeps the probability that every draw so far missed, updating it once per candidate. This makes the calculation linear in the size of a single large tie.

```sh
work=$(mktemp -d)
python3.11 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install torch==2.8.0 numpy==2.3.5 lightning-utilities==0.15.3 packaging==26.4
git clone --no-checkout --depth 1 https://github.com/Lightning-AI/torchmetrics.git "$work/tm"
git -C "$work/tm" fetch --depth 1 origin 4ceac84edd3cdcea7bcd28011807b45607c2f042
git -C "$work/tm" checkout --detach FETCH_HEAD
PYTHONPATH="$work/tm/src" "$py" studies/contributions/tied_rank.py
```

The script checks the two source file digests and enumerates all positions of relevant items in one or two groups with up to eight documents. Both implementations matched all **2,928** cases. It then times the full CPU function with one relevant document, equal positive scores and no cutoff. With 4,096 documents I measured **229 ms** for the proposed PR and **0.28 ms** with my suggestion on macOS arm64 (one thread, median of seven calls after one warmup). This stress test isolates a large tie. Short cutoffs such as RR@10 skip almost all those ranks, and timings depend on hardware.

## JiWER word boundaries

[Review on PR #141](https://github.com/jitsi/jiwer/pull/141#discussion_r5074533591) · [My patch and regression test](https://github.com/RahmatullohToirov/jiwer/commit/1fc7f859bfb40606487cccac48ffe287a0e4b8d3) · [Check](word_boundary.py)

```sh
python3.11 -S studies/contributions/word_boundary.py
```

I tested one whole-word substitution from `tog'` to `togʻ` (U+02BB) on 345 distinct raw Uzbek prompts. The expected substitution changes four standalone words and leaves prefixes alone. The [base version](https://github.com/jitsi/jiwer/blob/2227002889f20f3fb19d523eeb322732cb67b431/src/jiwer/transforms.py) disagreed on ten prompts. [The contributor’s revision](https://github.com/loppyy100/jiwer/blob/e89a2e74450476f031d2e2ea111ed5d26db865cb/src/jiwer/transforms.py) handled the four standalone words but still changed six prefixes. The suggested right boundary resolved all six. The script also checks a trailing comma and the existing English contraction example.

[The author updated the PR](https://github.com/jitsi/jiwer/pull/141#discussion_r5074604477) and added regression tests. I [verified the revision](https://github.com/jitsi/jiwer/pull/141#discussion_r5075165426) at [9d3d123](https://github.com/loppyy100/jiwer/commit/9d3d123e144ae45860b79352ae02f3c8d6d3c9ef). All four standalone substitutions worked, all six prefixes stayed intact and all 84 tests passed. The script above checks the revised implementation separately from my proposed patch.

This narrow test uses whitespace-delimited words as its reference for the chosen term in this particular split. It cannot establish general Unicode segmentation accuracy.

## FLEURS retrieval negatives

[Dataset card PR #36](https://huggingface.co/datasets/google/fleurs/discussions/36) · [Proposed example](https://huggingface.co/datasets/google/fleurs/blob/73b0505cb8c6fb2a19fddbeee3ec5a4fdedbcb62/README.md) · [Check](retrieval.py)

```sh
python3.11 -m venv .work/speech
.work/speech/bin/python -m pip install datasets==5.2.0 pyarrow==27.0.0
.work/speech/bin/python studies/contributions/retrieval.py
```

The [reader](columns.py) requests the ID, path and transcript columns of the pinned Parquet files over HTTP. The path stands in for audio. Each row takes a turn as the anchor, with the rest of the rows in cyclic order. The revised example selected 19 distinct negative texts for all 2,541 anchors, excluding the anchor’s ID and transcript.

| Split | Recordings | Distinct IDs | Same-ID, same-text pairs within 19 rows |
| --- | ---: | ---: | ---: |
| Afrikaans train | 1,032 | 829 | 9 |
| US English test | 647 | 350 | 16 |
| Uzbek test | 862 | 345 | 30 |

The original first Afrikaans anchor works. Switching to zero-based row 252 puts another reading of sentence 219 at row 267 among the next 19 candidates. These indices refer to Parquet order. The check excludes repeated readings, but semantically similar sentences can still appear.

## Masked language model evaluation

[Hugging Face Course PR #1424](https://github.com/huggingface/course/pull/1424) · [Original lesson](https://github.com/huggingface/course/blob/8b893f0ede6c781045692a7f892f25a0c92b4805/chapters/en/chapter7/3.mdx) · [Proposed lesson](https://github.com/RahmatullohToirov/course/blob/b6eb47b2f0e0ec189d754e824da9f433d1462475/chapters/en/chapter7/3.mdx) · [Check](masked.py)

Use the CPU environment in [the causal LM study](../loss#rerun-the-two-course-loops), or set up a fresh one as follows.

```sh
python3.11 -m venv .work/masked
. .work/masked/bin/activate
if [ "$(uname -s)" = Darwin ]; then
    python -m pip install torch==2.8.0
    export GLOO_SOCKET_IFNAME=lo0
else
    python -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
    export GLOO_SOCKET_IFNAME=lo
fi
python -m pip install transformers==4.57.6 accelerate==1.16.0
export OMP_NUM_THREADS=1 ACCELERATE_USE_CPU=true HF_HUB_OFFLINE=1
python studies/contributions/masked.py
torchrun --nproc-per-node=2 --master-addr=127.0.0.1 --master-port=29729 studies/contributions/masked.py
```

The reference is the exponential of the loss from one forward pass over all five sequences. For the fixed mask with 1, 2, 4, 3 and 6 targets and a local batch size of two, the original returned 32.875126 on one process and 32.989454 on two. The proposed calculation yielded 32.351164 on both.

The check compares three mask patterns and four batch sizes on one and two CPU processes, with relative tolerance 10⁻⁶. A separate test checks the error when every label is ignored. The one-layer DistilBERT starts with random weights and a fixed seed. Results describe aggregation under the selected masks, with no training or model quality claim.

## Sources

The checks reference [FLEURS](https://huggingface.co/datasets/google/fleurs/tree/70bb2e84b976b7e960aa89f1c648e09c59f894dd) by Conneau et al. ([2022](https://arxiv.org/abs/2205.12446), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), [JiWER](https://github.com/jitsi/jiwer/blob/master/LICENSE) and the [Hugging Face Course](https://github.com/huggingface/course/blob/main/LICENSE). The upstream source files and dataset records stay in the local cache. My check scripts use the repository’s [MIT license](../../LICENSE).
