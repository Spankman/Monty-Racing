"""Side branch only: one round of the ticker on public feeds."""
import news_ticker as n
f = n.Feeds()
for tag, c, items in n.sections(f): print('RESULT', tag, items())
