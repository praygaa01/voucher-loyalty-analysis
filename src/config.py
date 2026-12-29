"""Shared paths and constants. Every path is relative to the project root."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
POWERBI = PROCESSED / "powerbi"
SQL = ROOT / "sql"
SCREENSHOTS = ROOT / "screenshots"
DB_PATH = PROCESSED / "voucher_loyalty.duckdb"

# Study window (local US-Eastern dates, after the timezone fix)
STUDY_START, STUDY_END = "2017-01-01", "2017-12-31"
SNAPSHOT = "2018-01-01"        # day after the last transaction, used for recency
SEED = 42

# The three large "Type A" mailings, each sent to more than 1,000 households and
# each with 16 weeks of purchase history before launch.
MAIN_CAMPAIGNS = (8, 13, 18)

# Chart colours: blue = main / mailed, orange = voucher or campaign, grey = comparison
BLUE, ORANGE, GREY, INK, MUTED = "#2563A8", "#E08A1E", "#A7B0BD", "#1F2937", "#6B7280"
