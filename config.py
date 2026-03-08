from __future__ import annotations

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "fmm_config.json"

DEFAULTS = {
    "pnl_data_dir": r"\\ywnas.csc.com.cn\cscysp\衍生品交易部\__衍生品交易部\场内组\基金做市组\0.DeltaOne公共盘\BYY\PNL",
    "fallback_data_dirs": [r"D:\\work\\pnl_decompo"],
    "excel_patterns": ["*Simple*.xlsx", "*pnl*.xlsx", "*.xlsx"],
}


def _load_user_config() -> dict:
    if not CONFIG_FILE.exists():
        CONFIG_FILE.write_text(json.dumps(DEFAULTS, ensure_ascii=False, indent=2), encoding="utf-8")
        return DEFAULTS.copy()

    try:
        cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        return {**DEFAULTS, **cfg}
    except Exception:
        # 配置损坏时回退默认，避免系统启动失败
        return DEFAULTS.copy()


USER_CONFIG = _load_user_config()

DATA_DIR = Path(USER_CONFIG.get("pnl_data_dir", DEFAULTS["pnl_data_dir"]))
FALLBACK_DATA_DIRS = [Path(p) for p in USER_CONFIG.get("fallback_data_dirs", DEFAULTS["fallback_data_dirs"])]
EXCEL_PATTERNS = USER_CONFIG.get("excel_patterns", DEFAULTS["excel_patterns"])
