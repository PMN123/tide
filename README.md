# Tide

**What changes when some results never make it into the record?** Tide simulates three ways a study can lose data. Compare every estimate with the smaller set a reader would actually see.

[Download the offline lab](https://github.com/PMN123/tide/raw/refs/heads/main/demo/Tide.html) · [Read the simulation](tide/challenge.py) · [Check the counts](tests/test_report.py)

![Tide compares 1,998 simulated estimates with 905 reported estimates in an interactive histogram.](demo/preview.png)

## Try a counterexample

Open the downloaded [Tide.html](demo/Tide.html) in a browser. The file includes the data, chart and controls. It runs offline.

1. In **Selective reporting**, 418 of 1,998 estimates exceed 1.96 standard errors in magnitude. Among reported rows, 248 of 905 do. The share rises from **20.9% to 27.4%**.
2. Switch to **Subgroup difference**. The shares are now **17.1% and 31.6%**. Only 152 of the 666 subgroup differences are visible.
3. Choose **Site dropout**. For this same estimate type the shares are **9.9% and 10.5%**. Here the decision to report never checks the size of the measured effect. A gap alone does not prove someone selected results by size.
4. Move the cutoff to count a different part of the distribution. The reporting decisions stay fixed. Select a bar, expand **Inspect the counts**, or download the counts as CSV.

All numbers above are from the included seed 710. These are invented examples. They cannot establish how often reporting bias occurs in real research.

## Generate a different sample

Use CPython 3.13–3.15. The generator and unit tests use only the standard library.

```sh
python3 -m tide --seed 42 --out report.html
python3 -m unittest discover -s tests
```

Open `report.html` locally. Each run takes a seed from 0 through 4,294,967,295 and writes a new file. Choose another path if a file exists. To reproduce the included example, use `--seed 710` and a fresh output name.

## Under the hood

| Simulation | Source of missing rows | Dependence between estimates |
| --- | --- | --- |
| [Selective reporting](tide/challenge.py) | Studies can disappear. Larger absolute ratios have a higher reporting probability above 1.96. | Overall, subgroup and interaction estimates share measurement error. |
| [Site dropout](tide/worlds.py) | Fewer pairs of sites survive later visits. Some omit subgroup tables. | Site effects carry over between visits. |
| [Missing records](tide/stepped.py) | An entire file, its later visits or its subgroup tables can be absent. | Each simulated person keeps their first enrollment time across visits. |

The [report builder](tide/report.py) retains the absolute estimate divided by its standard error, grouped by estimate type and reporting status. It drops study IDs and latent effects. Each estimate contributes one count, so studies with more observations have more weight. The simulated rows overlap and should not be treated as independent participants.

The [browser view](tide/view.html) compares the original ratios using a strict `>` cutoff. Histogram bins are 0.25 wide with an overflow bin starting at 5. The CSV includes the seed, filters, bin boundaries, observed and missing counts, and the number above the cutoff for both groups. The empty last upper bound means there is no ceiling.

## Verification

The Python suite checks repeatability, group algebra, event-time moments, exact preview reproduction, invalid inputs and protection against overwriting files. An optional browser test exercises all 12 filter combinations at four widths, keyboard controls, chart bins, CSV downloads, exact equality and an empty reported group.

```sh
npm install --no-save --no-package-lock playwright@1.62.1
npx playwright install chromium
node tests/browser.cjs
```

## Scope and credits

This is a standalone teaching tool built with OpenAI Codex assistance for the simulations, interface, documentation and tests. It uses synthetic measurements only. It contains no participant records, competition data, fitted predictors or submission files. The reporting mechanisms are design choices, and the complete data are visible only because the studies are simulated.

[MIT license](LICENSE)
