from __future__ import annotations

import pandas as pd
from dash import Input, Output, callback, clientside_callback

from .common import DDB_DB_PATH, q_df


def _build_cols(df: pd.DataFrame):
    return [{"name": str(c), "id": str(c)} for c in df.columns]


@callback(
    Output("sig-meta", "children"),
    Output("sig-err", "children"),
    Output("sig-table", "data"),
    Output("sig-table", "columns"),
    Output("sig-event-table", "data"),
    Output("sig-event-table", "columns"),
    Output("sig-store", "data"),
    Input("sig-refresh", "n_intervals"),
)
def refresh_signal_page(_n):
    try:
        snap_q = f"""
        t = loadTable('{DDB_DB_PATH}', 'signal_snapshots')
        ts = exec max(created_at) from t
        if(isNull(ts)) return table(1:0, `stkcode`marketid`signal_int`signal_time`shua_last_time`shua_last_price`active_time_list`created_at, [STRING, STRING, INT, STRING, STRING, DOUBLE, STRING, DATETIME])
        select stkcode, marketid, signal_int, signal_time, shua_last_time, shua_last_price, active_time_list, created_at
        from t where created_at = ts
        order by signal_int desc, stkcode desc
        """
        ev_q = f"""
        select top 100 created_at, stkcode, marketid, signal_int, signal_time, shua_last_time, shua_last_price, active_time_list, event_type
        from loadTable('{DDB_DB_PATH}', 'signal_events')
        order by created_at desc
        """

        snap = q_df(snap_q)
        ev = q_df(ev_q)

        if "signal_int" in snap.columns:
            active = int(pd.to_numeric(snap["signal_int"], errors="coerce").fillna(0).sum())
        else:
            active = 0

        last_update = "-"
        if not snap.empty and "created_at" in snap.columns:
            last_update = str(snap.iloc[0]["created_at"])

        meta = f"更新时间: {last_update} | 总数: {len(snap)} | 触发中: {active}"
        snap_rows = snap.fillna("").to_dict("records")
        ev_rows = ev.fillna("").to_dict("records")
        return (
            meta,
            "",
            snap_rows,
            _build_cols(snap),
            ev_rows,
            _build_cols(ev),
            snap_rows,
        )
    except Exception as e:
        return (
            "加载失败",
            f"异常: {e}",
            [],
            [],
            [],
            [],
            [],
        )


clientside_callback(
    """
    function(n_clicks){
        if(!n_clicks){
            return "语音状态：未启用";
        }
        window.__sigAudioEnabled = true;
        try{
            const AC = window.AudioContext || window.webkitAudioContext;
            if(AC){
                window.__sigAudioCtx = window.__sigAudioCtx || new AC();
                if(window.__sigAudioCtx.state === 'suspended') window.__sigAudioCtx.resume();
            }
            if(window.speechSynthesis && window.speechSynthesis.getVoices){
                window.speechSynthesis.getVoices();
            }
        }catch(e){
            return '语音状态：启用失败 ' + e;
        }
        try{
            const u = new SpeechSynthesisUtterance('语音播报已开启');
            u.lang = 'zh-CN';
            u.rate = 0.95;
            u.pitch = 1.18;
            u.volume = 1.0;
            window.speechSynthesis.cancel();
            window.speechSynthesis.speak(u);
        }catch(e){
            return '语音状态：已启用，但测试播报失败';
        }
        return '语音状态：已启用';
    }
    """,
    Output("sig-audio-status", "children"),
    Input("sig-test-voice", "n_clicks"),
)


clientside_callback(
    """
    function(rows){
        if(!rows){ return ''; }
        window.__sigPrevState = window.__sigPrevState || {};
        if(!window.__sigAudioEnabled){
            for(const r of rows){
                const key = (r.marketid || '') + ':' + (r.stkcode || '');
                window.__sigPrevState[key] = Number(r.signal_int || 0) > 0;
            }
            return '';
        }
        const synth = window.speechSynthesis;
        if(!synth){ return ''; }

        for(const r of rows){
            const key = (r.marketid || '') + ':' + (r.stkcode || '');
            const curr = Number(r.signal_int || 0) > 0;
            const prev = !!window.__sigPrevState[key];
            if(!prev && curr){
                const code = String(r.stkcode || '未知标的').split('').join(' ');
                const u = new SpeechSynthesisUtterance('代码 ' + code + ' 刷单了');
                u.lang = 'zh-CN';
                u.rate = 0.95;
                u.pitch = 1.18;
                u.volume = 1.0;
                synth.cancel();
                synth.speak(u);
            }
            window.__sigPrevState[key] = curr;
        }
        return '';
    }
    """,
    Output("sig-voice-dummy", "children"),
    Input("sig-store", "data"),
)
