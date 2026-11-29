"""Complete six-institution synthetic registry for the V4 100-crore story."""

from copy import deepcopy

from app.demo.registry import COLUMNS


def _rows(table, *lines):
    return [dict(zip(COLUMNS[table], line.split(","), strict=True)) for line in lines]


BASE_REGISTRY = {
    "institutions": _rows(
        "institutions",
        "DEMO-P01,Rural Primary School,BGD,DEMO-RURAL,primary,school,2026-27,700,700,1000,25,80000000,BDT,demo,SIMULATED,rural_primary,DEMO-REGISTRY-01",
        "DEMO-P02,Urban Primary School,BGD,DEMO-URBAN,primary,school,2026-27,800,1000,800,30,70000000,BDT,demo,SIMULATED,urban_primary,DEMO-REGISTRY-01",
        "DEMO-S01,Secondary School,BGD,DEMO-URBAN,secondary,school,2026-27,600,650,620,40,140000000,BDT,demo,SIMULATED,secondary,DEMO-REGISTRY-01",
        "DEMO-C01,College,BGD,DEMO-URBAN,college,college,2026-27,900,1000,950,45,90000000,BDT,demo,SIMULATED,college,DEMO-REGISTRY-01",
        "DEMO-T01,Technical Institute,BGD,DEMO-RURAL,tvet,institute,2026-27,450,500,480,30,50000000,BDT,demo,SIMULATED,tvet,DEMO-REGISTRY-01",
        "DEMO-U01,University,BGD,DEMO-URBAN,higher,university,2026-27,4000,4500,4200,200,120000000,BDT,demo,SIMULATED,higher,DEMO-REGISTRY-01",
    ),
    "facilities": _rows(
        "facilities",
        "DEMO-ROOM-01,DEMO-P01,2026-27,classroom,inspected_unsafe,false,0,0,0,30000000,10,DEMO-FACILITY-01",
        "DEMO-LAB-01,DEMO-S01,2026-27,science_lab,inspected_safe,true,200,50,40,20000000,8,DEMO-FACILITY-02",
    ),
    "research": _rows(
        "research",
        "DEMO-U01,BGD,2026,2026-27,30000000,20000000,400000000,BDT,50,20,10,15,5000000,DEMO-RESEARCH-01,SIMULATED",
    ),
    "assets": _rows(
        "assets",
        "DEMO-READERS-01,DEMO-S01,2026-27,reader,250,250,true,true,DEMO-ASSET-01",
    ),
}


def demo_registry(*, rural_safe_seats=700):
    tables = deepcopy(BASE_REGISTRY)
    tables["institutions"][0]["capacity"] = str(rural_safe_seats)
    return tables
