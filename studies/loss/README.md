# When five examples count as eight

[Interactive note](https://rahmatullohtoirov.github.io/loss.html) · [Proposed change to the Hugging Face Course](https://github.com/huggingface/course/pull/1420) · [CSV files](../../docs/assets/loss)

If only the order changes, the mean loss over five fixed-length sequences should stay the same. I tested this property against two versions of the evaluation loop in Chapter 7, section 6.

| CPU processes | Original example | Proposed change |
| --- | --- | --- |
| 1 | Scalar concatenation failed on all 120 orders | Maximum absolute error 2.38 × 10⁻⁷ |
| 2 | Loss ranged from 3.423288 to 3.451242 | Maximum absolute error 2.38 × 10⁻⁷ |

The reference loss was **3.434951** on a single batch of five. These are measurements of one synthetic fixture. The 120 permutations reuse the same five examples, so they are not 120 independent samples.

## Check the numbers without installing packages

Run from the repository root with Python 3.11 or later.

```sh
python -S studies/loss/results.py
python -S -Werror -m unittest discover -s studies
```

The [audit](results.py) checks every permutation and reconstructs the original aggregate from independent [single-sequence losses](../../docs/assets/loss/sequences.csv). It compares both proposed results with the reference, checks the grand mean and verifies the [browser data](../../docs/assets/loss/data.js).

[One process](../../docs/assets/loss/cpu-1.csv) and [two processes](../../docs/assets/loss/cpu-2.csv) share a schema. `order` lists the five input IDs. `observed` records the gathered IDs before removing repeats. `original` and `proposed` give each evaluation loop’s scalar loss, with `scalar_error` denoting the original single-process exception. `reference` is the direct whole-batch loss.

For ABCDE on two processes, the observed order was ABCDEABC. The four local batches were AB, CD, EA and BC. Each contains two examples. Averaging their four means gives the first three examples double weight. The resulting loss was 3.447753. The proposed code gathers per-sequence losses, removes padding and averages five values. Each ID occupies one of the first three positions in exactly 72 permutations. This explains why averaging the original results over every order conceals the error.

## Rerun the two course loops

I ran this on macOS arm64 with Python 3.11 and CPU-only evaluation. Use a fresh environment on macOS or Linux, with curl and an available local port 29726. On Linux, use the PyTorch CPU index shown below. On macOS, omit the index option.

```sh
python3.11 -m venv .work/venv
. .work/venv/bin/activate
python -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install transformers==4.57.6 accelerate==1.16.0
python studies/loss/reproduce.py
python -S studies/loss/results.py --from-run .work/loss
```

The [runner](reproduce.py) fetches two pinned lesson files and verifies each SHA-256 digest before executing the selected Python blocks. Read the [original](https://github.com/huggingface/course/blob/8b893f0ede6c781045692a7f892f25a0c92b4805/chapters/en/chapter7/6.mdx) and [proposed](https://github.com/RahmatullohToirov/course/blob/a0d20a9d703e09a1c46172dd1ced63b9f3aeb334/chapters/en/chapter7/6.mdx) cells before running them. Cached lessons in `.work/loss` are verified again on each run. No model or dataset download is needed.

- Both versions use the proposed CPU-compatible setup to isolate evaluation. The original `fp16` constructor argument is unsupported by this Accelerate version.
- The runner seeds PyTorch with 41, initializes a one-layer GPT-2 with two heads, hidden size 16 and vocabulary size 32, then draws five 128-token sequences. It replaces the last sequence with zeros to make the effect visible. The model stays in evaluation mode with fixed weights.
- The two-process run uses a local batch size of two, even batches and no shuffling. The runner gathers row IDs independently and checks that the proposed collection keeps exactly the original IDs. Controls cover four examples with no repeats and a single repeated example. A separate check compares the weighted training objective with individual forward passes.
- Each sequence contributes 127 targets after shifting. With unequal numbers of unmasked targets, preserve loss sums and valid target counts per example until duplicates are removed, then divide the total loss by the total count.

The second command compares new measurements with the published CPU run at absolute tolerance 10⁻⁶. Different hardware and package versions can affect rounding or initialization. To deliberately replace the published CSV files and regenerate the browser data after reviewing the differences, append `--write` to the results command. Check the article text and run the tests again.

The [portfolio workflow](../../.github/workflows/checks.yml) audits the published data on every push. A manual run also repeats inference on a Linux CPU. The website works offline and replays the recorded values.

The [Hugging Face Course](https://github.com/huggingface/course/blob/8b893f0ede6c781045692a7f892f25a0c92b4805/LICENSE) is licensed under Apache 2.0. This repository contains my test harness and measurements. See the [code license](../../LICENSE) and [credits](../../README.md#limits-and-credits).
