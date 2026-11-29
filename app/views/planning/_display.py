CRORE = 10_000_000


def crore(amount_bdt):
    return f"{amount_bdt / CRORE:,.2f} cr"


def project_table(projects, selected):
    selected = set(selected or ())
    return [
        {
            "Project": f"{p['id']} · {p['name']}",
            "Level": p["level"].title(),
            "Cost": crore(p["cost"]) if p["cost"] is not None else "Unknown",
            "Points": p["points"],
            "Status": (
                "Selected" if p["id"] in selected
                else "Unknown" if p["eligible"] is None
                else "Deferred" if p["eligible"]
                else "Ineligible"
            ),
        }
        for p in projects
    ]
