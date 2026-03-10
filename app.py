from dash import Dash, Input, Output, dcc, html

from modules.pnl import page as pnl_page
from modules.risk_monitor import page as risk_page
from modules.trade_analysis import page as trade_page
from modules.order_monitor import page as order_page
from modules.settings import page as settings_page
from modules.signal_monitor import page as signal_page

app = Dash(__name__, suppress_callback_exceptions=True)
app.title = "FMM System"


def nav_item(label: str, href: str, active_key: str):
    class_name = "menu-item active" if active_key == href else "menu-item"
    return html.Li(dcc.Link(label, href=href, className="menu-link"), className=class_name)


app.layout = html.Div(
    className="app-shell",
    children=[
        dcc.Location(id="url", refresh=False),
        html.Nav(
            className="main-header",
            children=[
                html.Div([html.Span("☰", className="menu-icon"), html.Span("主页", className="nav-home")], className="nav-left"),
                html.Div([html.Span("FMM System", className="nav-title")], className="nav-center"),
                html.Div([html.Span("Market Making", className="nav-user")], className="nav-right"),
            ],
        ),
        html.Aside(
            className="main-sidebar",
            children=[
                html.Div("FMM", className="brand-link"),
                html.Ul(id="sidebar-menu", className="sidebar-menu"),
            ],
        ),
        html.Div(id="page-content", className="content-wrapper"),
    ],
)


@app.callback(Output("sidebar-menu", "children"), Input("url", "pathname"))
def render_sidebar(pathname: str):
    pathname = pathname or "/pnl_decomposition"
    return [
        html.Li("做市策略", className="menu-group"),
        nav_item("PnL Decomposition", "/pnl_decomposition", pathname),
        nav_item("风险监控", "/risk_monitor", pathname),
        nav_item("交易分析", "/trade_analysis", pathname),
        html.Li("监控", className="menu-group"),
        nav_item("订单监控", "/order_monitor", pathname),
        nav_item("刷量信号监控", "/signal_monitor", pathname),
        html.Li("系统", className="menu-group"),
        nav_item("Settings", "/settings", pathname),
    ]


@app.callback(Output("page-content", "children"), Input("url", "pathname"))
def render_page(pathname: str):
    pathname = pathname or "/pnl_decomposition"

    if pathname == "/risk_monitor":
        return risk_page.layout()
    if pathname == "/trade_analysis":
        return trade_page.layout()
    if pathname == "/order_monitor":
        return order_page.layout()
    if pathname == "/settings":
        return settings_page.layout()
    if pathname == "/signal_monitor":
        return signal_page.layout()
    return pnl_page.layout()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8888, debug=True)
