from __future__ import annotations

import json
import subprocess
from pathlib import Path

from dash import Input, Output, State, callback, ctx, dcc, html

from config import USER_CONFIG


def _find_ingest_processes(bat_path: str) -> list[dict]:
    p = Path(str(bat_path).strip())
    bat_name = p.name.lower()
    ingest_py = "ingest_csv_to_dolphindb.py"

    ps_cmd = (
        "Get-CimInstance Win32_Process | "
        "Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Depth 3"
    )
    raw = subprocess.check_output(["powershell", "-NoProfile", "-Command", ps_cmd], text=True, encoding="utf-8", errors="ignore")
    if not raw.strip():
        return []

    data = json.loads(raw)
    if isinstance(data, dict):
        rows = [data]
    else:
        rows = data

    found = []
    for r in rows:
        cmd = str(r.get("CommandLine") or "").lower()
        if (bat_name and bat_name in cmd) or (ingest_py in cmd):
            found.append(r)
    return found


def layout():
    default_bat = USER_CONFIG.get("order_ingest_bat", r"D:\Project\order_sub_project\order_stats_dolphinDB.bat")
    return html.Div(
        className="card",
        children=[
            dcc.Interval(id="settings-ingest-status-timer", interval=5000, n_intervals=0),
            html.H4("Settings", className="card-title"),
            html.P("订单写库控制（DolphinDB）", className="page-desc"),
            html.Div(
                className="input-row",
                children=[
                    html.Div(
                        [
                            html.Label("写库脚本路径(.bat)"),
                            dcc.Input(id="settings-ingest-bat", type="text", value=default_bat, style={"width": "100%"}),
                        ],
                        className="input-block",
                    ),
                    html.Button("启动写库", id="settings-start-ingest", n_clicks=0),
                    html.Button("停止写库", id="settings-stop-ingest", n_clicks=0),
                ],
            ),
            html.Div(
                className="input-row",
                style={"marginTop": "10px"},
                children=[
                    html.Div("写库状态：", className="page-desc"),
                    html.Div(id="settings-ingest-light", style={"width": "12px", "height": "12px", "borderRadius": "50%", "backgroundColor": "#dc2626", "marginTop": "4px"}),
                    html.Div(id="settings-ingest-status-text", className="page-desc"),
                ],
            ),
            html.Div(id="settings-start-result", className="page-desc"),
            html.P("说明：启动会新开窗口运行写库脚本；停止会结束该写库相关进程。", className="page-desc"),
        ],
    )


@callback(
    Output("settings-start-result", "children"),
    Input("settings-start-ingest", "n_clicks"),
    Input("settings-stop-ingest", "n_clicks"),
    State("settings-ingest-bat", "value"),
    prevent_initial_call=True,
)
def control_ingest(_, __, bat_path: str):
    p = Path(str(bat_path).strip())
    trigger = ctx.triggered_id

    if trigger == "settings-start-ingest":
        if not p.exists():
            return f"启动失败：脚本不存在 -> {p}"
        try:
            subprocess.Popen(["cmd", "/c", "start", "", str(p)], shell=False)
            return f"已启动写库脚本：{p}"
        except Exception as e:
            return f"启动失败：{e}"

    if trigger == "settings-stop-ingest":
        try:
            procs = _find_ingest_processes(str(p))
            if not procs:
                return "未发现写库进程（无需停止）"
            killed = 0
            for r in procs:
                pid = r.get("ProcessId")
                if pid:
                    subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, text=True)
                    killed += 1
            return f"已停止写库相关进程：{killed} 个"
        except Exception as e:
            return f"停止失败：{e}"

    return ""


@callback(
    Output("settings-ingest-light", "style"),
    Output("settings-ingest-status-text", "children"),
    Input("settings-ingest-status-timer", "n_intervals"),
    State("settings-ingest-bat", "value"),
)
def refresh_ingest_status(_, bat_path: str):
    base_style = {"width": "12px", "height": "12px", "borderRadius": "50%", "marginTop": "4px"}
    try:
        procs = _find_ingest_processes(bat_path)
        if procs:
            st = base_style | {"backgroundColor": "#16a34a"}
            return st, f"运行中（{len(procs)}个进程）"
        st = base_style | {"backgroundColor": "#dc2626"}
        return st, "未运行"
    except Exception as e:
        st = base_style | {"backgroundColor": "#f59e0b"}
        return st, f"状态检查失败：{e}"
