"""Exact single-item reuse, repair, and purchase accounting."""


def cost_resource_bundle(*, demand, transferable, transfer_cost_bdt, new_cost_bdt,
                         repairable=0, repair_cost_bdt=0, other_cost_bdt=0,
                         safe=True, compatible=True):
    values = (demand, transferable, transfer_cost_bdt, new_cost_bdt,
              repairable, repair_cost_bdt, other_cost_bdt)
    if any(type(value) is not int or value < 0 for value in values):
        raise ValueError("Resource quantities and costs must be nonnegative integers")
    if new_cost_bdt <= 0:
        raise ValueError("New unit cost must be positive")
    if transferable and (not safe or not compatible):
        raise ValueError("Unsafe or incompatible stock cannot be transferred")
    if repairable and (not safe or not compatible):
        raise ValueError("Unsafe or incompatible stock cannot be repaired for this service")
    available = [
        (transfer_cost_bdt, "transferred", transferable),
        (repair_cost_bdt, "repaired", repairable),
        (new_cost_bdt, "purchased", demand),
    ]
    counts = {"transferred": 0, "repaired": 0, "purchased": 0}
    remaining = demand
    material_cost = 0
    for unit_cost, kind, quantity in sorted(available):
        taken = min(remaining, quantity)
        counts[kind] = taken
        material_cost += taken * unit_cost
        remaining -= taken
    baseline = demand * new_cost_bdt
    return {
        **counts,
        "demand": demand,
        "delivered": demand - remaining,
        "unmet": remaining,
        "material_cost_bdt": material_cost,
        "total_project_cost_bdt": material_cost + other_cost_bdt,
        "all_new_material_cost_bdt": baseline,
        "equal_service": remaining == 0,
        "avoidable_material_cost_bdt": baseline - material_cost if remaining == 0 else None,
        "data_status": "SIMULATED",
        "limitations": "Single compatible item; no competing projects or fixed transfer fees.",
    }
