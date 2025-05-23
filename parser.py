import os
import sys
import re
import html
from typing import List, Dict, Optional
from mailparser import parse_from_file

def strip_html(html_content: str) -> str:
    """
    Strip HTML tags and unescape entities to plain text.
    """
    text = re.sub(r'<[^>]+>', '', html_content)
    return html.unescape(text)

def parse_eml_file(filepath: str) -> Optional[Dict]:
    """
    Parse a single .eml file into a dict with the fields our app expects.
    Returns None on failure or missing Message-ID.
    """
    try:
        mp = parse_from_file(filepath)
    except Exception as ex:
        print(f"[Tenderbot][ERROR] Failed to parse {filepath!r}: {ex}", file=sys.stderr)
        return None

    # Get Message-ID, trying both attribute and header variants
    mid = getattr(mp, "message_id", None)
    if not mid:
        for key, val in mp.headers.items():
            if key.lower() == "message-id":
                mid = val
                break

    if not mid:
        print(f"[Tenderbot][WARN] No Message-ID in {filepath!r}; skipping", file=sys.stderr)
        return None

    # From address
    from_addr = ""
    if mp.from_:
        _, addr = mp.from_[0]
        from_addr = addr or ""

    subject = mp.subject or ""
    if mp.date is not None and hasattr(mp.date, "isoformat"):
        date_sent = mp.date.isoformat()
    else:
        date_sent = mp.date or ""

    # Prefer plain text body, fall back to stripped HTML
    if mp.text_plain:
        body_text = mp.text_plain[0]
    elif mp.text_html:
        body_text = strip_html(mp.text_html[0])
    else:
        body_text = ""

    return {
        "message_id": mid,
        "from_addr":  from_addr,
        "subject":    subject,
        "date_sent":  date_sent,
        "body_text":  body_text,   # for display in the GUI
        "body":       body_text,   # for classification logic
    }

def load_eml_folder(folder: str) -> List[Dict]:
    """
    Recursively walk `folder` for *.eml (case-insensitive),
    parse each, and return a list of record dicts.
    Emits a debug line to stderr showing how many found vs parsed.
    """
    emails = []
    total_found = 0

    for root, _, files in os.walk(folder):
        for fn in files:
            if fn.lower().endswith(".eml"):
                total_found += 1
                path = os.path.join(root, fn)
                rec = parse_eml_file(path)
                if rec:
                    # store the full absolute path so we never lose track of where it came from
                    rec["filename"] = os.path.abspath(path)
                    emails.append(rec)

    # Debug summary
    print(
        f"[Tenderbot] load_eml_folder: found {total_found} .eml files, "
        f"parsed {len(emails)} valid records.",
        file=sys.stderr
    )
    return emails
