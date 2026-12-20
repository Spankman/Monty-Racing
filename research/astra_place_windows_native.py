"""Native Windows ACL preparation for a bounded owner-local source diagnostic.

No PowerShell and no changes to existing directory or system permissions.
Only new run-owned directories are restricted. No data/credentials in logs.
"""
import csv
import ctypes
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest
from datetime import datetime

from research.astra_place_runner_gate import gate, ZONE

SYSTEM = "S-1-5-18"
FULL = 0x1F01FF
PROTECTED = 0x1000
REPARSE = 0x400


def acl_shape(owner, expected, control, aces):
    """Reject inherited/extra/denied/partial entries. Pure shape test."""
    allowed = {expected, SYSTEM}
    return (owner == expected and bool(control & PROTECTED)
            and len(aces) == len(allowed)
            and {a[0] for a in aces} == allowed
            and all(t == 0 and flags == 3 and mask == FULL
                    for _, t, flags, mask in aces))


def current_sid():
    proc = subprocess.run(["whoami","/user","/fo","csv","/nh"],
                          capture_output=True, text=True, check=True)
    rows = list(csv.reader(proc.stdout.splitlines()))
    if len(rows)!=1 or len(rows[0])!=2:
        raise ValueError("SID_SCHEMA")
    sid = rows[0][1].strip()
    if not re.fullmatch(r"S-1-(?:[0-9]+-)*[0-9]+",sid):
        raise ValueError("SID_SCHEMA")
    return sid


def acl_info(path):
    """Win32 native descriptor query; no shell policy change."""
    from ctypes import wintypes as w
    ad = ctypes.WinDLL("advapi32",use_last_error=True)
    kernel = ctypes.WinDLL("kernel32",use_last_error=True)
    void=ctypes.c_void_p
    dp=ctypes.POINTER(void)
    ad.GetNamedSecurityInfoW.argtypes=[w.LPWSTR,w.DWORD,w.DWORD,dp,dp,dp,dp,dp]
    ad.GetNamedSecurityInfoW.restype=w.DWORD
    ad.GetSecurityDescriptorControl.argtypes=[void,ctypes.POINTER(w.WORD),ctypes.POINTER(w.DWORD)]
    ad.GetSecurityDescriptorControl.restype=w.BOOL
    ad.GetAclInformation.argtypes=[void,void,w.DWORD,w.DWORD]
    ad.GetAclInformation.restype=w.BOOL
    ad.GetAce.argtypes=[void,w.DWORD,dp]
    ad.GetAce.restype=w.BOOL
    ad.ConvertSidToStringSidW.argtypes=[void,ctypes.POINTER(w.LPWSTR)]
    ad.ConvertSidToStringSidW.restype=w.BOOL
    kernel.LocalFree.argtypes=[void]
    kernel.LocalFree.restype=void
    class Size(ctypes.Structure):
        _fields_=[("count",w.DWORD),("used",w.DWORD),("free",w.DWORD)]
    def sid_text(ptr):
        value=w.LPWSTR()
        if not ad.ConvertSidToStringSidW(ptr,ctypes.byref(value)):
            raise ValueError("SID_CONVERSION")
        try:
            return value.value
        finally:
            kernel.LocalFree(ctypes.cast(value,void))
    owner,dacl,sd=void(),void(),void()
    status=ad.GetNamedSecurityInfoW(str(path),1,5,ctypes.byref(owner),None,
                                   ctypes.byref(dacl),None,ctypes.byref(sd))
    if status or not owner.value or not dacl.value or not sd.value:
        if sd.value: kernel.LocalFree(sd)
        raise ValueError("ACL_QUERY")
    try:
        control,revision=w.WORD(),w.DWORD()
        if not ad.GetSecurityDescriptorControl(sd,ctypes.byref(control),ctypes.byref(revision)):
            raise ValueError("ACL_CONTROL")
        size=Size()
        if not ad.GetAclInformation(dacl,ctypes.byref(size),ctypes.sizeof(size),2):
            raise ValueError("ACL_SIZE")
        if not 1<=size.count<=2:
            raise ValueError("ACL_COUNT")
        aces=[]
        for i in range(size.count):
            ptr=void()
            if not ad.GetAce(dacl,i,ctypes.byref(ptr)) or not ptr.value:
                raise ValueError("ACL_ACE")
            header=ctypes.string_at(ptr,8)
            atype,flags,ace_size=header[0],header[1],int.from_bytes(header[2:4],"little")
            if atype!=0 or ace_size<16:
                raise ValueError("ACL_ACE_TYPE")
            aces.append((sid_text(void(ptr.value+8)),atype,flags,int.from_bytes(header[4:8],"little")))
        return sid_text(owner),control.value,aces
    finally:
        kernel.LocalFree(sd)


def non_reparse(path):
    return (path.is_dir() and path.resolve()==path
            and not getattr(path.lstat(),"st_file_attributes",0)&REPARSE)


def verified_acl(path,sid):
    if not non_reparse(path):
        raise ValueError("REPARSE_OR_PATH")
    owner,control,aces=acl_info(path)
    if not acl_shape(owner,sid,control,aces):
        raise ValueError("ACL_NOT_EXACT")


def new_restricted(path,sid):
    # No existing file or directory is modified. Empty directory before ACL.
    path.mkdir(exist_ok=False)
    try:
        if not non_reparse(path):
            raise ValueError("NEW_PATH")
        grants=[f"*{x}:(OI)(CI)F" for x in sorted({sid,SYSTEM})]
        subprocess.run(["icacls",str(path),"/inheritance:r","/grant:r",*grants],
                       capture_output=True,check=True)
        subprocess.run(["icacls",str(path),"/setowner","*"+sid],
                       capture_output=True,check=True)
        verified_acl(path,sid)
    except Exception:
        # Only the newly created, still-empty directory; never recurse.
        path.rmdir()
        raise


def roots(env):
    rid=env.get("GITHUB_RUN_ID","")
    if not re.fullmatch(r"[0-9]+",rid):
        raise ValueError("RUN_ID")
    ws=Path(env["GITHUB_WORKSPACE"]).resolve(strict=True)
    root=ws/("astra-preflight-"+rid)
    if env.get("PILOT_ROOT")!=root.name:
        raise ValueError("ROOT_MISMATCH")
    return root


def authorized(env):
    return gate(dict(env,MONTY_ASTRA_LOCAL_ACL_VERIFIED="on",
                     MONTY_ASTRA_OWNER_LOCAL="on"),datetime.now(ZONE),sys.platform)


def prepare():
    env=os.environ
    if not authorized(env): raise ValueError("WINDOW")
    root=roots(env)
    new_restricted(root,current_sid())
    try:
        with open(env["GITHUB_ENV"],"a",encoding="utf-8") as f:
            f.write("MONTY_ASTRA_CREATED_ROOT="+root.name+"\n")
    except Exception:
        root.rmdir()
        raise


def process():
    env=os.environ
    if not authorized(env): raise ValueError("WINDOW")
    root=roots(env)
    if env.get("MONTY_ASTRA_CREATED_ROOT")!=root.name:
        raise ValueError("OWNERSHIP_MARKER")
    sid=current_sid()
    verified_acl(root,sid)
    parent=Path(env["LOCALAPPDATA"])/"MontyAstraPrivate"
    if parent.exists():
        verified_acl(parent,sid)   # Never modify pre-existing permissions.
    else:
        new_restricted(parent,sid)
    report=parent/env["GITHUB_RUN_ID"]
    new_restricted(report,sid)
    key_temp=report/"key-temp"
    new_restricted(key_temp,sid)
    try:
        child=dict(env,TMP=str(key_temp),TEMP=str(key_temp),TMPDIR=str(key_temp),
                   MONTY_ASTRA_OWNER_LOCAL="on",MONTY_ASTRA_LOCAL_ACL_VERIFIED="on")
        result=subprocess.run([sys.executable,"-m","research.astra_place_runner_gate",str(root)],
                              env=child,capture_output=True,text=True)
        if result.returncode or result.stdout.strip()!="SOURCE_DIAGNOSTIC_COMPLETE_NO_ACQUISITION":
            raise ValueError("SOURCE_DIAGNOSTIC_BLOCKED")
        print("SOURCE_DIAGNOSTIC_COMPLETE_NO_ACQUISITION")
    finally:
        verified_acl(key_temp,sid)
        shutil.rmtree(key_temp)


def cleanup():
    env=os.environ
    root=roots(env)
    if env.get("MONTY_ASTRA_CREATED_ROOT")!=root.name:
        print("CLEANUP_SKIPPED_NO_OWNED_ROOT")
        return
    if root.exists():
        verified_acl(root,current_sid())
        shutil.rmtree(root)
    print("SOURCE_CHECKOUT_CLEANUP_COMPLETE")


def main():
    if sys.platform!="win32" or len(sys.argv)!=2 or sys.argv[1] not in ("prepare","process","cleanup"):
        print("BLOCKED: NATIVE_WINDOWS_GUARD")
        return 1
    action=sys.argv[1]
    try:
        {"prepare":prepare,"process":process,"cleanup":cleanup}[action]()
        if action=="prepare": print("PRIVATE_SOURCE_ROOT_READY")
        return 0
    except Exception:
        print("BLOCKED: NATIVE_"+action.upper())
        return 1


class Tests(unittest.TestCase):
    def test_exact_acl(self):
        sid="S-1-5-21-123"
        good=[(sid,0,3,FULL),(SYSTEM,0,3,FULL)]
        self.assertTrue(acl_shape(sid,sid,PROTECTED,good))
        for bad in (good+[(sid,0,3,FULL)],[(sid,0,19,FULL),good[1]],
                    [(sid,1,3,FULL),good[1]],[(sid,0,3,1),good[1]],
                    [good[0],("S-1-1-0",0,3,FULL)]):
            self.assertFalse(acl_shape(sid,sid,PROTECTED,bad))
        self.assertFalse(acl_shape(sid,sid,0,good))
        self.assertFalse(acl_shape(SYSTEM,sid,PROTECTED,good))
    def test_system_owner(self):
        self.assertTrue(acl_shape(SYSTEM,SYSTEM,PROTECTED,[(SYSTEM,0,3,FULL)]))
    def test_root_guard(self):
        with self.assertRaises(ValueError):
            roots({"GITHUB_RUN_ID":"../bad"})
        with self.assertRaises(ValueError):
            roots({"GITHUB_RUN_ID":"1","GITHUB_WORKSPACE":str(Path.cwd()),"PILOT_ROOT":"wrong"})


if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:
        unittest.main(argv=[sys.argv[0]])
    else:
        raise SystemExit(main())
