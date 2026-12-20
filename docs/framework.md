# A process-based transferable economy-land-river-ocean framework

ELRO enables coastal impacts to be traced continuously back to production sources and final consumption drivers. The framework can be applied to river basins and coastal seas worldwide by adapting each of its four systems to the region of interest.

## Transferring ELRO across regions

Start with a coastal receptor and define the catchments that supply it. The economic boundary can extend beyond those catchments to include distant consumers. Select the regional accounts, release inventory, watershed model and coastal model for the study area. Preserve source identities, units and nutrient mass across the interfaces, and evaluate the models against regional observations.

The Pearl River Basin and its adjacent coastal ocean provide the demonstration below. The regional settings and numerical results apply to that system in 2018.

ELRO follows nutrient releases through a river network to the coast. The **nutrient chain** retains the producing city and sector. The **supply chain** assigns the same releases to final demand while preserving the physical routing origin. Outlet totals agree in both accounts.

<figure id="figure-1">
<button class="enlarge" aria-label="Enlarge Figure 1"><img src="../assets/publication/image1.png" loading="lazy" alt="Figure 1 | Process-based economy-land-river-ocean framework for coastal impact attribution. a, Global context of terrestrial net anthropogenic nitrogen inputs (NANI) and reported coastal hypoxia. The nitrogen background shows NANI in 2015 at a spatial resolution of 5 arc minutes (27). b, General framework linking final consumption and production to nutrient release, river transport and coastal ecological responses. c, Application to the Pearl River Basin and adjacent coastal ocean, coupling a city-level multiregional input-output model (MRIO), spatially resolved nutrient inventories, the Soil and Water Assessment Tool (SWAT) and the China Sea Multiscale Ocean Modeling System (CMOMS) to attribute eutrophication and hypoxia along nutrient pathways and supply chains."></button>
<figcaption>Figure 1 · Select to enlarge &nbsp; / &nbsp; <a href="../source_data/">Model resources →</a><p>Figure 1 | Process-based economy-land-river-ocean framework for coastal impact attribution. a, Global context of terrestrial net anthropogenic nitrogen inputs (NANI) and reported coastal hypoxia. The nitrogen background shows NANI in 2015 at a spatial resolution of 5 arc minutes (27). b, General framework linking final consumption and production to nutrient release, river transport and coastal ecological responses. c, Application to the Pearl River Basin and adjacent coastal ocean, coupling a city-level multiregional input-output model (MRIO), spatially resolved nutrient inventories, the Soil and Water Assessment Tool (SWAT) and the China Sea Multiscale Ocean Modeling System (CMOMS) to attribute eutrophication and hypoxia along nutrient pathways and supply chains.</p></figcaption>
</figure>

[Economy](#economy) · [Land](#land) · [River](#river) · [Ocean](#ocean) · [Attribution](#attribution)

## Economy

**Economic drivers.** Link final demand to production through the regional supply network. In the demonstration, the environmentally extended multiregional input–output system covers 313 Chinese cities and 42 sectors. A transaction from sector i in city r to sector j in city s is divided by the purchasing sector’s output. A contains these coefficients, I is the identity and L is the Leontief inverse. Applying L to a final demand vector Y captures both direct and indirect production.

$$
a_{ij}^{rs}=\frac{z_{ij}^{rs}}{x_j^s}\tag{2}
$$

$$
x=Ax+Y\tag{3}
$$

$$
x=(I-A)^{-1}Y=LY\tag{4}
$$

## Land

**Terrestrial nutrient emissions.** Map each release to its physical source location and hydrological unit. Preserve the producing sector and associated final demand as separate labels.

For each of 46 basin cities r, sector i, species q and month m of 2018, the inventory combines agricultural non-point losses with point sources including domestic and industrial wastewater, livestock and aquaculture. The five forms are organic N, ammonium, nitrate, particulate P and soluble P. Loads are in Gg N or Gg P.

$$
D_{i,q,m}^{r}=NPS_{i,q,m}^{r}+PS_{i,q,m}^{r}\tag{1}
$$

$$
f_i^r=\frac{D_i^r}{x_i^r}\tag{5}
$$

$$
C=FLY\tag{6}
$$

With species and month implicit, f gives release per million CNY and F is its diagonal matrix. C assigns embodied releases to demand. Source-specific spatial weights place releases in landscape units. Household and environment-and-ecology releases are excluded from economic allocation. Atmospheric deposition and other unresolved inputs remain in the baseline forcing.

## River

**River transport.** Route each nutrient form through the regional channel network. Tributary convergence, retention and flow partitioning determine how much reaches each estuarine outlet.

SWAT+ (Revision 62.0.0) resolves land export and channel processes. Excluding three station units from 694 landscape unit–channel units leaves 691 routing nodes. For each species and month, inflow and outflow give a transmission fraction bounded by zero and one. Transmission is set to zero when inflow is non-positive. Matrix rows represent receptors i and columns represent sources j. E contains spatially assigned releases.

$$
\sigma_k=\frac{L_k^{out}}{L_k^{in}}\tag{7}
$$

$$
P_{ij}=\begin{cases}\displaystyle\prod_{k\in\mathrm{Path}(j\to i)}\sigma_k &\text{if a hydrological connection exists}\\0 &\text{otherwise}\end{cases}\tag{8}
$$

$$
L_{total}=P\cdot E\tag{9}
$$

The 60 monthly, species-specific matrices treat transformation out of a species as loss. The routing code accumulates all connected paths, weighting each branch by its split and applying transmission upstream of the receptor. The western outlets are Modaomen, Jitimen, Hutiaomen and Yamen. The eastern outlets are Humen, Jiaomen, Hongqimen and Hengmen.

## Ocean

**Coastal physical–biogeochemical responses.** Couple outlet fluxes to a regional ocean model that resolves circulation, mixing, biological production and oxygen dynamics.

The eight outlet loads feed 13 river forcing points in the China Sea Multi-scale Ocean Modeling System (CMOMS). For outlet j, month m and component c, monthly mass M (kg), atomic mass MW (g mol⁻¹) and freshwater volume V (m³) give concentration in mmol m⁻³. The forcing conserves total N across six tracers and combines both P forms as phosphate.

$$
C_{j,m,c}=\frac{M_{j,m,c}\times10^6}{MW_c\,V_{j,m}}\tag{10}
$$

The 400 × 441 grid has 30 terrain-following layers. Plume transport, stratification and mixing affect surface phytoplankton growth and the oxygen available for remineralisation at depth. The primary surface chlorophyll-a threshold is 10 µg L⁻¹. The bottom dissolved oxygen threshold is 3 mg L⁻¹.

$$
B^{EU}(x,y)=\sum_t\max(Chl_{surf}(x,y,t)-\theta_{Chl},0)\,\Delta t\tag{11}
$$

$$
B^{HY}(x,y)=\sum_t\max(\theta_{DO}-DO_{bot}(x,y,t),0)\,\Delta t\tag{12}
$$

$$
B^k(\Gamma)=\sum_\Gamma B^k(x,y)\,dA,\quad k\in\{EU,HY\}\tag{13}
$$

The time weight Δt is in days and cell area dA in km². Over domain Γ the cumulative eutrophication burden (CEB10) is in µg L⁻¹ km² d and the cumulative hypoxia deficit (CHD3) in mg L⁻¹ km² d.

## Attribution

Thirteen simulations compare the baseline with removals of three production regions, four consumption regions, all attributable sources and four outlet pairs. The perturbations retain 0.1% of the targeted load. Other forcing stays fixed. Each regional experiment s uses the same baseline 0 for endpoint k.

$$
\Delta B_s^k(x,y)=B_0^k(x,y)-B_s^k(x,y)\tag{14}
$$

$$
R_s^k(\Gamma)=\frac{\sum_\Gamma\max(\Delta B_s^k(x,y),0)\,dA}{B_0^k(\Gamma)}\times100\%\tag{15}
$$

Figure 2 integrates positive local responses. Increases in burden are tracked separately. Independent removal responses are non-additive. For Figure 3 the monthly regional response is distributed among contributors i using delivered nitrogen and phosphorus shares, with α = 0.5 and sensitivity tests at 0.25 and 0.75.

$$
S_{i,r,m}^{X}=\frac{L_{i,r,m}^{X}}{\sum_i L_{i,r,m}^{X}},\quad X\in\{N,P\}\tag{16}
$$

$$
w_{i,r,m}^{NP}(\alpha)=\alpha S_{i,r,m}^{N}+(1-\alpha)S_{i,r,m}^{P}\tag{17}
$$

$$
C_i^k=\sum_m w_{i,r(i),m}^{NP}(\alpha)R_{r(i),m}^k\tag{18}
$$

Here r(i) denotes release region or final demand region. Monthly positive responses use the annual baseline denominator. Allocations close within each region and month. Figure 3 normalises each panel separately.

For Figure 4, the upper decile of positive burden cells is partitioned at 113.8° E. Eight-neighbour components are retained in descending burden order to cover 90% of the selected burden on each side. The outlet-pair weights use net responses relative to the outlet experiments’ own baseline.

$$
\omega_{o,h}^{k}=\frac{\max(0,R_{o,h}^{k,net})}{\sum_{o'}\max(0,R_{o',h}^{k,net})}\tag{19}
$$

The all-attributable positive response is distributed by normalised monthly regional responses. Outlet weighting then redistributes city–sector shares within regional totals. These are allocations of simulated responses, not independent city experiments.

[Examine the Pearl River results →](case_study.md)
