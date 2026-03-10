from __future__ import annotations

import glob
import json
import warnings
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
from dash import Input, Output, State, callback, ctx, dash_table, dcc, html

from config import DATA_DIR, FALLBACK_DATA_DIRS, EXCEL_PATTERNS


STATE_DIR = Path(__file__).resolve().parents[2] / "runtime"
STATE_DIR.mkdir(parents=True, exist_ok=True)
TRADE_DAY_STATE_FILE = STATE_DIR / "pnl_trade_day_state.json"


def _to_datetime_safe(series: pd.Series) -> pd.Series:
    # 混合格式日期列在 pandas 新版本会触发大量 warning，这里统一兼容处理
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        try:
            return pd.to_datetime(series, errors="coerce", format="mixed")
        except TypeError:
            # 旧版 pandas 不支持 format="mixed"
            return pd.to_datetime(series, errors="coerce")


def _all_excel_files() -> list[Path]:
    files: list[Path] = []
    for base_dir in [DATA_DIR, *FALLBACK_DATA_DIRS]:
        for pattern in EXCEL_PATTERNS:
            files.extend(Path(p) for p in glob.glob(str(base_dir / pattern)))
    # 去重
    uniq = {str(p): p for p in files}
    return list(uniq.values())


def _pick_file(scope: str) -> Path:
    files = _all_excel_files()
    if not files:
        raise FileNotFoundError("未找到任何 Excel 文件")

    if scope == "y2026":
        preferred = [f for f in files if "2026" in f.name and "Simple" in f.name]
    else:
        preferred = [f for f in files if "Simple" in f.name and "2026" not in f.name]

    if not preferred:
        preferred = files

    preferred.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return preferred[0]


def _read_workbook(path: Path) -> dict[str, pd.DataFrame]:
    wb = pd.read_excel(path, sheet_name=None)
    if not wb:
        raise RuntimeError(f"{path.name} 无可用sheet")
    return wb


def _detect_trade_day(workbook: dict[str, pd.DataFrame]) -> str | None:
    best_date = None
    for df in workbook.values():
        if df is None or df.empty:
            continue
        for c in df.columns:
            s = _to_datetime_safe(df[c])
            valid = s.dropna()
            if valid.empty:
                continue
            candidate = valid.max().date()
            if best_date is None or candidate > best_date:
                best_date = candidate
    return best_date.isoformat() if best_date else None


def _load_state() -> dict:
    if TRADE_DAY_STATE_FILE.exists():
        try:
            return json.loads(TRADE_DAY_STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_state(scope: str, source_file: Path, trade_day: str | None):
    state = _load_state()
    scopes = state.get("scopes", {})
    scopes[scope] = {
        "current_trade_day": trade_day,
        "file_mtime": datetime.fromtimestamp(source_file.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source_file": str(source_file),
    }
    state["scopes"] = scopes
    TRADE_DAY_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _pick_date_col(df: pd.DataFrame) -> str | None:
    for c in df.columns:
        c_str = str(c)
        if any(k in c_str for k in ["日期", "时间", "交易日"]) or "date" in c_str.lower():
            return c
    best_col, best_ratio = None, 0.0
    for c in df.columns:
        s = _to_datetime_safe(df[c])
        ratio = s.notna().mean()
        if ratio > best_ratio:
            best_col, best_ratio = c, ratio
    return best_col if best_ratio >= 0.4 else None


def _resolve_metric_col(df: pd.DataFrame, target: str) -> str | None:
    if target in df.columns:
        return target
    for c in df.columns:
        c_str = str(c)
        if target in c_str or c_str in target:
            return c
    return None


def _format_df_for_table(df: pd.DataFrame, max_rows: int = 500) -> pd.DataFrame:
    out = df.copy().head(max_rows)
    for c in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[c]):
            out[c] = out[c].dt.strftime("%Y-%m-%d")
    return out


def _build_columns(df: pd.DataFrame):
    cols = []
    for c in df.columns:
        c_name = str(c)
        is_code_col = ("代码" in c_name) or ("code" in c_name.lower())

        if pd.api.types.is_numeric_dtype(df[c]):
            if is_code_col:
                cols.append({"name": c_name, "id": c_name, "type": "numeric", "format": {"specifier": "d"}})
            else:
                cols.append({"name": c_name, "id": c_name, "type": "numeric", "format": {"specifier": ",.2f"}})
        else:
            cols.append({"name": c_name, "id": c_name, "type": "text"})
    return cols


def _normalize_code(v) -> str:
    if v is None:
        return ""
    s = str(v).strip()
    # 兼容 float 代码如 159922.0
    if s.endswith('.0'):
        s = s[:-2]
    return ''.join(ch for ch in s if ch.isdigit()) or s


def _find_code_sheet(workbook: dict[str, pd.DataFrame], code: str) -> str | None:
    if code in workbook:
        return code
    for s in workbook.keys():
        if _normalize_code(s) == code:
            return s
    return None


def _pick_col_by_keywords(df: pd.DataFrame, keywords: list[str]) -> str | None:
    for c in df.columns:
        c_str = str(c)
        if all(k in c_str for k in keywords):
            return c
    return None


def _build_code_detail_figures(scope: str, code: str):
    wb = WORKBOOKS.get(scope, {})
    sheet_name = _find_code_sheet(wb, code)
    if not sheet_name:
        return None, px.line(title=f"未找到 {code} 对应子表"), px.bar(title="未识别到买卖成交额")

    df = wb.get(sheet_name, pd.DataFrame()).copy()
    if df.empty:
        return sheet_name, px.line(title=f"{code} 子表为空"), px.bar(title="无数据")

    date_col = _pick_date_col(df)
    if not date_col:
        return sheet_name, px.line(title=f"{code} 缺少日期列"), px.bar(title="无数据")

    df[date_col] = _to_datetime_safe(df[date_col])

    total_col = _resolve_metric_col(df, "年初至今累计盈亏") or _pick_col_by_keywords(df, ["累计", "总", "盈亏"])
    bench_base_col = _resolve_metric_col(df, "年初至今累计基准底仓盈亏")

    if total_col is None:
        return sheet_name, px.line(title=f"{code} 未识别到累计总盈亏列"), px.bar(title="无数据")

    df["累计总盈亏"] = pd.to_numeric(df[total_col], errors="coerce")
    if bench_base_col is not None:
        df["真实交易盈亏"] = df["累计总盈亏"] - pd.to_numeric(df[bench_base_col], errors="coerce")
    else:
        df["真实交易盈亏"] = pd.NA

    plot_df = df[[date_col, "累计总盈亏", "真实交易盈亏"]].dropna(subset=[date_col]).sort_values(date_col)
    melt_df = plot_df.melt(id_vars=[date_col], value_vars=["累计总盈亏", "真实交易盈亏"], var_name="指标", value_name="值").dropna(subset=["值"])

    if melt_df.empty:
        fig = px.line(title=f"{code} 无可绘制数据")
    else:
        fig = px.line(melt_df, x=date_col, y="值", color="指标", title=f"{code} 累计总盈亏 vs 真实交易盈亏")
        fig.update_layout(hovermode="x unified")

    buy_col = _pick_col_by_keywords(df, ["买", "成交", "额"])
    sell_col = _pick_col_by_keywords(df, ["卖", "成交", "额"])

    if buy_col is None:
        buy_col = _pick_col_by_keywords(df, ["买", "成交"])
    if sell_col is None:
        sell_col = _pick_col_by_keywords(df, ["卖", "成交"])

    if buy_col is None and sell_col is None:
        bs_fig = px.bar(title=f"{code} 未识别到买卖成交额列")
    else:
        bs = df[[date_col]].copy()
        buy_s = pd.to_numeric(df[buy_col], errors="coerce") if buy_col is not None else 0
        sell_s = pd.to_numeric(df[sell_col], errors="coerce") if sell_col is not None else 0
        bs["总成交额(万元)"] = (buy_s + sell_s) / 10000.0
        bs = bs.dropna(subset=[date_col, "总成交额(万元)"]).sort_values(date_col)
        bs_fig = px.bar(bs, x=date_col, y="总成交额(万元)", title=f"{code} 总成交额") if not bs.empty else px.bar(title=f"{code} 总成交额无数据")

    return sheet_name, fig, bs_fig


# 预加载两个口径
SCOPES = {
    "y2026": {"label": "今年(2026)", "path": _pick_file("y2026")},
    "live": {"label": "存续", "path": _pick_file("live")},
}

WORKBOOKS: dict[str, dict[str, pd.DataFrame]] = {}
META: dict[str, dict] = {}

for key, v in SCOPES.items():
    wb = _read_workbook(v["path"])
    WORKBOOKS[key] = wb
    sheets = list(wb.keys())

    overview_sheets = [
        s for s in sheets if ("summary" in str(s).lower()) or ("概览" in str(s))
    ]
    if not overview_sheets:
        overview_sheets = sheets

    if any("概览" in str(s) for s in overview_sheets):
        default_overview = next(s for s in overview_sheets if "概览" in str(s))
    elif any(str(s).lower() == "summary" for s in overview_sheets):
        default_overview = next(s for s in overview_sheets if str(s).lower() == "summary")
    else:
        default_overview = overview_sheets[0]

    summary_sheets = [s for s in sheets if "summary" in str(s).lower()] or [default_overview]
    default_summary = "Summary" if "Summary" in summary_sheets else summary_sheets[0]

    trade_day = _detect_trade_day(wb)
    _save_state(key, v["path"], trade_day)
    META[key] = {
        "sheets": sheets,
        "overview_sheets": overview_sheets,
        "default_overview": default_overview,
        "summary_sheets": summary_sheets,
        "default_summary": default_summary,
    }

DEFAULT_SCOPE = "y2026"
PLOT_METRICS = ["年初至今累计盈亏", "年初至今累计底仓盈亏", "累计交易盈亏", "实际交易盈亏"]


def _build_plot_df(scope: str, sheet_name: str) -> tuple[pd.DataFrame, str | None]:
    wb = WORKBOOKS.get(scope, {})
    src = wb.get(sheet_name, pd.DataFrame()).copy()
    if src.empty:
        return pd.DataFrame(), None

    date_col = _pick_date_col(src)
    if not date_col:
        return pd.DataFrame(), None

    src[date_col] = _to_datetime_safe(src[date_col])
    total_col = _resolve_metric_col(src, "年初至今累计盈亏")
    base_col = _resolve_metric_col(src, "年初至今累计底仓盈亏")
    bench_base_col = _resolve_metric_col(src, "年初至今累计基准底仓盈亏")

    if total_col is None or base_col is None:
        return pd.DataFrame(), date_col

    src["年初至今累计盈亏"] = pd.to_numeric(src[total_col], errors="coerce")
    src["年初至今累计底仓盈亏"] = pd.to_numeric(src[base_col], errors="coerce")
    src["累计交易盈亏"] = src["年初至今累计盈亏"] - src["年初至今累计底仓盈亏"]
    if bench_base_col is not None:
        src["实际交易盈亏"] = src["年初至今累计盈亏"] - pd.to_numeric(src[bench_base_col], errors="coerce")
    else:
        src["实际交易盈亏"] = src["累计交易盈亏"]

    out = src[[date_col] + PLOT_METRICS].dropna(subset=[date_col]).sort_values(date_col)
    return out, date_col


def layout():
    state = _load_state().get("scopes", {}).get(DEFAULT_SCOPE, {})
    m = META[DEFAULT_SCOPE]

    return html.Div(
        [
            html.Div(
                className="card",
                children=[
                    html.H4("PnL 概览", className="card-title"),
                    html.Div(
                        className="input-row",
                        children=[
                            html.Div(
                                [
                                    html.Label("口径"),
                                    dcc.Dropdown(
                                        id="pnl-scope-dd",
                                        options=[{"label": v["label"], "value": k} for k, v in SCOPES.items()],
                                        value=DEFAULT_SCOPE,
                                        clearable=False,
                                    ),
                                ],
                                className="input-block",
                            ),
                            html.Div(
                                [
                                    html.Label("选择概览 Sheet"),
                                    dcc.Dropdown(
                                        id="pnl-overview-sheet-dd",
                                        options=[{"label": s, "value": s} for s in m["overview_sheets"]],
                                        value=m["default_overview"],
                                        clearable=False,
                                    ),
                                ],
                                className="input-block",
                            ),
                        ],
                    ),
                ],
            ),
            html.Div(id="pnl-file-info", className="page-desc", children=f"当前数据文件：{Path(state.get('source_file','')).name}"),
            html.Div(id="pnl-trade-day-info", className="page-desc", children=f"当前识别交易日：{state.get('current_trade_day','未知')} ｜ 文件更新时间：{state.get('file_mtime','未知')}"),
            html.Div("说明：17:40前可能仍是上一交易日，跨周末会保持最近交易日。", className="page-desc"),
            html.Div(
                className="card",
                children=[
                    html.H4(id="pnl-overview-title", className="card-title"),
                    dash_table.DataTable(
                        id="pnl-overview-table",
                        page_size=25,
                        filter_action="native",
                        sort_action="native",
                        style_table={"overflowX": "auto", "maxHeight": "720px", "overflowY": "auto"},
                        style_cell={"padding": "8px", "fontSize": "13px", "fontFamily": "Segoe UI, Microsoft YaHei, sans-serif", "textAlign": "left", "minWidth": "120px", "maxWidth": "300px", "whiteSpace": "normal"},
                        style_header={"backgroundColor": "#f4f6f9", "fontWeight": "bold"},
                    ),
                ],
            ),
            html.Div(
                id="pnl-code-modal",
                style={"display": "none", "position": "fixed", "zIndex": "9999", "left": 0, "top": 0, "width": "100%", "height": "100%", "backgroundColor": "rgba(0,0,0,0.35)"},
                children=[
                    html.Div(
                        style={"background": "#fff", "width": "62%", "maxWidth": "900px", "margin": "28px auto", "padding": "12px", "borderRadius": "8px"},
                        children=[
                            html.Div(
                                style={"display": "flex", "justifyContent": "space-between", "alignItems": "center"},
                                children=[
                                    html.H4(id="pnl-code-modal-title", className="card-title"),
                                    html.Button("Close", id="pnl-code-modal-close", n_clicks=0),
                                ],
                            ),
                            dcc.Graph(id="pnl-code-pnl-fig", style={"height": "320px"}),
                            dcc.Graph(id="pnl-code-bs-fig", style={"height": "260px"}),
                        ],
                    )
                ],
            ),
            html.Div(
                className="card",
                children=[
                    html.H4("交易盈亏分解趋势", className="card-title"),
                    html.Div(
                        className="input-row",
                        children=[
                            html.Div(
                                [
                                    html.Label("选择趋势 Sheet"),
                                    dcc.Dropdown(id="pnl-plot-sheet-dd", clearable=False),
                                ],
                                className="input-block",
                            )
                        ],
                    ),
                    dcc.Graph(id="pnl-decomp-line"),
                ],
            ),
            html.Div(
                className="card",
                children=[
                    html.H4("周期收益（试行版）", className="card-title"),
                    html.Div(
                        className="input-row",
                        children=[
                            html.Div(
                                [
                                    html.Label("周期"),
                                    dcc.Dropdown(
                                        id="pnl-period-dd",
                                        options=[
                                            {"label": "月度", "value": "M"},
                                            {"label": "周度", "value": "W"},
                                        ],
                                        value="W",
                                        clearable=False,
                                    ),
                                ],
                                className="input-block",
                            )
                        ],
                    ),
                    dcc.Graph(id="pnl-monthly-bar"),
                ],
            ),
        ]
    )


@callback(
    Output("pnl-overview-sheet-dd", "options"),
    Output("pnl-overview-sheet-dd", "value"),
    Output("pnl-plot-sheet-dd", "options"),
    Output("pnl-plot-sheet-dd", "value"),
    Output("pnl-file-info", "children"),
    Output("pnl-trade-day-info", "children"),
    Input("pnl-scope-dd", "value"),
)
def on_scope_change(scope: str):
    meta = META[scope]
    state = _load_state().get("scopes", {}).get(scope, {})
    overview_opts = [{"label": s, "value": s} for s in meta["overview_sheets"]]
    plot_opts = [{"label": s, "value": s} for s in meta["summary_sheets"]]
    file_info = f"当前数据文件：{Path(state.get('source_file','')).name}"
    td_info = f"当前识别交易日：{state.get('current_trade_day','未知')} ｜ 文件更新时间：{state.get('file_mtime','未知')}"
    return overview_opts, meta["default_overview"], plot_opts, meta["default_summary"], file_info, td_info


@callback(
    Output("pnl-overview-title", "children"),
    Output("pnl-overview-table", "data"),
    Output("pnl-overview-table", "columns"),
    Input("pnl-scope-dd", "value"),
    Input("pnl-overview-sheet-dd", "value"),
)
def update_overview_table(scope: str, sheet: str):
    df = WORKBOOKS.get(scope, {}).get(sheet, pd.DataFrame())
    if df.empty:
        return f"概览表：{sheet}（无数据）", [], []

    view_df = _format_df_for_table(df, max_rows=500)
    return f"概览表：{sheet}（展示前 {len(view_df)} 行）", view_df.to_dict("records"), _build_columns(view_df)


@callback(
    Output("pnl-code-modal", "style"),
    Output("pnl-code-modal-title", "children"),
    Output("pnl-code-pnl-fig", "figure"),
    Output("pnl-code-bs-fig", "figure"),
    Input("pnl-overview-table", "active_cell"),
    Input("pnl-code-modal-close", "n_clicks"),
    State("pnl-overview-table", "data"),
    State("pnl-scope-dd", "value"),
    State("pnl-overview-sheet-dd", "value"),
)
def show_code_modal(active_cell, close_clicks, table_data, scope, overview_sheet):
    trigger = ctx.triggered_id

    hidden_style = {"display": "none"}
    if trigger == "pnl-code-modal-close":
        return hidden_style, "", px.line(title=""), px.bar(title="")

    if overview_sheet != "Summary" or not active_cell or not table_data:
        return hidden_style, "", px.line(title=""), px.bar(title="")

    row = active_cell.get("row")
    col_id = active_cell.get("column_id")
    if row is None or col_id is None or row >= len(table_data):
        return hidden_style, "", px.line(title=""), px.bar(title="")

    if ("代码" not in str(col_id)) and ("code" not in str(col_id).lower()):
        return hidden_style, "", px.line(title=""), px.bar(title="")

    code = _normalize_code(table_data[row].get(col_id))
    if not code:
        return hidden_style, "", px.line(title=""), px.bar(title="")

    sheet_name, fig_pnl, fig_bs = _build_code_detail_figures(scope, code)
    title = f"{code} 子表详情（{sheet_name or '未匹配到子表'}）"
    show_style = {
        "display": "block",
        "position": "fixed",
        "zIndex": "9999",
        "left": 0,
        "top": 0,
        "width": "100%",
        "height": "100%",
        "backgroundColor": "rgba(0,0,0,0.35)",
    }
    return show_style, title, fig_pnl, fig_bs


@callback(Output("pnl-decomp-line", "figure"), Input("pnl-scope-dd", "value"), Input("pnl-plot-sheet-dd", "value"))
def update_decomp_line(scope: str, sheet: str):
    df, date_col = _build_plot_df(scope, sheet)
    if df.empty or not date_col:
        return px.line(title=f"{sheet}：缺少绘图所需字段")

    plot_df = df.melt(id_vars=[date_col], value_vars=PLOT_METRICS, var_name="指标", value_name="值")
    plot_df = plot_df.dropna(subset=["值"]).sort_values(date_col)
    fig = px.line(plot_df, x=date_col, y="值", color="指标", title=f"{sheet} 交易盈亏分解趋势", markers=False)
    fig.update_layout(hovermode="x unified")
    return fig


@callback(
    Output("pnl-monthly-bar", "figure"),
    Input("pnl-scope-dd", "value"),
    Input("pnl-plot-sheet-dd", "value"),
    Input("pnl-period-dd", "value"),
)
def update_monthly_bar(scope: str, sheet: str, period_mode: str):
    df, date_col = _build_plot_df(scope, sheet)
    if df.empty or not date_col:
        return px.bar(title=f"{sheet}：缺少周期收益所需字段")

    s = df[[date_col, "年初至今累计盈亏"]].dropna().copy().sort_values(date_col)

    if period_mode == "W":
        period_label = "周"
        s["period"] = s[date_col].dt.to_period("W-FRI").astype(str)
    else:
        period_label = "月"
        s["period"] = s[date_col].dt.to_period("M").astype(str)

    p_end = s.groupby("period", as_index=False).last()
    p_end["周期收益"] = p_end["年初至今累计盈亏"].diff()
    p_end = p_end.dropna(subset=["周期收益"]).copy()

    if p_end.empty:
        return px.bar(title=f"{sheet}：{period_label}度收益数据不足")

    # 换算成万元，避免尺度过大太拥挤
    p_end["收益(万元)"] = p_end["周期收益"] / 10000.0
    p_end["涨跌"] = p_end["收益(万元)"].apply(lambda x: "正收益" if x >= 0 else "负收益")

    fig = px.bar(
        p_end,
        x="period",
        y="收益(万元)",
        color="涨跌",
        color_discrete_map={"正收益": "#d62728", "负收益": "#2ca02c"},
        title=f"{sheet} {period_label}度收益（基于累计盈亏期末差分）",
    )
    fig.update_layout(xaxis_title=f"{period_label}份", yaxis_title="收益(万元)", showlegend=False)
    return fig
