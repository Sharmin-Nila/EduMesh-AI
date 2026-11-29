# EduMesh AI

### Make every education budget decision explainable.

**EduMesh AI** helps education planners turn a limited budget and local institution records into a clear, salary-protected investment plan. It shows **what to fund, what to defer, why the choice was made, and how other feasible choices compare**.

Built by **HackHive — Team 10 Alytics** for the Education Track. The project connects **SDG 4: Quality Education** with **SDG 12: Responsible Consumption and Production**.

## The problem

Education budgets are often discussed at a national level, while the actual constraints live inside schools, colleges, technical institutes and universities. One area may need safe places for learners; another may have space but lack practical teaching, usable equipment or research capacity. At the same time, salaries and existing commitments cannot simply be redirected to new projects.

A useful recommendation must answer more than “which project scores highest?” It must account for the **money already committed**, the **needs recorded at each institution**, the **resources that can be repaired or shared**, and the **evidence behind every proposed action**.

## What EduMesh does

EduMesh is an interactive decision support app. An officer can:

1. **Understand the context** through dated, source-labelled global education indicators.
2. **Enter one budget** with protected salary, other mandatory costs, commitments and reserve.
3. **Select or add institutions** with demand, safe capacity, payroll and optional facility, asset or research records.
4. **Review local needs and candidate costs**, and add their own investment ideas.
5. **Generate a verified allocation** under the budget and funding rules.
6. **Compare up to three distinct feasible alternatives**, inspect the reasons behind funded and deferred projects, and export a report for human review.

The main innovation is the direct link from the **validated Institution Registry to the Budget Optimizer**. Institution payroll is protected automatically. Recorded demand and safe capacity affect eligibility. Facility, research and reusable-stock records affect which actions can be recommended and at what illustrative cost.

## Try the guided example

The fictional six-institution case runs without uploading a dataset:

| Budget line | Crore BDT |
| --- | ---: |
| Total budget | 100.00 |
| Protected institution salary | 55.00 |
| Other protected costs | 10.00 |
| Existing commitments | 0.00 |
| Reserve | 5.00 |
| Funded projects | 28.98 |
| Unallocated balance | 1.02 |

Every line reconciles to the **100.00 crore** total. EduMesh also presents alternative portfolios and explains which changed condition produced each one.

## Use your own inputs

Open **Local Planning** to enter all planning inputs on **one page**:

**Plan details → Budget → Institutions → Needs → Projects and rules → Generate recommendation**

You can add institutions manually or use the advanced CSV editor. For each institution, the app validates the record and updates the salary and capacity picture. Local investment ideas include a cost, an institution, an evidence note and five visible policy factors: need, equity, use of existing resources, readiness and documentation.

The six main app sections are **Overview**, **Global Insights**, **Local Planning**, **Recommendation**, **Explain & Compare**, and **Reports & Methods**. The result shows the complete budget distribution, funded and deferred actions, resource reuse, alternatives, assumptions, source coverage and the report for the currently selected option.

## Run locally

Use PowerShell from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app/Home.py
```

Open the local address printed by Streamlit, usually **http://localhost:8501**. The Streamlit Community Cloud main file is `app/Home.py`. The planning flow runs locally and needs no API key. There is no separate HTTP API; the Streamlit UI calls the Python planning services directly.

To run the automated checks:

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m compileall -q app edumesh
```

The backend also exposes command-line workflows:

```powershell
.\.venv\Scripts\python.exe -m edumesh.cli inventory
.\.venv\Scripts\python.exe -m edumesh.cli train
.\.venv\Scripts\python.exe -m edumesh.cli demo --rural-seats 1050
```

Training outputs go to the ignored `artifacts/` directory.

## How the recommendation is produced

```text
Institution records + budget + project costs + policy choices
    → registry validation and a versioned snapshot
    → project eligibility and visible priority scores
    → constrained portfolio optimization
    → independent budget and rule verification
    → alternative plans, explanations and report
```

The optimizer uses **OR-Tools CP-SAT**. It treats protected salary and obligations, project affordability, level funding limits, safety rules, prerequisites, conflicts and available stock as hard constraints. An independent verifier checks the resulting allocation. A changed institution record, budget, cost or assumption requires a new solve.

The five-factor score expresses a **transparent policy preference**. It is not an estimate of future learning gains. Global country comparisons provide historical context; they do not determine which local project is optimal or prove a causal effect.

## Data and transparency

- **Historical source data:** Four supplied challenge CSVs under `data/raw/`, plus downloaded public indicator and official-file collections under `data/external/`. Sources, observation years and missing values are shown in the app.
- **Guided example:** Six fictional institutions and 14 illustrative candidate actions. Their project costs and supplemental learning values are examples.
- **Officer-entered data:** Self-reported scenario inputs. The app validates their structure and arithmetic, but does not independently verify the underlying records.
- **Unknown evidence:** Missing demand, inspection, research or asset information remains unknown and can block a dependent action.

The app includes a **35-metric library**, historical model checks and resource-reuse analysis. Historical associations and forecast backtests are displayed with their limits. The app does **not** claim to predict the learning impact or financial return of a proposed budget.

For real expenditure decisions, institutions and costs need authoritative review, and the deployment needs authentication, access controls and a governed approval process. The current human-review entry documents scrutiny; it does not authorize spending.

## Repository map

| Path | What it contains |
| --- | --- |
| `app/Home.py` | Streamlit entrypoint and six-section routing |
| `app/views/global_ui/` | Active interface, including the one-page planner and result views |
| `app/local_services.py` | Connection between the interface and planning engine |
| `edumesh/` | Data processing, registry validation, metrics, scoring, optimizer, alternatives, explanation and audit |
| `data/raw/`, `data/external/` | Supplied challenge data and downloaded public sources |
| `tests/` | Backend and end-to-end UI checks |

**EduMesh supports a decision that an officer can inspect and challenge. The final decision remains human.**
