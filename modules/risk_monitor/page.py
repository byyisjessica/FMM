from dash import html


def layout():
    return html.Div(
        className="card",
        children=[
            html.H4("风险监控（待扩展）", className="card-title"),
            html.P("这里预留给风控指标、告警、敞口与限额模块。", className="page-desc"),
        ],
    )
