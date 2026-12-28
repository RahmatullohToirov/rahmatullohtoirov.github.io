# Rahmatulloh Toirov

[Research portfolio](https://rahmatullohtoirov.github.io/) · [Interactive research note](https://rahmatullohtoirov.github.io/marks.html) · [Hugging Face](https://huggingface.co/RahmatullohToirov)

I study how search systems rank results, how language models reason and when AI agents make mistakes. Open [the homepage](docs/index.html) locally to explore six projects in the illustrated grid or switch to a compact list. All four pages work offline. The charts, icons, tables and fonts are bundled.

[![Rahmatulloh Toirov. A trefoil knot built from Uzbek Latin and Cyrillic letters.](docs/assets/preview.png)](https://rahmatullohtoirov.github.io/)

## When five examples count as eight

[Try all 120 orders](https://rahmatullohtoirov.github.io/loss.html) · [Reproduce on CPU](studies/loss) · [Proposed fix in Hugging Face Course #1420](https://github.com/huggingface/course/pull/1420)

With two CPU processes, the course example counted three sequences twice. The validation loss changed when I reordered the same five inputs. I tested both evaluation loops over every permutation. The proposed change recovered the five-sequence reference within 0.00000024 on one and two processes. Run `python -S studies/loss/results.py` to check the [recorded measurements](docs/assets/loss) without installing packages.

## Open-source contributions

[Read the proposals and code reviews](https://rahmatullohtoirov.github.io/#contributions) · [Run the checks](studies/contributions)

In [TorchEval #252](https://github.com/meta-pytorch/torcheval/pull/252), I proposed moving sample weights to the same device as predictions and labels. I checked [480 weighted and unweighted AUROC scores](studies/contributions#torcheval-weighted-auroc) on Apple silicon using both scikit-learn and a direct count of positive-negative pairs.

For [TorchMetrics](studies/contributions#torchmetrics-reciprocal-rank), I checked how ties affect ranking metrics and tested a faster reciprocal rank calculation. The local experiment uses a pinned checkout. The [portfolio workflow](.github/workflows/checks.yml) also supports manual runs for the Hugging Face Course, Google FLEURS and JiWER checks.

## Selected findings

[Read the six comparisons](https://rahmatullohtoirov.github.io/findings.html) · [Download the one-page PDF](docs/rahmatulloh-toirov-research.pdf)

Each comparison links to an experiment, a report and a table at a fixed Git revision. The [verification script](studies/findings.py) fetches the six tables in [the source manifest](studies/sources.json), verifies their digests and recomputes the chart values. This checks the reported counts. Repeating model inference or collecting new timings requires the original project environments.

Run these commands with Python 3.11 or later and curl. For the browser and PDF steps, install Playwright 1.50.0 and its Chromium browser.

```sh
python -S studies/findings.py
python studies/browser.py
```

Pass `--workspace PATH` to the first command to use local checkouts at the listed revisions. To edit the findings, change [the template](studies/findings.template.html), run the first command with `--write`, then run `python studies/print_brief.py` to print the same page as a PDF.

### How many successful attempts are enough?

[Change the threshold](https://rahmatullohtoirov.github.io/findings.html#thresholds) · [Download 32 comparisons](docs/assets/thresholds.csv)

I used [Gatecheck’s task table](https://github.com/RahmatullohToirov/gatecheck-agent-reliability/blob/65765e92a0a6dedd35325c2b336e48268252e024/reports/reliability/tasks.tsv) to compare policies while holding the four observed attempts per task fixed. Under each policy I counted a task as passing if it succeeded at least **k** times. The example below uses o4-mini working alone without a supplied plan.

| Minimum successes | Standard | Workflow | Gained | Lost | Net |
|---|---:|---:|---:|---:|---:|
| 1 of 4 | 81 | 102 | 23 | 2 | +21 |
| 2 of 4 | 79 | 91 | 12 | 0 | +12 |
| 3 of 4 | 78 | 78 | 4 | 4 | 0 |
| 4 of 4 | 69 | 58 | 5 | 16 | -11 |

At three successes, the policies tie even though eight tasks switch sides. The four net changes add up to 22, the difference in successful attempts. This identity holds because each task with **s** successes clears exactly **s** thresholds. The script matches tasks by ID and counts both directions of change.

The eight settings reuse the same 114 simulated telecom tasks. The thresholds are exploratory, and the counts describe the recorded runs. This analysis uses [Sierra Research’s τ²-bench results](https://github.com/sierra-research/tau2-bench/tree/37199f36924c8896f5e048360691f8476cd89ba1/data/tau2/results/final) under their [MIT license](docs/assets/tau2-license.txt).

## How the lettering works

I drew the [trefoil](docs/assets/knot.js) by placing characters along a tube around a parametric curve. You can drag it, use the arrow keys or pause it. It stops rendering offscreen and starts still when reduced motion is enabled. The six project illustrations are original SVGs. The knot and illustrations are decorative. The interactive chart below the projects uses the actual retrieval ranks.

## What the top ten hide

For 900 Northern Uzbek questions, I changed the apostrophe character while holding every predicted position fixed. The source passage moved in at least one of two encoders for 601 questions. The top-ten score changed for 292. Another 309 had movement only below the cutoff.

This is an exploratory reanalysis of [my existing encoder study](https://huggingface.co/RahmatullohToirov/uzbek-apostrophe-restorer/tree/14590729190f5be2e4c6948b79104ed1012df898/studies/belebele/controls). It uses the unprefixed 128-token int8 runs of multilingual E5 small and paraphrase multilingual MiniLM. The study's 512-token E5 configuration with prefixes addresses a different question.

| Result in either encoder | Questions |
| --- | ---: |
| At least one nDCG@10 score changed | 292 |
| Rank changed, both scores stayed fixed | 309 |
| Both source ranks stayed fixed | 299 |

The [rank table](docs/assets/ranks.csv) has one row per question. `source` identifies one of 488 passages. The four numeric columns give one-based positions. The `straight` and `modifier` suffixes denote two spellings with identical mark positions. Lower ranks are better. Each question is counted once. A visible change takes precedence over a change below the cutoff.

## Reproduce the analysis

From a clone, run these commands with Python 3.11 or later and curl. The script checks SHA-256 digests of four archived tables before use. It compares both complete runs, then replaces the 20 affected questions with the whitespace controls and recomputes all three counts.

```sh
python -S -m unittest discover -s studies
python -S studies/ranks.py
```

To work offline, pass `--source` with a local copy of [the records directory](https://huggingface.co/RahmatullohToirov/uzbek-apostrophe-restorer/tree/14590729190f5be2e4c6948b79104ed1012df898/studies/belebele/controls/records). Add `--write` to regenerate the published CSV and chart data. The score check requires no model downloads. For the optional browser checks, install Playwright 1.50.0 and Chromium, then run `python studies/browser.py`. Use `--capture` to rebuild the no-script artwork and the social previews.

## Limits and credits

The 900 questions reuse passages, and the mark omissions were simulated. The source passage is a proxy for relevance. A rank change can be too small or too far down the list to affect a reader. The interactive cutoffs illustrate sensitivity. They were chosen after seeing the results.

The study builds on [Belebele](https://aclanthology.org/2024.acl-long.44/) by Bandarkar et al. (2024), [multilingual E5 small](https://huggingface.co/intfloat/multilingual-e5-small) and [paraphrase multilingual MiniLM](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2). This repository redistributes derived ranks only. The [source study](https://huggingface.co/RahmatullohToirov/uzbek-apostrophe-restorer/tree/14590729190f5be2e4c6948b79104ed1012df898/studies/belebele/controls) documents the original transforms and encoder revisions.

Code is available under [MIT](LICENSE). The notes and derived results are © 2026 Rahmatulloh Toirov, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [DM Sans](docs/assets/dm-sans-OFL.txt) and [IBM Plex Mono](docs/assets/ibm-plex-mono-OFL.txt) retain their respective licenses.

The GitHub, LinkedIn and Hugging Face logos come from [SVGL](https://svgl.app/). The respective brands retain their rights to the marks.
