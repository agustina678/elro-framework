# ELRO: Economy–Land–River–Ocean

## Overview

ELRO links economic activity, land nutrient releases, river transport and coastal responses. The PRB–PRE application concerns the Pearl River Basin–Estuary; the tutorial uses entirely synthetic data.

## Framework architecture

![Conceptual ELRO architecture](docs/assets/framework.svg)

The five reusable operators in [`elro/`](elro/) describe economy, land, river, ocean and attribution. Nutrient-chain attribution follows release locations; supply-chain attribution associates the same releases with final demand.

## Tutorial

Open [`tutorial/elro_tutorial.ipynb`](tutorial/elro_tutorial.ipynb) in Jupyter. Inputs in `tutorial/data/` are synthetic; `tutorial/make_demo_data.py` regenerates them.

## PRB–PRE application

[`analysis/`](analysis/) contains the case-study scripts. Licensed or restricted inputs and the external coastal model are not distributed. See [case study](docs/case_study.md) for the reproducibility boundary.

## Figure source data

[`source_data/`](source_data/) contains selected processed source-data workbooks for manuscript Figures 2–4. Figure 1 is conceptual. Panel-level completeness and supplementary source data remain to be checked.

## Installation

```bash
conda env create -f environment.yml
conda activate elro
jupyter lab tutorial/elro_tutorial.ipynb
pytest tests
```

Build the documentation with `mkdocs build`. See [`docs/`](docs/) for the scientific interfaces.

## Citation

See [`CITATION.cff`](CITATION.cff). Manuscript authors, publication details and DOI will be added when confirmed.
Code is distributed under the MIT license; the data license and permissions must be confirmed separately.
