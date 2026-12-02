![Graphical user interface, text, application Description automatically
generated](media/image1.jpeg){width="2.009027777777778in"
height="0.7194444444444444in"} **Research Plan **

**PERSONAL INFORMATION**

+-------------------+------------------------+
| **PhD candidate** |                        |
+===================+========================+
| First name        | Beijia                 |
+-------------------+------------------------+
| > Last name       | Qin                    |
+-------------------+------------------------+
| > E-mail:         | Kenzie123\@foxmail.com |
+-------------------+------------------------+

+--------------+---+
| **Promotor** |   |
+==============+===+
| First name   |   |
+--------------+---+
| > Last name  |   |
+--------------+---+
| > E-mail:    |   |
+--------------+---+

**Faculty**

☐ Law and Criminology

☐ Economic and Social Sciences and Solvay Business School

☐ Psychology and Educational Sciences

☐ Arts and Philosophy

☐ Sciences and (bio-)Science Engineering

☐ Medicine and Pharmacy

☐ Engineering

☐ Physical Education and Physiotherapy

**Department or Research group**

**Doctoral School**

☐ DSh (Human Sciences)

☐ NSE (Natural Sciences and (Bioscience) Engineering)

☐ LSM (Life Sciences and Medicine)

**Doctoral degree to be obtained:** (see
[annex](https://www.vub.be/en/studying-vub/practical-info-for-students/regulations-and-insurance/regulations#paragraph--id--71069)
to the Central PhD regulations for full list of titles):

In case of an interdisciplinary doctorate, please specify the domains:

**Joint or double PhD**

Add your partner institution if applicable

**Supervisor(s)** duplicate this box if necessary

+---------------+---+
| > First name: |   |
+===============+===+
| > Last name:  |   |
+---------------+---+
| > Faculty:    |   |
+---------------+---+
| > E-mail:     |   |
+---------------+---+

**Academic year of first enrolment**

Yyyy-yyyy

**Target date or academic year of public defense**

Dd/mm/yyyy or yyyy-yyyy

**\
**

**RESEARCH PROJECT DESCRIPTION**

*In case you have an approved research proposal by FWO or another
funding agency, you can hand in that proposal instead of this template.*

**Title of the PhD Research**

**Measuring blood oxygen from limited sensors for dark-skinned patients
under variant conditions**

**Abstract**

Pulse oximetry systematically overestimates arterial oxygen saturation
(SpO₂) in darkly pigmented skin because melanin preferentially absorbs
the red (660 nm) channel, producing occult hypoxaemia that is most
severe in dark-skinned patients. This problem is compounded by the
low-resource settings across Africa and by the scarcity of
African-native, gold-standard calibration data. The five main
acquisition routes (two-wavelength oximeter, contact smartphone,
contactless rPPG, minimal add-on accessory, and reflective
MAX30100/MAX30102) share five challenges: melanin bias, spectral
colouring, dyshaemoglobins, low perfusion, and anaemia. Field
calibration is further challenged by day-to-day, diurnal,
activity-state, subject-wise, and illumination variations. This proposal
therefore asks how to extract maximum information from low-cost, limited
sensors for dark-skinned patients under variant conditions.

Three objectives follow. First, build the first African-native,
calibration-oriented dataset (\~400 subjects plus a \~50--100
calibration sub-cohort) with CO-oximetry gold standard
(SaO₂/COHb/MetHb/tHb). Second, port and benchmark existing adaptation
modules across five acquisition routes (two-wavelength oximeter, contact
smartphone, contactless rPPG, minimal add-on accessory, reflective
MAX30100/MAX30102). Third, develop optimized algorithoms for the five
challenges first on the two-wavelength route, then transferred to the
richer routes. The algorithm optimization will be based on testing a
series of methods, some tentative ones including individualised transfer
calibration, white-balance normalisation, MCR-ALS/PLS unmixing,
short-channel regression + ICA, and multivariate confounding modelling.

The expected impact is a public fairness benchmark, along with a test
report of existing calibration methods, and a set of optimized
algorithms that support the FDA 2025 guidance and reduce undetected
hypoxaemia in African populations.

**Rationale and positioning with regard to the state-of-the-art**

Systematic errors occur in blood oxygen estimation for dark-skinned
populations due to melanin absorption. Melanin is a broadband absorber
whose spectrum overlaps that of haemoglobin at the red (660 nm) and
near-infrared (940 nm) wavelengths used by conventional two-wavelength
pulse oximeters, thereby violating the Beer--Lambert assumptions of
tissue homogeneity (Bierman et al., 2024). As a result, SpO₂ is
systematically overestimated in individuals with higher melanin content,
causing occult hypoxaemia. Under low-perfusion conditions, missed
hypoxaemia reached 21.1% in darkly pigmented subjects versus 1.1% in
light-skinned subjects (Gudelunas et al., 2024), and a parallel
discrepancy was documented in Black preterm infants in the NICU
(Vesoulis et al., 2022). During the COVID-19 pandemic, occult hypoxaemia
delayed the identification of treatment eligibility and was associated
with worse outcomes among minority racial and ethnic groups (Fawzy et
al., 2022; Henry et al., 2022). These findings underscore the need to
develop dedicated technical solutions for oximetry in darkly pigmented
skin rather than relying on devices calibrated predominantly on
lighter-skinned populations.

Beyond the optical bias, pulse oximetry in African low-resource settings
faces more fundamental operational barriers. A mixed-methods study of
223 healthcare professionals at a tertiary hospital in Ethiopia
identified power consumption (84.8%) and short battery life (64.1%) as
the dominant challenges, followed by infrastructure limitations (52.9%),
limited device access (17.5%), and sensor inaccuracy (13.9%); most
devices operated continuously for only 1--3 hours (Tesema et al., 2026).
These constraints imply that any solution deployed in such settings must
be low-power, require minimal supporting infrastructure, and remain
readily obtainable. Equally important, devices should output a
quantified reading-confidence indicator alongside each value.

Another problem is the structural absence of African data. First, the
hard evidence quantifying skin-tone bias comes almost entirely from U.S.
cohorts (e.g., Henry et al., 2022; Gudelunas et al., 2024; Vesoulis et
al., 2022; Fawzy et al., 2022), so the magnitude of the bias
specifically in African populations remains an extrapolation --- a
pattern echoed by the under-representation of Black and Asian
populations across 12 publicly available pulse oximetry databases,
including MIMIC-III, MIMIC-IV, and VitalDB (Sinaki et al., 2022).
Second, skin-tone quantification has not been standardized in African
settings, because the Monk Skin Tone scale and Individual Typology Angle
depend on standardized reference charts, spectrophotometry, and
controlled lighting that are largely unavailable in the field (Cheng,
2024; FDA, 2025); even these same large public clinical databases
(Johnson et al., 2016; Lee & Jung, 2022) carry no skin-tone or melanin
quantification. Third, personalised calibration approaches implicitly
assume computational and data resources that are disconnected from the
power, device, and connectivity realities of African clinical
environments (Kong & Hedayatipour, 2024). Existing waveform repositories
compound the problem, as their SpO₂ is mostly device-reported rather
than synchronously paired with arterial blood-gas gold standards, and
public PPG/rPPG datasets such as BIDMC (Pimentel et al., 2017) and
wearable PPG sets are restricted to light-skinned, healthy,
near-normoxic volunteers. Although the Uganda Hypoxia Lab has begun to
address the scarcity of African-specific validation data, real-world
clinical data with quantitatively graded, standardized skin tone that
jointly capture anaemia and other confounders remain scarce (UCSF, 2026;
Open Oximetry, 2023). A dataset jointly capturing (i) gold-standard
arterial oxygenation (ABG or CO-oximetry), (ii) quantitative skin tone
(Monk/ITA/melanin), (iii) deep-pigmentation strata (Monk 5--10), (iv)
low SpO₂ (70--100%), (v) anaemia/haemoglobin stratification, and (vi)
synchronised multi-wavelength AC/DC waveforms with perfusion index is
therefore necessary.

Five technical routes span the cost--accuracy--accessibility spectrum
relevant to African low-resource settings: (a) conventional
two-wavelength transmission oximetry with broadband red and infrared
LEDs (Bierman et al., 2024; Gudelunas et al., 2024); (b) contact
smartphone oximetry with the finger placed over the flash and camera
(Scully et al., 2012); (c) fully contactless rPPG smartphone oximetry
from ambient-light face or hand video (Verkruysse et al., 2008); (d) a
minimal add-on accessory plus phone, the frugal "OptoBeat" class (Adams
et al., 2021); and (e) open-source reflective PPG modules such as
MAX30100/MAX30102 (Analog Devices, 2016; Reiser et al., 2025).

There are challenges that all five routes share, including
deep-skin-tone bias (melanin absorption overlaps the haemoglobin
spectrum, violating the Beer--Lambert assumption of tissue homogeneity
and overestimating SpO₂ in darker skin; Bierman et al., 2024; Gudelunas
et al., 2024), spectral colouring (the effective wavelength of a
broadband source drifts with tissue chromophore composition, so the
ratio-to-SpO₂ mapping is no longer unique; Bierman et al., 2024),
COHb/MetHb interference (two wavelengths can resolve only O₂Hb and HHb,
leaving abnormal haemoglobins invisible; Barker & Badal, 2008), low
perfusion (the pulsatile signal is faint and buried under
superficial-tissue and sensor noise, collapsing the signal-to-noise
ratio; Gudelunas et al., 2024; Barker, 2002), anaemia (reduced total
haemoglobin shifts the absorption baseline and confounds the SpO₂ ratio;
Barker & Badal, 2008; Gokhale et al., 2023), and data scarcity
(gold-standard paired data spanning dark skin and low SpO₂ are nearly
absent in African populations; Open Oximetry, 2023; UCSF, 2026).

Even a fixed sensor--subject pair yields unstable readings across days,
within a day, and with activity state (Smolander et al., 1993; Lima &
Bakker, 2005), while subject-wise differences in tissue optical
properties make a single global calibration insufficient (Vasudevan &
Unni, 2022; Kong & Hedayatipour, 2024); all these sources of variation
demand an explicit calibration stage. The overestimation of SpO₂ caused
by melanin\'s overlapping absorption is now addressed by
multi-wavelength pigmentation-correcting systems and ITA-based
calibration (UK Independent Review on Equity in Medical Devices, 2024;
Guo et al., 2023), but this method can still fail where skin-tone
acquisition itself is not standardised in the field (FDA, 2025; Cheng,
2024). The non-unique ratio-to-SpO₂ mapping caused by
effective-wavelength drift is now addressed by narrowband or
multi-wavelength emitters (Bierman et al., 2024), but this method can
only approximate the correction under broadband LEDs. The invisible
dyshaemoglobins caused by two-wavelength underdetermination are now
addressed by multi-wavelength pulse CO-oximetry (Barker & Badal, 2008),
but this method can require costly hardware that is unavailable in
low-resource settings. The collapsed signal-to-noise ratio caused by
weak pulsatile flow is now addressed by motion- and perfusion-resistant
extraction algorithms (Barker, 2002), but this method can remain
unvalidated for dark skin under extreme hypoperfusion (Gudelunas et al.,
2024). The absorption-baseline shift caused by reduced total haemoglobin
is now addressed by multi-wavelength total-haemoglobin measurement or
joint Hb--SpO₂ modelling (Barker & Badal, 2008; Gokhale et al., 2023),
but this method can again depend on additional wavelengths and
calibration data. Finally, the scarcity of gold-standard African data is
now addressed by Monte-Carlo synthetic generation and equity validation
labs (Al-Halawani et al., 2024, 2025; Reiser et al., 2025; Open
Oximetry, 2023; UCSF, 2026), but this method can only supplement, not
replace, real field validation.

**Scientific research goals**

1\. Build the first African-native, calibration-oriented dataset (\~400
subjects plus a \~50--100 calibration sub-cohort) with CO-oximetry gold
standard (SaO₂/COHb/MetHb/tHb).

2\. Port and benchmark existing adaptation modules across five
acquisition routes (two-wavelength oximeter, contact smartphone,
contactless rPPG, minimal add-on accessory, reflective
MAX30100/MAX30102).

3\. Develop optimized algorithoms for the five challenges first on the
two-wavelength route, then transferred to the richer routes. The
algorithm optimization will be based on testing a series of methods,
some tentative ones including individualised transfer calibration,
white-balance normalisation, MCR-ALS/PLS unmixing, short-channel
regression + ICA, and multivariate confounding modelling.

**Research methodology and work plan**

**1．Dadaset building**

This project will build a calibration-oriented, condition-rich dataset
that is (1) African-native (prospectively collected across Ethiopia,
Kenya, Rwanda, the DRC, and South Africa); (2) gold-standard-referenced
(arterial oxygenation from CO-oximetry (SaO₂/COHb/MetHb/tHb)); (3)
skin-tone-stratified (quantitatively graded Monk/ITA/melanin with Monk
5--10 oversampled); and (4) condition-rich (deliberately spanning low
SpO₂ (70--100%), anaemia, and low perfusion, with synchronised
multi-wavelength raw AC/DC waveforms and perfusion index preserved for
calibration development and validation).

Data will be collected through collaborators in Ethiopia, Kenya, Rwanda,
the Democratic Republic of Congo, and South Africa, as well as in
Brussels, with blood samples and reference values provided by the
Brussels hospital. The available infrastructure supports gold-standard
collection: melanin meters for validating the camera-based melanin
estimation, and controlled-oxygen rooms for acquiring measurements under
precisely controlled oxygen levels, together with hospital collaboration
for blood sampling and reference values.

An overview of the dataset\'s acquisition dimensions and their purpose
is given in Table 1.

*Table 1. Acquisition dimensions of the proposed dataset, the
measurements collected under each, and the research question each
dimension is designed to address.*

  **Dimension**                                                                  **What is collected / specification**                                                                                                                 **Purpose (research question addressed)**
  ------------------------------------------------------------------------------ ----------------------------------------------------------------------------------------------------------------------------------------------------- -------------------------------------------------------------------------------------------------------------------------------
  Quantitative skin-tone stratification                                          Monk Skin Tone scale (1--10), Individual Typology Angle (ITA, °), and melanin content; Monk 5--10 oversampled                                         Quantify pigmentation bias against ground truth and enable melanin-specific calibration
  Gold-standard arterial oxygenation                                             CO-oximetry --- SaO₂, COHb, MetHb, tHb from arterial blood                                                                                            Provide ground-truth oxygenation/anemia reference, avoiding device-reported SpO₂ bias
  Hypoxic range                                                                  SpO₂ 70--100% (induced or ambient)                                                                                                                    Cover the low-SpO₂ regime where bias is largest and calibration is most needed
  Anaemia / haemoglobin stratification                                           tHb strata (normal / mild / moderate / severe)                                                                                                        Jointly model anaemia and pigmentation as interacting confounders
  Light source (broadband vs narrow-band)                                        Same subjects measured under broadband-LED and narrow-band sources                                                                                    Enable spectral colouring / white-balance normalisation
  Synchronised multi-wavelength raw waveforms                                    Raw AC and DC photoplethysmographic waveforms (red/IR/green) + perfusion index                                                                        Preserve raw signals for developing and validating calibration algorithms against ground truth
  Longitudinal / multi-condition repeats (calibration sub-cohort, n ≈ 50--100)   Repeat measurements of the same subject across ≥2 days, within-day (morning/noon/evening), activity states (rest/light activity), and light sources   Evaluate stability and generalisation of calibration modules across day-to-day, diurnal, activity, and illumination variation

Notes. ABG, arterial blood gas; CO-oximetry, co-oximeter-measured
arterial oxygenation and dyshaemoglobin fractions (SaO₂, COHb, MetHb,
tHb); ITA, Individual Typology Angle; PI, perfusion index; AC/DC,
alternating/direct components of the photoplethysmographic waveform.
Monk 5--10 are oversampled because the bias is concentrated in deep
pigmentation. Hypoxia is induced in controlled-oxygen rooms and/or
captured from ambiently hypoxic clinical cases. The main cohort (\~400
subjects) contributes rows 1--6; the calibration sub-cohort (\~50--100
subjects) contributes the longitudinal repeats in row 7, reusing the
dual-source rig of row 5 for its illumination condition.

**2. Calibration**

WP2 ports, validates and benchmarks existing calibration/adaptation
modules against the five sources of variability on each of the five
acquisition routes. The modules considered here are restricted to the
software/algorithm/data layer --- excluding narrow-band sources,
multi-wavelength hardware and proprietary algorithms that are not
deployable in African low-resource settings (Section 3).

*Table 2. Existing adaptation modules, the acquisition routes on which
they are deployed, and their validation/benchmark protocol.*

  **Variability source**     **Existing adaptation module**                     **Deployed on routes**   **Validation / benchmark**                                                      **Metric**
  -------------------------- -------------------------------------------------- ------------------------ ------------------------------------------------------------------------------- -----------------------------
  Day-to-day drift           Drift compensation / scheduled recalibration       a--e                     Calibration sub-cohort repeated across ≥2 days, with vs without recalibration   Cross-day bias drift
  Diurnal variation          Time-of-day covariate / intraday recalibration     a--e                     Morning/noon/evening repeats, with vs without time covariate                    Within-day bias variance
  Activity state             Motion-artifact rejection + signal-quality index   a--e                     Rest vs light activity, with vs without rejection                               SNR, A_rms, usable-fraction
  Subject-wise differences   Individualised (per-subject) calibration           a--e                     Global vs individualised calibration                                            Stratified bias / A_rms
  Illumination change        White-balance / source normalisation               b--e (and a)             Broadband vs narrow-band source, with vs without normalisation                  Colouring bias

Evaluation protocol. All modules are validated on the WP1 dataset
against the same gold-standard reference and metrics; a module is
retained only if it simultaneously (1) reduces the deep-pigmentation
bias significantly, (2) does not regress light-skinned accuracy (no
trading accuracy for fairness), and (3) meets the FDA A_rms ≤ 3% target
(goal ≤ 2%). The output of WP2 is a variability-source × module × route
matrix that decides which modules are carried forward into WP3.

**3. Algorithm optimization**

All corrections are first developed and validated on the conventional
two-wavelength transmission oximeter (route a), the worst case in
information content (two wavelengths, one ratio); a correction that is
effective there generalises to the richer routes (b--e), which provide
RGB or multi-wavelength channels. For each challenge we state the
formation principle/problem definition, the tentative method, the
comparative experiment, and the improvement metric.

**3.1 Melanin absorption**

*Formation principle and problem definition.* With
$R = \frac{AC_{\text{red}}/DC_{\text{red}}}{AC_{\text{ir}}/DC_{\text{ir}}}$
and $\text{Sp}O_{2} = a + \text{bR}$, melanin adds an extra attenuation
$e^{- c_{\text{mel}}\,\varepsilon_{\text{mel}}(\lambda)\, d}$ to each
DC. Because
$\varepsilon_{\text{mel}}(660\, nm) \gg \varepsilon_{\text{mel}}(940\, nm)$,
the red DC is depressed far more than the infrared DC, so R shifts and
the global (a, b) maps it to a spuriously high SpO₂.

*Tentative method.* Individualised transfer calibration (Method 1):
condition the mapping on a per-subject pigmentation indicator m and
fine-tune on the dark-skinned subset,

$$\text{Sp}O_{2} = f_{\theta}(R,m),\quad\theta^{*} = \theta_{0} - \text{η }\nabla_{\theta}\mathcal{L}_{\text{target}}$$

following ITA-based calibration (Guo et al., 2023), personalised ML
correction of skin-tone bias (Ostrowski et al., 2025; Blaney et al.,
2026), and the domain-adaptation scheme transferred from non-invasive
glucose NIR prediction (Liao et al., 2026).

*Comparative experiment.* Train f(R) vs f(R, m) and test by Monk strata
1--2 / 3--4 / 5--6 / 7--8 / 9--10.

*Improvement metric.* Stratified bias/A_rms, with the Monk 7--10 bias →
0 and no light-skinned regression.

**3.2 Spectral colouring (broadband source)**

*Formation principle and problem definition.* With a broadband source
$DC_{c} = \int I_{0}(\lambda)\, e^{- \mu_{a}(\lambda)d}\,\eta(\lambda)\,\text{dλ}$,
melanin and haemoglobin enter the same exponent and can no longer be
factored after integrating over λ. Because the intensity-weighted
effective wavelength therefore drifts with melanin, the ratio-to-SpO₂
mapping is no longer unique.

*Tentative method.* White-balance / colour-constancy normalisation
(Method 2): in the narrow-band limit melanin and the source reduce to a
diagonal gain g_c, which is divided out analytically (the LED and
melanin spectra are known, so no blind estimation),

$${\widehat{\text{DC}}}_{c} = DC_{c}/g_{c},\quad\widehat{R} = \frac{AC_{R}/{\widehat{\text{DC}}}_{R}}{AC_{\text{IR}}/{\widehat{\text{DC}}}_{\text{IR}}}$$

following Bierman et al. (2024) and transferring von Kries white-balance
/ skin colour constancy from computational photography (Zhou et al.,
2024).

*Comparative experiment.* Same subjects under broadband-LED vs
narrow-band sources, comparing R vs R̂.

*Improvement metric.* Colouring bias (narrow-band ≈ 0 as the reference).

**3.3 COHb/MetHb (dyshaemoglobins)**

*Formation principle and problem definition.* With
$\mu_{a}(\lambda) = \sum c_{i}\varepsilon_{i}(\lambda)$, two wavelengths
resolve only two unknowns, so
$\text{Sp}O_{2} = \frac{c_{O_{2}\text{Hb}}}{c_{O_{2}\text{Hb}} + c_{\text{HHb}}}$
is blind to COHb/MetHb. Because these extra chromophores are absorbed
into the O₂Hb/HHb fit, saturation is polluted (CO poisoning reads
falsely normal). Since N wavelengths resolve at most N components,
three-wavelength RGB can unmix {melanin, O₂Hb, HHb} --- enough to fix
the skin-tone bias --- but not COHb/MetHb (≥5 wavelengths required).

*Tentative method.* Multivariate spectral unmixing via MCR-ALS / PLS
(Method 3), $D = C\, S^{T} + E$ under non-negativity and closure, using
the third channel to unmix melanin explicitly; the COHb/MetHb boundary
then guides device selection rather than an algorithmic cure,

following multi-wavelength CO-oximetry principles (Barker & Badal, 2008)
and transferring constrained multivariate curve resolution from
chemometrics (Tauler, 1995).

*Comparative experiment.* On known-composition phantoms/simulation: can
three wavelengths recover melanin (yes) vs COHb/MetHb (no).

*Improvement metric.* Component-concentration regression RMSE.

**3.4 Low perfusion**

*Formation principle and problem definition.* Detected light is
$S_{\text{LS}} = S_{\text{deep}} + \beta\, S_{\text{SS}}$. Because
S_deep (arterial) → 0 under low perfusion while the shallow/melanin term
β·S_SS dominates the DC, the AC/DC signal-to-noise ratio collapses, and
this is compounded in dark skin.

*Tentative method.* fNIRS short-channel regression for spatial
separation plus ICA for temporal blind-source separation (Method 4),
with the DC as the shallow-tissue proxy in the pure-algorithm version,

$$S_{\text{deep}} \approx S_{\text{LS}} - \text{β DC}$$

following motion-/perfusion-resistant extraction (Barker, 2002) and
transferring short-channel regression from fNIRS (Wyser et al., 2020).

*Comparative experiment.* Low-PI (≤1%) subjects, with vs without
short-channel regression and with vs without ICA.

*Improvement metric.* SNR, A_rms, and usable-fraction (fewer rejected
outputs).

**3.5 Anaemia**

*Formation principle and problem definition.* With R read from
$\mu_{a}(\lambda) = \sum c_{i}\varepsilon_{i}(\lambda)$ and
$tHb = c_{O_{2}\text{Hb}} + c_{\text{HHb}} + \ldots$, anaemia lowers tHb
and shifts the red/infrared absorption baseline. Because R is thus
confounded by tHb, the univariate $\text{Sp}O_{2} = a + \text{bR}$ is
biased within each haemoglobin stratum.

*Tentative method.* Multivariate confounding modelling (Method 5): add
tHb and m as explicit covariates, or use PLS latent variables,

$$\text{Sp}O_{2} = \beta_{0} + \beta_{1}R + \beta_{2}(DC_{\text{ratio}}) + \beta_{3}m + \beta_{4}\text{PI} + \ldots$$

following joint Hb--SpO₂ modelling (Barker & Badal, 2008; Gokhale et
al., 2023) and transferring interference-joint multivariate calibration
from non-invasive glucose NIR (Heise et al., 2021).

*Comparative experiment.* Stratify by haemoglobin (normal / mild /
moderate / severe), with vs without the Hb covariate.

*Improvement metric.* Per-stratum bias and A_rms.

*Table 3. Ablation-style comparative experiments for the five
corrections, plus the dataset itself.*

  **Problem**           **Baseline**           **Tentative method**                **Comparative experiment**                             **Metric**
  --------------------- ---------------------- ----------------------------------- ------------------------------------------------------ ------------------------------------------
  Deep-skin-tone bias   SpO₂ = a + bR global   ① individualised transfer f(R, m)   f(R) vs f(R, m) by Monk strata                         stratified bias/A_rms, Monk 7--10 → 0
  Spectral colouring    R from raw DC          ② white-balance R̂                   broadband vs narrow-band, R vs R̂                       colouring bias (narrow-band ≈ 0)
  COHb/MetHb            2 wavelengths          ③ MCR-ALS (3-wavelength RGB)        recover melanin (yes) vs COHb/MetHb (no) on phantoms   component RMSE
  Low perfusion         raw AC/DC              ④ short-channel regression + ICA    with/without short channel, with/without ICA           SNR, A_rms, usable-fraction
  Anaemia               R only                 ⑤ multivariate + Hb covariate       Hb strata, with/without Hb covariate                   per-stratum bias/A_rms
  Data scarcity         device-reported GT     ⑥ gold-standard dataset (WP1)       same model trained on old vs new data                  dark-skin/low-SpO₂ A_rms, GT reliability

A tentative method is retained only if it simultaneously (1) reduces the
deep-pigmentation bias significantly, (2) does not regress light-skinned
accuracy, and (3) meets the FDA A_rms ≤ 3% target (goal ≤ 2%).

**5. Expected Contributions**

**(C1) A first African-native, gold-standard calibration dataset.** The
first prospectively collected, skin-tone-stratified (Monk 1--10, Monk
5--10 oversampled), gold-standard-referenced (SaO₂/COHb/MetHb/tHb)
dataset covering low SpO₂ (70--100%), anaemia, and low perfusion across
five African countries, publicly released for the field.

**(C2) A systematic validation and benchmark of existing calibration
methods.** A reproducibility-graded, route × variability-source × module
benchmark of existing adaptation modules (individualised calibration,
white-balance normalisation, motion/quality-based rejection), with an
explicit A_rms-based decision of which corrections are robust and which
are brittle in dark skin.

**(C3) A set of optimized algorithms for fair blood oxygen sensing in
dark-skinned populations.** Algorithms for melanin-specific transfer
calibration, white-balance normalisation, MCR-ALS unmixing,
short-channel regression + ICA, and multivariate confounding modelling,
delivered with a documented bound on their applicable conditions and an
implementation that meets FDA 2025 A_rms ≤ 3% for dark-skinned patients.

**6. Timeline**

  **Phase**               **Year**       **Milestones**
  ----------------------- -------------- -----------------------------------------------------------------------------------------------------------------
  WP1 --- dataset build   Y1 Q1--Y2 Q2   Ethics approval; device/site setup; pilot; main cohort (\~400) + calibration sub-cohort (\~50--100) acquisition
  WP2 --- benchmark       Y2 Q1--Q4      Port & validate existing adaptation modules; produce the variability-source × module × route matrix
  WP3 --- algorithms      Y2 Q3--Y3 Q4   Develop and ablate Methods 1--5 on route a; generalise to routes b--e; submit paper(s)
  Integration & writing   Y4             Integrated validation, dataset release, thesis and defence

**PhD advisory committee**

The PhD advisory committee consists of the supervisors and **at least
one other member preferably outside of the research groups of the
supervisors** (they can be from the VUB or another institute)[^1]. In
case you have one supervisor, you need to invite at least two other
members to the advisory committee. The composition is done in
consultation between the supervisor/supervisory team and the doctoral
researcher. All members need to have a PhD, but exceptions are possible
(for example a medical doctor with a lot of expertise in a specific
research domain). The committee meets at least once a year to discuss
your PhD progress.

Please add the name(s) and **their affiliation (Institute,
department/research group)** of all member(s) of your advisory
committee.

This information needs to be completed by the first progress report at
the latest, please specify here at least the domains of expertise you
are looking for.

**Publication strategy**

Detail the number and type of publications you are aiming for (e.g.
number of articles in an international peer-reviewed journal or
published book/manuscript), and to what extent other researchers will be
involved in them. For doctoral researchers of the Faculty of Social
Sciences & Solvay Business School this is an obligatory field. For
doctoral researchers of the Faculty of Physical Education and
Physiotherapy the provisional titles, authors and journals should be
specified. For all other faculties this is optional.

**Ethics**

Are you obliged to ask for an ethical approval at the competent ethics
committee? Have you obtained ethical approval yet? If you are obliged
but have not yet obtained approval, please add the commission you will
be submitting it to and the time frame you are aiming at.

Please do take into account that even when there is no obligation with
regard to the research itself, for the publication of the results an
approval may still be necessary.

**References**

> Adams, A., Mandel, I., & Gao, Y. (2021). OptoBeat: An ultra-low-cost
> optical system for measuring skin tone calibrated SpO₂ with a
> smartphone. JMIR Preprints. https://doi.org/10.2196/preprints.34934
>
> Al-Halawani, R., Qassem, M., & Kyriacou, P. A. (2024). Monte Carlo
> simulation of the effect of melanin concentration on light--tissue
> interactions in transmittance and reflectance finger
> photoplethysmography. Scientific Reports, 14, 8145.
>
> Al-Halawani, R., Qassem, M., & Kyriacou, P. A. (2025). Analysis of the
> effect of skin pigmentation and oxygen saturation on Monte
> Carlo-simulated reflectance photoplethysmography signals. Sensors,
> 25(2), 372.
>
> Al-Halawani, R., Qassem, M., & Kyriacou, P. A. (2025). Monte Carlo
> simulation of the effect of melanin concentration on light--tissue
> interactions in reflectance pulse oximetry. Sensors, 25(2), 559.
>
> Analog Devices (Maxim Integrated). (2016). MAX30102 high-sensitivity
> pulse oximeter and heart-rate sensor for wearable health (Data sheet).
> Analog Devices, Inc.
>
> Barker, S. J. (2002). "Motion-resistant" pulse oximetry: a comparison
> of new and old models. Anesthesia & Analgesia, 95(4), 967--972.
>
> Barker, S. J., & Badal, J. J. (2008). The measurement of
> dyshemoglobins and total hemoglobin by pulse oximetry. Current Opinion
> in Anesthesiology, 21(6), 805--810.
>
> Bhusal, A., et al. (2024). Development and characterization of
> silicone-based tissue phantoms for pulse oximeter performance testing.
> Journal of Biomedical Optics, 29(S3), S33314.
>
> Bierman, A., Benner, K., & Rea, M. S. (2024). Melanin bias in pulse
> oximetry explained by light source spectral bandwidth. British Journal
> of Anaesthesia, 132(5), 957--963.
>
> Blaney, G., Frias, J., Durbha, R., Fantini, S., & Koomson, V. (2026).
> Melanin- and linewidth-corrected pulse-oximetry. arXiv preprint
> arXiv:2609.30122. https://arxiv.org/abs/2609.30122
>
> Cheng, W. C. (2024). Monastic color reproduction: a software tool for
> printing and assessing the Monk Skin Tone scale. Journal of Imaging
> Science and Technology, 68(5), 050404.
>
> Else, T. R., Hacker, L., Gröhl, J., et al. (2024). Effects of skin
> tone on photoacoustic imaging and oximetry. Journal of Biomedical
> Optics, 29(S1), S11506.
>
> Fawzy, A., Wu, T. D., Wang, K., Robinson, M. L., Farha, J., Bradke,
> A., Golden, S. H., Xu, Y., & Garibaldi, B. T. (2022). Racial and
> ethnic discrepancy in pulse oximetry and delayed identification of
> treatment eligibility among patients with COVID-19. JAMA Internal
> Medicine, 182(7), 730--738.
>
> Gokhale, S. G., Daggubati, V., & Alexandrakis, G. (2023). Innovative
> technology to eliminate the racial bias in non-invasive, point-of-care
> haemoglobin and pulse oximetry measurements. BMJ Innovations, 9(2),
> 73--77.
>
> Gudelunas, M. K., Lipnick, M., Hendrickson, C., Vanderburg, S.,
> Okunlola, B., Auchus, I., Feiner, J. R., & Bickler, P. E. (2024). Low
> perfusion and missed diagnosis of hypoxemia by pulse oximetry in
> darkly pigmented skin: A prospective study. Anesthesia & Analgesia,
> 138(3), 552--561.
>
> Guo, C. Y., Huang, W. Y., Chang, H. C., & Hsieh, T. L. (2023).
> Calibrating oxygen saturation measurements for different skin colors
> using the individual typology angle. IEEE Sensors Journal, 23(15),
> 16993--17001.
>
> Heise, H. M., Delbeck, S., & Marbach, R. (2021). Noninvasive
> monitoring of glucose using near-infrared reflection spectroscopy of
> skin---constraints and effective novel strategy in multivariate
> calibration. Biosensors, 11(3).
>
> Henry, N. R., Hanson, A. C., Schulte, P. J., Warner, N. S., Manento,
> M. N., Weister, T. J., et al. (2022). Disparities in hypoxemia
> detection by pulse oximetry across self-identified racial groups and
> associations with clinical outcomes. Critical Care Medicine, 50(2),
> 204--211.
>
> Johnson, A. E. W., Pollard, T. J., Shen, L., Lehman, L.-W. H., Feng,
> M., Ghassemi, M., Moody, B., Szolovits, P., Celi, L. A., & Mark, R. G.
> (2016). MIMIC-III, a freely accessible critical care database.
> Scientific Data, 3, 160035.
>
> Kong, T., & Hedayatipour, A. (2024). Oximeter for all: An innovative
> look in inclusive physiological monitoring \[Innovations Corner\].
> IEEE Circuits and Systems Magazine, 24(3).
>
> Lee, H.-C., Park, Y., Yoon, S. B., Yang, S. M., Park, D., & Jung,
> C.-W. (2022). VitalDB, a high-fidelity multi-parameter vital signs
> database in surgical patients. Scientific Data, 9, 279.
>
> Liao, C.-Y., Lo, Y.-L., & Yang, Y.-C. (2026). Transfer learning for
> non-invasive glucose prediction under albumin interference in NIR
> spectroscopy. Computers in Biology and Medicine, 201, 111426.
>
> Lima, A., & Bakker, J. (2005). Noninvasive monitoring of peripheral
> perfusion. Intensive Care Medicine, 31(10), 1316--1326.
>
> Lipnick, M. S., Ehie, O., Igaga, E. N., & Bickler, P. (2025). Pulse
> oximetry and skin pigmentation---new guidance from the FDA. JAMA,
> 333(16), 1393--1395.
>
> Open Oximetry Project. (2023). Open Oximetry.
> https://openoximetry.org/
>
> Ostrowski, C. D., Karli, H. B., & Unluturk, B. D. (2025). Mitigating
> skin pigmentation bias in pulse oximetry through personalized machine
> learning models. In 2025 IEEE EMBS International Conference on
> Biomedical and Health Informatics (BHI) (pp. 1--7). IEEE.
>
> Pimentel, M. A. F., Johnson, A. E. W., Charlton, P. H., Birrenkott,
> D., Watkinson, P. J., Tarassenko, L., & Clifton, D. A. (2017). Toward
> a robust estimation of respiratory rate from pulse oximeters. IEEE
> Transactions on Biomedical Engineering, 64(8), 1914--1923.
>
> Reiser, M., Amft, O., & Breidenassel, A. (2025). Analysis of melanin
> concentration on reflective pulse oximetry using Monte Carlo
> simulations. IEEE Access, 13, 24454--24462.
>
> Ren, S., Zupetic, J. A., Tabary, M., et al. (2022). Machine learning
> based algorithms to impute PaO₂ from SpO₂ values. Scientific Reports,
> 12, 8235.
>
> Rodriguez, A. J., et al. (2024). Tissue mimicking materials and finger
> phantom design for pulse oximetry. Biomedical Optics Express, 15(4),
> 2308--2327.
>
> Scully, C. G., Lee, J., Meyer, J., Gorbach, A. M., Granquist-Fraser,
> D., Mendelson, Y., & Chon, K. H. (2012). Physiological parameter
> monitoring from optical recordings with a mobile phone. IEEE
> Transactions on Biomedical Engineering, 59(2), 303--306.
>
> Sinaki, F. Y., Ward, R., Abbott, D., Allen, J., Fletcher, R. R.,
> Menon, C., & Elgendi, M. (2022). Ethnic disparities in
> publicly-available pulse oximetry databases. Communications Medicine,
> 2, 59.
>
> Smolander, J., Härmä, M., Lindqvist, A., Kolari, P., & Laitinen, L. A.
> (1993). Circadian variation in peripheral blood flow in relation to
> core temperature at rest. European Journal of Applied Physiology and
> Occupational Physiology, 67(2), 192--196.
>
> Swamy, S. K. N., et al. (2024). Pulse oximeter bench tests under
> different simulated skin tones. Medical & Biological Engineering &
> Computing.
>
> Tauler, R. (1995). Multivariate curve resolution applied to second
> order data. Chemometrics and Intelligent Laboratory Systems, 30(1),
> 133--146.
>
> Tesema, W., Jimma, W., Stiens, J., & da Silva, B. (2026). Challenges
> of pulse oximetry in Ethiopian healthcare. Discover Public Health, 23,
> 658.
>
> UK Independent Review on Equity in Medical Devices. (2024). Equity in
> medical devices: independent review --- final report.
>
> UCSF Institute for Global Health Sciences / Hypoxia Research
> Laboratory. (2026). Uganda Hypoxia Lab: a step toward greater equity
> in medical device testing.
>
> U.S. Food and Drug Administration. (2025). Pulse Oximeters for Medical
> Purposes --- Non-Clinical and Clinical Performance Testing, Labeling,
> and Premarket Submission Recommendations (Draft Guidance,
> FDA-2023-N-4976).
>
> Vasudevan, V., & Unni, S. N. (2022). Quantification of soft tissue
> parameters from spatially resolved diffuse reflectance finite element
> models. International Journal for Numerical Methods in Biomedical
> Engineering, 38(1), e3546.
>
> Verkruysse, W., Svaasand, L. O., & Nelson, J. S. (2008). Remote
> plethysmographic imaging using ambient light. Optics Express, 16(26),
> 21434--21445.
>
> Vesoulis, Z., Tims, A., Lodhi, H., Lalos, N., & Whitehead, H. (2022).
> Racial discrepancy in pulse oximeter accuracy in preterm infants.
> Journal of Perinatology, 42(1), 79--85.
>
> Wyser, D., Mattille, M., & Wolf, M. (2020). Short-channel regression
> in functional near-infrared spectroscopy is more effective when
> considering heterogeneous scalp hemodynamics. Neurophotonics, 7(3),
> 035011.
>
> Zhou, S., Li, H., & Sun, W. (2024). Auto-white balance algorithm of
> skin color based on asymmetric generative adversarial network. Color
> Research & Application.

**DOCTORAL TRAINING PROGRAMME**

**Compulsory Introduction Package**

Please be aware that every PhD candidate (even those candidates that are
exempt of the doctoral training program) needs to complete the [PhD
Introduction
Package](https://vub.sharepoint.com/sites/PUB_PhD/SitePages/PhD-Introduction-Days-%26-The.aspx)
which includes:

-   The PhD Introduction e-learning

-   The Research Data Management -- track (e-learning)

-   The Ethics & Scientific Integrity -- track (e-learning + 2 sessions
    of the Ethics week)

Keep in mind that you need to fulfill the compulsory doctoral training
programme: 30 credits of which 5 credits for each of the following
quadrants in the [PhD
Portfolio](https://vub.sharepoint.com/sites/PUB_PhD/SitePages/PhD-Portfolio.aspx):
(1) research output (including research papers and presentations); (2)
teaching and societal outreach (including supervision of BA/MA thesis);
(3) domain-specific skills training (i.e. following specialist courses,
workshops and summer schools, etc.) and (4) transferable skills training
(including organization of events and taking part in working groups).
You can use up to 4 wildcard-credits to fill gaps in these quadrants.
Use the [credit
table ](https://vub.sharepoint.com/sites/PUB_PhD/Lists/Test%20formulieren%20PhD/DispForm.aspx?ID=6&e=6msHPV)to
find out what activities will earn you credits in your PhD Portfolio and
plan some of these trainings ahead (in preparation of writing your first
article for example, or your first presentation on a conference...) in
consultation with your supervisor(s). Check upcoming seminars/training
on [wearephd.vub.be](https://wearephd.vub.be/).

**Teaching**

Indicate if you are involved in teaching courses to BA/MA students and
elaborate in case there is agreement on the specific courses/exercises.

**Doctoral training**

Indicate the training that would be useful to take in the first year
(e.g. summer schools, methodological courses, in/outside VUB).

[^1]: Please check the latest version of the Central PhD Regulations for
    all conditions and timeline on [Regulations \| Vrije Universiteit
    Brussel
    (vub.be)](https://www.vub.be/en/studying-vub/practical-info-for-students/regulations-and-insurance/regulations#paragraph--id--71069)
