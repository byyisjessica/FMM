from dash import html


def layout():
    return html.Div(
        className="card",
        children=[
            html.H4("交易分析（待扩展）", className="card-title"),
            html.P("这里预留给成交分析、滑点、撤单与策略归因模块。", className="page-desc"),
        ],
    )
