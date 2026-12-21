"""Check Dempsey's public wage-index review trail and how to request underlying records."""
import csv
from datetime import date
from html import unescape
from io import StringIO
import json
import re
from zipfile import ZipFile

from pypdf import PdfReader

from pipeline.investigations import expect, need


def _page(pdf, number):
    return " ".join(pdf.pages[number-1].extract_text().split())


def _calendar(path, fy, values):
    """Scheduled milestones. These do not establish any action by this provider."""
    pdf = PdfReader(path)
    pages = [_page(pdf, n) for n in (1, 2, 3)]
    start = fy-4
    events = [
        ("preliminary", f"Release of preliminary FY {fy} unaudited FY {start} Worksheet"),
        ("request", "Deadline for hospitals to request revisions to their Worksheet S-3 wage data"),
        ("transfer", "Deadline for MACs to transmit revised Worksheet S-3 wage data"),
        ("revised", f"Release of revised FY {fy} wage index"),
        ("correction", "Deadline for hospitals to submit requests (including supporting"),
        ("disposition", "Deadline for the following: 1. MACs to transmit final revised wage index data"),
        ("appeal", "Deadline for hospitals to appeal and request CMS"),
        ("final_puf", f"Release of final FY {fy} wage index"),
    ]
    dates = {}
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    for (key, label), value in zip(events, values, strict=True):
        d = date.fromisoformat(value)
        pattern = months[d.month-1]+r"[a-z]* "+str(d.day)+", "+str(d.year)+" "+re.escape(label)
        need(sum(len(re.findall(pattern, p)) for p in pages)==1, f"FY{fy} timetable {key}")
        dates[key] = value
    expect(pages[0], "Division of Acute Care (DAC)", "electronic format (HCRIS hdt format)")
    expect(pages[1], "must also send written notification", "all correspondence between the hospital and MAC",
           "Wage Index Appeals (WIA) module")
    return dates


def _html(path):
    return " ".join(unescape(re.sub("<[^>]*>", " ", path.read_text("utf8"))).split())


def _access(paths):
    contract = "75FCMC22C0003"
    expect(_html(paths["cmsjk"]), "National Government Services, Inc.", contract,
           "JK processes FFS Medicare Part A and Part B claims for Connecticut")
    expect(_html(paths["cmsrollup"]), "13001 CONNECTICUT AND NEW YORK (PART A ROLL UP NUMBER)",
           "13101 CONNECTICUT - NATIONAL GOVERNMENT SERVICES, INC.")
    manual = PdfReader(paths["cmsdisclosure"])
    expect(_page(manual,36), "Provider Cost Reports", "Ten Day Notice Requirement",
           "sent simultaneously to the provider", "For exception")
    expect(_page(manual,37), "documents or schedules", "desk review", "audit adjustment summaries",
           "be disclosed under the Freedom of Information Act by the CMS regional office")
    expect(_page(manual,38), "asks for both the settled and unsettled cost reports")
    address = "FOIA_Request@cms.hhs.gov"
    portal = "https://www.foia.gov/request/agency-component/e07b59b9-db3b-4611-898d-23b42f7ead8d/"
    expect(_html(paths["cmsrecords"]), "CMS cost reports, provider records", "FOIA.gov Portal", address,
           "choose only one method")
    expect(paths["cmsrecords"].read_text("utf8"), portal)
    return (dict(name="National Government Services, Inc.", jurisdiction="K", contract=contract,
                 state_part_a="13101", rollup="13001"),
            dict(portal=portal, email=address, pages=[36,37,38],
                 scope="Submit once to CMS for agency review. Contractor disclosure of supporting schedules, "
                       "desk-review materials and adjustment summaries is restricted. Release is uncertain."))


def _s3(path, key, expected):
    """Do not infer a plan allocation or name an initiator from the file creation date."""
    def read(z, suffix):
        member, = [n for n in z.namelist() if n.endswith(suffix)]
        text = z.read(member).decode("cp1252").replace("\r", "")
        reader = csv.DictReader(StringIO(text), delimiter="\t")
        out = {}
        for i, row in enumerate(reader,2):
            if not any(row.values()):
                continue
            ccn = row["PROV"]
            need(re.fullmatch("[0-9]{6}",ccn) and ccn not in out, "Nonunique provider")
            out[ccn] = i,row
        return member, out

    with ZipFile(path) as z:
        active_file, active = read(z, "S-3 Data PUF.txt")
        deleted_file, deleted = read(z, "Deleted S-3 Data.txt")
        layout, = [n for n in z.namelist() if n.endswith("S-3 Variable Layout.txt")]
        expect(z.read(layout).decode("cp1252"), "FC_DATE\tFile Creation Date", "IVWG10\t")
    need(not active.keys() & deleted.keys() and "070036" in active, "S-3 status")
    line, row = active["070036"]
    need([row[k] for k in ["NAME","FYB","FYE","MAC"]]==
         ["JOHN DEMPSEY HOSPITAL","20230701","20240630","13001"], "S-3 identity")
    part4 = [k for k in row if k.startswith("IVWG")]
    need(part4==["IVWG8","IVWG8_01","IVWG8_02","IVWG8_03","IVWG9","IVWG10"],
         "Check availability of retirement detail")
    benefits = int(row["IIIWG5"])
    need((len(active),len(deleted),line,row["FC_DATE"],benefits)==expected and
         int(row["IIWG17"])+int(row["IIWG22"])==benefits, "S-3 control totals")
    result = dict(source=key, active=len(active), deleted=len(deleted), active_file=active_file,
                  deleted_file=deleted_file, row=line, file_created=row["FC_DATE"],
                  benefits=benefits, part4=part4)
    return result, set(active), set(deleted)


def _review(path, january, april):
    """The rule identifies the reviewer. The two public files identify exclusions only."""
    text = " ".join(path.read_text("utf8").split())
    def section(n):
        return text.split(f"[[Page {n}]]",1)[1].split(f"[[Page {n+1}]]",1)[0]
    expect(section(49790), "Verification of Worksheet S-3 Wage Data",
           "FY 2027, the wage data was not subject to a desk review by the Medicare Administrative Contractors",
           "CMS performed a review of the wage data", "regional and national level",
           "68 hospitals were identified and excluded with aberrant data instead of 66 hospitals",
           "adjusted certain aberrant data and included these data in the wage index")
    expect(section(49791), "no later than March 21, 2026", "restored the data of 8 hospitals",
           "removed the data of 1 hospital", "59 hospitals with aberrant data remain excluded")
    expect(section(49792), "complete, detailed supporting documentation to its MAC",
           "November 14, 2025", "revised wage index data on January 30, 2026")
    expect(section(49793), "reconsideration requests by March 20, 2026", "request CMS intervention")
    expect(section(49794), "CMS conducted its own review of the data",
           "hospitals provide additional documentation, adjustments, or corrections")
    _, a, x = january
    _, b, y = april
    need(a|x == b|y and len(a|x)==3072, "Changed S-3 provider universe")
    restored, removed = sorted(x&b), sorted(a&y)
    need(len(restored)==8 and removed==["160029"] and "070036" in a&b,
         "Reconcile national S-3 exclusions to rule")
    return dict(source="dshPools27", pages=[49790,49791,49792,49793,49794],
                mac_desk_review=False, cms_aberrancy_review=True,
                ccn_review_confirmed=None, universe=len(a|x), restored=restored, removed=removed,
                limit="Continued inclusion cannot establish whether CMS examined Dempsey’s pension detail.")


def verify(paths):
    """Inputs are checked against source locks by the caller."""
    fy27 = _calendar(paths["cms27calendar"],2027,[
        "2025-05-23","2025-09-02","2025-11-14","2026-01-30",
        "2026-02-17","2026-03-20","2026-04-03","2026-04-30"])
    fy28 = _calendar(paths["cms28calendar"],2028,[
        "2026-05-22","2026-09-01","2026-11-13","2027-01-29",
        "2027-02-16","2027-03-19","2027-04-02","2027-04-30"])
    custodian, disclosure = _access(paths)
    january = _s3(paths["ctjan"],"ctjan",(3006,66,523,"20251009",129214371))
    april = _s3(paths["ctapr"],"ctapr",(3013,59,523,"20260223",129215573))
    review = _review(paths["dshPools27"], january, april)
    header, *captures = json.loads(paths["hcriscdx"].read_bytes())
    need(header[1:5]==["timestamp","original","mimetype","statuscode"] and
         all(r[2]=="https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2023.ZIP" and r[4]=="200"
             for r in captures), "Unexpected Wayback archive index")
    latest = max(r[1] for r in captures)
    need(latest=="20250628102414", "Review new HCRIS archive captures")
    appeal = PdfReader(paths["cmsprrb"])
    expect(_page(appeal,160), "John Dempsey Hospital (07-0036), FYE 06/30/2019",
           "PRRB Case No. 23-0027", "Medicaid Eligible Days")
    return dict(fy27=fy27, fy28=fy28, custodian=custodian, disclosure=disclosure,
                s3=[january[0],april[0]], review=review,
                archive=dict(captures=len(captures),latest=latest,
                             scope="Exact CMS URL in this Internet Archive index snapshot"),
                excluded_case=dict(case="23-0027",end="2019-06-30",page=160,
                                   reason="Earlier fiscal year. Dismissal concerned Medicaid days."))
