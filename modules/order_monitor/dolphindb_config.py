import os

DDB_HOST = os.getenv("DDB_HOST", "127.0.0.1")
DDB_PORT = int(os.getenv("DDB_PORT", "8848"))
DDB_USER = os.getenv("DDB_USER", "admin")
DDB_PASSWORD = os.getenv("DDB_PASSWORD", "123456")

DDB_DB_PATH = os.getenv("DDB_DB_PATH", "dfs://order_monitor")
DDB_ARCHIVE_DB_PATH = os.getenv("DDB_ARCHIVE_DB_PATH", "dfs://order_monitor_archive")
DDB_USER_TABLE = os.getenv("DDB_USER_TABLE", "user_snapshot")
DDB_ETF_TABLE = os.getenv("DDB_ETF_TABLE", "etf_snapshot")
DDB_ETF_WATCHLIST_TABLE = os.getenv("DDB_ETF_WATCHLIST_TABLE", "etf_watchlist_snapshot")
DDB_USER_ARCHIVE_TABLE = os.getenv("DDB_USER_ARCHIVE_TABLE", "user_snapshot_archive")
DDB_ETF_ARCHIVE_TABLE = os.getenv("DDB_ETF_ARCHIVE_TABLE", "etf_snapshot_archive")
DDB_ETF_WATCHLIST_ARCHIVE_TABLE = os.getenv("DDB_ETF_WATCHLIST_ARCHIVE_TABLE", "etf_watchlist_snapshot_archive")

CSV_USER_PATH = os.getenv("CSV_USER_PATH", "snapshot_user.csv")
CSV_ETF_PATH = os.getenv("CSV_ETF_PATH", "snapshot_etf.csv")
ETF_CONFIG_PATH = os.getenv("ETF_CONFIG_PATH", "etf_config.csv")
POLL_SECONDS = float(os.getenv("POLL_SECONDS", "1.5"))
