# Interactive Tutorial

Explore a **synthetic watershed**. Change one input and all five steps update in your browser. The fixed reference uses the original notebook inputs. Values are in synthetic units throughout, separate from the Pearl River results.

<p class="legend"><span>Baseline</span><span>Current scenario</span> <a href="../framework/">Methods and notation →</a></p>

<div class="steps"><button aria-pressed="true" data-step="0">01 Economy</button><button aria-pressed="false" data-step="1">02 Land</button><button aria-pressed="false" data-step="2">03 River</button><button aria-pressed="false" data-step="3">04 Ocean</button><button aria-pressed="false" data-step="4">05 Attribution</button></div>
<div class="desk"><aside><div id="controls"></div><button id="reset">Restore baseline</button></aside><div id="plot" aria-live="polite"></div></div>

<section class="method" markdown="1" >

## How does demand change production?

Scale the three columns of Y independently. The 6 × 6 Leontief inverse L maps each six-entry column to induced production. I is the identity matrix and A contains technical coefficients. Sum across the three consumers to obtain x. Compare agriculture and industry within each region.

**Exact matrix operation · Synthetic output units**



$$
x=(I-A)^{-1}Y=LY\tag{4}
$$




</section>

<section class="method" markdown="1" hidden>

## Which producers release nutrients?

Change the release per unit output for each sector. In the study, D combines non-point and point releases (NPS and PS) for city r, sector i, species q and month m, in Gg N or Gg P. Intensity f is release per million CNY and F its diagonal matrix. Here the supplied intensities e give D = e ⊙ x. Each row of C partitions that direct release among consumers. Add across consumers to recover D without double counting.

**Exact embodied release calculation · Single synthetic constituent, no separate inventory model**



$$
D_{i,q,m}^{r}=NPS_{i,q,m}^{r}+PS_{i,q,m}^{r}\tag{1}
$$

$$
f_i^r=\frac{D_i^r}{x_i^r}\tag{5}
$$

$$
C=FLY\tag{6}
$$




</section>

<section class="method" markdown="1" hidden>

## How much reaches each outlet?

Transmission σ applies at each non-outlet node. The first three producers feed T1, the next two enter T2 and Delta industry drains to O2. T1 sends its remainder to O1 and T2 to O2. The 2 × 6 outlet block of P acts on six releases E = D. Losses accumulate at producers and tributaries.

**Exact synthetic network routing · Prescribed transmission replaces watershed simulation**



$$
\sigma_k=\frac{L_k^{out}}{L_k^{in}}\tag{7}
$$

$$
P_{ij}=\begin{cases}\displaystyle\prod_{k\in\mathrm{Path}(j\to i)}\sigma_k &\text{if a hydrological connection exists}\\0 &\text{otherwise}\end{cases}\tag{8}
$$

$$
L_{total}=P\cdot E\tag{9}
$$




</section>

<section class="method" markdown="1" hidden>

## Why does doubling the load change the response by less than twofold?

Adjust upstream demand and inspect a cell. The study integrates chlorophyll excess and oxygen deficit over time and area. This example has no chlorophyll, oxygen, volume or time fields. It computes the generator’s saturating index for two outlet loads M and a fixed 2 × 8 synthetic matrix K.

**Simplified illustration · Dimensionless response index, no CMOMS simulation**

Teaching equation from the synthetic data generator

$$
R_j=\frac{\sum_{o=1}^2 K_{oj}M_o}{1+0.2\sum_{o=1}^2 M_o},\quad j=0,\ldots,7
$$

The study instead uses these endpoint definitions.

$$
B^{EU}(x,y)=\sum_t\max(Chl_{surf}(x,y,t)-\theta_{Chl},0)\,\Delta t\tag{11}
$$

$$
B^{HY}(x,y)=\sum_t\max(\theta_{DO}-DO_{bot}(x,y,t),0)\,\Delta t\tag{12}
$$

$$
B^k(\Gamma)=\sum_\Gamma B^k(x,y)\,dA,\quad k\in\{EU,HY\}\tag{13}
$$

Here Δt is in days and dA in km². Thresholds are 10 µg L⁻¹ for surface chlorophyll-a and 3 mg L⁻¹ for bottom oxygen.


</section>

<section class="method" markdown="1" hidden>

## Which regional removal changes the response most?

Switch between physical production and final demand. Each group is removed independently from the current scenario. The study compares endpoint k with and without group s, integrating positive differences over area. Here the same subtraction is applied to eight synthetic indices with equal weights. Complete removal in the tutorial differs from the study’s 99.9% reduction.

**Exact subtraction · Simplified synthetic counterfactuals, no city–sector allocation**



$$
\Delta B_s^k(x,y)=B_0^k(x,y)-B_s^k(x,y)\tag{14}
$$

$$
R_s^k(\Gamma)=\frac{\sum_\Gamma\max(\Delta B_s^k(x,y),0)\,dA}{B_0^k(\Gamma)}\times100\%\tag{15}
$$


Residual = all-source net response minus the sum of the three separate net responses. It records non-additivity and can have either sign. Negative cell differences are included in net totals. Percentages use the current unperturbed sum and are undefined at zero. The paper’s [monthly N–P allocations and hotspot weights](framework.md#attribution) require additional data.

</section>

<details id="reproduce" markdown="1">
<summary>Reproduce locally</summary>

[Download the original notebook](https://raw.githubusercontent.com/agustina678/elro-framework/main/tutorial/elro_tutorial.ipynb) or [open it on GitHub](https://github.com/agustina678/elro-framework/blob/main/tutorial/elro_tutorial.ipynb). From the repository root run

```bash
conda env create -f environment.yml
conda activate elro
jupyter lab tutorial/elro_tutorial.ipynb
```

The notebook reads precomputed synthetic baseline and producer-removal responses. The browser evaluates the same function with the recovered K matrix, including new consumer-removal scenarios. The original data are in `tutorial/data/`.

</details>
