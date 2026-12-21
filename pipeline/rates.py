"""Replay FY 2021 charge evidence in the earlier CMS FY 2024 IPPS rate-setting input.

The S-10 reconciliation is exact. The departmental trim is a sensitivity check
on the published method, without CMS's internal cohort or disposition log.
"""
from contextlib import redirect_stdout
from decimal import Decimal
from io import BytesIO, StringIO
import json
from zipfile import ZipFile

import numpy as np
import pandas as pd

from pipeline.dsh_charge import s10
from pipeline.investigations import checked, expect, load, need
from pipeline.portable import assignment


LOCK = "config/rates.lock.json"
MEMBER = "prds_hosp10_yr2021.sas7bdat"
CASES = {
    "050324": ("715401", "760320", 65, "Inhalation Therapy", [65]),
    "050775": ("720931", "799640", 74, "Other Services", [74,94,75,76,90,9201,93,95,88,89]),
}


def inputs():
    lock = load(LOCK)
    paths = {m["id"]: checked(m) for m in lock["editions"]}
    need(len(paths) == len(lock["editions"]) == 3, "Rates inputs")
    rule = " ".join(paths["rule24"].read_text("utf8").split())
    expect(rule, "March 2023 update of the FY 2021 HCRIS", "[[Page 58792]]",
           "removed any CCRs that were greater than 10 or less than 0.01",
           "mean log plus/minus 3 times the standard deviation",
           "Medicare charges for each line item from Worksheet D-3")
    with ZipFile(paths["centers24"]) as archive:
        name, = [s for s in archive.namelist() if s.endswith(".txt")]
        centers = archive.read(name).decode("cp1252")
    for _,_,_,label,lines in CASES.values():
        group = centers.split(label,1)[1].split("Operating Room (excluding",1)[0]
        for line in lines:
            code = "92.01" if line == 9201 else str(line)
            expect(group, *(f"C_1_C{col}_{code}" for col in [5,6,7]), "D3_HOS_C2_"+code)
    # The pinned pandas reader emits a split-header diagnostic for this SAS
    # edition. Keep it in the result, check the full shape, then cross-check
    # each financial field used in the S-10 replay against the raw CMS CSVs.
    diagnostic = StringIO()
    with ZipFile(paths["rate24"]) as archive, redirect_stdout(diagnostic):
        frame = pd.read_sas(BytesIO(archive.read(MEMBER)),format="sas7bdat",encoding="latin1")
    msg = diagnostic.getvalue().strip()
    need(msg in ("", "Warning: column count mismatch (938 + 4095 != 5527)"), "Review SAS parser")
    frame.columns = frame.columns.str.lower()
    need(frame.shape == (6002,5527) and frame.columns.is_unique and
         frame.rpt_rec_num.nunique() == len(frame) and frame.prvdr_num.nunique() == 5930,
         "SAS statement or report identity drift")
    return frame, msg, lock


def whole(x):
    need(pd.notna(x) and x == int(x), "Expected whole dollars")
    return int(x)


def reconcile(row, later):
    """Check period, charge splits and each term of the independent S-10 replay."""
    ccn = later["ccn"]
    old,new,line,group,_ = CASES[ccn]
    need(row.prvdr_num == ccn and str(whole(row.rpt_rec_num)) == old and
         later["report"] == new and row.fy_bgn_dt.date().isoformat() == later["begin"] and
         row.fy_end_dt.date().isoformat() == later["end"], "CCN, period or version")
    cells = {}
    for i,col in [(20,1),(20,2),(22,3),(26,1),(27,1),(2701,1),(28,1),(29,1),(23,3),(30,1)]:
        value = row[f"s10_c{col}_{i}"]
        key = f'S10/{i*100 if i < 100 else i:05}/{col:03}'
        if pd.isna(value):
            need((i,col) == (22,3) and key not in later["cells"], "Missing S-10 amount")
            continue
        cells[key] = [whole(value)]
    cells.update({"C0/20200/003":[whole(row.c_1_c3_202)], "C0/20200/008":[whole(row.c_1_c8_202)],
                  f"C0/{line:03}00/006":[whole(row[f"c_1_c6_{line}"])],
                  f"C0/{line:03}00/008":[whole(row[f"c_1_c6_{line}"]+row[f"c_1_c7_{line}"])]})
    need(all(later["cells"][k][0] == value[0] for k,value in cells.items()) and
         row.c_1_c6_202 + row.c_1_c7_202 == row.c_1_c8_202 and
         row.s10_c1_26 - row.s10_c1_2701 == row.s10_c1_28, "Charge or S-10 input revision")
    result = s10(cells, whole(row.c_1_c8_202))
    need(result == later["filed"] and result["ucc"] == later["years"][2] == row.s10_c1_30 and
         result["charity"] == row.s10_c3_23 and result["bad_debt"] == row.s10_c1_29 and
         Decimal(result["ccr"]) == Decimal(str(row.s10_c1_1)), "Earlier S-10 arithmetic")
    return dict(ccn=ccn,report=old,later_report=new,begin=later["begin"],end=later["end"],
                sas_row=int(row.name)+1, processed=row.proc_dt.date().isoformat(),
                later_processed=later["processed"],line=line,group=group,
                inpatient=whole(row[f"c_1_c6_{line}"]), outpatient=whole(row[f"c_1_c7_{line}"]),
                center_cost=whole(row[f"c_1_c5_{line}"]), hospital_cost=whole(row.c_1_c3_202),
                filed=result)


def trim(cohort,ccn,lines,require_medicare):
    """88 FR 58792, testing group-level screens with two timing choices for D-3."""
    def total(fields):
        return cohort[fields].sum(axis=1,min_count=1)
    cost = total([f"c_1_c5_{line}" for line in lines])
    charges = total([f"c_1_c{col}_{line}" for col in (6,7) for line in lines])
    medicare = total([f"d3_hos_c2_{line}" for line in lines])
    group = cost / charges
    # C Part I line 202, column 3 / column 8, as in the hospital-wide S-10 ratio.
    overall = cohort.c_1_c3_202 / cohort.c_1_c8_202
    use = group.between(.01,10) & overall.gt(0) & np.isfinite(overall)
    if require_medicare:
        use &= medicare.gt(0)
    normalized = np.log(group[use] / overall[use])
    score = (normalized - normalized.mean()) / normalized.std(ddof=1)
    idx, = cohort.index[cohort.prvdr_num == ccn]
    retained = score[score.abs() <= 3].index
    need(idx in score.index and medicare[idx] > 0 and score.notna().all(), "Department coverage")
    return dict(positive_d3_required=require_medicare, tested=len(score), retained=len(retained),
                ratio=round(float(group[idx]),8), score=round(float(score[idx]),4),
                trimmed=idx not in retained, d3=whole(medicare[idx]))


def verify():
    d, diagnostic, config = inputs()
    parent = assignment("ancillary-data.js")
    need(parent["id"] == config["ancillary"], "Changed parent S-10 edition")
    # Form 2552-10 S-2 I. Require explicit N on lines 105 and 115.
    # Column 4 of line 3 identifies service type. The restricted alternative
    # additionally requires general short-term status (code 1).
    use = (((d.fy_end_dt - d.fy_bgn_dt).dt.days >= 364) & d.s2_1_c1_105.eq("N") &
           d.s2_1_c1_115.eq("N") & d.s2_1_c4_3.notna() & d.s2_1_c4_3.ne(11))
    base = d[use]
    short = base[base.s2_1_c4_3 == 1]
    need(base.prvdr_num.is_unique and (len(base),len(short)) == (4080,3084), "Review trim cohort")
    records = []
    for ccn,(_,_,_,_,lines) in CASES.items():
        later, = [m for m in parent["payment"]["records"] if m["ccn"] == ccn]
        index, = base.index[base.prvdr_num == ccn]
        result = reconcile(base.loc[index],later)
        result["tests"] = [dict(short_only=flag,**trim(cohort,ccn,lines,require))
                           for flag,cohort in [(False,base),(True,short)] for require in (False,True)]
        records.append(result)
    return dict(snapshot="2023-03-31",reports=len(d),providers=d.prvdr_num.nunique(),
                columns=len(d.columns),member=MEMBER,diagnostic=diagnostic,base=len(base),
                short=len(short),records=records)


if __name__ == "__main__":
    print(json.dumps(verify(),allow_nan=False))
