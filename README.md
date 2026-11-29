# EduMesh AI

**Explainable education investment and budget planning**

HackHive — Team 10 Alytics · Education Track · SDG 4 and SDG 12

## Problem statement

Education systems must improve access, learning, and equity with limited public funds. The constraint is different from place to place: one institution may lack safe classrooms, while another has usable space but too few trained teachers, functioning labs, or practical lessons. New purchases can also overlook equipment that could be repaired, shared, or reused.

National indicators reveal important patterns, but they cannot show whether a particular school needs a building or whether a proposed project is the best use of its available budget. Funding decisions need to connect those broad signals to **verified local needs**, actual costs, existing resources, and protected obligations such as salaries.

**Our central question:** How can an education planner direct the next available unit of funding to the most justified intervention, explain that choice, and show what needs remain unmet?

## Solution

EduMesh AI is a decision support project for education planners. The local application can:

1. **Diagnose** historical access, gender and learning signals with source and year information. The learning-conversion benchmark and enrolment forecast are reproduced from the supplied challenge data.
2. **Validate local records** and create a content-derived registry snapshot. Missing denominators and outcomes stay unknown.
3. **Compare interventions**, including compatible resource reuse, repair or purchase at equal service. The fictional reference case includes exact resource costs once in project cost.
4. **Solve a protected budget** with OR-Tools CP-SAT. Salary, other obligations, level floors and caps, prerequisites, conflicts, fund limits, safety requirements and stock are hard constraints. An independent verifier checks each returned allocation.
5. **Explain a portfolio** through re-solved project alternatives and record a human review against an exact input hash.

The goal is to support accountable decisions, not to automatically approve or disburse public funds. Missing data will be shown as unknown; simulated examples will be labelled as simulated.

## Why this matters

The same spending pattern cannot solve every education problem. Construction is essential where safe capacity is insufficient. Where capacity already exists, better use of facilities, teaching support, practical equipment, or targeted student support may address a more immediate constraint. Colleges, technical institutions, and universities also have distinct skills and research needs. EduMesh aims to make these differences visible before a budget is allocated.

The project links **SDG 4** (quality education) with **SDG 12** (responsible consumption and production) by examining both educational outcomes and the use of materials, facilities, and procurement funds.

## Current repository status

The five-workspace Streamlit app uses a local backend. The four challenge CSVs are normalized with missing values preserved; historical learning and forecast models are backtested. Registry validation accepts edited records and computes the metrics supported by them. Planning inputs and project evidence come from the **fictional V4 reference case**; scenario and budget changes run a fresh solve. The sample registry is a partial illustration and its payroll does not reconcile to that portfolio, so it cannot serve as a live planning scope. Budget-to-learning, infrastructure-return, research-productivity and peer DEA models remain unavailable until comparable verified data exist. A human review log does not grant financial approval.

### Run the app

From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app/Home.py
```

Open the local URL printed by Streamlit. In **Budget & registry → Institution registry**, load or edit a case and select **Validate and create snapshot**. In **Optimize & circular → Scenario lab**, change inputs and select **Solve scenario**. The local review log is stored under ignored `data/local_private/`.

The backend also runs without Streamlit:

```powershell
python -m edumesh.cli inventory
python -m edumesh.cli train
python -m edumesh.cli demo --rural-seats 1050
```

`train` writes dataset hashes, feature tables, splits, the fitted forecast pipeline and evaluation report under ignored `artifacts/`. The historical forecast uses training target years through 2012, validation in 2013–14 and an untouched 2015–19 test period. The LCG fit is a cross-country association, not a causal estimate.

To run the checks:

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```

| Dataset in [`data/raw/`](data/raw/) | Planned use |
| --- | --- |
| `basic_edu_share.csv` | Historical education access and attainment context |
| `gender_edu_gap.csv` | Gender differences in enrolment |
| `learning_adjusted_years.csv` | Learning-adjusted years of schooling |
| `out_of_school_children.csv` | Out-of-school population trends |

These files are unchanged copies of the supplied `Dataset/01_original/` challenge data.

The downloaded collection is under [`data/external/`](data/external/):

| Collection | Contents |
| --- | --- |
| `wdi/` | World Bank indicator panel, per-indicator and per-domain extracts, country metadata, and coverage information |
| `official_files/` | HCI and HCI+ data, a UIS SDG 4 archive, and a UGC annual report |
| `hci_plus_bangladesh_niger.csv` | Bangladesh and Niger extract from HCI+ |

Download status and source URLs are recorded in `data/external/run_report.json` and `data/external/official_files/download_log.csv`. The downloaded WDI indicators and official files have different definitions, dates, and coverage; their presence alone does not qualify a budget-outcome or institutional model. The original acquisition pack's README files, download tools, empty templates, and the local V4 documentation folder are excluded from Git.

## Project structure and team ownership

| Path | Responsibility |
| --- | --- |
| `app/views/intelligence/` | Education and investment intelligence UI |
| `app/views/planning/` | Budget and policy planning UI |
| `app/components/`, `app/assets/` | Shared interface components and assets |
| `edumesh/` | Dataset adapters, validation, metrics, historical models, scoring, solver, explanation and audit |
| `data/` | Challenge data and future verified or clearly labelled demo inputs |
| `tests/` | Backend, UI, and integration checks as features are built |

The app keeps the two UI areas while `app/local_services.py` binds them to the local backend. `app/services.py` and the reference fixtures remain for isolated UI previews and tests.
