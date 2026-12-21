"""Distinguish OIG estimates, hospital claims and court findings in four wage cases."""
from decimal import Decimal, ROUND_HALF_UP
import re

from pypdf import PdfReader

from pipeline.holy_family import normalized
from pipeline.investigations import checked, expect, load, need


LOCK = "config/wage-precedents.lock.json"


def page(pdf, number):
    return " ".join(pdf.pages[number - 1].extract_text().split())


def nantucket(path):
    """Check five geographic rows and separate the index setter's own estimate."""
    pdf = PdfReader(path)
    expect(page(pdf,1), "March 2017", "A-01-15-00502")
    expect(page(pdf,5), "$434,907", "$290,435", "15,943", "$26,973", "2,138", "$60,920", "21")
    expect(page(pdf,6), "did not concur", "housing costs", "home office",
           "we maintain that our findings")
    expect(page(pdf,17), "underreported $19,049", "physician Part B salaries", "typographical errors")
    expect(page(pdf,18), "overstated its patient care contract labor costs by $52,434",
           "typographical error", "$51,474")
    expect(page(pdf,40), "Typographical Errors in Contract Labor Wages We concur")
    text = page(pdf,19)
    expect(text, "FY 2011", "$232,365", "18,060", "$49.0523 to $52.9095",
           "from 1.2363 to 1.3336", "$156,131", "$59,658 for FY 2015", "$96,473 for CY 2015",
           "only 13 hospitals", "Total 55 $133,557,039")
    need(434907-290435+26973+60920 == 232365 and 15943+2138-21 == 18060, "Nantucket net inputs")
    rows = []
    pattern = (r"(\d{5}) ([A-Za-z -]+) (\d+) (\d\.\d{4}) (\d\.\d{4}) "
               r"(\d\.\d{4}) (\d+\.\d{2})% \$?([0-9,]+)")
    for code,name,n,pre,assigned,corrected,pct,dollars in re.findall(pattern,text):
        decrease = (100*(Decimal(assigned)-Decimal(corrected))/Decimal(assigned))
        need(assigned == "1.3336" and Decimal(pre) < Decimal(assigned) and
             max(Decimal(pre),Decimal("1.2363")) == Decimal(corrected) and
             decrease.quantize(Decimal(".01"),rounding=ROUND_HALF_UP) == Decimal(pct),
             "Nantucket floor comparison")
        rows.append(dict(cbsa=code,name=name.replace("- ","-"),hospitals=int(n),pre=pre,
                         assigned=assigned,corrected=corrected,estimate=int(dollars.replace(",",""))))
    peer_sum = sum(r["estimate"] for r in rows)
    still_bound = sum(r["hospitals"] for r in rows if r["corrected"]!=r["pre"])
    need(len(rows)==len({r["cbsa"] for r in rows})==5 and sum(r["hospitals"] for r in rows)==55
         and still_bound==13 and peer_sum==133557039 and 59658+96473==156131,
         "Nantucket OIG subtotals")
    return dict(source="NantWage",report_year=2011,year=2015,other_hospitals=55,
                floor_before="1.3336",floor_after="1.2363",still_bound=still_bound,areas=rows,
                other_estimate=peer_sum,own_estimate=156131,contract_typo=52434,
                disputed_in_part=True,basis="OIG estimate, FY inpatient and calendar-year outpatient")


def sierra(path):
    pdf = PdfReader(path)
    expect(page(pdf,1),"September 2017","A-09-16-02044")
    expect(page(pdf,10),"FY 2014 Medicare cost report", "$68.0986 to $68.1513",
           "did not increase the Hospital’s wage index","reclassified to an urban California CBSA")
    expect(page(pdf,11), "$32,174", "$32,258", "$36,746", "$36,821", "clerical errors",
           "overstated wages by $69,079 and hours by 108","$0.0527")
    expect(page(pdf,12),"from 1.2764 to 1.2766","173 hospitals in 16 California CBSAs",
           "$216,594 for inpatient services", "October 1, 2016, through March 31, 2017",
           "the Hospital agreed with our findings")
    need(32258+36821==69079 and Decimal("68.1513")-Decimal("68.0986")==Decimal("0.0527"),
         "Sierra occupational adjustment")
    return dict(source="SierraWage",report_year=2014,year=2017,start="2016-10-01",end="2017-03-31",
                other_estimate=216594,other_hospitals=173,areas=16,own_estimate=0,
                floor_before="1.2766",floor_after="1.2764",adjusted_wage_error=69079,hour_error=108,
                basis="OIG estimate, first six months of inpatient payments only")


def baystate(paths):
    pdf=PdfReader(paths["BayWage"])
    expect(page(pdf,1),"18-5264","Decided February 11, 2020")
    expect(page(pdf,5),"September 2, 2015","Nantucket Cottage Hospital","April 4, 2016",
           "hospital estimated","$43.78 to $60.50")
    expect(page(pdf,6),"Baystate Health’s public comment estimated","$115 million",
           "inpatient and outpatient reimbursement to 39 Massachusetts hospitals in 2017",
           "refused to accept Nantucket’s proposed revisions")
    expect(page(pdf,7),"approximately $19,907,000")
    expect(page(pdf,17),"we affirm","in favor of the Secretary")
    expect(normalized(paths["BayLegal"]),"February 28, 2020","claimed that",
           "39 Massachusetts hospitals lost $115 million","FFY 2017")
    return dict(source="BayWage",coverage="BayLegal",year=2017,hospitals=39,
                claimed_loss=115000000,baystate_claim=19907000,wage_before="43.78",
                wage_proposed="60.50",deadline="2015-09-02",request="2016-04-04",
                basis="Baystate estimate, deadline upheld, no verified settlement amount")


def hendrick(paths):
    for source,case in (("HendrickWage","19-10334"),("AnsonWage","19-10470")):
        pdf=PdfReader(paths[source])
        expect(page(pdf,1),case,"February 24, 2020")
        expect(page(pdf,3),"Novitas Solutions","original uncorrected wage data",
               "Abilene wage area index", "June 2, 2014 deadline")
        expect(page(pdf,4),"Hendrick and the Hospitals received lowered Medicare reimbursements",
               "additional $2 million", "2015 FFY")
        expect(page(pdf,9),"we affirm","in favor of the Secretary")
        if source=="AnsonWage":
            expect(page(pdf,1),"Anson General Hospital, ContinueCare Hospital, Stamford Memorial Hospital,",
                   "Southern Oaks Healthcare", "should not be published")
    return dict(source="HendrickWage",companion="AnsonWage",year=2015,other_providers=4,
                amount_sought=2000000,deadline="2014-06-02",
                basis="Court confirmed lower reimbursements in Abilene. Hendrick requested the amount.")


def verify():
    entries=load(LOCK)["editions"]
    paths={e["id"]:checked(e) for e in entries}
    need(len(paths)==len(entries)==6, "Wage precedent coverage")
    return dict(nantucket=nantucket(paths["NantWage"]),sierra=sierra(paths["SierraWage"]),
                baystate=baystate(paths),hendrick=hendrick(paths))
