"""Single place for the universe, dates, and paths. Every script reads this.

To change the universe, edit FIRMS, then run `python run.py all`
(the pull step needs WRDS and a Duo push).
"""
import os
from pathlib import Path

WRDS_USER = os.environ.get("WRDS_USER", "")   # set WRDS_USER in your shell

# Dates stay as YYYY-MM-DD text everywhere (pandas date parsing segfaults on 3.14).
START = "2016-01-01"         # daily returns and announcements
FUNDQ_START = "2014-01-01"   # 2 extra years so YoY EPS lag and rolling std exist from 2016
TEST_START = "2018-01-01"    # propagation tests use announcements from here on
SUBPERIOD_SPLIT = "2022-01-01"

SPY_PERMNO = 84398           # the ETF; ticker "SPY" maps to 3 PERMNOs in CRSP

# Event windows, in trading days relative to day 0 (first trading day >= rdq). Inclusive.
EAR_WINDOW = (0, 1)          # announcer's reaction = "surprise"
DRIFT_SHORT = (2, 6)
DRIFT_LONG = (2, 21)

N_PLACEBO = 500
SEED = 0

# ticker -> Revere company-name prefixes (lowercase, matched with startswith).
# Use several prefixes if Revere lists the firm under more than one name.
FIRMS = {
    "NVDA": ["nvidia"],
    "AMD":  ["advanced micro devices"],
    "INTC": ["intel corp"],
    "TSM":  ["taiwan semiconductor manufacturing"],
    "AVGO": ["broadcom"],
    "QCOM": ["qualcomm"],
    "MU":   ["micron technology"],
    "AMAT": ["applied materials"],
    "LRCX": ["lam research"],
    "KLAC": ["kla corp", "kla-tencor"],
    "ASML": ["asml"],
    "MRVL": ["marvell"],
    "TXN":  ["texas instruments"],
    "ADI":  ["analog devices"],
    "GFS":  ["globalfoundries"],
    # Data-center / system customers
    "MSFT": ["microsoft"],
    "AMZN": ["amazon.com"],
    "GOOGL": ["alphabet", "google"],
    "META": ["meta platforms", "facebook"],
    "AAPL": ["apple"],
    "ORCL": ["oracle corp"],
    "CSCO": ["cisco systems"],
    "DELL": ["dell technologies"],
    "SMCI": ["super micro computer"],
    # Smaller suppliers: packaging, materials, test, equipment
    "AMKR": ["amkor technology"],
    "ASX":  ["ase technology", "advanced semiconductor engineering"],
    "ENTG": ["entegris"],
    "TER":  ["teradyne"],
    "FORM": ["formfactor"],
    "ONTO": ["onto innovation", "nanometrics"],
    "COHU": ["cohu"],
    "KLIC": ["kulicke"],
    "MKSI": ["mks"],
    "UCTT": ["ultra clean"],
    "ICHR": ["ichor"],
    "ACLS": ["axcelis"],
    "CAMT": ["camtek"],
    "AEHR": ["aehr test"],
    "PLAB": ["photronics"],
}

# Firm groups, for segment tests. Original 15 semis, data-center/system customers, smaller suppliers.
_order = list(FIRMS)
GROUP = {t: "semi" if i < 15 else "customer" if t in
         {"MSFT", "AMZN", "GOOGL", "META", "AAPL", "ORCL", "CSCO", "DELL", "SMCI"} else "small"
         for i, t in enumerate(_order)}

# Exact Revere names (lowercase) to drop after reviewing data/edge_names.csv,
# e.g. a prefix that also catches an unrelated company.
EXCLUDE_NAMES = {
    "broadcom corp.",               # pre-2016 Broadcom, a different company from AVGO
    "nanometrics, inc. (ontario)",  # Canadian seismology firm, not the chip-metrology Nanometrics
    "oracle corp japan",            # separately listed subsidiary
}

# Pin a ticker to a PERMNO when crsp.stocknames maps it to more than one company.
# META: ticker belonged to a Roundhill ETF before Facebook took it in 2022.
PERMNO_OVERRIDE = {"META": 13407}
SANITY_PAIR = ("TSM", "NVDA")   # known supplier -> customer link, printed as a check

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"     # gitignored: everything derived from WRDS

# ---------------------------------------------------------------------------------------------
# Second universe: healthcare (pre-registered in docs/healthcare_preregistration.md).
# Select with:  UNIVERSE=healthcare python run.py all   -> uses its own folder data_healthcare/
# ---------------------------------------------------------------------------------------------
import os
UNIVERSE = os.environ.get("UNIVERSE", "semis")
if UNIVERSE == "healthcare":
    _G = {
        "pharma": {"PFE": ["pfizer"], "MRK": ["merck & co"], "JNJ": ["johnson & johnson"],
                   "LLY": ["eli lilly"], "ABBV": ["abbvie"], "BMY": ["bristol-myers squibb", "bristol myers squibb"],
                   "AMGN": ["amgen"], "GILD": ["gilead sciences"], "REGN": ["regeneron"],
                   "VRTX": ["vertex pharmaceuticals"], "BIIB": ["biogen"], "MRNA": ["moderna"]},
        "devices": {"MDT": ["medtronic"], "ABT": ["abbott laboratories"], "SYK": ["stryker"],
                    "BSX": ["boston scientific"], "BDX": ["becton, dickinson", "becton dickinson"],
                    "ISRG": ["intuitive surgical"], "EW": ["edwards lifesciences"], "ZBH": ["zimmer biomet"],
                    "BAX": ["baxter international"]},
        "services": {"UNH": ["unitedhealth"], "CVS": ["cvs health"], "CI": ["cigna"],
                     "ELV": ["elevance health", "anthem"], "HUM": ["humana"], "MCK": ["mckesson"],
                     "CAH": ["cardinal health"], "ABC": ["amerisourcebergen", "cencora"],
                     "HCA": ["hca healthcare"], "LH": ["laboratory corp", "labcorp"], "DGX": ["quest diagnostics"]},
        "suppliers": {"TMO": ["thermo fisher"], "DHR": ["danaher"], "A": ["agilent"],
                      "IQV": ["iqvia", "quintiles"], "CRL": ["charles river laboratories"],
                      "WST": ["west pharmaceutical"], "MEDP": ["medpace"], "ICLR": ["icon plc", "icon public"],
                      "CTLT": ["catalent"], "STE": ["steris"], "OMI": ["owens & minor"], "HSIC": ["henry schein"]},
    }
    FIRMS = {t: p for g in _G.values() for t, p in g.items()}
    GROUP = {t: g for g, fs in _G.items() for t in fs}
    EXCLUDE_NAMES = {                       # from reviewing data_healthcare/edge_names.csv
        "biogend therapeutics co., ltd.",   # unrelated company caught by the "biogen" prefix
        "pfizer ltd. (india)",              # separately listed subsidiaries (same rule as Oracle Japan)
        "abbott laboratories (pakistan) ltd.",
        "mckesson europe ag",
    }
    PERMNO_OVERRIDE = {}
    SANITY_PAIR = ("CAH", "CVS")   # CVS is Cardinal Health's largest customer
    DATA = ROOT / "data_healthcare"

TICKERS = list(FIRMS)
RAW = DATA / "raw"
