# EduMesh AI

**Explainable education investment and budget planning**

HackHive — Team 10 Alytics · Education Track · SDG 4 and SDG 12

## Problem statement

Education systems must improve access, learning, and equity with limited public funds. The constraint is different from place to place: one institution may lack safe classrooms, while another has usable space but too few trained teachers, functioning labs, or practical lessons. New purchases can also overlook equipment that could be repaired, shared, or reused.

National indicators reveal important patterns, but they cannot show whether a particular school needs a building or whether a proposed project is the best use of its available budget. Funding decisions need to connect those broad signals to **verified local needs**, actual costs, existing resources, and protected obligations such as salaries.

**Our central question:** How can an education planner direct the next available unit of funding to the most justified intervention, explain that choice, and show what needs remain unmet?

## Proposed solution

EduMesh AI is a decision support project for education planners. The planned system will:

1. **Diagnose** gaps in access, learning, gender equity, infrastructure, practical education, and research using data with visible source and year information.
2. **Verify local needs** from institution records before treating a national trend as a reason to fund a specific project.
3. **Compare interventions**, including safe reuse, repair, or sharing of existing resources where they provide equivalent service.
4. **Plan within a protected budget** by keeping salaries and other obligations fixed, then evaluating eligible projects against available funds and education level constraints.
5. **Explain recommendations** through their evidence, costs, constraints, trade-offs, and remaining unmet demand so an authorized officer can review the plan.

The goal is to support accountable decisions, not to automatically approve or disburse public funds. Missing data will be shown as unknown; simulated examples will be labelled as simulated.

## Why this matters

The same spending pattern cannot solve every education problem. Construction is essential where safe capacity is insufficient. Where capacity already exists, better use of facilities, teaching support, practical equipment, or targeted student support may address a more immediate constraint. Colleges, technical institutions, and universities also have distinct skills and research needs. EduMesh aims to make these differences visible before a budget is allocated.

The project links **SDG 4** (quality education) with **SDG 12** (responsible consumption and production) by examining both educational outcomes and the use of materials, facilities, and procurement funds.

## Current repository status

This repository contains a runnable **UI demonstration** with five workspaces: Overview, Diagnosis, Budget & registry, Optimize & circular, and Evidence & approval. The screens use clearly labelled historical extracts, reported figures, and fixed simulated cases. Registry validation works for the supplied demo cases only; planning results are precomputed fixtures and do not recalculate from the registry. The backend solver and approval service are not connected yet.

### Run the UI

From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app/Home.py
```

Open the local URL printed by Streamlit. In **Budget & registry → Institution registry**, load a demo case and select **Validate and create snapshot** to inspect its local metrics in **Diagnosis**. In **Optimize & circular → Scenario lab**, load a reference result to inspect its portfolio and explanation. The two fixture sets are separate until backend integration.

To run the UI checks:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/ui_a tests/integration -q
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

Download status and source URLs are recorded in `data/external/run_report.json` and `data/external/official_files/download_log.csv`. The datasets have different definitions, dates, and coverage. They are inputs for future analysis, not evidence that the proposed policy engine has been implemented or that a particular intervention is justified. The original acquisition pack's README files, download tools, empty templates, and the local V4 documentation folder are excluded from Git.

## Project structure and team ownership

| Path | Responsibility |
| --- | --- |
| `app/views/intelligence/` | Education and investment intelligence UI |
| `app/views/planning/` | Budget and policy planning UI |
| `app/components/`, `app/assets/` | Shared interface components and assets |
| `edumesh/`, `contracts/`, `config/` | Shared contracts, backend logic, and policy configuration |
| `data/` | Challenge data and future verified or clearly labelled demo inputs |
| `tests/` | Backend, UI, and integration checks as features are built |

The two UI areas are developed by separate team members. The shared UI shell and mock service keep their definitions and status labels consistent. Backend integration is a later stage; the planned analytical stack includes Python, Streamlit, Plotly, pandas, statsmodels, and OR-Tools.
