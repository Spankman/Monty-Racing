"""One-off (owner OK 1 Jan 2027): save today's colours to the private archive so the silks can be built on real data."""
from datetime import datetime, timedelta, timezone
from operations import silks
from operations.private_delivery import Sink
day = datetime.now(timezone(timedelta(hours=10))).date().isoformat()
print('result: races', silks.prepare(day, Sink()), 'runners', sum(map(len, silks.CARD.values())), 'sample keys', sorted(silks.CARD)[:3])
