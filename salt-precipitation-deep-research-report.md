# Thermodynamic and Kinetic Modeling of Sodium Sulfate Precipitation in Methanol–Water Systems and Implications for Precipitator Design and SembaSMB Integration

## Executive summary

The literature base for **equilibrium thermodynamics** of Na₂SO₄ in methanol–water is meaningfully stronger than the literature base for **precipitation kinetics**. Direct experimental studies exist for Na₂SO₄ solubility in water–methanol over broad temperature ranges, for saturated-solution density and viscosity, and for mixed-solvent vapor–liquid/solid–liquid equilibrium. Across those studies, the consistent qualitative result is that **methanol strongly depresses Na₂SO₄ solubility**, while **pure methanol behaves as an essentially insoluble limit** for sodium sulfate. Rigorous model families used on this system or on very close analogs include **extended UNIQUAC**, **mixed-solvent Pitzer-type models**, **transfer-Gibbs-energy formulations**, and more recent **mixed-solvent local-composition/correlation models**. What is still limited is a broadly accepted, openly parameterized Na₂SO₄–MeOH–H₂O model that is validated across the full solvent-composition and temperature space a process designer would want. citeturn16search0turn14search5turn15search11turn15search2turn42search6

The **kinetics literature is much thinner**, especially for **neutral Na₂SO₄ precipitation from water by methanol addition**. In the primary literature surfaced here, the most relevant Na₂SO₄-specific kinetic rate laws come from **salting-out in sulfuric-acid/methanol media** in MSMPR operation, supplemented by **batch methanol salting-out CSD studies** and by **aqueous mirabilite induction/growth studies** that are mechanistically relevant but not numerically transferable without refitting. That means the defensible engineering strategy is not to import literature constants directly, but to import the **rate-law structure**—supersaturation-dependent nucleation and growth, plus optional agglomeration—and then estimate the constants in your own solvent-composition and temperature window. citeturn19search2turn20search2turn23search2turn23search3turn24search1turn25search0turn25search1

For design, this should be treated as an **antisolvent crystallization problem dominated by local supersaturation control**. Final methanol fraction determines yield, but **micromixing, staging of methanol addition, seed loading, residence time, and temperature control** determine whether the process makes filterable crystals or fines. The lowest-risk design is therefore a **seeded semibatch or staged MSMPR configuration**, with **high-intensity contact only at the methanol injection point**, followed by a separate **growth/aging zone**, explicit **temperature control**, and integrated **methanol recovery** from the mother liquor. The current SembaSMB repository is already modular and computes cycle-averaged outlet streams, so the safest software path is to build the precipitor first as a **downstream module driven by SMB outlet compositions**, and only later to attempt a fully periodic SMB–precipitator co-simulation. citeturn28search0turn28search1turn45search11turn27search0turn30view0turn31view0turn38view1turn38view2

## Thermodynamic landscape

The direct Na₂SO₄ thermodynamic data most relevant to methanol precipitation come from a small but important sequence of papers. One study measured Na₂SO₄ solubility in water and aqueous methanol from **10 to 50 °C** and also measured saturated-solution density; it reported that methanol greatly reduces solubility and that Na₂SO₄ is essentially insoluble in pure methanol. An earlier study at **40 °C** reported **solubility, density, and viscosity** over the full range from dilute to saturated solutions. A later mixed-solvent equilibrium study used literature Na₂SO₄ solubilities in water–methanol to support a ternary water–methanol–Na₂SO₄ SLE/VLE model, and a recent 2025 study extended low-temperature water–methanol solubility measurements for Na₂SO₄ and related salts. For design work, these papers mean that a credible model can and should be anchored to **measured \(C^*(T,z_{\mathrm{MeOH}})\)** rather than to generic salting-out heuristics. citeturn16search0turn14search5turn15search11turn14search0

A second thermodynamic issue is **solid-phase identity**. Sodium sulfate is not a one-solid system in water: the aqueous Na₂SO₄ phase diagram contains **hydrate and anhydrous domains** and metastable behavior, and modern thermodynamic treatments of Na₂SO₄–H₂O explicitly review and correlate those phase boundaries with Pitzer-type methods. In methanol-containing mixtures, however, the literature found here is much richer in **solubility data** than in **definitive phase-identification data**, so a process model should not hard-code “thenardite” or “mirabilite” without experimental confirmation. This matters because the solid phase changes the molecular-weight basis, slurry density, equilibrium relation, and crystallization enthalpy. citeturn26search11turn17search0

A third issue is **medium specificity**. The sulfuric-acid/methanol Na₂SO₄ literature is useful, but it is **not** the same thermodynamic problem as neutral water–methanol. In fact, spectroscopic work on methanol with sulfuric acid found evidence for formation of **methyl hydrogen sulfate**, so acid-rich Na₂SO₄/H₂SO₄/MeOH systems should be treated as chemically distinct from neutral Na₂SO₄/H₂O/MeOH systems. This is one of the main reasons to separate the literature into a neutral mixed-solvent branch and an acid salting-out branch instead of blending them indiscriminately. citeturn41search1turn41search7

The practical model hierarchy is summarized below.

| Model class | Core idea | What it can do well | What it needs | Best use in your project |
|---|---|---|---|---|
| Empirical solubility surface | Fit \(C^*(T,z_{\mathrm{MeOH}})\) directly with algebraic correlations | Fast interpolation, optimization, screening | Dense solubility grid | First implementation and process optimization |
| Transfer-Gibbs-energy model | Represent solvent effects via Gibbs energy of transfer between water and mixed solvent | Useful physical interpretation of salt transfer | Transfer parameters plus pure-water reference data | Mid-level physical model when data are limited |
| Mixed-solvent Pitzer family | Electrolyte model with long-range ionic interactions adapted to mixed solvents | Strong choice for electrolyte thermodynamics and salting-out interpretation | Salt-specific mixed-solvent parameters | Rigorous offline thermodynamic package |
| Extended UNIQUAC / e-UNIQUAC | Local-composition + electrolyte terms for SLE/VLE in mixed electrolytes | Rigorous SLE and VLE for alcohol–water–salt systems | Binary interaction parameters, solvent-property functions | Rigorous equilibrium and solvent-recovery studies |
| E-NRTL in mixed solvents | NRTL short-range + ionic terms, with consistency corrections | Good for MIAC/VLE when parameters exist | Careful parameter regression and model consistency | Later-stage model if sulfate data are generated |
| Recent local-composition correlation models | Newer mixed-solvent regressions for water–methanol salts | Low-temperature datasets and modern regressions | Paper-specific adjusted parameters | Secondary benchmark rather than first choice |

This comparison is synthesized from the Na₂SO₄-in-methanol/water papers, the methanol–water–salt extended UNIQUAC and extended Pitzer studies, the semiempirical mixed-solvent solubility model literature, and the recent mixed-solvent electrolyte benchmark and review papers. The key gap is not the absence of model families; it is the absence of a widely adopted **open sulfate parameter set** in methanol–water that covers the whole design space. citeturn15search2turn15search13turn15search11turn42search6turn43search9turn44search0turn44search3turn44search8

For implementation, I would use a **two-level thermodynamic strategy**. Level one is an empirical or semiempirical \(C^*(T,z_{\mathrm{MeOH}})\) surface used directly in simulation and optimization. Level two is a rigorous electrolyte model—preferably **mixed-solvent Pitzer** or **extended UNIQUAC/e-UNIQUAC**—used offline to reconcile new data, check extrapolations, and eventually replace the surrogate if the data become good enough. That split is analytically conservative and software-practical. citeturn15search2turn15search11turn42search6turn43search1

## Kinetic landscape

The single most important kinetic conclusion is that **direct rate-law literature for neutral Na₂SO₄ antisolvent precipitation in water–methanol is sparse**. In the sources found here, the clearest Na₂SO₄-specific mechanistic dataset is the **MSMPR salting-out study in sulfuric acid with methanol/water antisolvent**, supported by a related thesis and later secondary summaries. A separate batch study analyzed Na₂SO₄ CSD during methanol salting-out from concentrated sulfuric acid and identified strong effects of methanol dosage, agitation, temperature, and residence time on size distribution. That literature is highly valuable structurally, but because the solvent medium is acidic, its constants should be treated as **priors** or **initial guesses**, not as neutral water–methanol truth. citeturn19search2turn23search2turn23search3turn20search2turn41search17

Within that acid/methanol MSMPR system, the reported kinetic picture is still very useful. The crystal growth kinetic order was **essentially unity**, \(g \approx 1\), and the nucleation kinetic order was **about 2.11**. The fitted temperature dependences implied that higher temperature increased growth and the apparent nucleation constant decreased with temperature, leading the authors to conclude that **high temperature, high crystal suspension density, and long residence time** favor larger Na₂SO₄ crystals. Those are exactly the directions a designer would expect if the goal is not merely high yield, but large, filterable particles. citeturn23search2turn23search3

For **neutral sodium sulfate**, the best mechanistic analogs come from aqueous mirabilite studies. Seeded growth experiments at 18–20 °C found that the growth rate was **parabolic in supersaturation at low supersaturation** and transitioned toward **linear dependence at higher supersaturation**, consistent with BCF-type behavior and surface-diffusion control. A separate constant-temperature turbidity-titration study quantified induction times and metastable-zone data for sodium sulfate decahydrate over supersaturation ratios of roughly **1.01–1.43** and temperatures from **7 to 22 °C**. Ultrasound studies showed, unsurprisingly, that induction time drops and nucleation accelerates under sonication. These papers do not supply neutral MeOH–water constants, but they strongly support the **choice of kinetic structure**: a supersaturation-dependent induction step, a seeded growth law, and a PBM capable of representing fines. citeturn25search0turn25search1turn24search1turn24search0turn24search8

The consequence is that the most defensible kinetic framework is a **modular one**: start with size-independent growth plus primary/secondary nucleation, then add agglomeration only if the experiments require it. I did not find a Na₂SO₄–MeOH paper that robustly parameterized an agglomeration kernel. If your microscopy, FBRM, or filtration tests show clustering, then it is reasonable to borrow generic agglomeration PBM structure from mineral-precipitation literature and fit the kernel yourself rather than invent a sodium-sulfate-specific kernel from thin evidence. citeturn26search1turn26search9turn45search11

A practical kinetic model hierarchy is below.

| Kinetic level | Representative expression | Parameters | What it captures | Recommended role |
|---|---|---|---|---|
| Induction-time model | \(\ln \tau_{\mathrm{ind}} = A + B/(\ln S)^2\) or similar | Interfacial-energy surrogate, temperature dependence | First crystal appearance and MSZW | Unseeded screening and controller design |
| Seeded growth law | \(G = k_g \sigma^g\) or low-\(\sigma\) parabolic BCF form | \(k_g, E_g, g\) | Growth-dominant seeded operation | Core law for scale-up |
| Nucleation law | \(B_0 = k_b \sigma^b\) or \(B_0 = k_b M_T^j \sigma^b\) | \(k_b, E_b, b, j\) | Fines generation and seed demand | Essential for yield–PSD tradeoff |
| Steady MSMPR model | \(n(L)=\frac{B_0}{G}\exp[-L/(G\tau)]\) | \(B_0, G, \tau\) | Continuous PSD and characteristic size | Best first continuous model |
| Dynamic PBM | \(\partial_t n + \partial_L(Gn)=B-D+\cdots\) | Kinetic laws plus feed/addition policy | Batch/semibatch/cascade transients | Best general-purpose process model |
| Agglomeration-extended PBM | Add \(B_{\mathrm{agg}}-D_{\mathrm{agg}}\) | Kernel constants | Clustering and oversized granules | Only if experiments show it |

The table condenses the Na₂SO₄-specific MSMPR and batch work, the aqueous mirabilite kinetic literature, and the general antisolvent PBM literature used for parameter estimation and dynamic simulation. citeturn19search2turn20search2turn23search2turn25search0turn24search1turn45search11turn28search1

## Precipitator design principles

The central design principle is simple: **yield is controlled by final equilibrium, but PSD is controlled by the supersaturation trajectory**. In antisolvent crystallization, a poor mixer can create a perfect final mother-liquor composition and still produce unusable crystals because the local methanol concentration near the injection point briefly drives supersaturation far above the metastable region. Concentration-control work in antisolvent crystallization, dynamic PBM studies, and industrial patent literature all point in the same direction: **track or limit supersaturation**, do not just meter methanol to a final composition. citeturn28search0turn28search21turn45search11turn39search6

That principle matches the Na₂SO₄ literature. The sulfuric-acid/methanol MSMPR work found that conditions favoring more growth and less nucleation—higher temperature, higher suspension density, longer residence time—produce larger crystals. The 1996 bittern-by-methanol process also showed that methanol-based Na₂SO₄ recovery can be quite fast, reporting more than 94% recovery at about 20 minutes residence time under its specific chemistry and operating conditions. So the target is **not** maximal instantaneous precipitation; it is **controlled precipitation plus enough growth time**. citeturn23search3turn40search4

For equipment selection, the comparison that matters most is below.

| Precipitator type | Strongest use case | Main control handles | Typical advantage | Main risk |
|---|---|---|---|---|
| Seeded semibatch stirred tank | Lab development and flexible production | Methanol feed profile, seed charge, jacket temperature | Easiest to instrument and regress kinetically | Broad batch-to-batch variability if mixing is inconsistent |
| Single-stage MSMPR | Continuous operation with moderate PSD demands | Residence time, feed/antisolvent ratio, solids holdup | Directly compatible with literature MSMPR kinetics | Sensitive to high fines if supersaturation is not staged |
| Two- or three-stage MSMPR cascade | Continuous operation with better PSD control | Stage temperatures, antisolvent split, interstage recycle | Separates nucleation from growth, best for scale-up | More complex controls and more solvent inventory |
| Static mixer plus aging tank | Fast micromixing followed by controlled growth | Injection geometry, recycle ratio, downstream hold time | Excellent for controlling local supersaturation | Fouling or plugging at the contact point |
| Draft-tube-baffle / forced-circulation crystallizer | Larger crystal targets and higher slurry density | Circulation rate, classification, fines destruction | Robust solids suspension and industrial familiarity | Overdesign if kinetics are still uncertain |

This table synthesizes the Na₂SO₄ MSMPR/batch literature, the broader antisolvent PBM and concentration-control literature, and the continuous-crystallization process literature. The strongest first pilot choice here is usually **seeded semibatch** for parameter estimation and **one- or two-stage MSMPR** for continuous demonstration. citeturn19search2turn20search2turn28search0turn28search1turn28search2turn28search20turn45search11

My recommended baseline flowsheet is a **two-zone design**. Zone A is a high-intensity contactor where feed, recycle mother liquor, and the first fraction of methanol meet. Zone B is a lower-intensity seeded crystallizer or MSMPR where the crystals grow. If final yield requires a high methanol fraction, reach that composition **after** crystals exist, not before. This recommendation is partly inferential, but it follows directly from the sodium sulfate nucleation/growth exponents and from the general antisolvent-control literature: raising supersaturation increases growth, but it often increases nucleation much faster. citeturn23search2turn23search3turn28search0turn45search11

The process concept below reflects that logic and also aligns with modular downstream coupling from SMB.

The flow below follows the antisolvent-crystallization design framework and matches the current modular structure of the SembaSMB repository, where a downstream unit can be attached to outlet streams without first rewriting the SMB core. citeturn27search0turn30view0turn31view0

```mermaid
flowchart LR
    A[SMB extract or raffinate stream] --> B[Feed equalization and salt assay]
    B --> C[Seed slurry tank]
    C --> D[Fast methanol contactor]
    D --> E[Growth tank or MSMPR]
    E --> F[Solid-liquid separation]
    F --> G[Crystal wash and drying]
    F --> H[Mother liquor]
    H --> I[Methanol recovery]
    I --> J[Recovered methanol recycle]
    I --> K[Water-rich recycle or purge]
    J --> D
    K --> B
```

Instrumentation should be designed around the actual levers of failure. At minimum, use **temperature**, **flow**, and **density/refractive-index-based solvent composition** measurement on the liquid side; **turbidity**, **imaging/FBRM if available**, and **slurry density** on the solids side; and off-line ion analysis for Na⁺/SO₄²⁻ closure. Methanol recovery should be treated as part of the crystallization design, not an afterthought, because ASC economics depend on solvent recycle. citeturn27search0turn45search0turn28search21turn45search4

Safety is non-optional here. Methanol is a **Class IB flammable liquid** with flash point around **52 °F**, explosive limits around **6–36 vol % in air**, and acute toxicity through inhalation, skin absorption, or ingestion; authoritative hazard data also emphasize ignition, flashback, and toxic-gas hazards in fires. That means **closed handling, inerting where justified, explosion-proof electrical classification, vapor detection, and careful solvent recovery ventilation** should be part of the base design. If sulfuric acid is present, add corrosivity and methanol–acid side-reaction risk to the hazard review. citeturn46search0turn46search4turn46search15turn41search7

## Model architecture for SembaSMB

The current codebase in entity["company","GitHub","Git repository host"] is a modular Pyomo DAE SMB/TMB chromatography model. The repository README says the project contains modularized model code in `src`, and the source tree contains separate modules for configuration, discretization, isotherms, metrics, the core SMB model, optimization, plotting, and the solver. The present default configuration uses four components—`GA`, `MA`, `Water`, and `MeOH`—and the isotherm helper returns fixed parameter tuples for `L`, `MLL`, and `MLLE` cases. The core SMB model uses continuous sets in axial position and time, solves liquid/solid mass balances with axial dispersion and LDF-type mass transfer, and the metrics/optimization modules already compute average extract and raffinate compositions and optimize flowrates and switching time. citeturn30view0turn31view0turn37view0turn38view0turn34view0turn38view1turn38view2turn38view3

That architecture suggests a clear integration order. **Do not** try to put a full precipitation PBM inside the SMB model first. The current SMB core is already a DAE discretized in time and space; adding a crystal-size coordinate inside the same NLP would massively increase problem size. The lower-risk path is to add a **downstream precipitation module** that consumes either (a) **cycle-averaged SMB outlet streams** or (b) later, the full periodic outlet trajectory. Conveniently, the repository already exposes the first option: `compute_outlet_averages` and the optimization code both build average extract/raffinate concentrations from the SMB state. citeturn38view1turn38view2turn34view0turn38view3

The most useful mathematical structure for the precipitation module is:

\[
\frac{dV}{dt} = F_f + F_a - F_o
\]

\[
\frac{d(C_s V)}{dt} = F_f C_{s,f} + F_a C_{s,a} - F_o C_s - r_{\mathrm{cryst}}V
\]

\[
\frac{d(TV)}{dt} = \frac{1}{\rho C_p}\left(\sum F h_{\mathrm{in}} - F_o h - UA(T-T_j) + Q_{\mathrm{mix}} + Q_{\mathrm{cryst}}\right)
\]

with a thermodynamic closure

\[
\sigma = \max\!\left(0,\frac{C_s}{C^*(T,z_{\mathrm{MeOH}})}-1\right)
\]

or, when you have a rigorous electrolyte model,

\[
S = \frac{a_{\mathrm{Na^+}}^2 a_{\mathrm{SO_4^{2-}}}}{K_{sp,s}(T,z_{\mathrm{MeOH}})}, \qquad \sigma = \max(0,S^{1/3}-1).
\]

This “equilibrium + kinetic source term” structure is standard for antisolvent dynamic simulation and MSMPR rate-regression, while remaining simple enough to implement as a separate unit operation. citeturn45search11turn28search1

For kinetics, use

\[
G = k_g \exp\!\left(-\frac{E_g}{RT}\right)\sigma^{g}
\]

\[
B_0 = k_b \exp\!\left(-\frac{E_b}{RT}\right) M_T^{j}\sigma^{b}
\]

with \(g\) and \(b\) initially seeded from literature structure—especially \(g\approx 1\) and \(b\approx 2.11\) as a prior from the Na₂SO₄ acid/methanol MSMPR study—and then refit from your experiments. If low-supersaturation seeded data look more like the mirabilite literature, allow a parabolic low-\(\sigma\) form for growth and switch smoothly to a linear/power-law form at higher \(\sigma\). citeturn23search2turn23search3turn25search0turn25search1

The PBM should begin in the **moment form**, not as a full sectional discretization:

\[
\frac{d(V\mu_0)}{dt}=F_{\mathrm{in}}\mu_{0,\mathrm{in}}-F_o\mu_0 + VB_0
\]

\[
\frac{d(V\mu_k)}{dt}=F_{\mathrm{in}}\mu_{k,\mathrm{in}}-F_o\mu_k + kVG\mu_{k-1}, \qquad k\ge 1
\]

with crystal mass tied to \(\mu_3\). If needed later, upgrade to the full PBE

\[
\frac{\partial n}{\partial t} + \frac{\partial (Gn)}{\partial L}
=
B_0\delta(L-L_0) + B_{\mathrm{agg}} - D_{\mathrm{agg}} + B_{\mathrm{br}} - D_{\mathrm{br}}.
\]

For steady single-stage MSMPR operation with size-independent growth and negligible agglomeration, you can exploit the closed form

\[
n(L)=\frac{B_0}{G}\exp\!\left(-\frac{L}{G\tau}\right),
\qquad
L_{43}=4G\tau,
\]

which is extremely convenient for early design, regression, and sensitivity studies. citeturn19search2turn28search1turn45search11

Concretely, I would add the following language-agnostic data structures.

| Object | Key fields | Purpose |
|---|---|---|
| `ThermoModel` | model type, solid phase, \(C^*(T,z)\) params or electrolyte params, density and heat-capacity closures | Equilibrium and property package |
| `KineticModel` | \(k_g, E_g, g, k_b, E_b, b, j\), optional agglomeration/breakage params | Nucleation and growth closure |
| `PrecipitatorConfig` | type, volume(s), \(UA\), seed policy, antisolvent policy, operating limits | Unit-operation setup |
| `PrecipitatorState` | \(V, T, z_{\mathrm{MeOH}}, C_s, M_c, \mu_0...\mu_4\) or size bins | Dynamic state |
| `SMBCouplingPolicy` | source stream, average vs periodic forcing, hold-up model, recycle rule | SMB → precipitator interface |
| `ExperimentRecord` | run conditions, measurements, analytics, uncertainty | Parameter-estimation and validation data |

The best file-level integration points are straightforward. Put new dataclasses and defaults in `src/smb_config.py`; build a separate precipitation unit model in a new module rather than overloading `src/smb_model.py`; reuse `src/smb_metrics.py` to export average outlet streams and add precipitation KPIs there; and mirror the current design of `src/smb_optimization.py` by freeing **methanol addition rate, precipitation temperature, seed fraction, and residence time** as optimization variables after the first validation stage. The current SMB optimizer already follows that “fixed physics, free operating variables” pattern. citeturn37view0turn38view1turn38view2turn34view0

A practical implementation sequence is below.

This sequence follows both the current repository structure and the way antisolvent-crystallization models are typically developed: from surrogate equilibrium, to moment models, to PBMs, and only then to integrated process optimization. citeturn30view0turn31view0turn45search11turn28search1

```mermaid
flowchart LR
    A[Audit existing SMB outputs and define salt basis] --> B[Implement empirical C* T z model]
    B --> C[Build downstream equilibrium-yield block]
    C --> D[Collect solubility and solid-ID data]
    D --> E[Add semibatch moment model with sigma control]
    E --> F[Run induction seeded-growth and MSMPR tests]
    F --> G[Estimate kg kb g b and validate PSD]
    G --> H[Upgrade to sectional PBM only if needed]
    H --> I[Integrate economics methanol recycle and SMB optimization]
```

For parameter estimation, use a **weighted nonlinear least-squares** or **maximum-likelihood** objective. Fit thermodynamics on \(\ln C^*\) to stabilize relative errors at low solubility, then fit kinetics jointly to induction times, desupersaturation curves, and PSD/CSD data. The antisolvent PBM literature explicitly uses maximum-likelihood identification and steady-state MSMPR regression; a recent automated inorganic-salt workflow is especially relevant if you want a disciplined experimental data pipeline. citeturn45search11turn28search1turn45search4turn45search6

## Experimental program and worked example

Because the literature gap is mostly kinetic—not thermodynamic-structural—the experimental program should begin with a **thermodynamic matrix** and then move immediately to **kinetic identification in the actual solvent system**. That is more important here than trying to infer kinetics from mixed literature media. citeturn16search0turn14search5turn25search0turn24search1

A compact but rigorous program is:

| Experiment | Minimum outputs | Why it matters |
|---|---|---|
| Equilibrium solubility matrix over \(T\) and methanol fraction | \(C^*(T,z_{\mathrm{MeOH}})\), mother-liquor density, uncertainty | Core thermodynamic closure |
| Solid-phase ID at each equilibrium point | XRPD, TGA/DSC, optical morphology | Determines hydrate/anhydrous basis |
| Density and viscosity matrix | \(\rho(T,z,C)\), \(\mu(T,z,C)\) | Mixer, pump, and filtration design |
| Unseeded induction/MSZW tests | \(\tau_{\mathrm{ind}}(T,z,\sigma)\), metastable limit | Safe operating window and controller bounds |
| Seeded desupersaturation/growth tests | \(G(T,z,\sigma)\), morphology evolution | Growth law for scale-up |
| MSMPR or semibatch PSD runs | PSD/CSD vs time or steady state | Nucleation and PBM fitting |
| Filtration/washing tests | Cake resistance, mother-liquor retention, methanol loss | Downstream solids handling |
| Mother-liquor solvent recovery tests | Distillation or recovery energy and composition closure | Process economics and recycle design |

This program is directly supported by the experimental approaches used in the Na₂SO₄ solubility papers, the sodium sulfate induction/growth literature, the Na₂SO₄ MSMPR/batch CSD papers, and recent automated kinetic-workflow papers for inorganic salts. citeturn16search0turn14search5turn24search1turn25search0turn19search2turn20search2turn45search4turn45search6

The worked example below is **illustrative**, not a validated process design. Because the user left solvent composition, temperature, and concentration ranges open-ended, I am making explicit assumptions. The only purpose is to show how the equations wire together and how to think about sensitivity. The surrogate solubility form is chosen only to reproduce the **literature trend** that methanol sharply lowers Na₂SO₄ solubility and lower temperature modestly increases yield; it must be replaced by a fit to your own measurements before any real design use. citeturn16search0turn14search5turn15search11

Assume a neutral feed containing dissolved Na₂SO₄ in water, with methanol added as antisolvent. Use the surrogate

\[
C^*(T,z_{\mathrm{MeOH}})=0.19\exp(-5z_{\mathrm{MeOH}})\exp[0.015(T-25)]
\]

where \(C^*\) is in kg Na₂SO₄ per kg salt-free solvent, \(T\) is in °C, and \(z_{\mathrm{MeOH}}\) is the methanol mass fraction in the solvent only. This is **not** literature-fitted; it is a compact stand-in for the literature trend.

| Assumption | Value |
|---|---:|
| Dissolved Na₂SO₄ feed | 80 kg/h |
| Water in feed | 900 kg/h |
| Base-case temperature | 25 °C |
| Base-case final methanol mass fraction in solvent | 0.50 |
| Crystal density for example | 2660 kg/m³ |
| Shape factor \(k_v\) for example | 0.5 |
| Base-case growth rate for MSD example | \(2\times 10^{-8}\) m/s |
| Base-case residence time for MSMPR example | 30 min |

Using those assumptions gives:

| Scenario | Final \(z_{\mathrm{MeOH}}\) | \(T\) | \(C^*\) | Initial \(\sigma\) after mixing | Crystals formed | Yield |
|---|---:|---:|---:|---:|---:|---:|
| Seed-friendly stage | 0.35 | 25 °C | 0.0330 kg/kg solvent | 0.75 | 34.3 kg/h | 42.9% |
| Base case | 0.50 | 25 °C | 0.0156 kg/kg solvent | 1.85 | 51.9 kg/h | 64.9% |
| Higher-yield push | 0.60 | 25 °C | 0.00946 kg/kg solvent | 2.76 | 58.7 kg/h | 73.4% |
| Cooler base case | 0.50 | 15 °C | 0.0134 kg/kg solvent | 2.31 | 55.8 kg/h | 69.8% |
| Warmer base case | 0.50 | 35 °C | 0.0181 kg/kg solvent | 1.45 | 47.4 kg/h | 59.2% |

The message in that table is more important than the absolute numbers. Pushing methanol fraction from 0.35 to 0.60 improves yield, but it also raises the **instantaneous supersaturation** from about 0.75 to about 2.76 in this example. If you combine that with the Na₂SO₄ literature exponents \(g\approx 1\) and \(b\approx 2.11\), the tradeoff becomes obvious: moving from \(\sigma=0.75\) to \(\sigma=1.85\) multiplies growth by roughly **2.5**, but multiplies nucleation by roughly **6.7**. Moving from \(\sigma=1.85\) to \(\sigma=2.76\) raises growth by only about **49%** more while still more than doubling nucleation. That is the quantitative reason to **stage methanol addition** and use seed instead of jumping directly to the final solvent composition. citeturn23search2turn23search3

For a steady MSMPR approximation with size-independent growth and negligible agglomeration,

\[
L_{43}=4G\tau.
\]

Under the example assumptions:

| Case | \(G\) | \(\tau\) | Predicted \(L_{43}\) |
|---|---:|---:|---:|
| Base | \(2\times10^{-8}\) m/s | 30 min | 144 µm |
| \(G\) halved | \(1\times10^{-8}\) m/s | 30 min | 72 µm |
| \(G\) doubled | \(4\times10^{-8}\) m/s | 30 min | 288 µm |
| \(\tau\) reduced | \(2\times10^{-8}\) m/s | 20 min | 96 µm |
| \(\tau\) increased | \(2\times10^{-8}\) m/s | 45 min | 216 µm |

This tells you how to use the first round of data. If you need \(L_{43}\) near 150–250 µm, then either a moderate growth rate with 30–45 minutes residence time or a higher growth rate with shorter residence time will work; if you instead operate at very high supersaturation and create many nuclei, you will need much longer growth volume to recover the same crystal size. In the illustrative base case above, producing about 51.9 kg/h of crystals at \(G=2\times10^{-8}\) m/s and \(\tau=30\) min implies an effective \(B_0\) of the order of \(2\times10^4\) nuclei m\(^{-3}\) s\(^{-1}\) in the simple MSMPR closure—again, not as a literature value, but as a placeholder for what your estimator would infer from production and PSD data. citeturn19search2turn28search1

The practical recommendation that falls out of the example is straightforward. Start development with a **seed-friendly first stage** around the lower-\(\sigma\) region, confirm growth kinetics there, and only then increase methanol fraction to hit the desired yield. Build the first SembaSMB coupling around a **cycle-averaged downstream equilibrium block**, then upgrade to a moment model, then to a PBM only if the experiments show fines, clustering, or strong dynamic forcing from the SMB cycle. That sequencing respects both the literature and the current repository architecture. citeturn38view1turn38view2turn45search11turn28search1