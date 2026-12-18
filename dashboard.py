import json
import os
from uuid import uuid4

import streamlit as st

from sample import dataset, payload
from workflow import connect, run

st.set_page_config(page_title="Leadflow", layout="wide")
st.title("Leadflow")
st.caption("Sales inbox  /  Synthetic enquiries only  /  Simulated delivery")
model = st.sidebar.selectbox("Qualification", ["rules", os.getenv("MODEL", "gemma3:1b")])
case = st.sidebar.selectbox("Example", {"Hot":1,"Warm":7,"Cold":15,"Injection":25,"Opt-out":29})
i = {"Hot":1,"Warm":7,"Cold":15,"Injection":25,"Opt-out":29}[case]
with st.form("capture"):
    a,b = st.columns(2)
    channel = a.radio("Source", ["Instagram","Website"], horizontal=True, key=f"s{i}")
    email = b.text_input("Contact", f"demo{i}@example.org", key=f"c{i}")
    text = st.text_area("Enquiry", dataset()[i-1]["text"], key=f"t{i}")
    if st.form_submit_button("Process enquiry", type="primary"):
        p = payload(uuid4().hex, text, channel=="Instagram")
        p["sender" if "sender" in p else "form"]["email"] = email
        try:
            result = run(p, model=model)
            st.success(f"{result['score']} · {result['action']} · {result['reason']}")
            st.write(result.get("message") or result.get("hold") or "No outbound message")
        except (ValueError, RuntimeError) as exc:
            st.error(str(exc))

db = connect("crm.db")
leads = [json.loads(row[0]) for row in db.execute("SELECT record FROM leads ORDER BY id DESC")]
for col, label in zip(st.columns(4), ["Hot","Warm","Cold","Review"]):
    col.metric(label, sum(label in (l["score"],l["status"]) for l in leads))
only = st.checkbox("Show sales handovers only")
for lead in leads:
    if only and lead["status"] != "Review":
        continue
    with st.expander(f"#{lead['id']} · {lead['source']} · {lead['score']} · {lead['status']}"):
        st.write(lead.get("hold") or lead["reason"])
        st.json(lead)
        st.write([row[0] for row in db.execute("SELECT message FROM outbox WHERE lead=?", (lead["id"],))])
st.subheader("Error queue")
st.table(db.execute("SELECT stage,problem FROM errors").fetchall())
db.close()
