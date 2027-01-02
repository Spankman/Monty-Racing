"""Side branch only: one round of the ticker on public feeds."""
import news_ticker as n
for tag, c, items in n.sections(n.Feeds()): print("RESULT", tag, items())
