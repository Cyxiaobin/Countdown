import json


def render_mobile_html(token: str, app_title: str = "Countdown") -> str:
    safe_token = json.dumps(token)
    safe_title = app_title.replace("<", "&lt;").replace(">", "&gt;")
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <title>{safe_title} · 手机遥控</title>
  <style>
    * {{ box-sizing: border-box; -webkit-tap-highlight-color: transparent; }}
    html, body {{
      margin: 0; padding: 0; min-height: 100%;
      background: #0b0f17; color: #f1f5f9;
      font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei UI", sans-serif;
    }}
    .wrap {{ max-width: 440px; margin: 0 auto; padding: 12px 14px 28px; display: flex; flex-direction: column; gap: 12px; }}
    .topbar {{
      display: flex; align-items: center; justify-content: space-between;
      background: #161e2e; border: 1px solid #263145; border-radius: 12px;
      padding: 10px 14px; font-size: 13px;
    }}
    .conn {{ display: flex; align-items: center; gap: 7px; font-weight: 600; }}
    .dot {{ width: 9px; height: 9px; border-radius: 50%; background: #34d399; display: inline-block; }}
    .dot.off {{ background: #f59e0b; }}
    .dot.err {{ background: #ef4444; }}
    .pill {{ background: #1e293b; color: #cbd5e1; padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }}
    .screen {{
      background: #090d15; border: 1.5px solid #334155; border-radius: 16px;
      padding: 18px 12px 16px; text-align: center; transition: all .2s ease;
    }}
    .screen.overtime {{ background: #200a10; border-color: #ef4444; }}
    .screen.paused {{ background: #171208; border-color: #d97706; }}
    .badges {{ display: flex; align-items: center; justify-content: center; gap: 8px; flex-wrap: wrap; margin-bottom: 8px; }}
    .badge {{ padding: 4px 12px; border-radius: 999px; font-size: 12px; font-weight: 700; background: #1e293b; color: #cbd5e1; }}
    .badge.run {{ background: rgba(16,185,129,.2); color: #6ee7b7; }}
    .badge.pause {{ background: rgba(245,158,11,.22); color: #fde68a; }}
    .badge.ot {{ background: #dc2626; color: #ffffff; }}
    .clock {{
      font-family: "Consolas", "SFMono-Regular", ui-monospace, monospace;
      font-variant-numeric: tabular-nums;
      font-size: 52px; font-weight: 800; letter-spacing: 2px; line-height: 1.15;
      color: #ff3b30; margin: 4px 0 8px;
    }}
    .sub {{ font-size: 12px; color: #94a3b8; }}
    .sub span {{ font-family: "Consolas", ui-monospace, monospace; color: #e2e8f0; }}
    .row {{ display: grid; gap: 10px; }}
    .row-main {{ grid-template-columns: 2fr 1fr; }}
    .row-3 {{ grid-template-columns: repeat(3, 1fr); }}
    .row-5 {{ grid-template-columns: repeat(5, 1fr); gap: 6px; }}
    button {{
      border: none; border-radius: 12px; font-family: inherit; cursor: pointer;
      transition: transform .08s ease, opacity .15s ease, background .15s ease;
    }}
    button:active {{ transform: scale(0.97); }}
    .btn-primary {{ padding: 15px 10px; font-size: 16px; font-weight: 700; color: #fff; background: #059669; }}
    .btn-primary.pause {{ background: #d97706; }}
    .btn-reset {{ padding: 15px 10px; font-size: 15px; font-weight: 600; color: #f1f5f9; background: #334155; }}
    .card {{
      background: #111722; border: 1px solid #243044; border-radius: 14px;
      padding: 12px; display: flex; flex-direction: column; gap: 9px;
    }}
    .card-hd {{ display: flex; justify-content: space-between; align-items: center; font-size: 13px; font-weight: 600; color: #e2e8f0; }}
    .card-hd small {{ font-size: 11px; font-weight: 500; color: #94a3b8; }}
    .btn-adj {{
      padding: 11px 6px; font-size: 14px; font-weight: 700;
      background: #1b2436; border: 1px solid #2e3c56; border-radius: 10px;
    }}
    .btn-adj.neg {{ color: #fda4af; }}
    .btn-adj.pos {{ color: #6ee7b7; }}
    .btn-chime {{ padding: 13px 10px; font-size: 14px; font-weight: 700; color: #fff; background: #0284c7; }}
    .btn-mute {{ padding: 13px 8px; font-size: 13px; font-weight: 600; color: #cbd5e1; background: #1e293b; border: 1px solid #334155; }}
    .btn-seg {{
      padding: 10px 4px; font-size: 13px; font-weight: 600;
      background: #1b2436; color: #cbd5e1; border: 1px solid #2e3c56; border-radius: 10px;
    }}
    .btn-seg.active {{ background: rgba(2,132,199,.25); border-color: #38bdf8; color: #e0f2fe; }}
    .btn-seg.locked {{ opacity: 0.42; }}
    .modal-bg {{
      position: fixed; inset: 0; background: rgba(5,8,15,.82);
      display: none; align-items: center; justify-content: center; padding: 24px; z-index: 50;
    }}
    .modal-bg.show {{ display: flex; }}
    .modal {{
      width: 100%; max-width: 320px; background: #161e2e; border: 1px solid #334155;
      border-radius: 16px; padding: 20px; text-align: center;
    }}
    .modal h3 {{ margin: 0 0 8px; font-size: 16px; color: #fff; }}
    .modal p {{ margin: 0 0 16px; font-size: 13px; color: #94a3b8; line-height: 1.5; }}
    .modal-btns {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
    .modal-btns button {{ padding: 11px; font-size: 14px; font-weight: 600; }}
    .toast {{
      position: fixed; bottom: 18px; left: 50%; transform: translateX(-50%);
      background: #0284c7; color: #fff; padding: 9px 16px; border-radius: 999px;
      font-size: 13px; font-weight: 600; box-shadow: 0 8px 24px rgba(0,0,0,.45);
      display: none; z-index: 60; max-width: 90vw; white-space: nowrap;
    }}
    .toast.show {{ display: block; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="topbar">
      <div class="conn">
        <span id="conn-dot" class="dot"></span>
        <span id="conn-txt">公网已连接</span>
      </div>
      <span id="top-scheme" class="pill">方案 1</span>
    </div>

    <div id="screen" class="screen">
      <div class="badges">
        <span id="state-badge" class="badge">倒计时 · 就绪</span>
        <span id="view-badge" class="pill">电脑：主界面</span>
      </div>
      <div id="clock" class="clock">00:15:00</div>
      <div class="sub">
        预计结束 <span id="end-time">00:00:00</span> · 总时长 <span id="total-time">00:15:00</span>
      </div>
    </div>

    <div class="row row-main">
      <button id="btn-play" class="btn-primary" onclick="onPlayPause()">▶ 开始计时</button>
      <button class="btn-reset" onclick="openResetModal()">↺ 复位</button>
    </div>

    <div class="card">
      <div class="card-hd">
        <span>临时加减时间</span>
        <small>仅本次生效 · 超时加时可拉回</small>
      </div>
      <div class="row row-3">
        <button class="btn-adj neg" onclick="sendAction('adjust', -300, '-5 分钟')">-5 分</button>
        <button class="btn-adj neg" onclick="sendAction('adjust', -60, '-1 分钟')">-1 分</button>
        <button class="btn-adj neg" onclick="sendAction('adjust', -30, '-30 秒')">-30 秒</button>
        <button class="btn-adj pos" onclick="sendAction('adjust', 30, '+30 秒')">+30 秒</button>
        <button class="btn-adj pos" onclick="sendAction('adjust', 60, '+1 分钟')">+1 分</button>
        <button class="btn-adj pos" onclick="sendAction('adjust', 300, '+5 分钟')">+5 分</button>
      </div>
    </div>

    <div class="row row-main">
      <button class="btn-chime" onclick="sendAction('chime', null, '🔔 已触发提示音与闪烁')">🔔 手动提示音 + 闪烁</button>
      <button class="btn-mute" onclick="sendAction('stop_audio', null, '🔕 已停止音频')">🔕 停止音频</button>
    </div>

    <div class="card">
      <div class="card-hd"><span>电脑显示模式</span></div>
      <div class="row row-3">
        <button id="v-main" class="btn-seg" onclick="sendAction('switch_view', 'main', '切换主界面')">主界面</button>
        <button id="v-toolbar" class="btn-seg" onclick="sendAction('switch_view', 'toolbar', '切换工具条')">工具条</button>
        <button id="v-fullscreen" class="btn-seg" onclick="sendAction('switch_view', 'fullscreen', '切换全屏投影')">全屏投影</button>
      </div>
    </div>

    <div class="card">
      <div class="card-hd">
        <span>计时方案切换</span>
        <small id="scheme-hint">点击切换</small>
      </div>
      <div class="row row-5">
        <button id="s-1" class="btn-seg" onclick="onSelectScheme(1)">方案1</button>
        <button id="s-2" class="btn-seg" onclick="onSelectScheme(2)">方案2</button>
        <button id="s-3" class="btn-seg" onclick="onSelectScheme(3)">方案3</button>
        <button id="s-4" class="btn-seg" onclick="onSelectScheme(4)">方案4</button>
        <button id="s-5" class="btn-seg" onclick="onSelectScheme(5)">方案5</button>
      </div>
    </div>
  </div>

  <div id="reset-modal" class="modal-bg">
    <div class="modal">
      <h3>确认复位计时？</h3>
      <p>复位将清零当前计时或超时进度，并恢复到当前方案的初始设定时长。</p>
      <div class="modal-btns">
        <button style="background:#334155;color:#e2e8f0" onclick="closeResetModal()">取消</button>
        <button style="background:#dc2626;color:#fff" onclick="confirmReset()">确认复位</button>
      </div>
    </div>
  </div>

  <div id="toast" class="toast"></div>

  <script>
    const TOKEN = {safe_token};
    let latest = {{ state: 'ready', active_scheme_id: 1, active_view: 'main', is_overtime: false }};
    let toastTimer = null;
    let lastSseAt = 0;
    let revoked = false;

    function showToast(msg) {{
      const el = document.getElementById('toast');
      el.textContent = msg;
      el.classList.add('show');
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => el.classList.remove('show'), 1800);
    }}

    function setConn(kind, text) {{
      const dot = document.getElementById('conn-dot');
      dot.className = 'dot' + (kind === 'off' ? ' off' : (kind === 'err' ? ' err' : ''));
      document.getElementById('conn-txt').textContent = text;
    }}

    function render(st) {{
      if (!st || !st.state) return;
      latest = st;
      const scr = document.getElementById('screen');
      const badge = document.getElementById('state-badge');
      const clock = document.getElementById('clock');
      const btnPlay = document.getElementById('btn-play');
      const viewMap = {{ main: '主界面', toolbar: '工具条', fullscreen: '全屏投影' }};
      const isOt = !!st.is_overtime;
      const isActive = ['running', 'paused', 'overtime', 'overtime_paused'].includes(st.state);

      clock.textContent = st.display_text || '00:00:00';
      document.getElementById('end-time').textContent = st.end_time_str || '00:00:00';
      document.getElementById('total-time').textContent = st.total_time_str || '00:00:00';
      document.getElementById('top-scheme').textContent = '方案 ' + (st.active_scheme_id || 1);
      document.getElementById('view-badge').textContent = '电脑：' + (viewMap[st.active_view] || '主界面');

      scr.className = 'screen' + (isOt ? ' overtime' : ((st.state === 'paused') ? ' paused' : ''));
      if (isOt) {{
        clock.style.color = st.overtime_color || '#FF3B30';
        badge.className = 'badge ot';
        badge.textContent = st.state === 'overtime' ? '● 时间已到 · 超时计时中' : '❚❚ 超时已暂停';
      }} else if (st.state === 'running') {{
        clock.style.color = st.normal_color || '#FF3B30';
        badge.className = 'badge run';
        badge.textContent = (st.direction === 1 ? '● 正计时运行中' : '● 倒计时运行中');
      }} else if (st.state === 'paused') {{
        clock.style.color = '#FACC15';
        badge.className = 'badge pause';
        badge.textContent = '❚❚ 已暂停';
      }} else if (st.state === 'finished') {{
        clock.style.color = st.normal_color || '#38BDF8';
        badge.className = 'badge';
        badge.textContent = '✓ 计时已结束';
      }} else {{
        clock.style.color = st.normal_color || '#FF3B30';
        badge.className = 'badge';
        badge.textContent = (st.direction === 1 ? '正计时 · 就绪' : '倒计时 · 就绪');
      }}

      if (st.state === 'running' || st.state === 'overtime') {{
        btnPlay.textContent = '⏸ 暂停计时';
        btnPlay.className = 'btn-primary pause';
      }} else if (st.state === 'paused' || st.state === 'overtime_paused') {{
        btnPlay.textContent = '▶ 继续计时';
        btnPlay.className = 'btn-primary';
      }} else {{
        btnPlay.textContent = '▶ 开始计时';
        btnPlay.className = 'btn-primary';
      }}

      ['main', 'toolbar', 'fullscreen'].forEach(v => {{
        const el = document.getElementById('v-' + v);
        if (el) el.className = 'btn-seg' + (st.active_view === v ? ' active' : '');
      }});

      const hint = document.getElementById('scheme-hint');
      hint.textContent = isActive ? '运行中锁定防误切' : '点击一键切换';
      hint.style.color = isActive ? '#fbbf24' : '#34d399';
      for (let i = 1; i <= 5; i++) {{
        const el = document.getElementById('s-' + i);
        if (!el) continue;
        let cls = 'btn-seg';
        if (st.active_scheme_id === i) cls += ' active';
        else if (isActive) cls += ' locked';
        el.className = cls;
      }}
    }}

    async function refreshState() {{
      if (revoked) return;
      try {{
        const r = await fetch('/api/state?token=' + encodeURIComponent(TOKEN) + '&_t=' + Date.now(), {{ cache: 'no-store' }});
        if (r.status === 403) {{
          revoked = true;
          setConn('err', '密钥已失效，请重新扫码');
          return;
        }}
        if (r.ok) {{
          const data = await r.json();
          if (data && data.state) {{
            render(data);
            setConn('ok', '公网已连接 · HTTPS');
          }}
        }}
      }} catch (e) {{}}
    }}

    async function sendAction(action, value, toastMsg) {{
      try {{
        const resp = await fetch('/api/action?token=' + encodeURIComponent(TOKEN), {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json', 'X-Remote-Token': TOKEN }},
          body: JSON.stringify({{ action, value }})
        }});
        if (resp.status === 403) {{
          revoked = true;
          setConn('err', '密钥已失效，请重新扫码');
          showToast('密钥已失效，请重新扫码');
          return;
        }}
        if (toastMsg) showToast(toastMsg);
        setTimeout(refreshState, 120);
      }} catch (e) {{
        setConn('off', '网络波动，重连中...');
        showToast('发送失败，请检查网络');
      }}
    }}

    function onPlayPause() {{
      const st = latest.state;
      const msg = (st === 'running' || st === 'overtime')
        ? '已暂停'
        : ((st === 'paused' || st === 'overtime_paused') ? '继续计时' : '开始计时');
      sendAction('toggle', null, msg);
    }}

    function onSelectScheme(id) {{
      if (['running', 'paused', 'overtime', 'overtime_paused'].includes(latest.state)) {{
        showToast('运行中已锁定，请先复位');
        return;
      }}
      sendAction('select_scheme', id, '已切换至方案 ' + id);
    }}

    function openResetModal() {{ document.getElementById('reset-modal').classList.add('show'); }}
    function closeResetModal() {{ document.getElementById('reset-modal').classList.remove('show'); }}
    function confirmReset() {{ closeResetModal(); sendAction('reset', null, '已复位'); }}

    function connectSSE() {{
      const es = new EventSource('/api/events?token=' + encodeURIComponent(TOKEN));
      es.onopen = () => {{
        lastSseAt = Date.now();
        setConn('ok', '公网已连接 · HTTPS');
      }};
      es.onmessage = (ev) => {{
        lastSseAt = Date.now();
        try {{ render(JSON.parse(ev.data)); }} catch (e) {{}}
      }};
      es.addEventListener('revoked', () => {{
        revoked = true;
        es.close();
        setConn('err', '密钥已刷新，请重新扫码');
        showToast('电脑端已刷新密钥，请重新扫码');
      }});
      es.onerror = () => {{
        if (!revoked) setConn('off', '连接波动，自动同步中...');
      }};
    }}

    refreshState();
    connectSSE();
    // Lightweight fallback poll if mobile browser / tunnel throttles SSE
    setInterval(() => {{
      if (!revoked && Date.now() - lastSseAt > 2000) {{
        refreshState();
      }}
    }}, 1000);
  </script>
</body>
</html>
"""
