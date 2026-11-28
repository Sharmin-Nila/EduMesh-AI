# HackHive — 10 Alytics

EduMesh AI is a planned education investment analysis and budgeting project. This repository is the initial collaboration scaffold for the three-member team. It contains the four supplied challenge datasets and no application implementation yet.

## Team areas

| Area | Owner | Planned work |
| --- | --- | --- |
| `app/views/intelligence/` | UI member 2 | Education, institution, budget history, research and skills screens |
| `app/views/planning/` | UI member 3 | Budget, project, resource, optimization, scenario and approval screens |
| `app/components/`, `app/assets/` | Shared, coordinated by member 1 | Reusable UI components and assets |
| `edumesh/`, `contracts/`, `config/` | Member 1 | Backend logic, service contracts and policy configuration |
| `data/raw/` | Member 1 | Unmodified challenge CSVs |
| `data/external/`, `data/demo/`, `data/templates/` | Member 1 | Verified external extracts, clearly labelled demo fixtures and input templates when needed |
| `tests/` | All members | Backend, UI and integration checks for implemented features |

## Data included

The four CSVs in `data/raw/` are copied unchanged from the supplied `Dataset/01_original/` directory:

- `basic_edu_share.csv`
- `gender_edu_gap.csv`
- `learning_adjusted_years.csv`
- `out_of_school_children.csv`

The bulk acquisition pack, its README files, and the local V4 documentation folder stay outside Git. Add further datasets only when a feature needs them and their source and redistribution terms are checked. Do not commit private institution records, secrets or generated data.

## Collaboration

Member 1 owns `main` and shared contracts. UI members should use separate `ui/intelligence-*` and `ui/planning-*` branches; backend work uses `backend/*`. Coordinate changes to shared files. The planned stack is Python with Streamlit, Plotly, pandas, statsmodels, OR-Tools and pytest. Dependencies and run commands will be added with the first implementation.
