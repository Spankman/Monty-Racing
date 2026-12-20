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
EARLIEST=515  # 08:35 AEST, after morning capture and watchdog.
FINGERPRINT="9B4CC33D47009BACB62D6FA4B5761C6A0F96FFFBB4761B680F314E1AC19E4083"
PACKET=b"Monty synthetic recovery confirmation v1\n"


def gate(env,now,platform):
    try:
        first=int(env.get("MONTY_ASTRA_WINDOW_START",""))
        last=int(env.get("MONTY_ASTRA_WINDOW_END",""))
    except ValueError:
        return False
    return (platform=="win32" and now.tzinfo is not None
        and now.astimezone(ZONE).date()==DAY
        and EARLIEST<=first<=last<=1439 and last-first<=4
        and first<=now.astimezone(ZONE).hour*60+now.astimezone(ZONE).minute<=last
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


def candidates(env):
    """Bounded standard installed locations, never the checkout or arbitrary PATH."""
    from pathlib import PureWindowsPath
    result=[]
    for name in ("ProgramW6432","ProgramFiles","ProgramFiles(x86)","LOCALAPPDATA"):
        value=env.get(name,"")
        if not value:
            continue
        base=PureWindowsPath(value)
        if not base.is_absolute() or ".." in base.parts:
            continue
        if name=="LOCALAPPDATA":
            roots=[(base/"Programs"/"Git",("usr/bin/openssl.exe","mingw64/bin/openssl.exe","mingw32/bin/openssl.exe"))]
        else:
            roots=[(base/"Git",("usr/bin/openssl.exe","mingw64/bin/openssl.exe","mingw32/bin/openssl.exe")),
                   (base/"OpenSSL-Win64",("bin/openssl.exe",)),
                   (base/"OpenSSL-Win32",("bin/openssl.exe",)),
                   (base/"OpenSSL",("bin/openssl.exe",))]
        for root, children in roots:
            for child in children:
                item=(root,root/child)
                if item not in result:
                    result.append(item)
    return result


def discover_openssl(env):
    for root,path in candidates(env):
        try:
            base=Path(root).resolve(strict=True)
            exe=Path(path).resolve(strict=True)
            if base!=Path(root) or exe!=Path(path) or not exe.is_file() or not exe.is_relative_to(base):
                continue
            # No checkout-relative, PATH, drive scan, installation or global mutation.
            version=openssl(exe,["version"],None,env,timeout=3)
            if re.match(rb"OpenSSL (?:1[.]1[.]|[3-9][.])",version):
                return exe
        except (OSError,subprocess.SubprocessError,ValueError):
            continue
    return None


def openssl(exe,args,data,env,timeout=15):
    return subprocess.run([str(exe),*args],input=data,capture_output=True,
                          env=env,timeout=timeout,check=True).stdout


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
    # Remove credentials from process environment before any helper subprocess.
    encrypted_key=env.pop("MONTY_RECOVERY_KEY")
    passphrase=env.pop("MONTY_RECOVERY_PASSPHRASE")
    public_env=dict(env)
    decrypt_env=dict(public_env,MONTY_RECOVERY_PASSPHRASE=passphrase)
    stage="OPENSSL_DISCOVERY"
    root=None
    created=False
    sid=None
    result="BLOCKED: UNKNOWN"
    try:
        exe=discover_openssl(public_env)
        if exe is None:
            return "BLOCKED: OPENSSL_NOT_DISCOVERED"
        print("EXISTING_OPENSSL_VERIFIED",flush=True)
        stage="PUBLIC_CERTIFICATE"
        cert=Path("operations/evidence/recipient-public.pem").resolve(strict=True)
        if not fingerprint_match(openssl(exe,["x509","-in",str(cert),"-noout","-fingerprint","-sha256"],None,public_env)):
            return "BLOCKED: PUBLIC_CERTIFICATE_FINGERPRINT"
        stage="SYNTHETIC_ENCRYPT"
        ciphertext=openssl(exe,["cms","-encrypt","-binary","-aes-256-cbc","-outform","DER",str(cert)],PACKET,public_env)
        stage="PROTECTED_DIRECTORY"
        from research.astra_place_windows_native import new_restricted,verified_acl,current_sid
        root=Path(env["RUNNER_TEMP"]).resolve(strict=True)/("monty-key-canary-"+env["GITHUB_RUN_ID"])
        sid=current_sid()
        new_restricted(root,sid)
        created=True
        stage="PROTECTED_KEY_FILE"
        key=root/"encrypted-key.pem"
        with key.open("xb") as f:
            f.write(encrypted_key.strip().encode("ascii")+b"\n")
        stage="SYNTHETIC_DECRYPT"
        actual=openssl(exe,["cms","-decrypt","-binary","-inform","DER","-inkey",str(key),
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
            RUNNER_NAME="test",MONTY_ASTRA_EXPECTED_RUNNER="test",MONTY_ASTRA_KEY_CANARY="on",GITHUB_RUN_ID="1",
            MONTY_ASTRA_WINDOW_START="515",MONTY_ASTRA_WINDOW_END="519")
        now=datetime(2026,12,21,8,36,tzinfo=ZONE)
        self.assertTrue(gate(e,now,"win32"))
        self.assertFalse(gate(e,datetime(2026,12,21,8,40,tzinfo=ZONE),"win32"))
        self.assertFalse(gate(e,now,"linux"))
        self.assertFalse(gate(dict(e,RUNNER_NAME="other"),now,"win32"))
        self.assertFalse(gate(dict(e,MONTY_ASTRA_WINDOW_START="514"),now,"win32"))
        self.assertFalse(gate(dict(e,MONTY_ASTRA_WINDOW_END="520"),now,"win32"))
    def test_candidates(self):
        from pathlib import PureWindowsPath as P
        paths=candidates({"ProgramFiles":r"C:\Program Files","LOCALAPPDATA":r"C:\Users\Owner\AppData\Local","ProgramFiles(x86)":"relative"})
        self.assertIn((P(r"C:\Program Files\Git"),P(r"C:\Program Files\Git\usr\bin\openssl.exe")),paths)
        self.assertIn((P(r"C:\Users\Owner\AppData\Local\Programs\Git"),P(r"C:\Users\Owner\AppData\Local\Programs\Git\mingw64\bin\openssl.exe")),paths)
        self.assertTrue(all(p.is_absolute() and p.is_relative_to(root) for root,p in paths))



if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:
        unittest.main(argv=[sys.argv[0]])
    elif len(sys.argv)==1:
        status=run()
        print(status)
        raise SystemExit(0 if status=="RECOVERY_CANARY_MATCH" else 1)
    else:
        raise SystemExit(1)
