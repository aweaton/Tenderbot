import os
import sys
from dotenv import load_dotenv
from parser import load_eml_folder
from db import Database
from classifier import classify_email_record
from config import Config

def main():
    load_dotenv()
    cfg = Config()

    # Prompt for input folder if not set
    if not cfg.input_folder:
        p = input("EML folder path: ").strip()
        while not os.path.isdir(p):
            p = input("Invalid—try again: ").strip()
        cfg.input_folder = p

    # Prompt for DB if not set
    if not cfg.db_path:
        p = input("DB file path (will create): ").strip()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        cfg.db_path = p

    cfg.save()
    db = Database(cfg.db_path)

    emails = load_eml_folder(cfg.input_folder)
    print(f"Found {len(emails)} emails.")
    new = []
    for e in emails:
        db.insert_email(e)
        rec = db.get_email_by_message_id(e['message_id'])
        if rec and rec.get('decision') is None:
            new.append(e)

    print(f"Classifying {len(new)} new emails…")
    for e in new:
        try:
            classify_email_record(e, db)
        except Exception as ex:
            print("Error:", ex)

    print("Done.")
    db.close()

if __name__ == '__main__':
    main()
