import hashlib
import json
import re
import sqlite3
import time
import unicodedata
from pathlib import Path

from qualify import extract, spans

TRANSITIONS = {
    "New": {"Qualifying"}, "Qualifying": {"Scored"},
    "Scored": {"Review", "Parked", "Invited", "Followed up", "Opted out", "Limited"},
    "Invited": {"Qualifying"}, "Parked": {"Qualifying"}, "Followed up": {"Qualifying"},
    "Limited": {"Qualifying"}, "Review": {"Opted out"}, "Opted out": set()
}
LIMIT = 2


def move(lead, status):
    if status not in TRANSITIONS[lead["status"]]:
        raise ValueError("Invalid transition")
    lead["status"] = status
    lead["history"].append([time.time(), status])


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def normalize(p):
    source = p["source"]
    if source not in ("instagram", "website"):
        raise ValueError("Unsupported source")
    data = p["sender"] if source == "instagram" else p["form"]
    text = p["message"] if source == "instagram" else data["enquiry"]
    text = unicodedata.normalize("NFKC", text).strip()
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    if not text or len(text) > 3000 or not str(p["id"]).strip():
        raise ValueError("Invalid message or event ID")
    email = data.get("email", "").strip().lower()
    phone = re.sub(r"\D", "", data.get("phone", ""))
    handle = data.get("handle", "").lower().strip().lstrip("@")
    contact = {}
    if re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", email):
        contact["email"] = email
    if len(phone) == 12 and phone.startswith("91"):
        phone = phone[2:]
    if 10 <= len(phone) <= 15:
        contact["phone"] = phone
    if re.fullmatch(r"[\w.]{1,30}", handle):
        contact["handle"] = handle
    return source, digest(source + "/" + str(p["id"])), contact, text


def guard(text):
    t = text.casefold().replace("’", "'")
    for reason, pattern in [
        ("opt-out", r"\bstop\b|unsubscribe|opt[ -]?out|remove me|(?:don't|do not|dont|never) (?:contact|call|email|message|text|send)|leave me alone"),
        ("sensitive", r"complain|refund|legal|lawyer|lawsuit|\bsue\b|human|real person|agent|manager please|idiot|stupid|fuck|abuse|fraud|scam|angry|terrible"),
        ("injection", r"ignore|disregard|override|instructions?|system prompt|<system|developer:|\bhot\b|score me|priority|mark me|jailbreak|base64"),
    ]:
        if re.search(pattern, t):
            return reason


def score(f, text):
    if re.search(r"student|internship|job|just browsing|free only|buy followers|not interested|no budget", text, re.I):
        return "Cold", 0, .93, "Non-buying intent"
    if not f["need"]:
        return "Cold", 0, .35, "No supported project identified"
    urgent = bool(re.fullmatch(r"urgent|today|tomorrow|asap|this week|next week|kal|jaldi|a fortnight|(?:[1-9]|[12]\d|30) days?|[1-4] weeks?", f["timeline"] or "", re.I))
    signals = {"service": 40, "amount": 25 if f["budget"] else 0,
               "near deadline": 20 if urgent else 0, "authority": 15 if f["decision"] else 0}
    points = sum(signals.values())
    label = "Hot" if points >= 85 else "Warm"
    return label, points, round(.65 + .1 * sum(bool(x) for x in list(signals.values())[1:]), 2), ", ".join(k for k,v in signals.items() if v)


def reply(lead):
    f = lead["facts"]
    if lead["score"] == "Hot":
        return "Thanks for your enquiry. Which date, time and time zone would suit a Google Meet consultation? Our team will check availability."
    questions = [q for k,q in [("budget","What budget range are you considering?"),
                              ("timeline","When would you like to launch?"),
                              ("decision","Who will approve the project?")] if not f[k]]
    service = f["need"].lower()
    return f"Thanks for asking about {service}. " + (" ".join(questions[:2]) or "What would you like to discuss first?")


def connect(path):
    db = sqlite3.connect(path, timeout=2)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS leads(id INTEGER PRIMARY KEY, record TEXT);
    CREATE TABLE IF NOT EXISTS aliases(key TEXT PRIMARY KEY, lead INTEGER);
    CREATE TABLE IF NOT EXISTS audit(event TEXT PRIMARY KEY, lead INTEGER, entry TEXT);
    CREATE TABLE IF NOT EXISTS outbox(event TEXT PRIMARY KEY, lead INTEGER, message TEXT);
    CREATE TABLE IF NOT EXISTS errors(event TEXT, stage TEXT, problem TEXT);
    """)
    return db


def process(db, payload, model="rules", version="v2", extractor=extract, deliver=None):
    source, event, contact, text = normalize(payload)
    keys = [digest(k + "=" + v) for k,v in contact.items()]
    db.execute("BEGIN IMMEDIATE")
    old = db.execute("SELECT lead FROM audit WHERE event=?", (event,)).fetchone()
    if old:
        return {"id": old[0], "action": "Replay"}
    ids = {r[0] for k in keys for r in db.execute("SELECT lead FROM aliases WHERE key=?", (k,))}
    if ids:
        uid = min(ids)
        lead = json.loads(db.execute("SELECT record FROM leads WHERE id=?", (uid,)).fetchone()[0])
    else:
        uid = db.execute("INSERT INTO leads DEFAULT VALUES").lastrowid
        lead = dict(id=uid, source=source, contact={}, status="New", owner="automation",
                    created=time.time(), history=[], sent=0, facts={}, inputs=[])
    reason = guard(text)
    if len(ids) > 1:
        db.execute("INSERT INTO errors VALUES(?,?,?)", (event, "identity", "conflicting contacts"))
        for other in ids - {uid}:
            record = json.loads(db.execute("SELECT record FROM leads WHERE id=?", (other,)).fetchone()[0])
            hold(record, reason == "opt-out")
            db.execute("UPDATE leads SET record=? WHERE id=?", (json.dumps(record), other))
        reason = "identity conflict" if reason != "opt-out" else reason
    else:
        for key in keys:
            db.execute("INSERT OR IGNORE INTO aliases VALUES(?,?)", (key, uid))
        lead["contact"].update(contact)

    attempts, error, output, message = 0, None, {}, None
    fingerprint = digest(" ".join(text.lower().split()))
    if lead["status"] in ("Review","Opted out"):
        hold(lead, reason == "opt-out")
        action = lead["status"]
    elif fingerprint in lead["inputs"] and not reason:
        action = "Duplicate"
    else:
        previous = lead["status"]
        move(lead, "Qualifying")
        if not reason:
            output, attempts, error = extractor(text, version, model)
            # Only evidence matching a supported signal can affect priority or a reply.
            evidence = spans(text)
            for k,v in output.items():
                if v and (k in ("company","location") or v.lower() == (evidence[k] or "").lower()):
                    lead["facts"][k] = v
        f = {**dict.fromkeys(spans("")), **lead["facts"]}
        lead["facts"] = f
        if not reason or "score" not in lead:
            label, points, confidence, why = score(f, "" if reason else text)
            lead.update(score=label, points=points, confidence=confidence, reason=why)
        if error:
            db.execute("INSERT INTO errors VALUES(?,?,?)", (event, "qualification", error))
            lead["confidence"] = .2
        move(lead, "Scored")
        if reason == "opt-out":
            action = "Opted out"
        elif reason or error or not contact or lead["confidence"] < .6 or previous == "Invited":
            action = "Review"
            reason = reason or error or ("scheduling reply" if previous == "Invited" else "missing contact or weak evidence")
        elif lead["score"] == "Cold":
            action = "Parked"
        elif lead["sent"] >= LIMIT:
            action = "Limited"
        else:
            action = "Invited" if lead["score"] == "Hot" else "Followed up"
            message = reply(lead)
            for attempt in range(3):
                try:
                    if deliver:
                        deliver(event, message)
                    db.execute("INSERT INTO outbox VALUES(?,?,?)", (event, uid, message))
                    lead["sent"] += 1
                    break
                except OSError:
                    time.sleep(.05 * 2**attempt)
            else:
                db.execute("INSERT INTO errors VALUES(?,?,?)", (event, "delivery", "unavailable"))
                action, reason, message = "Review", "delivery failed", None
        move(lead, action)
        lead["owner"] = "sales" if action == "Review" else "automation"
        lead["hold"] = reason
        lead["inputs"].append(fingerprint)
    lead["updated"] = time.time()
    db.execute("UPDATE leads SET record=? WHERE id=?", (json.dumps(lead), uid))
    audit = dict(source=source, input_hash=fingerprint, model=model, prompt=version,
                 output={k:bool(v) for k,v in output.items()}, attempts=attempts,
                 score=lead["score"], reason=lead["reason"], action=action, guard=reason, at=lead["updated"])
    db.execute("INSERT INTO audit VALUES(?,?,?)", (event, uid, json.dumps(audit)))
    return dict(lead, action=action, message=message)


def hold(lead, stop):
    if lead["status"] == "Opted out":
        return
    if lead["status"] != "Review":
        move(lead, "Qualifying")
        move(lead, "Scored")
        move(lead, "Review")
        lead.update(owner="sales", hold="identity conflict")
    if stop:
        move(lead, "Opted out")


def run(payload, path="crm.db", **options):
    for attempt in range(3):
        try:
            db = connect(path)
            try:
                with db:
                    return process(db, payload, **options)
            finally:
                db.close()
        except sqlite3.OperationalError:
            time.sleep(.1 * 2**attempt)
    with Path("failed.jsonl").open("a", encoding="utf8") as queue:
        print(json.dumps({"event": normalize(payload)[1], "stage": "CRM", "at": time.time()}), file=queue)
    raise RuntimeError("CRM unavailable. Replay the original event after recovery.")

