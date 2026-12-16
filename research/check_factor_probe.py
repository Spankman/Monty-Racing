from factor_probe import parse, linked, html, SAMPLES

assert all(len(set(v)) == 3 for v in SAMPLES.values())
def table(head, row):
    return ("<table><tr><th>"+"</th><th>".join(head.split())+"</th></tr><tr><td>"+"</td><td>".join(row.split("|"))+"</td></tr></table>").encode()
s = parse("speed",table("Tab Horse BP AES AFS WT","1|A B (AU) - C (NZ)|4|-|15.8|54"))
assert len(s)==1 and s[0]["pedigree_pair"] and s[0]["afs"] and not s[0]["aes"]
s = parse("splits",table("Race Horse 800m 200m","R1|A|0:47.02 4th|–"))
assert s[0]["800m_ordinal"] and not s[0]["200m"]
for key,txt,field in [("gear","Gear Changes Blinkers OFF AGAIN","off"),("qld","raced wide","wide"),("guide","a2.5","claim_marker")]:
    s=parse(key,("<p>"+txt+" x"*100+"</p>").encode())[0]
    assert s[field]
    if key=="gear":
        assert not s["reapplied"]
assert len(linked(html.fromstring('<a href="/RacingFile.ashx?path=%2FSectional%2F20261210_T.pdf">PDF</a>'),"sectional"))==1
print("Synthetic parser checks passed")
