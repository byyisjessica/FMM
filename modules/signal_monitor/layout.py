from dash import dcc, html, dash_table

from .common import DDB_DB_PATH
from modules.order_monitor.common import TABLE_STYLE


def layout():
    return html.Div(
        className="wrapper",
        children=[
            dcc.Interval(id="sig-refresh", interval=3000, n_intervals=0),
            dcc.Store(id="sig-store"),
            html.Div(f"数据源：{DDB_DB_PATH}（每3秒刷新）", className="page-desc"),
            html.Div(
                className="input-row",
                children=[
                    html.Button("测试语音", id="sig-test-voice", n_clicks=0),
                    html.Span(id="sig-audio-status", className="kpi-text", children="语音状态：未启用", style={"marginLeft": "10px"}),
                ],
            ),
            html.Div(id="sig-voice-dummy", style={"display": "none"}),
            html.Div(id="sig-meta", className="kpi-text", children="加载中..."),
            html.Div(id="sig-err", className="page-desc", style={"color": "#b00020", "whiteSpace": "pre-wrap"}),
            html.Div(
                className="card",
                children=[
                    html.H4("实时信号快照", className="card-title"),
                    dash_table.DataTable(id="sig-table", page_size=30, **TABLE_STYLE),
                ],
            ),
            html.Div(
                className="card",
                children=[
                    html.H4("最近信号事件（ON/OFF）", className="card-title"),
                    dash_table.DataTable(id="sig-event-table", page_size=20, **TABLE_STYLE),
                ],
            ),
        ],
    )
