import re
from pathlib import Path

import dolphindb as ddb
import pandas as pd

from . import dolphindb_config as cfg

ETF_CONFIG_PATH = Path(__file__).resolve().parent / "etf_config.csv"

# 账户报撤单告警阈值（可持续补充）
ACCOUNT_ALERT_LIMITS = {
    "D890763743": 1200000,
}

TABLE_STYLE = {
    "style_table": {"overflowX": "auto"},
    "style_header": {
        "backgroundColor": "#f4f6f9",
        "color": "#343a40",
        "fontWeight": "bold",
        "border": "1px solid #dee2e6",
    },
    "style_data": {
        "backgroundColor": "#ffffff",
        "color": "#212529",
        "border": "1px solid #e9ecef",
    },
    "style_cell": {
        "padding": "8px",
        "fontSize": "13px",
        "fontFamily": "Segoe UI, Microsoft YaHei, sans-serif",
        "textAlign": "left",
    },
}


def load_watchlist_codes() -> set[str]:
    try:
        df = pd.read_csv(ETF_CONFIG_PATH, dtype={"code": str})
        if "code" not in df.columns:
            return set()
        return set(df["code"].astype(str).str.extract(r"(\d{6})", expand=False).dropna().tolist())
    except Exception:
        return set()


def get_session():
    s = ddb.session()
    s.connect(cfg.DDB_HOST, cfg.DDB_PORT, cfg.DDB_USER, cfg.DDB_PASSWORD)
    return s


def q_df(script: str) -> pd.DataFrame:
    s = get_session()
    df = s.run(script)
    if isinstance(df, pd.DataFrame):
        return df
    return pd.DataFrame(df)


def normalize_etf_code(v: str) -> str:
    if not v:
        return "510300"
    v = str(v).strip()
    m = re.search(r"\d{6}", v)
    return m.group(0) if m else "510300"


def ddb_escape_str(v: str) -> str:
    return str(v).replace("\\", "\\\\").replace("'", "\\'")
