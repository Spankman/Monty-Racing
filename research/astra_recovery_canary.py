"""Owner-authorized synthetic recovery canary. Only a public certificate and
synthetic bytes enter OpenSSL. Never reads a racing archive or emits credentials.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest
from datetime import datetime, date, timezone, timedelta

ZONE=timezone(timedelta(hours=10))
DAY=date(2026,12,21)
FIRST,LAST=470,475  # 07:50–07:55, before protected morning capture.
FINGERPRINT="9B4CC33D47009BACB62D6FA4B5761C6A0F96FFFBB4761B680F314E1AC19E4083"
PACKET=b"Monty synthetic recovery confirmation v1\n"


def gate(env,now,platform):
    return (platform=="win32" and now.tzinfo is not None
        and now.astimezone(ZONE).date()==DAY
        and FIRST<=now.astimezone(ZONE).hour*60+now.astimezone(ZONE).minute<=LAST
        and env.get("GITHUB_ACTIONS")=="true"
        and env.get("GITHUB_REPOSITORY")=="Spankman/Monty-Private-Archive"
        and env.get("GITHUB_RUN_ATTEMPT")=="1"
        and env.get("RUNNER_OS")=="Windows"
        and env.get("RUNNER_ENVIRONMENT")=="self-hosted"
        and bool(env.get("MONTY_ASTRA_EXPECTED_RUNNER"))
        and env.get("RUNNER_NAME")==env.get("MONTY_ASTRA_EXPECTED_RUNNER")
        and env.get("MONTY_ASTRA_KEY_CANARY")=="on"
        and bool(re.fullmatch(r"[0-9]+",env.get("GITHUB_RUN_ID",""))))


def fingerprint_match(stdout):
    try:
        line=stdout.decode("ascii").strip()
        _,value=line.split("=",1)
        return value.replace(":","").upper()==FINGERPRINT
    except (ValueError,UnicodeError):
        return False


def openssl(args,data,env):
    return subprocess.run(["openssl",*args],input=data,capture_output=True,
                          env=env,timeout=20,check=True).stdout


def run():
    env=os.environ
    if not gate(env,datetime.now(ZONE),sys.platform):
        return "BLOCKED: CANARY_WINDOW_OR_RUNNER"
    if not env.get("MONTY_RECOVERY_KEY"):
        return "BLOCKED: RECOVERY_KEY_MISSING"
    if not env.get("MONTY_RECOVERY_PASSPHRASE"):
        return "BLOCKED: RECOVERY_PASSPHRASE_MISSING"
    if not env["MONTY_RECOVERY_KEY"].strip().startswith("-----BEGIN ENCRYPTED PRIVATE KEY-----"):
        return "BLOCKED: ENCRYPTED_PEM_FORMAT"
    public_env=dict(env)
    public_env.pop("MONTY_RECOVERY_KEY",None)
    public_env.pop("MONTY_RECOVERY_PASSPHRASE",None)
    decrypt_env=dict(public_env,MONTY_RECOVERY_PASSPHRASE=env["MONTY_RECOVERY_PASSPHRASE"])
    stage="PUBLIC_CERTIFICATE"
    root=None
    created=False
    sid=None
    result="BLOCKED: UNKNOWN"
    try:
        cert=Path("operations/evidence/recipient-public.pem").resolve(strict=True)
        if not fingerprint_match(openssl(["x509","-in",str(cert),"-noout","-fingerprint","-sha256"],None,public_env)):
            return "BLOCKED: PUBLIC_CERTIFICATE_FINGERPRINT"
        stage="SYNTHETIC_ENCRYPT"
        ciphertext=openssl(["cms","-encrypt","-binary","-aes-256-cbc","-outform","DER",str(cert)],PACKET,public_env)
        stage="PROTECTED_DIRECTORY"
        from research.astra_place_windows_native import new_restricted,verified_acl,current_sid
        root=Path(env["RUNNER_TEMP"]).resolve(strict=True)/("monty-key-canary-"+env["GITHUB_RUN_ID"])
        sid=current_sid()
        new_restricted(root,sid)
        created=True
        stage="PROTECTED_KEY_FILE"
        key=root/"encrypted-key.pem"
        with key.open("xb") as f:
            f.write(env["MONTY_RECOVERY_KEY"].strip().encode("ascii")+b"\n")
        stage="SYNTHETIC_DECRYPT"
        actual=openssl(["cms","-decrypt","-binary","-inform","DER","-inkey",str(key),
                        "-passin","env:MONTY_RECOVERY_PASSPHRASE"],ciphertext,decrypt_env)
        result="RECOVERY_CANARY_MATCH" if actual==PACKET else "BLOCKED: SYNTHETIC_BYTES_MISMATCH"
    except Exception:
        result="BLOCKED: "+stage
    finally:
        if created:
            try:
                verified_acl(root,sid)
                shutil.rmtree(root)
            except Exception:
                result="BLOCKED: PROTECTED_CLEANUP"
    return result


class Tests(unittest.TestCase):
    def test_fingerprint(self):
        self.assertTrue(fingerprint_match(("sha256 Fingerprint="+FINGERPRINT).encode()))
        self.assertFalse(fingerprint_match(b"sha256 Fingerprint=bad"))
        self.assertFalse(fingerprint_match(b"invalid"))
    def test_gate(self):
        e=dict(GITHUB_ACTIONS="true",GITHUB_REPOSITORY="Spankman/Monty-Private-Archive",
            GITHUB_RUN_ATTEMPT="1",RUNNER_OS="Windows",RUNNER_ENVIRONMENT="self-hosted",
            RUNNER_NAME="test",MONTY_ASTRA_EXPECTED_RUNNER="test",MONTY_ASTRA_KEY_CANARY="on",GITHUB_RUN_ID="1")
        now=datetime(2026,12,21,7,52,tzinfo=ZONE)
        self.assertTrue(gate(e,now,"win32"))
        self.assertFalse(gate(e,datetime(2026,12,21,7,56,tzinfo=ZONE),"win32"))
        self.assertFalse(gate(e,now,"linux"))
        self.assertFalse(gate(dict(e,RUNNER_NAME="other"),now,"win32"))


if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:
        unittest.main(argv=[sys.argv[0]])
    elif len(sys.argv)==1:
        status=run()
        print(status)
        raise SystemExit(0 if status=="RECOVERY_CANARY_MATCH" else 1)
    else:
        raise SystemExit(1)
