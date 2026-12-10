import json
import random
from datetime import datetime, timezone

import pandas as pd
import streamlit as st
import uuid

from app import (
    analyze_leak,
    apply_invisible_watermark,
    build_offline_payload,
    build_question_bank,
    generate_all_papers,
    is_time_in_window,
    paper_fingerprint,
    parse_leaked_ids,
)

st.set_page_config(
    page_title="GHOST//PAPER — Cyber Ops",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------- CYBER-OPS THEME CSS ----------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=Syne:wght@700;800&display=swap');

    .stApp {
        background: radial-gradient(circle at 20% 10%, #160d29 0%, #07060c 55%, #050508 100%);
        color: #f3f0ff;
        font-family: 'Space Mono', monospace;
    }

    h1, h2, h3, .gp-display {
        font-family: 'Syne', sans-serif !important;
        letter-spacing: -0.02em;
    }

    .gp-topbar {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 10px 0 18px 0;
        border-bottom: 1px solid rgba(168, 130, 255, 0.18);
        margin-bottom: 20px;
    }

    .gp-brand {
        font-family: 'Syne', sans-serif;
        font-weight: 800;
        font-size: 1.25rem;
        color: #ffffff;
        letter-spacing: 0.06em;
    }

    .gp-tag {
        font-size: 0.75rem;
        color: #a594d4;
        letter-spacing: 0.12em;
    }

    .gp-hero-title {
        font-family: 'Syne', sans-serif;
        font-weight: 800;
        font-size: clamp(2.6rem, 6vw, 4.4rem);
        line-height: 0.96;
        color: #ffffff;
        margin: 8px 0 14px 0;
    }

    .gp-hero-title span.outline {
        color: transparent;
        -webkit-text-stroke: 1.5px #c4b5fd;
    }

    .gp-pill-row {
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
        margin: 16px 0 22px 0;
    }

    .gp-pill {
        border: 1px solid rgba(139, 92, 246, 0.45);
        background: rgba(24, 16, 46, 0.72);
        color: #e9d5ff;
        padding: 7px 14px;
        font-size: 0.82rem;
        border-radius: 4px;
    }

    .gp-panel {
        background: rgba(15, 11, 28, 0.85);
        border: 1px solid rgba(139, 92, 246, 0.28);
        border-radius: 10px;
        padding: 18px 20px;
        margin-bottom: 16px;
    }

    .gp-mod-card {
        background: rgba(13, 18, 28, 0.88);
        border: 1px solid rgba(45, 212, 191, 0.25);
        border-radius: 8px;
        padding: 16px 18px;
        height: 100%;
        margin-bottom: 12px;
    }

    .gp-mod-code {
        color: #2dd4bf;
        font-size: 0.78rem;
        letter-spacing: 0.14em;
        margin-bottom: 6px;
    }

    .gp-mod-title {
        font-family: 'Syne', sans-serif;
        font-weight: 700;
        font-size: 1.15rem;
        color: #ffffff;
        margin-bottom: 6px;
    }

    .gp-stat-card {
        background: rgba(18, 13, 34, 0.86);
        border: 1px solid rgba(139, 92, 246, 0.26);
        border-radius: 10px;
        padding: 16px;
        margin-bottom: 12px;
    }

    .gp-stat-num {
        font-family: 'Syne', sans-serif;
        font-weight: 800;
        font-size: 2rem;
        color: #d8b4fe;
        line-height: 1.1;
    }

    .gp-stat-label {
        color: #9ca3af;
        font-size: 0.82rem;
        margin-top: 4px;
    }

    .gp-sealed-card {
        background: #f8fafc;
        color: #0f172a;
        border-radius: 12px;
        padding: 18px 20px;
        margin-bottom: 16px;
    }

    .gp-sealed-hdr {
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-weight: 700;
        font-size: 0.85rem;
        margin-bottom: 12px;
    }

    .gp-sealed-badge {
        border: 1.5px solid #e11d48;
        color: #e11d48;
        padding: 2px 8px;
        border-radius: 4px;
        font-size: 0.72rem;
        letter-spacing: 0.08em;
    }

    .gp-redacted-bar {
        height: 22px;
        background: #17153b;
        border-radius: 3px;
        margin-bottom: 8px;
    }

    .gp-dot-grid {
        display: grid;
        grid-template-columns: repeat(25, 1fr);
        gap: 6px;
        padding: 14px;
        background: rgba(12, 9, 24, 0.9);
        border: 1px solid rgba(139, 92, 246, 0.25);
        border-radius: 10px;
        margin: 10px 0;
    }

    .gp-dot {
        width: 11px;
        height: 11px;
        border-radius: 50%;
        justify-self: center;
    }

    .dot-online { background: #7c3aed; opacity: 0.85; }
    .dot-offline { background: #3f3f46; }
    .dot-suspect { background: #facc15; box-shadow: 0 0 8px #facc15; }
    .dot-top { background: #f43f5e; box-shadow: 0 0 10px #f43f5e; }

    .stButton > button {
        background: linear-gradient(90deg, #7c3aed, #6d28d9) !important;
        color: #ffffff !important;
        border: 1px solid rgba(196, 181, 253, 0.35) !important;
        border-radius: 8px !important;
        font-family: 'Space Mono', monospace !important;
        font-weight: 700 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)
@st.cache_data
def get_system_data():
  bank = build_question_bank()
  all_papers = generate_all_papers(bank)
  return bank, all_papers


bank, all_papers = get_system_data()

# Session defaults for terminal + vault + leak radar
if "ops_armed" not in st.session_state:
  st.session_state["ops_armed"] = False
if "ops_approvals" not in st.session_state:
  st.session_state["ops_approvals"] = [False, False, False, False, False]
if "ops_log" not in st.session_state:
  st.session_state["ops_log"] = [
      "[OK] loading vault kernel ......... [OK]",
      "[OK] mounting 500 centre nodes ... [OK]",
      "[WARN] 100 nodes offline (20%), fallback armed",
      "[LOCK] time lock engaged .......... [ARMED]",
  ]
if "leaked_ids_input" not in st.session_state:
  sample_c42 = ", ".join(sorted(list(all_papers[42]["qids"]))[:8])
  st.session_state["leaked_ids_input"] = f"{sample_c42}, Q9999"


def append_log(msg: str):
  stamp = datetime.now(timezone.utc).strftime("%H:%M:%S")
  st.session_state["ops_log"].append(f"[{stamp} UTC] {msg}")
  st.session_state["ops_log"] = st.session_state["ops_log"][-14:]


# ---------------- TOP BAR & HERO ----------------
st.markdown(
    """
    <div class="gp-topbar">
        <div class="gp-brand">GHOST//PAPER</div>
        <div class="gp-tag">SECURE EXAMINATION ECOSYSTEM • 500 CENTRES</div>
    </div>
    <div class="gp-tag">PROBLEM STATEMENT • SECURE EXAMINATION ECOSYSTEM</div>
    <div class="gp-hero-title">GHOST<br><span class="outline">PAPER</span></div>
    <p style="color:#d8d4e8; max-width:740px; font-size:0.95rem;">
        Every centre gets a distinct 90-question paper with a SHA-256 fingerprint.
        Controlled vault release, offline fallback payloads (&le;200B), and evidence-based leak attribution with explicit uncertainty.
    </p>
    <div class="gp-pill-row">
        <div class="gp-pill">500 centres</div>
        <div class="gp-pill">3 of 5 trustees</div>
        <div class="gp-pill">&le;200 byte offline release</div>
        <div class="gp-pill">90 Qs / 9 per topic / &le;6 per setter</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# System Spec Grid (matching screenshots)
s1, s2, s3, s4, s5 = st.columns(5)
for col, num, lbl in [
    (s1, "500", "exam centres"),
    (s2, "20%", "offline at release"),
    (s3, "3,000", "questions, 10 topics"),
    (s4, "90", "questions per paper"),
    (s5, "40", "setters x 75 items"),
]:
  col.markdown(
      f'<div class="gp-stat-card"><div class="gp-stat-num">{num}</div><div class="gp-stat-label">{lbl}</div></div>',
      unsafe_allow_html=True,
  )

tab1, tab2, tab3, tab4 = st.tabs([
    "01 • Vault & Trustee Gate",
    "02 • Paper Forge & Fingerprints",
    "03 • 500-Centre Leak Radar",
    "04 • Ops Terminal & Modules",
])

# ---------------- TAB 1: VAULT & TRUSTEE GATE ----------------
with tab1:
  st.markdown("### The vault opens only when time and trust agree.")
  st.caption(
      "Arm the clock, collect at least 3 of 5 trustee approvals, verify centre credential, and generate a compact offline payload."
  )

  left_v, right_v = st.columns([1.25, 1])

  with left_v:
    rel_centre = st.number_input(
        "Target Centre ID (401–500 = Offline Cohort)",
        min_value=1,
        max_value=500,
        value=405,
        key="v_centre",
    )
    expected_cred = f"CRED-CTR-{int(rel_centre):03d}"
    cred_input = st.text_input(
        "Centre Credential Key", value=expected_cred, key="v_cred"
    )
    cred_valid = cred_input.strip() == expected_cred

    st.markdown("**Trustee Approvals (Minimum 3 of 5 Required)**")
    t_cols = st.columns(5)
    t_labels = ["T1", "T2", "T3", "T4", "T5"]
    t_roles = [
        "Chief Controller",
        "Academic Dean",
        "Vigilance Officer",
        "External Auditor",
        "Security Custodian",
    ]
    updated_approvals = []
    for idx, (col_t, code, role) in enumerate(zip(t_cols, t_labels, t_roles)):
      checked = col_t.checkbox(
          f"{code}",
          value=st.session_state["ops_approvals"][idx],
          help=role,
          key=f"v_tr_{idx}",
      )
      updated_approvals.append(checked)
    st.session_state["ops_approvals"] = updated_approvals
    approval_count = sum(updated_approvals)
    approval_mask = sum(
        (1 << i) for i, ok in enumerate(updated_approvals) if ok
    )

    st.markdown("**Time-Bound Release Window (HH:MM)**")
    w1, w2, w3 = st.columns(3)
    sim_now_str = w1.text_input("Current Clock", value="09:00", key="v_now")
    start_str = w2.text_input("Window Open", value="08:30", key="v_open")
    end_str = w3.text_input("Window Close", value="10:00", key="v_close")

    b1, b2 = st.columns(2)
    arm_clock = b1.button("Arm Clock & Open Window", key="v_arm_btn")
    override_lock = b2.checkbox(
        "Emergency Trustee Override", value=False, key="v_override"
    )
    if arm_clock:
      st.session_state["ops_armed"] = True
      append_log(f"Clock armed for CTR-{int(rel_centre):03d}")

    window_ok = st.session_state["ops_armed"] or override_lock
    try:
      now_t = datetime.strptime(sim_now_str.strip(), "%H:%M").time()
      start_t = datetime.strptime(start_str.strip(), "%H:%M").time()
      end_t = datetime.strptime(end_str.strip(), "%H:%M").time()
      if is_time_in_window(now_t, start_t, end_t):
        window_ok = True
    except ValueError:
      st.error("Use valid HH:MM format (e.g., 08:30).")

    target_paper = all_papers[int(rel_centre)]
    is_offline = target_paper["offline_cohort"]
    payload_bytes = 0
    hex_payload = ""
    unlocked = (approval_count >= 3) and cred_valid and window_ok

    if unlocked:
      ts = int(datetime.now(timezone.utc).timestamp())
      raw_payload = build_offline_payload(
          int(rel_centre), ts, approval_mask, target_paper["assignment_hash"]
      )
      payload_bytes = len(raw_payload)
      hex_payload = raw_payload.hex()

    st.markdown(
        f"""
        <div class="gp-panel">
            <div style="display:flex; justify-content:space-between; margin-bottom:10px;">
                <span class="gp-tag">RELEASE VAULT • {target_paper['centre_id']}</span>
                <span style="color:{'#34d399' if unlocked else '#f59e0b'}; font-weight:700;">
                    {'UNLOCKED' if unlocked else 'LOCKED'}
                </span>
            </div>
            <div style="margin-bottom:8px;">
                <b>Trustee Approvals:</b> {approval_count} / 3 required &nbsp;|&nbsp;
                <b>Credential:</b> {'VALID' if cred_valid else 'INVALID'} &nbsp;|&nbsp;
                <b>Offline Node:</b> {'YES (20% cohort)' if is_offline else 'NO (Online)'}
            </div>
            <div style="color:#a594d4; font-size:0.85rem;">
                Release payload: <b>{payload_bytes} / 200 B</b>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.button("Issue Release Payload", key="v_issue_btn"):
      if approval_count < 3:
        st.error(
            f"Vault sealed: {approval_count}/3 minimum trustee approvals collected."
        )
        append_log(
            f"Release denied for {target_paper['centre_id']} ({approval_count}/3 approvals)"
        )
      elif not cred_valid:
        st.error(f"Vault sealed: Invalid credential. Expected `{expected_cred}`.")
        append_log(f"Invalid credential attempt for {target_paper['centre_id']}")
      elif not window_ok:
        st.warning("Vault sealed: Time lock active. Arm clock or enable override.")
      else:
        append_log(
            f"Payload issued for {target_paper['centre_id']} ({payload_bytes}B)"
        )
        st.success(
            f"Authorized ({approval_count}/5 trustees) — {payload_bytes} bytes (limit 200B)."
        )
        st.code(f"HEX ({payload_bytes}B): {hex_payload}", language="text")

  with right_v:
    fp_val = paper_fingerprint(int(rel_centre), target_paper)
    bars_html = "".join(
        '<div class="gp-redacted-bar"></div>'
        for _ in range(5 if not unlocked else 2)
    )
    badge_text = "SEALED" if not unlocked else "RELEASED"
    badge_color = "#e11d48" if not unlocked else "#059669"

    st.markdown(
        f"""
        <div class="gp-sealed-card">
            <div class="gp-sealed-hdr">
                <span>PAPER {target_paper['assignment_hash'][:4].upper()} &bull; CENTRE C-{int(rel_centre):04d}</span>
                <span class="gp-sealed-badge" style="border-color:{badge_color}; color:{badge_color};">{badge_text}</span>
            </div>
            {bars_html}
            <div style="font-size:0.72rem; color:#475569; margin-top:10px; word-break:break-all;">
                SHA-256: {fp_val}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if unlocked:
      st.dataframe(
          pd.DataFrame(target_paper["questions"][:10]),
          use_container_width=True,
          hide_index=True,
      )

# ---------------- TAB 2: PAPER FORGE & FINGERPRINTS ----------------
with tab2:
  st.markdown("### Paper Forge & Verifiable Fingerprints")
  pf_c1, pf_c2 = st.columns([1, 2])
  forge_centre = pf_c1.number_input(
      "Inspect Centre (1–500)", min_value=1, max_value=500, value=1, key="pf_cid"
  )
  paper = all_papers[int(forge_centre)]
  full_fp = paper_fingerprint(int(forge_centre), paper)

  pf_c2.markdown(
      f"""
      <div class="gp-panel">
          <div><b>Centre:</b> {paper['centre_id']} &nbsp;|&nbsp; <b>Cohort:</b> {'Offline (20%)' if paper['offline_cohort'] else 'Online (80%)'}</div>
          <div><b>Questions:</b> {len(paper['questions'])} &nbsp;|&nbsp; <b>Max / Setter:</b> {max(paper['setter_counts'].values())} (&le;6) &nbsp;|&nbsp; <b>Avg Difficulty:</b> {paper['avg_difficulty']}</div>
          <div style="margin-top:8px; font-size:0.8rem; color:#2dd4bf; word-break:break-all;">Fingerprint: {full_fp}</div>
      </div>
      """,
      unsafe_allow_html=True,
  )

  st.dataframe(
      pd.DataFrame(paper["questions"]), use_container_width=True, hide_index=True
  )

# ---------------- TAB 3: 500-CENTRE LEAK RADAR ----------------
with tab3:
  st.markdown("### Find the source. Admit what you don't know.")
  st.caption(
      "500 centres, 500 distinct papers. Simulate partial, mixed, or fabricated question IDs and inspect ranked suspects with explicit uncertainty."
  )

  sim_a, sim_b, sim_c = st.columns([1, 1, 1])
  sim_centre = sim_a.number_input(
      "Source Centre to Leak", min_value=1, max_value=500, value=135, key="lr_src"
  )
  leak_cnt = sim_b.slider(
      "Leaked Question Count", min_value=1, max_value=90, value=10, key="lr_cnt"
  )
  inject_fake = sim_c.checkbox(
      "Inject Fabricated ID (Q9999)", value=True, key="lr_fake"
  )

  btn_a, btn_b, btn_c = st.columns(3)
  if btn_a.button("Simulate a Leak", key="lr_sim_btn"):
    pool = sorted(list(all_papers[int(sim_centre)]["qids"]))
    sampled = random.sample(pool, k=int(leak_cnt))
    if inject_fake:
      sampled.append("Q9999")
    st.session_state["leaked_ids_input"] = ", ".join(sampled)
    st.session_state["last_forensic_result"] = analyze_leak(
        bank=bank,
        all_papers=all_papers,
        raw_leak_input=st.session_state["leaked_ids_input"],
        suspect_centre=int(sim_centre),
    )
    append_log(f"Simulated leak of {leak_cnt} Qs from CTR-{int(sim_centre):03d}")

  if btn_b.button("Flatten IDs", key="lr_flat_btn"):
    st.session_state["leaked_ids_input"] = ", ".join(
        parse_leaked_ids(st.session_state.get("leaked_ids_input", ""))
    )

  suspect_cmp = btn_c.number_input(
      "Compare Centre", min_value=1, max_value=500, value=int(sim_centre), key="lr_cmp"
  )

  st.text_area(
      "Leaked Question IDs (comma or space separated)",
      height=85,
      key="leaked_ids_input",
  )

  if st.button("Run Attribution Scan & Evidence Report", key="lr_scan_btn"):
    st.session_state["last_forensic_result"] = analyze_leak(
        bank=bank,
        all_papers=all_papers,
        raw_leak_input=st.session_state.get("leaked_ids_input", ""),
        suspect_centre=int(suspect_cmp),
    )
    append_log("Executed 500-centre leak attribution scan")

  res = st.session_state.get("last_forensic_result")
  top_cid = res["rankings"][0]["centre_id"] if (res and res["top_score"] > 0) else None
  tied_set = set(res["tied_top"]) if res else set()
  suspect_set = {
      r["centre_id"]
      for r in (res["rankings"][:5] if res and res["top_score"] > 0 else [])
      if r["matched_count"] > 0 and r["centre_id"] != top_cid
  }

  # 500-centre dot radar (25 x 20 grid)
  dots_html = []
  for cid in range(1, 501):
    if cid == top_cid:
      cls = "dot-top"
    elif cid in tied_set or cid in suspect_set:
      cls = "dot-suspect"
    elif all_papers[cid]["offline_cohort"]:
      cls = "dot-offline"
    else:
      cls = "dot-online"
    dots_html.append(f'<div class="gp-dot {cls}" title="CTR-{cid:03d}"></div>')

  st.markdown(
      f"""
      <div class="gp-dot-grid">{''.join(dots_html)}</div>
      <div style="display:flex; gap:18px; font-size:0.8rem; color:#cbd5e1; margin-bottom:14px;">
          <span><span style="color:#7c3aed;">&#9679;</span> online</span>
          <span><span style="color:#52525b;">&#9679;</span> offline (20%)</span>
          <span><span style="color:#facc15;">&#9679;</span> suspect</span>
          <span><span style="color:#f43f5e;">&#9679;</span> top source</span>
      </div>
      """,
      unsafe_allow_html=True,
  )

  if res:
    rm1, rm2, rm3, rm4 = st.columns(4)
    rm1.metric("Verified Leaked IDs", len(res["valid_leaked"]))
    rm2.metric("Fabricated IDs", len(res["fabricated_leaked"]))
    rm3.metric(
        "Top Match", f"{res['top_score']} / {len(res['unique_leaked']) or 1}"
    )
    rm4.metric("Uncertainty", f"{res['uncertainty_pct']}%")

    if res["top_score"] == 0:
      st.error("No leak match found across 500 centres — likely fabricated.")
    elif len(res["tied_top"]) > 1:
      st.warning(
          f"Ambiguous attribution: Centres {res['tied_top'][:5]} tied at {res['top_score']} hits (margin +{res['margin']})."
      )
    else:
      st.success(
          f"Primary Suspect: {res['rankings'][0]['centre']} ({res['top_score']} hits; margin +{res['margin']})."
      )

    st.dataframe(
        pd.DataFrame([
            {k: v for k, v in row.items() if k != "matched_qids"}
            for row in res["rankings"][:10]
        ]),
        use_container_width=True,
        hide_index=True,
    )

    report_json = json.dumps(res["report_payload"], indent=2)
    st.download_button(
        label="Download Evidence Report (JSON)",
        data=report_json,
        file_name="ghost_paper_evidence_report.json",
        mime="application/json",
        key="lr_dl_btn",
    )
  else:
    st.caption("No leak scan run yet. Press 'Simulate a Leak' or enter IDs.")

# ---------------- TAB 4: OPS TERMINAL & MODULES ----------------
with tab4:
  st.markdown("### OPS TERMINAL")
  cmd_input = st.text_input(
      "Command (`help`, `arm`, `approve 1..5`, `release`, `status`)",
      placeholder="type a command",
      key="t4_cmd_input",
  )
  q_cols = st.columns(7)
  quick_cmds = [
      "help",
      "arm",
      "approve 1",
      "approve 2",
      "approve 3",
      "release",
      "status",
  ]
  selected_cmd = None
  for c_box, q_cmd in zip(q_cols, quick_cmds):
    if c_box.button(q_cmd, key=f"qcmd_{q_cmd.replace(' ', '_')}"):
      selected_cmd = q_cmd

  active_cmd = (cmd_input.strip() or selected_cmd or "").lower()
  if active_cmd:
    if active_cmd == "help":
      append_log("Commands: help | arm | approve 1..5 | release | status")
    elif active_cmd == "arm":
      st.session_state["ops_armed"] = True
      append_log("Vault clock ARMED")
    elif active_cmd.startswith("approve "):
      try:
        idx = int(active_cmd.split()[1]) - 1
        if 0 <= idx < 5:
          st.session_state["ops_approvals"][idx] = True
          append_log(
              f"Trustee T{idx + 1} approved ({sum(st.session_state['ops_approvals'])}/5)"
          )
      except ValueError:
        append_log("Invalid trustee index")
    elif active_cmd == "release":
      cnt = sum(st.session_state["ops_approvals"])
      if cnt >= 3 and st.session_state["ops_armed"]:
        pkt = build_offline_payload(
            405,
            int(datetime.now(timezone.utc).timestamp()),
            sum((1 << i) for i, ok in enumerate(st.session_state["ops_approvals"]) if ok),
            all_papers[405]["assignment_hash"],
        )
        append_log(f"RELEASED CTR-405 payload ({len(pkt)}B)")
      else:
        append_log(f"RELEASE BLOCKED ({cnt}/3 approvals, armed={st.session_state['ops_armed']})")
    elif active_cmd == "status":
      append_log(
          f"Armed={st.session_state['ops_armed']} | Approvals={sum(st.session_state['ops_approvals'])}/5"
      )

  st.markdown(
      '<div class="gp-panel">'
      + "<br>".join(st.session_state["ops_log"])
      + "</div>",
      unsafe_allow_html=True,
  )

  st.markdown("### CORE MODULES")
  st.caption(
      "Six subsystems defending the examination lifecycle from adaptive generation to forensic leak attribution."
  )

  modules = [
      (
          "MOD-01",
          "PAPER FORGE",
          "Adaptive 90-question generation with comparable difficulty, 9 per topic, and a cap of 6 items per setter.",
      ),
      (
          "MOD-02",
          "TRUST GATE",
          "Centre-specific access released only with collective trustee authorization (3 of 5).",
      ),
      (
          "MOD-03",
          "TIME LOCK",
          "Controlled release gated by time window and explicit arming before disclosure.",
      ),
      (
          "MOD-04",
          "DARK RELAY",
          "Resilient retrieval for the 20% offline centre cohort via a compact payload (<200B).",
      ),
      (
          "MOD-05",
          "SEAL LEDGER",
          "SHA-256 paper fingerprints and assignment digests that expose manipulation.",
      ),
      (
          "MOD-06",
          "LEAK RADAR",
          "Attribution from altered, partial, mixed, or fabricated leaks with stated uncertainty.",
      ),
  ]

  for row_start in range(0, 6, 2):
    m_left, m_right = st.columns(2)
    for box, (m_code, m_title, m_desc) in zip(
        [m_left, m_right], modules[row_start : row_start + 2]
    ):
      box.markdown(
          f"""
          <div class="gp-mod-card">
              <div class="gp-mod-code">{m_code}</div>
              <div class="gp-mod-title">{m_title}</div>
              <div style="color:#cbd5e1; font-size:0.86rem;">{m_desc}</div>
          </div>
          """,
          unsafe_allow_html=True,
      )
      st.markdown("#### Invisible Watermark & Sequence Trace")
wm_centre = st.number_input(
    "Inspect Watermarked Order for Centre (1–500)",
    min_value=1,
    max_value=500,
    value=1,
    key="wm_inspect_cid",
)
wm_bundle = apply_invisible_watermark(
    int(wm_centre), all_papers[int(wm_centre)]["questions"]
)
st.caption(
    f"Watermark Signature: `{wm_bundle['wm_signature']}` | Sample Order:"
    f" `{', '.join(wm_bundle['wm_order_qids'][:8])}`"
)

excerpt_raw = st.text_input(
    "Observed Question IDs in Photo / Excerpt Order",
    value=", ".join(wm_bundle["wm_order_qids"][:5]),
    key="wm_excerpt_input",
)
if st.button("Trace Excerpt Sequence", key="wm_trace_btn"):
  excerpt_ids = parse_leaked_ids(excerpt_raw)
  traced = trace_watermarked_excerpt(all_papers, excerpt_ids)
  if traced:
    st.dataframe(pd.DataFrame(traced), use_container_width=True, hide_index=True)
  else:
    st.info("No matching question IDs found in centre papers.")
    #database
    import uuid
from app import (
    fetch_authoriser_activity,
    init_audit_db,
    log_authoriser_activity,
)
import pandas as pd
import streamlit as st

init_audit_db()

if "auth_logged_in" not in st.session_state:
  st.session_state["auth_logged_in"] = False
if "auth_id" not in st.session_state:
  st.session_state["auth_id"] = "AUTH-01"
if "auth_session_id" not in st.session_state:
  st.session_state["auth_session_id"] = None

# --- Authority Login / Logout Bar ---
with st.sidebar:
  st.markdown("### Authority Session")
  if not st.session_state["auth_logged_in"]:
    auth_input = st.text_input(
        "Authority ID", value="AUTH-01", key="sb_auth_id"
    )
    if st.button("Log In", key="sb_login_btn"):
      sid = str(uuid.uuid4())[:8]
      st.session_state["auth_logged_in"] = True
      st.session_state["auth_id"] = auth_input.strip().upper() or "AUTH-01"
      st.session_state["auth_session_id"] = sid
      log_authoriser_activity(
          session_id=sid,
          authority_id=st.session_state["auth_id"],
          centre_id=0,
          action="LOGIN",
          status="ACTIVE",
          details={"event": "authority_login"},
      )
      st.rerun()
  else:
    st.success(f"Logged in: {st.session_state['auth_id']}")
    st.caption(f"Session: `{st.session_state['auth_session_id']}`")
    if st.button("Log Out", key="sb_logout_btn"):
      sid = st.session_state["auth_session_id"]
      aid = st.session_state["auth_id"]
      log_authoriser_activity(
          session_id=sid,
          authority_id=aid,
          centre_id=0,
          action="LOGOUT",
          status="ENDED",
          details={"event": "authority_logout"},
      )
      st.session_state["auth_logged_in"] = False
      st.session_state["auth_session_id"] = None
      st.rerun()


def record_action(
    centre_id: int,
    action: str,
    status: str,
    approval_count: int = 0,
    approval_mask: int = 0,
    details: dict | None = None,
):
  aid = (
      st.session_state["auth_id"]
      if st.session_state["auth_logged_in"]
      else "UNAUTHENTICATED"
  )
  sid = st.session_state["auth_session_id"] or "NO-SESSION"
  log_authoriser_activity(
      session_id=sid,
      authority_id=aid,
      centre_id=centre_id,
      action=action,
      status=status,
      approval_count=approval_count,
      approval_mask=approval_mask,
      details=details,
  )


# Example inside your actions:
# record_action(rel_centre, "ARM_CLOCK", "ARMED", details={"clock": "09:00"})
# record_action(rel_centre, "ISSUE_RELEASE_PAYLOAD", "AUTHORIZED" if unlocked else "DENIED", approval_count, approval_mask)

# --- Activity Log Viewer ---
st.markdown("### Authority Activity & Session Log")
filter_auth = st.text_input(
    "Filter by Authority ID (leave blank for all)", value="", key="log_filter_auth"
).strip().upper()
log_rows = fetch_authoriser_activity(
    limit=100, authority_id=filter_auth if filter_auth else None
)
if log_rows:
  st.dataframe(pd.DataFrame(log_rows), use_container_width=True, hide_index=True)
else:
  st.caption("No activity logs found.")