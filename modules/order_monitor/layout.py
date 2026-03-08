from dash import dcc, html, dash_table

from .common import TABLE_STYLE


def layout():
    return html.Div(
        className="wrapper",
        children=[
            dcc.Interval(id="refresh", interval=3000, n_intervals=0),
            html.Div("每3秒刷新：用户快速撤单 + ETF撤单", className="page-desc"),
            html.Div(
                className="grid-2",
                children=[
                    html.Div(
                        className="card",
                        children=[
                            html.H4(id="ttl-user-cat1", className="card-title", children="用户快速撤单（当日）- 分类1"),
                            dash_table.DataTable(id="tbl-user-cat1", page_size=20, **TABLE_STYLE),
                        ],
                    ),
                    html.Div(
                        className="card",
                        children=[
                            html.H4(id="ttl-user-cat2", className="card-title", children="用户快速撤单（当日）- 分类2"),
                            dash_table.DataTable(id="tbl-user-cat2", page_size=20, **TABLE_STYLE),
                        ],
                    ),
                ],
            ),
            html.Div(
                className="card",
                children=[
                    html.H4("ETF 撤单 Top 20", className="card-title"),
                    dash_table.DataTable(id="tbl-etf", page_size=20, **TABLE_STYLE),
                ],
            ),
            html.Div(className="card", children=[html.H4("最近30个分钟桶撤单趋势（用户）", className="card-title"), dcc.Graph(id="g-user-trend")]),
            html.Div(className="card", children=[html.H4("最近30个分钟桶撤单趋势（ETF汇总）", className="card-title"), dcc.Graph(id="g-etf-trend")]),
            html.Div(
                className="card",
                children=[
                    html.H4("etf_config.csv 监控池（最新快照）", className="card-title"),
                    html.Div(id="watchlist-kpi", className="kpi-text"),
                    dash_table.DataTable(id="tbl-watchlist", page_size=20, **TABLE_STYLE),
                    dcc.Graph(id="g-watchlist-top"),
                ],
            ),
            html.Div(
                className="card",
                children=[
                    html.H4("单个ETF报撤单监控", className="card-title"),
                    html.Div(
                        className="input-row",
                        children=[
                            dcc.Input(id="single-etf-code", type="text", value="510300", debounce=True, placeholder="输入ETF代码，如 510300", className="etf-input"),
                            html.Span(id="single-etf-kpi", className="kpi-text"),
                        ],
                    ),
                    dcc.Graph(id="g-single-etf-trend"),
                ],
            ),
            html.Div(
                className="card",
                children=[
                    html.H4("历史每日账户报单/撤单", className="card-title"),
                    html.Div(
                        className="input-row",
                        children=[
                            dcc.Dropdown(
                                id="hist-account",
                                options=[{"label": "全部账户", "value": "__ALL__"}],
                                value="__ALL__",
                                clearable=False,
                                placeholder="选择账户(combi_no)",
                                style={"width": "260px"},
                            ),
                            dcc.Dropdown(
                                id="hist-category",
                                options=[{"label": "全部分类", "value": "__ALL__"}],
                                value="__ALL__",
                                clearable=False,
                                placeholder="选择分类(category)",
                                style={"width": "220px"},
                            ),
                        ],
                    ),
                    dcc.Graph(id="g-user-daily-history"),
                ],
            ),
            html.Div(
                className="card",
                children=[
                    html.H4("日内潜在成交量预测（基于历史同分钟进度）", className="card-title"),
                    html.Div(id="vol-forecast-kpi", className="kpi-text"),
                    dcc.Graph(id="g-vol-forecast"),
                ],
            ),
        ],
    )
