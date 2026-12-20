"""Structure only. Count XML tag contexts, never character data, attributes or runner names."""
from collections import Counter
import gzip
import hashlib
import io
import json
from pathlib import Path
import zipfile
from xml.parsers import expat
from research.astra_recover import inventory, key

# Map tags to fixed public categories. No source strings are emitted.
def category(tag):
    tag=key(tag)
    for label,tokens in (
        ('section',('section','split','interval','intermediate','checkpoint','sector','callpoint','segment')),
        ('finish',('finish','result','placing')),
        ('runner',('runner','competitor','horse','participant','entrant','athlete','rider')),
        ('timing',('speed','timing','elapsed','duration','distance','time','metre','meter','point')),
        ('race',('race','event','heat','meeting'))):
        if any(t in tag for t in tokens):
            return label
    return 'other'


def structure(raw):
    parser=expat.ParserCreate(namespace_separator='}')
    def reject(*args):
        raise ValueError('unsafe xml')
    parser.StartDoctypeDeclHandler=reject
    parser.EntityDeclHandler=reject
    parser.ExternalEntityRefHandler=reject
    stack=[]
    c=Counter()
    def start(tag,attrs):
        if len(stack)>=100:
            reject()
        group=category(tag)
        if stack:
            stack[-1][1].add(group)
            if key(tag)=='rank':
                stack[-1][2]+=1
        stack.append([group,set(),0])
    def end(tag):
        group,children,n=stack.pop()
        if n:
            context='_'.join([x[0] for x in stack[-3:]]+[group])
            c['rank_nodes']+=n
            c['path_'+context]+=n
            c['rank_parents']+=1
            for label in ('section','timing','finish','runner'):
                if label in children:
                    c['sibling_'+label]+=n
            if group=='section' or any(x[0]=='section' for x in stack):
                c['under_section']+=n
            if group=='finish' or any(x[0]=='finish' for x in stack):
                c['under_finish']+=n
    parser.StartElementHandler=start
    parser.EndElementHandler=end
    parser.Parse(raw,True)
    c['xml_files']=1
    c['files_with_multiple_rank_nodes']=int(c['rank_nodes']>1)
    return c


def archive(raw):
    counts=Counter()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if len(z.infolist())>500 or sum(i.file_size for i in z.infolist())>32_000_000:
            raise ValueError('archive limit')
        for i in z.infolist():
            if i.is_dir() or not i.filename.lower().endswith('.xml'):
                continue
            try:
                counts.update(structure(z.read(i)))
            except (expat.ExpatError,ValueError,LookupError):
                counts['xml_rejected']+=1
    return counts


def run(root):
    jobs=inventory(root)
    counts=Counter()
    for day in sorted(jobs):
        for file,venue,size,digest in jobs[day]:
            with gzip.open(file,'rb') as stream:
                raw=stream.read(size+1)
            if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=digest:
                raise ValueError('integrity')
            counts['verified_files']+=1
            try:
                counts.update(archive(raw))
            except (zipfile.BadZipFile,RuntimeError,ValueError,NotImplementedError):
                counts['zip_rejected']+=1
    if counts['verified_files']!=31 or counts['rank_nodes']!=sum(v for k,v in counts.items() if k.startswith('path_')):
        raise ValueError('reconciliation')
    return counts


if __name__=='__main__':
    print(json.dumps(run(Path.cwd()/'rq'),sort_keys=True))
