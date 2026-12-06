# Synthetic tutorial

--8<-- "assets/elro/river-demo.html"

Open `tutorial/elro_tutorial.ipynb` from the repository after creating the environment:

```bash
conda env create -f environment.yml
conda activate elro
jupyter lab tutorial/elro_tutorial.ipynb
```

The inputs in `tutorial/data/` and the coastal response are synthetic. They demonstrate interfaces and do not reproduce PRB model results. Run `python tutorial/make_demo_data.py` only when regeneration is desired.
