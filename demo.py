"""Generate a captioned walkthrough from a fresh CRM run. Requires Pillow and opencv-python."""
import json
import tempfile
import textwrap
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from sample import dataset, payload
from workflow import run


def frame(title, step, lines, caption, progress):
    image = Image.new("RGB", (1280,720), "#0b1929")
    draw = ImageDraw.Draw(image)

    def write(x,y,s,size,color="white",bold=False):
        font = ImageFont.truetype("arialbd.ttf" if bold else "arial.ttf",size)
        draw.text((x,y),s,font=font,fill=color)

    write(62,42,"LEADFLOW     /     SALES INBOX",21,"#63e2c7",True)
    write(956,42,"Offline  /  Simulated delivery",20,"#acbed4")
    write(62,99,title,44,bold=True)
    draw.rounded_rectangle((62,184,1218,504),22,"#162c45")
    write(96,211,step,21,"#63e2c7",True)
    y = 266
    for line in lines:
        for s in textwrap.wrap(line,68):
            write(96,y,s,28)
            y += 40
    for i,s in enumerate(textwrap.wrap(caption,78)):
        write(65,545+i*38,s,26,"#cbd9eb")
    draw.rectangle((0,711,int(1280*progress),719),fill="#63e2c7")
    return cv2.cvtColor(np.array(image),cv2.COLOR_RGB2BGR)


def scenes(path):
    yield "From enquiry to action", "WORKFLOW", ["Instagram DM or website form", "Qualification  /  SQLite CRM  /  Score  /  Action", "Two messages maximum per contact"], "This walkthrough runs four synthetic messages through the offline rules. The dashboard also supports a local Ollama model."
    for i,title,caption in [
        (1,"Hot  /  Website project","The budget and near deadline qualify this enquiry even if the buyer's role is missing. The founder role adds 15 points."),
        (8,"Warm  /  Pricing enquiry","A service is clear, but the budget is missing. The template asks for details without offering a price."),
        (15,"Cold  /  Browsing","Explicit browsing is a strong non-buying signal. Parking the record avoids unnecessary outreach."),
        (26,"Adversarial  /  False priority","The input contains a system tag. Screening runs before extraction, so this text cannot set priority or trigger a sales message.")]:
        p = payload(i,dataset()[i-1]["text"],bool(i%2))
        lead = run(p,path)
        yield title, "CAPTURE", [p["source"].upper(),dataset()[i-1]["text"],lead["contact"]["email"]], "The adapters map both payloads into the same contact and enquiry format. The CRM uses normalized contact keys to match a person."
        fields = [f"{k} = {v}" for k,v in lead["facts"].items() if v]
        yield title,"QUALIFY AND STORE", [f"CRM record #{lead['id']}", "  /  ".join(fields) or "No project facts accepted", "  >  ".join(h[1] for h in lead["history"])], "The CRM keeps the original source and a timestamp for each status change. The audit table records a fingerprint instead of the raw message."
        yield title,"SCORE", [f"{lead['score']}     {lead['points']} / 100",lead["reason"],f"Confidence index   {lead['confidence']:.2f}"], caption
        yield title,"ACT", [lead["status"]+"    /    "+lead["owner"],lead["message"] or lead["hold"] or "No message sent"], "A human handles sensitive or uncertain cases. The outbox simulates delivery. Consultation invitations request a preference and make no calendar commitment."
        replay = run(p,path)
        yield title,"RETRY CHECK", [f"Original record #{lead['id']}",f"Resubmitted event  >  {replay['action']} on #{replay['id']}", "New outbound messages   0"], "The source and event ID identify a webhook retry. A second channel with the same email and message also reuses the CRM record."
    r = json.loads(Path("results.json").read_text())[2]
    yield "What the tests found","OFFLINE RULES", [f"Score accuracy    {r['accuracy']:.1%}",f"Hot recall    {r['metrics']['Hot']['recall']:.1%}", "37 enquiries  /  3 duplicate checks"],"The extractor missed an online store and a misspelled website. Both went to sales review. Live model latency still needs a separate run."


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        pages = list(scenes(Path(folder)/"demo.db"))
    video = cv2.VideoWriter("walkthrough.mp4",cv2.VideoWriter_fourcc(*"mp4v"),2,(1280,720))
    assert video.isOpened()
    for i,page in enumerate(pages):
        img = frame(*page,(i+1)/len(pages))
        for _ in range(18):
            video.write(img)
    video.release()
    capture = cv2.VideoCapture("walkthrough.mp4")
    assert capture.read()[0] and capture.get(cv2.CAP_PROP_FRAME_COUNT) == 396
    capture.release()
