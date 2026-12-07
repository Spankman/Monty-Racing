import ctypes as c
import sys
from pathlib import Path
lib=c.CDLL('libarchive.so.13')
for n,typ,args in [
 ('archive_read_new',c.c_void_p,[]),('archive_read_support_filter_all',c.c_int,[c.c_void_p]),
 ('archive_read_support_format_all',c.c_int,[c.c_void_p]),('archive_read_open_filename',c.c_int,[c.c_void_p,c.c_char_p,c.c_size_t]),
 ('archive_read_next_header',c.c_int,[c.c_void_p,c.POINTER(c.c_void_p)]),('archive_entry_pathname',c.c_char_p,[c.c_void_p]),
 ('archive_read_data',c.c_ssize_t,[c.c_void_p,c.c_void_p,c.c_size_t]),('archive_read_free',c.c_int,[c.c_void_p])]:
 f=getattr(lib,n);f.restype=typ;f.argtypes=args
p=Path(sys.argv[1]); a=lib.archive_read_new()
lib.archive_read_support_filter_all(a);lib.archive_read_support_format_all(a)
assert lib.archive_read_open_filename(a,str(p).encode(),65536)==0
e=c.c_void_p(); b=c.create_string_buffer(65536)
while lib.archive_read_next_header(a,c.byref(e))==0:
 name=Path(lib.archive_entry_pathname(e).decode()).name
 if not name.lower().endswith(('.csv','.json','.xlsx','.parquet')):continue
 print(name)
 with (p.parent/('old_'+name)).open('wb') as f:
  while (n:=lib.archive_read_data(a,b,len(b)))>0:f.write(b.raw[:n])
  assert n==0
lib.archive_read_free(a)
