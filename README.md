# Borrowed Words: How Standardised Complaint Texts and Legal Claims Circulate on a Public Complaint Platform

Code and text-free derived data for the paper *Borrowed Words: How Standardised Complaint Texts and Legal Claims Circulate on a Public Complaint Platform* (revised version, R1).

> **Anonymised for peer review.** Author names, affiliations and the archive DOI are withheld until the review is complete.

The study analyses 26,573,905 detection-eligible complaints filed on Heimao Tousu (tousu.sina.com.cn) between January 2019 and September 2024. It detects text reuse with a character 5-gram Jaccard rule, clusters complaints around the earliest instance of each text, separates body reuse from titles inherited through collective complaints, links reuse to explicit legal citation, and relates both to platform review and recorded case completion. The revision adds measures that use only information available when each complaint was submitted, tests against the growth of the archive, clusters rebuilt after deleting statutory sentences, within-provision trends and further robustness checks of the outcome models (`code/step7_revision_R1.py`).

## What is shared and what is not

| Shared in this repository | Deposited in the data archive | Not shared |
| --- | --- | --- |
| All analysis code (`code/`) | Complaint-level indicators for all 26.6 million complaints (`release/complaints/`) | Complaint titles, bodies and demand texts |
| Text-free summary outputs of every step, including the revision analyses (`results/`) | Cluster-level table (`release/clusters/`) | Text samples of clusters |
| Figures of the revised manuscript (`figures/`) | Human validation labels (`release/validation/`) | Raw crawl archives and the MongoDB database |
| Date anchors used to impute publication dates (`data/date_anchors.csv`) | | Intermediate files of the revision analysis (`R1_base.parquet` etc.) |

Complaint texts are not redistributed, in line with the platform’s terms of use and to protect complainants. Complaints that failed review have no public page.

The complaint-level files total several hundred megabytes and exceed GitHub’s file-size limit, so they are deposited in a data archive: **[archive DOI to be added after review]**.

## Repository layout

```
code/                     analysis scripts (pipeline order below)
results/                  text-free summary outputs of every step (Chinese file and column names)
  分析_修订R1/             outputs of the revision analyses (step 20)
figures/                  Figures 1 and 3 of the revised manuscript
data/date_anchors.csv     complaint IDs with known publication times (date imputation anchors)
DATA_DICTIONARY.md        variables in the released data and the revision outputs
requirements.txt          Python packages
LICENSE                   MIT licence for the code
LICENSE-DATA.md           CC BY 4.0 for the released data
```

## Three ways to use the material

**Redraw the revised figures (no data download needed).**

```
pip install -r requirements.txt
python code/make_figures_R1.py      # Figures 1 and 3 from results/分析_修订R1/
python code/make_figures.py         # figures of the original submission
```

**From the released data.** `code/reproduce_from_release.py` recomputes the reuse shares, citation comparisons, the 2019–2023 decomposition and the baseline outcome regressions (Table 7, columns 1 and 3) from the complaint-level files in the archive:

```
python code/reproduce_from_release.py --release path/to/release
```

About 10 GB of memory is needed for the full 26.6 million rows.

**From raw complaint texts.** The full pipeline below requires the complaint texts, which are not redistributed. Scripts in steps 1–19 read and write under one base folder set at the top of each script (`I:\黑猫投诉项目` in the versions used for the paper); change it to your own path. `step7_revision_R1.py` uses the folder it is placed in as its base folder and must sit next to `parquet/`, `复用检测_J020/` and the other output folders. Comments and console messages are in Chinese.

## Pipeline

| Step | Script | What it does | Main output | Manuscript |
| --- | --- | --- | --- | --- |
| 1 | `export_complaints_parquet.py` | Exports complaints from MongoDB to Parquet; imputes publication dates from complaint IDs using `data/date_anchors.csv` | `parquet/` | Section 3.2 |
| 2 | `script_lifecycle.py` | Sentence-level template detection (detector M1) | `话术_2019_2024/` | Table A1 |
| 3 | `validation_sampling.py`, `baseline_comparison.py` | Draws coding samples; runs detectors M1–M4 on a 2023 sample and pools pairs for blind coding | coding sheets | Section 4.2 |
| 4 | `validation_metrics.py`, `step0_hybrid_rules.py` | Inter-coder agreement; precision and recall of each detector; weighted held-out selection of the 5-gram Jaccard rule (validation procedure A) | validation reports | Table 3, Table A1 |
| 5 | `analysis_legal_outcomes.py` | Statute flags, including the strict explicit-citation measure (part A is used in the paper) | `statute_flags.parquet` | Section 4.6 |
| 6 | `step2_reuse_clusters.py` | Full-scale candidate generation (bottom-16 fingerprints) and exact Jaccard verification; connected components by year | `复用检测_J020/<year>/` | Section 4.1 |
| 7 | `step3_seed_clusters.py` | Chronological seed clustering across years; cluster typology | `seed_flags.parquet` | Sections 4.1, 4.5 |
| 8 | `step3b_cluster_validation.py` | Cluster-level validation sample (360 member–seed pairs) | coding sheet | Section 4.2 |
| 9 | `step3c_title_vs_body.py` | Separates body reuse from inherited titles; body-only indicator | `正文复用_成员.parquet` | Section 4.1 |
| 10 | `step3d_inspect_clusters.py` | Longest shared passages in the largest clusters | inspection workbook (contains text; not released) | Table 5 |
| 11 | `step3e_platform_boilerplate.py` | Finds platform text in bodies; removes the complaint pledge; final reuse flags | `去掉声明后_复用标识.parquet` | Section 4.1 |
| 12 | `step3f_cluster_validation_metrics.py` | Cluster-level precision with bootstrap intervals (validation procedure B) | report | Table 3, Table A2 |
| 13 | `step3g_recall_check.py` | Recall of the full-scale pipeline against coded pairs (validation procedure C) | report | Table 3 |
| 14 | `mongo_check_group.py`, `extract_group_ids_targeted.py` | Collective-complaint IDs and roles from detail pages (`extract_group_ids.py` is the slower full-scan alternative) | `集体投诉标识_定向.parquet` | Sections 3.2, 5.3 |
| 15 | `step4_legal_reuse_bridge.py` | Reuse and legal citation | `分析_复用与法律化/` | Section 6, Figure 2 |
| 16 | `step4b_mask_statutes.py` | Masks statutory sentences within existing clusters | report | Section 6.2, Table 6 |
| 17 | `step5_rq3_moderation.py`, `step5b_rq3_robustness.py` | Review and handling outcomes | `分析_RQ3审核/` | Section 7, Tables 7–8 |
| 18 | `step6_appendix_checks.py` | Alternative thresholds and the detail-page subsample | `分析_附录检验/` | Tables A3, A4 |
| 19 | `export_release_data.py` | Writes the text-free release dataset | `release/` | Data availability |
| 20 | `step7_revision_R1.py` | Revision analyses, parts A–F (see below) | `分析_修订R1/` | Sections 4.3–7.5; Tables 4, 6, 7, A4b–A8; Figures 1, 3 |
| 21 | `make_figures_R1.py` | Figures 1 and 3 of the revised manuscript from `results/分析_修订R1/` | `figures/` | Figures 1, 3 |

Steps 6–7 need about 8–12 GB of memory and several hours on a desktop computer for the full sample. `step5b_rq3_robustness.py` imports `step5_rq3_moderation.py` and must sit in the same folder.

### Step 20: revision analyses

```
python step7_revision_R1.py              # runs parts A–F; finished parts are skipped
python step7_revision_R1.py B D          # selected parts (A must have been run)
```

| Part | Content | Manuscript |
| --- | --- | --- |
| A | Analysis base table (one row per complaint, no text): sector, status, dates, demand options, stated amounts, text features, statute, reuse and collective-complaint flags | Section 7.1 |
| B | Ex ante measures using only earlier (published) copies; 1- and 7-day lags; fixed 365/180/90-day windows; archive thinned to the 2020 monthly volume (50 replications); thresholds proportional to volume; k = 5–100 | Sections 4.4, 5.2; Table 4; Table A5; Figure 1b |
| C | Re-clustering: C0 bodies only; C1 after deleting statutory sentences; C2 only published complaints as seeds | Section 6.2; Tables 6, A6 |
| D | Legal citation under each construction; quarterly within-provision trajectories and trends | Sections 6.1–6.3; Tables 6, A7; Figure 3 |
| E | Outcome models with two-way clustering (company × reuse cluster), complaint-level controls, completion without conditioning on review, exclusion of likely coordinated claiming and of the largest clusters, company × quarter and crawl-batch fixed effects, sector-by-sector exclusion | Section 7; Tables 7, A8 |
| F | Bounds and reweighted estimates for collective-complaint membership; concentration by cluster and sector; distribution of cluster sizes | Sections 4.3, 5.3, 5.4; Tables A4b, A5 |

Runtime: about 4–8 hours in total; parts A and E need 10–14 GB of memory (set `E_SAMPLE_FRAC` below 1 to reduce it). Sectors are assigned from company names with the keyword list `SECTORS` in the script.

## Licence

Code: MIT (see `LICENSE`). Released data and summary results: CC BY 4.0 (see `LICENSE-DATA.md`). Users of the data must also respect the terms of the source platform.

## Citation

Citation details will be added after peer review.
