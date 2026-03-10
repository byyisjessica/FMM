import os

import dolphindb as ddb
import pandas as pd

DDB_HOST = os.getenv("DDB_HOST", "127.0.0.1")
DDB_PORT = int(os.getenv("DDB_PORT", "8848"))
DDB_USER = os.getenv("DDB_USER", "admin")
DDB_PASSWORD = os.getenv("DDB_PASSWORD", "123456")
DDB_DB_PATH = os.getenv("DDB_DB_PATH", "dfs://monitor_data")


def get_session():
    s = ddb.session()
    s.connect(DDB_HOST, DDB_PORT, DDB_USER, DDB_PASSWORD)
    return s


def q_df(script: str) -> pd.DataFrame:
    s = get_session()
    out = s.run(script)
    if isinstance(out, pd.DataFrame):
        return out
    try:
        return pd.DataFrame(out)
    except Exception:
        return pd.DataFrame()
