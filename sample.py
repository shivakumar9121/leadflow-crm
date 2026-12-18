import csv
from pathlib import Path


def dataset():
    with Path(__file__).with_name("cases.psv").open(encoding="utf8") as file:
        return list(csv.DictReader(file, delimiter="|"))


def payload(i, text, instagram=False, person=None):
    contact = {"email": f"demo{person or i}@example.org"} if i != 22 else {}
    if instagram:
        return dict(source="instagram", id=str(i), sender=contact, message=text)
    return dict(source="website", id=str(i), form=dict(contact, enquiry=text))
