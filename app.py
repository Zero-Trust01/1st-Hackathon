import hashlib
import json
import re
from datetime import datetime
import pandas as pd
import streamlit as st


def paper_fingerprint(centre_id: int, paper_obj: dict) -> str:
  canonical = json.dumps(
      {
          "centre_id": int(centre_id),
          "qids": sorted(list(paper_obj["qids"])),
      },
      sort_keys=True,
  )
  return hashlib.sha256(canonical.encode("utf-8")).hexdigest()



import streamlit as st

st.title("GHOST PAPER")
st.write("Hackathon starter app is live.")
import hashlib
import random
import streamlit as st

st.set_page_config(page_title="GHOST PAPER", layout="wide")
st.title("GHOST PAPER — Examination Integrity & Leak Attribution")


@st.cache_data
def build_question_bank(seed: int = 42):
  rng = random.Random(seed)
  topics = [f"Topic-{i:02d}" for i in range(1, 11)]
  setters = [f"Setter-{i:02d}" for i in range(1, 41)]
  bank = []
  qid = 1
  for setter in setters:
    for _ in range(75):
      topic = topics[(qid - 1) % 10]
      difficulty = round(rng.uniform(0.3, 0.8), 2)
      bank.append({
          "qid": f"Q{qid:04d}",
          "topic": topic,
          "setter": setter,
          "difficulty": difficulty,
          "marks": 1,
      })
      qid += 1
  return bank


def generate_paper(bank, centre_id: int, seed: int = 42):
  rng = random.Random(f"{seed}-{centre_id}")
  by_topic = {}
  for q in bank:
    by_topic.setdefault(q["topic"], []).append(q)

  selected = []
  setter_counts = {}

  for topic, pool in sorted(by_topic.items()):
    candidates = pool.copy()
    rng.shuffle(candidates)
    picked = 0
    for q in candidates:
      s = q["setter"]
      if setter_counts.get(s, 0) < 6:
        selected.append(q)
        setter_counts[s] = setter_counts.get(s, 0) + 1
        picked += 1
        if picked == 9:
          break

  avg_diff = round(sum(q["difficulty"] for q in selected) / len(selected), 3)
  digest = hashlib.sha256(
        (f"C{centre_id:03d}:" + ",".join(q["qid"] for q in selected)).encode()
    ).hexdigest()[:16]
  return {
      "centre_id": f"CTR-{centre_id:03d}",
      "questions": selected,
      "setter_counts": setter_counts,
      "avg_difficulty": avg_diff,
      "assignment_hash": digest,
  }


bank = build_question_bank()
tab1, tab2 = st.tabs(["Paper Generator", "Leak Forensics"])

with tab1:
  st.subheader("Centre Paper Generation (90 Questions | 9/Topic | ≤6/Setter)")
  c1, c2 = st.columns(2)
  centre_num = c1.number_input(
      "Examination Centre (1–500)", min_value=1, max_value=500, value=1
  )
  offline_mode = c2.checkbox("Simulate Offline Centre (20% cohort)", value=False)

  paper = generate_paper(bank, int(centre_num))
  m1, m2, m3, m4 = st.columns(4)
  m1.metric("Total Questions", len(paper["questions"]))
  m2.metric("Max From Any Setter", max(paper["setter_counts"].values()))
  m3.metric("Avg Difficulty", paper["avg_difficulty"])
  m4.metric("Assignment Hash", paper["assignment_hash"])

  if offline_mode:
    compact_token = f"{paper['centre_id']}|{paper['assignment_hash']}"
    st.info(
        f"Offline Release Token ({len(compact_token.encode())} bytes, limit 200"
        f" bytes): `{compact_token}`"
    )

  st.dataframe(paper["questions"], use_container_width=True, hide_index=True)

with tab2:
  st.subheader("Leak Attribution & Uncertainty Check")
  from datetime import datetime, time, timedelta

st.markdown("**Time-Bound Release Window Check**")
win_col1, win_col2, win_col3 = st.columns([1, 1, 1])

with win_col1:
      sim_now_str = st.text_input(
          "Current Exam Clock (HH:MM)",
          key="t2_sim_clock",
      )
with win_col2:
      release_start_str = st.text_input(
          "Release Opens (HH:MM)", value="08:30", key="t2_release_open"
      )
with win_col3:
      release_end_str = st.text_input(
          "Release Closes (HH:MM)", value="10:00", key="t2_release_close"
      )

override_early = st.checkbox(
        "Emergency Trustee Override for Premature Release",
        value=False,
        key="t2_early_override",
    )

time_window_valid = False
try:
      now_t = datetime.strptime(sim_now_str.strip(), "%H:%M").time()
      start_t = datetime.strptime(release_start_str.strip(), "%H:%M").time()
      end_t = datetime.strptime(release_end_str.strip(), "%H:%M").time()

      if start_t <= end_t:
        in_window = start_t <= now_t <= end_t
      else:
        in_window = now_t >= start_t or now_t <= end_t

      if in_window:
        st.success(
            f"Window Open: {now_t.strftime('%H:%M')} is inside authorized"
            f" release window ({start_t.strftime('%H:%M')} –"
            f" {end_t.strftime('%H:%M')})."
        )
        time_window_valid = True
      elif now_t < start_t:
        st.warning(
            f"Premature Disclosure Blocked: Clock {now_t.strftime('%H:%M')} is"
            f" before release window ({start_t.strftime('%H:%M')})."
        )
        time_window_valid = override_early
      else:
        st.error(
            f"Window Closed: Clock {now_t.strftime('%H:%M')} is past release"
            f" window ({end_t.strftime('%H:%M')})."
        )
        time_window_valid = override_early
except ValueError:
      st.error("Enter valid HH:MM times (e.g., 08:30).")
suspect_centre = st.number_input(
      "Compare Against Centre ID", min_value=1, max_value=500, value=1
  )
leaked_qids_raw = st.text_area(
      "Paste leaked Question IDs (comma-separated, e.g. Q0001, Q0011, Q9999)",
      value="Q0001, Q0011, Q9999",
  )
if st.button("Analyze Leak"):
    leaked_ids = [x.strip().upper() for x in leaked_qids_raw.split(",") if x.strip()]
    bank_map = {q["qid"]: q for q in bank}
    target_paper = generate_paper(bank, int(suspect_centre))
    target_ids = {q["qid"] for q in target_paper["questions"]}

    matched = [qid for qid in leaked_ids if qid in target_ids]
    unverified_or_fabricated = [qid for qid in leaked_ids if qid not in bank_map]
    other_bank = [
        qid for qid in leaked_ids if qid in bank_map and qid not in target_ids
    ]

    match_rate = (len(matched) / len(leaked_ids)) if leaked_ids else 0.0
    uncertainty = round(1.0 - match_rate, 2)

    st.write(f"**Matched to {target_paper['centre_id']}:** {matched}")
    st.write(
        f"**In Bank, Different/Non-Assigned Set:** {other_bank} | **Unknown/Fabricated IDs:** {unverified_or_fabricated}"
    )
    st.warning(
        f"Attribution Match Score: {match_rate:.0%} | Estimated Uncertainty:"
        f" {uncertainty:.0%}"
    )
import datetime
import hashlib
import hmac
import random
import struct
import streamlit as st

st.set_page_config(page_title="GHOST PAPER", layout="wide")
st.title("GHOST PAPER — Secure Examination & Leak Attribution System")

MASTER_SECRET = b"ghost-paper-vertechx-2026-secret"


@st.cache_data
def build_question_bank(seed: int = 42):
  rng = random.Random(seed)
  topics = [f"Topic-{i:02d}" for i in range(1, 11)]
  setters = [f"Setter-{i:02d}" for i in range(1, 41)]
  bank = []
  qid = 1
  for setter in setters:
    for _ in range(75):
      topic = topics[(qid - 1) % 10]
      difficulty = round(rng.uniform(0.30, 0.80), 2)
      bank.append({
          "qid": f"Q{qid:04d}",
          "topic": topic,
          "setter": setter,
          "difficulty": difficulty,
          "marks": 1,
      })
      qid += 1
  return bank


@st.cache_data
def generate_all_papers(bank, seed: int = 42):
  by_topic = {}
  for q in bank:
    by_topic.setdefault(q["topic"], []).append(q)

  papers = {}
  for centre_id in range(1, 501):
    rng = random.Random(f"{seed}-{centre_id}")
    selected = []
    setter_counts = {}

    for _, pool in sorted(by_topic.items()):
      candidates = pool.copy()
      rng.shuffle(candidates)
      picked = 0
      for q in candidates:
        s = q["setter"]
        if setter_counts.get(s, 0) < 6:
          selected.append(q)
          setter_counts[s] = setter_counts.get(s, 0) + 1
          picked += 1
          if picked == 9:
            break

    q_nums = [int(q["qid"][1:]) for q in selected]
    avg_diff = round(sum(q["difficulty"] for q in selected) / len(selected), 3)
    raw_str = f"C{centre_id:03d}:" + ",".join(q["qid"] for q in selected)
    digest = hashlib.sha256(raw_str.encode()).hexdigest()[:16]

    papers[centre_id] = {
        "centre_id": f"CTR-{centre_id:03d}",
        "centre_num": centre_id,
        "offline_cohort": centre_id > 400,  # 20% (100 of 500) offline at release
        "questions": selected,
        "qids": {q["qid"] for q in selected},
        "q_nums": q_nums,
        "setter_counts": setter_counts,
        "avg_difficulty": avg_diff,
        "assignment_hash": digest,
    }
  return papers


def build_offline_payload(centre_num: int, release_ts: int, approval_mask: int, paper_hash_hex: str) -> bytes:
  # Compact binary packet (< 200 bytes):
  # Magic (2B) + CentreID (2B) + Timestamp (4B) + ApprovalMask (1B) + PaperHash (8B) + HMAC-Trunc (16B) = 33 bytes
  hash_bytes = bytes.fromhex(paper_hash_hex)
  header = struct.pack(">2sHIB8s", b"GP", centre_num, release_ts, approval_mask, hash_bytes)
  mac = hmac.new(MASTER_SECRET, header, hashlib.sha256).digest()[:16]
  return header + mac


bank = build_question_bank()
all_papers = generate_all_papers(bank)

tab1, tab2, tab3 = st.tabs([
    "1. Adaptive Paper Generator",
    "2. Trustee Release & Offline Payload",
    "3. 500-Centre Leak Forensics",
])

# ---------------- TAB 1: PAPER GENERATOR ----------------
with tab1:
  st.subheader("Centre-Specific Paper Generation (90 Qs | 9/Topic | ≤6/Setter)")
  c1, c2 = st.columns([1, 2])
  centre_num = c1.number_input("Select Centre (1–500)", min_value=1, max_value=500, value=1)
  paper = all_papers[int(centre_num)]

  m1, m2, m3, m4 = st.columns(4)
  m1.metric("Questions", len(paper["questions"]))
  m2.metric("Max / Setter", max(paper["setter_counts"].values()))
  m3.metric("Avg Difficulty", paper["avg_difficulty"])
  m4.metric("Connectivity", "Offline (20%)" if paper["offline_cohort"] else "Online (80%)")

  st.caption(f"Verifiable Assignment SHA-256 Digest: `{paper['assignment_hash']}`")
  st.dataframe(paper["questions"], use_container_width=True, hide_index=True)

# ---------------- TAB 2: TRUSTEE RELEASE & OFFLINE PAYLOAD ----------------
with tab2:
  st.subheader("3-of-5 Multi-Authority Release & ≤200-Byte Offline Token")
  col_a, col_b = st.columns(2)

  with col_a:
    rel_centre = st.number_input("Target Centre ID", min_value=1, max_value=500, value=405, key="rel_c")
    cred_input = st.text_input("Centre Credential Key", value=f"CRED-CTR-{int(rel_centre):03d}")
    expected_cred = f"CRED-CTR-{int(rel_centre):03d}"

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    exam_start = st.time_input("Scheduled Release Time (UTC)", value=now_utc.time())
    bypass_time = st.checkbox("Simulate Release Window Open", value=True)

  with col_b:
    st.markdown("**Release Trustees (Minimum 3 of 5 Required)**")
    t1 = st.checkbox("Trustee 1 — Chief Controller", value=True)
    t2 = st.checkbox("Trustee 2 — Academic Dean", value=True)
    t3 = st.checkbox("Trustee 3 — Vigilance Officer", value=True)
    t4 = st.checkbox("Trustee 4 — External Auditor", value=False)
    t5 = st.checkbox("Trustee 5 — Security Custodian", value=False)

  approvals = [t1, t2, t3, t4, t5]
  approval_count = sum(approvals)
  approval_mask = sum((1 << i) for i, ok in enumerate(approvals) if ok)
  cred_valid = (cred_input.strip() == expected_cred)

  if st.button("Authorize & Generate Release Token"):
    if approval_count < 3:
      st.error(f"Release Denied: Only {approval_count}/5 trustees approved (need at least 3).")
    elif not cred_valid:
      st.error(f"Release Denied: Invalid centre credential. Expected `{expected_cred}`.")
    elif not bypass_time:
      st.warning("Release Locked: Current time is outside the authorized release window.")
    else:
      ts = int(now_utc.timestamp())
      target_paper = all_papers[int(rel_centre)]
      raw_payload = build_offline_payload(int(rel_centre), ts, approval_mask, target_paper["assignment_hash"])
      hex_payload = raw_payload.hex()

      st.success(f"Release Authorized ({approval_count}/5 approvals) for {target_paper['centre_id']}!")
      st.metric("Binary Payload Size", f"{len(raw_payload)} bytes (Max 200 bytes)")
      st.code(f"HEX ({len(hex_payload)} chars / {len(raw_payload)} raw bytes): {hex_payload}")

# ---------------- TAB 3: LEAK FORENSICS ----------------
with tab3:
  st.subheader("Intelligent Leak Attribution Across All 500 Centres")
  import re

if "leaked_ids_input" not in st.session_state:
      sample_c42 = ", ".join(sorted(list(all_papers[42]["qids"]))[:8])
      st.session_state["leaked_ids_input"] = f"{sample_c42}, Q9999"

if st.button("Flatten to Comma-Separated"):
      current_text = st.session_state.get("leaked_ids_input", "")
      st.session_state["leaked_ids_input"] = ", ".join(
          [x.strip().upper() for x in re.split(r"[,\s]+", current_text) if x.strip()]
      )
      st.rerun()
      import hashlib
import json
import re
from datetime import datetime
import pandas as pd
import streamlit as st


def paper_fingerprint(centre_id: int, paper_obj: dict) -> str:
  canonical = json.dumps(
      {
          "centre_id": int(centre_id),
          "qids": sorted(list(paper_obj["qids"])),
      },
      sort_keys=True,
  )
  return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


st.subheader("5. GHOST PAPER INVESTIGATION")
st.caption("Paper fingerprints • Leak matching • Evidence report")

fp_col, leak_col = st.columns([1, 1])

with fp_col:
  st.markdown("### 1. Paper Fingerprints")
  inspect_centre = st.number_input(
      "Inspect Centre Fingerprint (1–500)",
      min_value=1,
      max_value=500,
      value=1,
      key="inv_centre_fp",
  )
  fp_hash = paper_fingerprint(inspect_centre, all_papers[inspect_centre])
  st.code(f"Centre {inspect_centre:03d} SHA-256: {fp_hash}", language="text")

with leak_col:
  st.markdown("### 2. Leak Matching")
  raw_leak_input = st.text_area(
      "Leaked Question IDs",
      value="Q0001, Q0011, Q9999",
      height=100,
      key="inv_leak_ids",
  )
  run_inv = st.button("Generate Investigation Evidence", key="inv_run_btn")

if run_inv:
  leaked_ids = [
      tok.strip().upper()
      for tok in re.split(r"[,\s]+", raw_leak_input)
      if tok.strip()
  ]
  unique_leaked = list(dict.fromkeys(leaked_ids))
  known_qids = {q["qid"].upper() for q in bank}

  valid_leaked = [qid for qid in unique_leaked if qid in known_qids]
  fabricated_leaked = [qid for qid in unique_leaked if qid not in known_qids]

  rows = []
  valid_set = set(valid_leaked)
  for cid in range(1, 501):
    c_qids = {q.upper() for q in all_papers[cid]["qids"]}
    matched = sorted(list(valid_set.intersection(c_qids)))
    match_count = len(matched)
    leak_coverage_pct = (
        (match_count / len(valid_set) * 100.0) if valid_set else 0.0
    )
    paper_share_pct = (match_count / 90.0) * 100.0
    rows.append({
        "centre_id": cid,
        "matched_count": match_count,
        "pct_of_leaked_found": round(leak_coverage_pct, 1),
        "pct_of_centre_paper": round(paper_share_pct, 1),
        "fingerprint_16": paper_fingerprint(cid, all_papers[cid])[:16],
        "matched_sample": ", ".join(matched[:6]),
    })

  df_rank = pd.DataFrame(rows).sort_values(
      by=["matched_count", "centre_id"], ascending=[False, True]
  )
  top_score = (
      int(df_rank.iloc[0]["matched_count"]) if not df_rank.empty else 0
  )
  second_score = (
      int(df_rank.iloc[1]["matched_count"]) if len(df_rank) > 1 else 0
  )
  tied_top = df_rank[df_rank["matched_count"] == top_score]["centre_id"].tolist()

  m1, m2, m3 = st.columns(3)
  m1.metric("Verified Leaked IDs", len(valid_leaked))
  m2.metric("Fabricated / Unknown IDs", len(fabricated_leaked))
  m3.metric(
      "Top Match Count", f"{top_score} / {len(valid_leaked) or 1}"
  )

  if fabricated_leaked:
    st.warning(f"Flagged non-bank / fabricated IDs: {', '.join(fabricated_leaked)}")

  if top_score == 0:
    st.info("No leaked IDs matched any of the 500 centre papers.")
  elif len(tied_top) > 1:
    st.warning(
        f"Ambiguous / Mixed Attribution: Centres {tied_top[:5]} tie at"
        f" {top_score} matches (margin over next: {top_score - second_score})."
    )
  else:
    top_cid = int(df_rank.iloc[0]["centre_id"])
    st.success(
        f"Primary Suspect: Centre {top_cid} ({top_score} matched IDs;"
        f" margin +{top_score - second_score} over runner-up)."
    )

  st.dataframe(df_rank.head(10), use_container_width=True, hide_index=True)

  st.markdown("### 3. Evidence Report")
  report_payload = {
      "generated_at": datetime.now().isoformat(),
      "total_centres_scanned": 500,
      "input_tokens_count": len(leaked_ids),
      "unique_tokens_count": len(unique_leaked),
      "verified_bank_qids": valid_leaked,
      "fabricated_or_unknown_qids": fabricated_leaked,
      "ambiguity_margin": top_score - second_score,
      "top_suspects": df_rank.head(5).to_dict(orient="records"),
  }
  report_json = json.dumps(report_payload, indent=2)
  st.json(report_payload)
  st.download_button(
      label="Download Evidence Report (JSON)",
      data=report_json,
      file_name="ghost_paper_evidence_report.json",
      mime="application/json",
  )
st.markdown("**Quick Leak Simulator (Auto-Populate from Any Centre)**")
sim_col1, sim_col2, sim_col3 = st.columns([1, 1, 1])
with sim_col1:
      sim_centre = st.number_input(
          "Source Centre to Leak", min_value=1, max_value=500, value=135
      )
with sim_col2:
      leak_count = st.slider("Number of Leaked Questions", 1, 90, 10)
with sim_col3:
      add_fake = st.checkbox("Inject Fake ID (Q9999)", value=True)

if st.button("Auto-Generate Leak Sample"):
      import random

      centre_qids = sorted(list(all_papers[sim_centre]["qids"]))
      sampled = random.sample(centre_qids, k=leak_count)
      if add_fake:
        sampled.append("Q9999")
      st.session_state["leaked_ids_input"] = ", ".join(sampled)
      st.rerun()
leaked_raw = st.text_area(
        "Paste Leaked Question IDs (supports partial, mixed-centre, or fabricated IDs)",
        key="leaked_ids_input",
    )
if st.button("Run Attribution Scan"):
    import re
    leaked_ids = [x.strip().upper() for x in re.split(r"[,\s]+", leaked_raw) if x.strip()]
    bank_map = {q["qid"]: q for q in bank}

    valid_bank_ids = [qid for qid in leaked_ids if qid in bank_map]
    fabricated_ids = [qid for qid in leaked_ids if qid not in bank_map]

    scores = []
    for cid, pdata in all_papers.items():
      overlap = len(set(valid_bank_ids) & pdata["qids"])
      if overlap > 0:
        scores.append({
            "Centre": pdata["centre_id"],
            "Matched Qs": overlap,
            "Coverage (%)": round((overlap / len(leaked_ids)) * 100, 1) if leaked_ids else 0.0,
            "Cohort": "Offline" if pdata["offline_cohort"] else "Online",
        })

    scores.sort(key=lambda x: x["Matched Qs"], reverse=True)
    top_candidates = scores[:5]

    if not top_candidates:
      st.error("No matching questions found in any centre paper. Leak appears entirely fabricated.")
    else:
      best = top_candidates[0]
      second_hits = top_candidates[1]["Matched Qs"] if len(top_candidates) > 1 else 0
      margin = best["Matched Qs"] - second_hits
      fab_ratio = len(fabricated_ids) / len(leaked_ids)
      confidence = max(0.0, min(1.0, (best["Matched Qs"] / len(leaked_ids)) * (1 - 0.5 * fab_ratio) * (0.5 + 0.5 * (margin / max(1, best["Matched Qs"])))))
      uncertainty = round((1.0 - confidence) * 100, 1)

      c_m1, c_m2, c_m3 = st.columns(3)
      c_m1.metric("Top Suspect Centre", best["Centre"])
      c_m2.metric("Fabricated / Altered IDs", len(fabricated_ids))
      c_m3.metric("Attribution Uncertainty", f"{uncertainty}%")

      if fabricated_ids:
        st.warning(f"Detected unverified/fabricated question IDs: {', '.join(fabricated_ids)}")
      if margin <= 1:
        st.info("High ambiguity: Multiple centres share similar overlap with this partial leak.")

      st.table(top_candidates)
      #code for analised .............
      import re
from datetime import datetime, timezone

def parse_leaked_ids(raw_text: str) -> list[str]:
  return [x.strip().upper() for x in re.split(r"[,\s]+", raw_text or "") if x.strip()]


def is_time_in_window(now_t, start_t, end_t) -> bool:
  if start_t <= end_t:
    return start_t <= now_t <= end_t
  return now_t >= start_t or now_t <= end_t


def analyze_leak(
    bank: list[dict],
    all_papers: dict[int, dict],
    raw_leak_input: str,
    suspect_centre: int | None = None,
) -> dict:
  leaked_ids = parse_leaked_ids(raw_leak_input)
  unique_leaked = list(dict.fromkeys(leaked_ids))
  bank_map = {q["qid"].upper(): q for q in bank}

  valid_leaked = [qid for qid in unique_leaked if qid in bank_map]
  fabricated_leaked = [qid for qid in unique_leaked if qid not in bank_map]
  valid_set = set(valid_leaked)

  rankings = []
  for cid, pdata in all_papers.items():
    paper_qids = {q.upper() for q in pdata["qids"]}
    matched = sorted(valid_set.intersection(paper_qids))
    match_count = len(matched)
    leak_coverage_pct = (
        round((match_count / len(unique_leaked)) * 100.0, 1)
        if unique_leaked
        else 0.0
    )
    paper_share_pct = round((match_count / 90.0) * 100.0, 1)
    rankings.append({
        "centre_id": cid,
        "centre": pdata["centre_id"],
        "cohort": "Offline" if pdata["offline_cohort"] else "Online",
        "matched_count": match_count,
        "pct_of_leaked_found": leak_coverage_pct,
        "pct_of_centre_paper": paper_share_pct,
        "fingerprint_16": paper_fingerprint(cid, pdata)[:16],
        "matched_qids": matched,
        "matched_sample": ", ".join(matched[:6]),
    })

  rankings.sort(key=lambda r: (-r["matched_count"], r["centre_id"]))

  top_score = rankings[0]["matched_count"] if rankings else 0
  second_score = rankings[1]["matched_count"] if len(rankings) > 1 else 0
  margin = top_score - second_score
  tied_top = [r["centre_id"] for r in rankings if r["matched_count"] == top_score]

  fab_ratio = (len(fabricated_leaked) / len(unique_leaked)) if unique_leaked else 0.0
  confidence = 0.0
  if top_score > 0 and unique_leaked:
    confidence = max(
        0.0,
        min(
            1.0,
            (top_score / len(unique_leaked))
            * (1.0 - 0.5 * fab_ratio)
            * (0.5 + 0.5 * (margin / max(1, top_score))),
        ),
    )
  uncertainty_pct = round((1.0 - confidence) * 100.0, 1)

  target_comparison = None
  if suspect_centre is not None:
    target_paper = all_papers[int(suspect_centre)]
    target_set = {q.upper() for q in target_paper["qids"]}
    matched_target = [qid for qid in unique_leaked if qid in target_set]
    other_bank_qids = [
        qid for qid in unique_leaked if qid in bank_map and qid not in target_set
    ]
    target_match_rate = (
        len(matched_target) / len(unique_leaked) if unique_leaked else 0.0
    )
    target_comparison = {
        "centre_id": int(suspect_centre),
        "centre_code": target_paper["centre_id"],
        "matched_qids": matched_target,
        "other_bank_qids": other_bank_qids,
        "fabricated_qids": fabricated_leaked,
        "match_rate": target_match_rate,
        "uncertainty": round(1.0 - target_match_rate, 2),
    }

  report_payload = {
      "generated_at": datetime.now(timezone.utc).isoformat(),
      "total_centres_scanned": len(all_papers),
      "input_tokens_count": len(leaked_ids),
      "unique_tokens_count": len(unique_leaked),
      "verified_bank_qids": valid_leaked,
      "fabricated_or_unknown_qids": fabricated_leaked,
      "ambiguity_margin": margin,
      "uncertainty_pct": uncertainty_pct,
      "tied_top_centres": tied_top,
      "top_suspects": [
          {k: v for k, v in row.items() if k != "matched_qids"}
          for row in rankings[:5]
      ],
  }

  return {
      "leaked_ids": leaked_ids,
      "unique_leaked": unique_leaked,
      "valid_leaked": valid_leaked,
      "fabricated_leaked": fabricated_leaked,
      "rankings": rankings,
      "top_score": top_score,
      "second_score": second_score,
      "margin": margin,
      "tied_top": tied_top,
      "uncertainty_pct": uncertainty_pct,
      "target_comparison": target_comparison,
      "report_payload": report_payload,
  }
def paper_fingerprint(centre_id: int, paper_obj: dict) -> str:
  canonical = json.dumps(
      {
          "centre_id": int(centre_id),
          "qids": sorted(list(paper_obj["qids"])),
      },
      sort_keys=True,
  )
  return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def verify_paper_fingerprint(
    centre_id: int, paper_obj: dict, expected_sha256: str
) -> bool:
  actual = paper_fingerprint(centre_id, paper_obj)
  return actual.lower() == (expected_sha256 or "").strip().lower()