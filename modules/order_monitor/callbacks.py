import pandas as pd
import plotly.express as px
from dash import Input, Output, callback
from dash.dash_table.Format import Format, Group

from .common import (
    ACCOUNT_ALERT_LIMITS,
    cfg,
    ddb_escape_str,
    load_watchlist_codes,
    normalize_etf_code,
    q_df,
)

px.defaults.template = "plotly_white"


@callback(
    Output("ttl-user-cat1", "children"),
    Output("tbl-user-cat1", "data"),
    Output("tbl-user-cat1", "columns"),
    Output("tbl-user-cat1", "style_data_conditional"),
    Output("ttl-user-cat2", "children"),
    Output("tbl-user-cat2", "data"),
    Output("tbl-user-cat2", "columns"),
    Output("tbl-user-cat2", "style_data_conditional"),
    Output("tbl-etf", "data"),
    Output("tbl-etf", "columns"),
    Output("g-user-trend", "figure"),
    Output("g-etf-trend", "figure"),
    Output("watchlist-kpi", "children"),
    Output("tbl-watchlist", "data"),
    Output("tbl-watchlist", "columns"),
    Output("g-watchlist-top", "figure"),
    Output("single-etf-kpi", "children"),
    Output("g-single-etf-trend", "figure"),
    Output("hist-account", "options"),
    Output("hist-category", "options"),
    Output("g-user-daily-history", "figure"),
    Output("vol-forecast-kpi", "children"),
    Output("g-vol-forecast", "figure"),
    Input("refresh", "n_intervals"),
    Input("single-etf-code", "value"),
    Input("hist-account", "value"),
    Input("hist-category", "value"),
)
def refresh(_, single_etf_code, hist_account, hist_category):
    etf_code = normalize_etf_code(single_etf_code)

    user_cat_rank_script = f"""
t = loadTable('{cfg.DDB_DB_PATH}', '{cfg.DDB_USER_TABLE}')
select sum(current_cancel_count) as cancel_cnt
from t
where pdate = today()
group by category
order by cancel_cnt desc
"""

    etf_top_script = f"""
t = loadTable('{cfg.DDB_DB_PATH}', '{cfg.DDB_ETF_TABLE}')
select top 20 * from t where pdate = today() order by current_cancel_count desc
"""

    user_trend_script = f"""
t = loadTable('{cfg.DDB_DB_PATH}', '{cfg.DDB_USER_TABLE}')
select top 30 sum(current_cancel_count) as cancel_cnt
from t
where pdate = today()
group by minute(ts) as m
order by m desc
"""
    etf_trend_script = f"""
t = loadTable('{cfg.DDB_DB_PATH}', '{cfg.DDB_ETF_TABLE}')
select top 30 sum(current_cancel_count) as cancel_cnt
from t
where pdate = today()
group by minute(ts) as m
order by m desc
"""

    watchlist_latest_script = f"""
t = loadTable('{cfg.DDB_DB_PATH}', '{cfg.DDB_ETF_TABLE}')
select top 1 * from t where pdate = today() context by code csort ts desc
"""

    single_kpi_script = f"""
t = loadTable('{cfg.DDB_DB_PATH}', '{cfg.DDB_ETF_TABLE}')
select top 1 ts, code, name, current_count, current_cancel_count
from t
where string(code) = '{etf_code}' and pdate = today()
order by ts desc
"""

    single_trend_script = f"""
t = loadTable('{cfg.DDB_DB_PATH}', '{cfg.DDB_ETF_TABLE}')
select top 30 max(current_count) as current_count, max(current_cancel_count) as current_cancel_count
from t
where string(code) = '{etf_code}' and pdate = today()
group by minute(ts) as m
order by m desc
"""

    acct_opt_script = f"""
t = loadTable('{cfg.DDB_DB_PATH}', '{cfg.DDB_USER_TABLE}')
select distinct string(combi_no) as combi_no from t order by combi_no
"""
    cat_opt_script = f"""
t = loadTable('{cfg.DDB_DB_PATH}', '{cfg.DDB_USER_TABLE}')
select distinct string(category) as category from t order by category
"""

    conds = []
    if hist_account and hist_account != "__ALL__":
        conds.append(f"string(combi_no) = '{ddb_escape_str(hist_account)}'")
    if hist_category and hist_category != "__ALL__":
        conds.append(f"string(category) = '{ddb_escape_str(hist_category)}'")
    where_clause = (" where " + " and ".join(conds)) if conds else ""

    user_daily_history_script = f"""
t = loadTable('{cfg.DDB_DB_PATH}', '{cfg.DDB_USER_TABLE}')
select sum(current_count) as order_cnt, sum(current_cancel_count) as cancel_cnt
from t{where_clause}
group by pdate as d
order by d
"""

    user_minute_history_script = f"""
t = loadTable('{cfg.DDB_DB_PATH}', '{cfg.DDB_USER_TABLE}')
select sum(current_count) as order_cnt
from t{where_clause}
group by pdate as d, minute(ts) as m
order by d, m
"""

    cat_df = q_df(user_cat_rank_script)
    etf_df = q_df(etf_top_script)
    user_trend = q_df(user_trend_script)
    etf_trend = q_df(etf_trend_script)
    watch_df = q_df(watchlist_latest_script)
    single_kpi = q_df(single_kpi_script)
    single_trend = q_df(single_trend_script)
    acct_opt_df = q_df(acct_opt_script)
    cat_opt_df = q_df(cat_opt_script)
    user_daily_history = q_df(user_daily_history_script)
    user_minute_history = q_df(user_minute_history_script)

    categories = []
    if not cat_df.empty and "category" in cat_df.columns:
        categories = [str(x) for x in cat_df["category"].dropna().tolist()]

    def get_user_cat_table(cat_name: str):
        if not cat_name:
            return pd.DataFrame()
        cat_esc = ddb_escape_str(cat_name)
        script = f"""
t = loadTable('{cfg.DDB_DB_PATH}', '{cfg.DDB_USER_TABLE}')
select top 20 * from t
where pdate = today() and string(category) = '{cat_esc}'
order by current_cancel_count desc
"""
        return q_df(script)

    cat1 = categories[0] if len(categories) >= 1 else None
    cat2 = categories[1] if len(categories) >= 2 else None

    user_cat1_df = get_user_cat_table(cat1)
    user_cat2_df = get_user_cat_table(cat2)

    ttl_user_cat1 = f"用户快速撤单（当日）- {cat1}" if cat1 else "用户快速撤单（当日）- 无分类数据"
    ttl_user_cat2 = f"用户快速撤单（当日）- {cat2}" if cat2 else "用户快速撤单（当日）- 无第二分类"

    def build_columns(df: pd.DataFrame):
        cols = []
        for c in df.columns:
            if c in ("current_count", "current_cancel_count"):
                cols.append({"name": c, "id": c, "type": "numeric", "format": Format(group=Group.yes)})
            else:
                cols.append({"name": c, "id": c})
        return cols

    user_cat1_cols = build_columns(user_cat1_df)
    user_cat2_cols = build_columns(user_cat2_df)
    etf_cols = build_columns(etf_df)

    def make_alert_style(df: pd.DataFrame):
        styles = []
        if df.empty or "stockholder_id" not in df.columns:
            return styles
        for acc, limit in ACCOUNT_ALERT_LIMITS.items():
            styles.append(
                {
                    "if": {
                        "filter_query": f"{{stockholder_id}} = '{acc}' && {{current_count}} > {limit}",
                        "column_id": "current_count",
                    },
                    "backgroundColor": "#ffcccc",
                    "color": "#8b0000",
                    "fontWeight": "bold",
                }
            )
            styles.append(
                {
                    "if": {
                        "filter_query": f"{{stockholder_id}} = '{acc}' && {{current_cancel_count}} > {limit}",
                        "column_id": "current_cancel_count",
                    },
                    "backgroundColor": "#ffcccc",
                    "color": "#8b0000",
                    "fontWeight": "bold",
                }
            )
        return styles

    user_cat1_style = make_alert_style(user_cat1_df)
    user_cat2_style = make_alert_style(user_cat2_df)

    if not user_trend.empty and "m" in user_trend.columns:
        user_trend = user_trend.sort_values("m")
    if not etf_trend.empty and "m" in etf_trend.columns:
        etf_trend = etf_trend.sort_values("m")

    fig_user = px.line(user_trend, x="m", y="cancel_cnt", title="User Cancel Trend") if not user_trend.empty else px.line(title="No data")
    fig_etf = px.line(etf_trend, x="m", y="cancel_cnt", title="ETF Cancel Trend") if not etf_trend.empty else px.line(title="No data")

    watch_codes = load_watchlist_codes()
    if not watch_df.empty and watch_codes:
        watch_df["code"] = watch_df["code"].astype(str).str.extract(r"(\d{6})", expand=False)
        watch_df = watch_df[watch_df["code"].isin(watch_codes)].copy()
        watch_df["cancel_ratio"] = watch_df.apply(
            lambda r: (float(r["current_cancel_count"]) / float(r["current_count"])) if float(r["current_count"]) > 0 else 0.0,
            axis=1,
        )
        watch_df = watch_df.sort_values(["current_cancel_count", "cancel_ratio"], ascending=False)
        watch_show = watch_df[["code", "name", "current_count", "current_cancel_count", "cancel_ratio", "ts"]].head(50)
        watch_kpi = (
            f"监控池ETF数量: {len(watch_codes)} | 当前有数据: {len(watch_df)} | "
            f"总报单: {int(watch_df['current_count'].sum())} | 总撤单: {int(watch_df['current_cancel_count'].sum())}"
        )
        fig_watch = px.bar(watch_show.head(20), x="code", y="current_cancel_count", hover_data=["name", "current_count", "cancel_ratio"], title="etf_config.csv 监控池 - 撤单Top20")
        watch_cols = build_columns(watch_show)
        watch_data = watch_show.to_dict("records")
    else:
        watch_kpi = "etf_config.csv 监控池暂无数据（请检查入库或配置文件）"
        watch_cols = []
        watch_data = []
        fig_watch = px.bar(title="No data")

    if single_kpi.empty:
        kpi_text = f"ETF {etf_code} 暂无数据"
        fig_single = px.line(title=f"ETF {etf_code} 最近30个分钟桶暂无数据")
    else:
        r = single_kpi.iloc[0]
        cancel_ratio = (float(r["current_cancel_count"]) / float(r["current_count"])) if float(r["current_count"]) > 0 else 0.0
        kpi_text = f"代码: {r['code']}  名称: {r['name']}  报单数: {int(r['current_count'])}  撤单数: {int(r['current_cancel_count'])}  撤单率: {cancel_ratio:.2%}"

        if single_trend.empty:
            fig_single = px.line(title=f"ETF {etf_code} 最近30个分钟桶暂无趋势数据")
        else:
            if "m" in single_trend.columns:
                single_trend = single_trend.sort_values("m")
            fig_single = px.line(single_trend, x="m", y=["current_count", "current_cancel_count"], title=f"ETF {etf_code} 最近30个分钟桶报单/撤单趋势")

    acct_options = [{"label": "全部账户", "value": "__ALL__"}]
    if not acct_opt_df.empty and "combi_no" in acct_opt_df.columns:
        acct_options.extend([{"label": str(v), "value": str(v)} for v in acct_opt_df["combi_no"].dropna().tolist()])

    cat_options = [{"label": "全部分类", "value": "__ALL__"}]
    if not cat_opt_df.empty and "category" in cat_opt_df.columns:
        cat_options.extend([{"label": str(v), "value": str(v)} for v in cat_opt_df["category"].dropna().tolist()])

    if not user_daily_history.empty and "d" in user_daily_history.columns:
        user_daily_history = user_daily_history.sort_values("d")
        fig_daily = px.bar(user_daily_history, x="d", y=["order_cnt", "cancel_cnt"], barmode="group", title="历史每日账户报单/撤单")
    else:
        fig_daily = px.bar(title="历史每日账户报单/撤单 - No data")

    if not user_minute_history.empty and {"d", "m", "order_cnt"}.issubset(set(user_minute_history.columns)):
        x = user_minute_history.copy().sort_values(["d", "m"])
        x["order_cnt"] = pd.to_numeric(x["order_cnt"], errors="coerce").fillna(0)
        x["cum_cnt"] = x.groupby("d")["order_cnt"].cumsum()

        day_total = x.groupby("d", as_index=False)["order_cnt"].sum().rename(columns={"order_cnt": "day_total"})
        x = x.merge(day_total, on="d", how="left")
        x = x[x["day_total"] > 0].copy()
        x["progress"] = x["cum_cnt"] / x["day_total"]

        today_d = x["d"].max()
        today_df = x[x["d"] == today_d].copy().sort_values("m")
        hist_df = x[x["d"] != today_d].copy()

        if today_df.empty or hist_df.empty:
            vol_kpi = "潜在成交量预测：历史样本不足（至少需要2个交易日）"
            fig_vol = px.line(title="日内潜在成交量预测 - No data")
        else:
            ratio_stats = hist_df.groupby("m")["progress"].agg(r_med="median", r_p25=lambda s: s.quantile(0.25), r_p75=lambda s: s.quantile(0.75)).reset_index()
            pred_df = today_df.merge(ratio_stats, on="m", how="left")
            pred_df = pred_df[(pred_df["r_med"] > 0.001) & (pred_df["r_p25"] > 0.001) & (pred_df["r_p75"] > 0.001)].copy()

            if pred_df.empty:
                vol_kpi = "潜在成交量预测：分钟进度样本不足"
                fig_vol = px.line(title="日内潜在成交量预测 - No data")
            else:
                pred_df["pred_med"] = pred_df["cum_cnt"] / pred_df["r_med"]
                pred_df["pred_low"] = pred_df["cum_cnt"] / pred_df["r_p75"]
                pred_df["pred_high"] = pred_df["cum_cnt"] / pred_df["r_p25"]
                latest = pred_df.iloc[-1]

                vol_kpi = f"截至 {latest['m']} 预测当日最终报单≈ {int(latest['pred_med']):,} （区间 {int(latest['pred_low']):,} ~ {int(latest['pred_high']):,}）"

                plot_df = pred_df[["m", "cum_cnt", "pred_med", "pred_low", "pred_high"]].rename(columns={"cum_cnt": "今日累计报单", "pred_med": "预测收盘报单(中位)", "pred_low": "预测下沿", "pred_high": "预测上沿"})
                fig_vol = px.line(plot_df, x="m", y=["今日累计报单", "预测收盘报单(中位)", "预测下沿", "预测上沿"], title="日内潜在成交量预测")
    else:
        vol_kpi = "潜在成交量预测：暂无数据"
        fig_vol = px.line(title="日内潜在成交量预测 - No data")

    return (
        ttl_user_cat1,
        user_cat1_df.to_dict("records"),
        user_cat1_cols,
        user_cat1_style,
        ttl_user_cat2,
        user_cat2_df.to_dict("records"),
        user_cat2_cols,
        user_cat2_style,
        etf_df.to_dict("records"),
        etf_cols,
        fig_user,
        fig_etf,
        watch_kpi,
        watch_data,
        watch_cols,
        fig_watch,
        kpi_text,
        fig_single,
        acct_options,
        cat_options,
        fig_daily,
        vol_kpi,
        fig_vol,
    )
