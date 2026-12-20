"""Local company exercise for an authorised K7 0.50 operator. No network listener."""
from pathlib import Path
import argparse
import csv
import hashlib
import os
import re
import sqlite3
import sys
from contextlib import closing, nullcontext

ROOT = Path(__file__).resolve().parent
TRIAL = ROOT / "test-company"
DB = TRIAL / "existing.sqlite"
ACCOUNTS = tuple(f"C-{n:03}" for n in range(1,11))


def prepare(mode):
    rows = list(csv.reader((ROOT / "existing.csv").read_text(encoding="utf8").splitlines()))
    if rows[0] != ["customer_id","plan","branch"] or [r[0] for r in rows[1:]] != list(ACCOUNTS):
        sys.exit("Use the original fictional existing.csv from the test project.")
    TRIAL.mkdir(mode=0o700)
    if mode == "existing":
        with closing(sqlite3.connect(DB)) as conn, conn:
            conn.execute("CREATE TABLE customers(customer_id TEXT PRIMARY KEY,plan TEXT,branch TEXT)")
            conn.executemany("INSERT INTO customers VALUES(?,?,?)",rows[1:])
    with (TRIAL/"mode").open("x", encoding="ascii") as marker:
        marker.write(mode)
    print("Prepared a separate fictional trial. Run enrol C-001 once.")


def apply(a):
    import aonline
    mode=(TRIAL/"mode").read_text(encoding="ascii")
    if mode not in ("direct","existing") or DB.exists() != (mode=="existing"):
        sys.exit("Check the original trial and mode. Do not reset or switch stores.")
    store=closing(sqlite3.connect(DB.as_uri()+"?mode=rw",uri=True)) if mode=="existing" else nullcontext(None)
    folder=TRIAL/a.account
    with store as conn:
        if conn is not None:
            if not conn.execute("SELECT 1 FROM customers WHERE customer_id=?", (a.account,)).fetchone():
                sys.exit("Account missing from the sample company.")
        try:
            # Fixed test IDs only. A real backend must obtain identity from its own signed-in session.
            member=aonline.account("test-project/"+a.account,conn,driver="sqlite")
            if a.command=="enrol":
                folder.mkdir(mode=0o700)
                name=folder/"first.html"
                data=member.first_setup()
            elif a.command=="export":
                name=folder/a.filename
                if name.parent !=folder or not name.name.endswith(".vdb"):
                    sys.exit("Choose a new .vdb filename without a path.")
                data=member.export()
            else:
                src=Path(a.share)
                if not folder.is_dir() or src.is_symlink() or src.suffix.lower()!=".vdb" or not 0<src.stat().st_size<=2**20:
                    sys.exit("Use a K7 share for this trial account.")
                data=src.read_bytes()
                if hashlib.sha256(data).hexdigest()!=a.fingerprint.lower():
                    sys.exit("Fingerprint mismatch. Stop.")
                if a.command=="link":
                    receipt=member.register(data,fingerprint=a.fingerprint.lower())
                else:
                    receipt=member.update(data,fingerprint=a.fingerprint.lower(),previous_revision=a.previous)
                if conn is not None:conn.commit()
                print("Accepted. Record the K7 receipt privately.",receipt)
                return
            if isinstance(data,str):data=data.encode()
            with name.open("xb") as out:
                out.write(data)
                out.flush()
                os.fsync(out.fileno())
            if conn is not None:conn.commit()
            print(name.relative_to(TRIAL),"SHA-256",hashlib.sha256(data).hexdigest())
        except BaseException:
            if conn is not None:conn.rollback()
            raise


def k7_revision(value):
    """Preserve the opaque K7 0.50 revision, including leading zeroes."""
    if re.fullmatch(r"[0-9a-f]{32}", value) is None:
        raise argparse.ArgumentTypeError("Use the previous K7 .vdb rev (32 lowercase hex characters).")
    return value


def main():
    if os.name=="posix":os.umask(0o077)
    cli=argparse.ArgumentParser(description=__doc__)
    commands=cli.add_subparsers(dest="command",required=True)
    commands.add_parser("prepare").add_argument("mode",choices=["direct","existing"])
    for action in ("enrol","link","export","update"):
        part=commands.add_parser(action)
        part.add_argument("account",choices=ACCOUNTS)
        if action in ("link","update"):
            part.add_argument("share")
            part.add_argument("fingerprint")
        if action=="update":part.add_argument("previous",type=k7_revision)
        if action=="export":part.add_argument("filename")
    args=cli.parse_args()
    if not (ROOT/"aonline.py").is_file() or not (ROOT/"start.py").is_file():
        sys.exit("Use a separate activated K7 trial folder. Read the guide first.")
    try:
        if args.command=="prepare":prepare(args.mode)
        else:apply(args)
    except FileExistsError:
        sys.exit("Already exists. Keep the original setup. Do not re-enrol.")
    except Exception as err:
        sys.exit(f"Stopped ({type(err).__name__}). Check the original installation and latest receipt privately. Never reset it to retry.")


if __name__=="__main__":
    main()
