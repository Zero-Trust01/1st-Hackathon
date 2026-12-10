from datetime import datetime, timezone
import hashlib
import hmac
import json
import random
import re
import struct

MASTER_SECRET = b"ghost-paper-vertechx-2026-secret"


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
        "offline_cohort": centre_id > 400,
        "questions": selected,
        "qids": {q["qid"] for q in selected},
        "q_nums": q_nums,
        "setter_counts": setter_counts,
        "avg_difficulty": avg_diff,
        "assignment_hash": digest,
    }
  return papers


def build_offline_payload(
    centre_num: int, release_ts: int, approval_mask: int, paper_hash_hex: str
) -> bytes:
  hash_bytes = bytes.fromhex(paper_hash_hex)
  header = struct.pack(
      ">2sHIB8s", b"GP", centre_num, release_ts, approval_mask, hash_bytes
  )
  mac = hmac.new(MASTER_SECRET, header, hashlib.sha256).digest()[:16]
  return header + mac


def parse_leaked_ids(raw_text: str) -> list[str]:
  return [
      x.strip().upper() for x in re.split(r"[,\s]+", raw_text or "") if x.strip()
  ]


def is_time_in_window(now_t, start_t, end_t) -> bool:
  if start_t <= end_t:
    return start_t <= now_t <= end_t
  return now_t >= start_t or now_t <= end_t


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


def apply_invisible_watermark(
    centre_id: int, questions: list[dict], seed: int = 42
) -> dict:
  rng = random.Random(f"wm-{seed}-{int(centre_id)}")
  ordered = list(questions)
  rng.shuffle(ordered)

  variant_tags = [
      "std",
      "alt-phrasing",
      "reordered-opts",
      "compact-stem",
  ]
  watermarked = []
  for idx, q in enumerate(ordered):
    item = dict(q)
    variant = variant_tags[(int(centre_id) + idx) % len(variant_tags)]
    item["wm_pos"] = idx + 1
    item["wm_variant"] = variant
    watermarked.append(item)

  wm_signature = hashlib.sha256(
      json.dumps(
          {
              "centre_id": int(centre_id),
              "order": [q["qid"] for q in watermarked],
              "variants": [q["wm_variant"] for q in watermarked],
          },
          sort_keys=True,
      ).encode("utf-8")
  ).hexdigest()[:16]

  return {
      "questions": watermarked,
      "wm_order_qids": [q["qid"] for q in watermarked],
      "wm_signature": wm_signature,
  }


def trace_watermarked_excerpt(
    all_papers: dict[int, dict], observed_qids_in_order: list[str]
) -> list[dict]:
  obs = [q.strip().upper() for q in observed_qids_in_order if q.strip()]
  matches = []

  for cid, pdata in all_papers.items():
    order = pdata.get("wm_order_qids") or [q["qid"] for q in pdata["questions"]]
    pos_map = {qid: i for i, qid in enumerate(order)}
    present_positions = [pos_map[q] for q in obs if q in pos_map]

    in_sequence = 0
    total_pairs = 0
    for i in range(len(present_positions)):
      for j in range(i + 1, len(present_positions)):
        total_pairs += 1
        if present_positions[i] < present_positions[j]:
          in_sequence += 1

    seq_score = (
        round((in_sequence / total_pairs) * 100.0, 1) if total_pairs else 0.0
    )
    if present_positions:
      matches.append({
          "centre_id": cid,
          "centre": pdata["centre_id"],
          "qids_found": len(present_positions),
          "sequence_match_pct": seq_score,
      })

  matches.sort(
      key=lambda r: (-r["sequence_match_pct"], -r["qids_found"], r["centre_id"])
  )
  return matches[:10]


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

  fab_ratio = (
      (len(fabricated_leaked) / len(unique_leaked)) if unique_leaked else 0.0
  )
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
    #database................
from datetime import datetime, timedelta, timezone
import json
import sqlite3
import uuid

DB_PATH = "ghost_paper_audit.db"


def init_audit_db(db_path: str = DB_PATH) -> None:
  with sqlite3.connect(db_path) as conn:
    conn.execute("""
            CREATE TABLE IF NOT EXISTS authoriser_activity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                authority_id TEXT NOT NULL,
                timestamp_utc TEXT NOT NULL,
                timestamp_ist TEXT NOT NULL,
                centre_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                status TEXT NOT NULL,
                approval_count INTEGER NOT NULL,
                approval_mask INTEGER NOT NULL,
                details_json TEXT NOT NULL
            )
            """)
    conn.commit()


def log_authoriser_activity(
    session_id: str,
    authority_id: str,
    centre_id: int,
    action: str,
    status: str,
    approval_count: int = 0,
    approval_mask: int = 0,
    details: dict | None = None,
    db_path: str = DB_PATH,
) -> None:
  init_audit_db(db_path)
  now_utc = datetime.now(timezone.utc)
  # IST is UTC+05:30
  now_ist = now_utc.astimezone(
      timezone(timedelta(hours=5, minutes=30)))
  payload_str = json.dumps(details or {}, sort_keys=True)
  with sqlite3.connect(db_path) as conn:
    conn.execute(
        """
            INSERT INTO authoriser_activity (
                session_id, authority_id, timestamp_utc, timestamp_ist,
                centre_id, action, status, approval_count, approval_mask, details_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
        (
            session_id,
            authority_id,
            now_utc.isoformat(),
            now_ist.strftime("%Y-%m-%d %H:%M:%S IST"),
            int(centre_id),
            action,
            status,
            int(approval_count),
            int(approval_mask),
            payload_str,
        ),
    )
    conn.commit()


def fetch_authoriser_activity(
    limit: int = 100,
    authority_id: str | None = None,
    db_path: str = DB_PATH,
) -> list[dict]:
  init_audit_db(db_path)
  with sqlite3.connect(db_path) as conn:
    conn.row_factory = sqlite3.Row
    if authority_id and authority_id != "ALL":
      rows = conn.execute(
          """
                SELECT id, session_id, authority_id, timestamp_ist, timestamp_utc,
                       centre_id, action, status, approval_count, approval_mask, details_json
                FROM authoriser_activity
                WHERE authority_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
          (authority_id, int(limit)),
      ).fetchall()
    else:
      rows = conn.execute(
          """
                SELECT id, session_id, authority_id, timestamp_ist, timestamp_utc,
                       centre_id, action, status, approval_count, approval_mask, details_json
                FROM authoriser_activity
                ORDER BY id DESC
                LIMIT ?
                """,
          (int(limit),),
      ).fetchall()
  return [dict(r) for r in rows]