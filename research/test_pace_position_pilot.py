import unittest
from datetime import date
from research.pace_position_pilot import extract,evaluate
class PilotTests(unittest.TestCase):
    def field(self, bad=False):
        h=''
        for i in range(1,4):
            ranks=[i, i, i]
            ss=''.join(f'<SectionSummary CumulatedDistance="{d}"><Rank>{r}</Rank><IntermediateTime Time="00:00:10.000"/></SectionSummary>' for d,r in zip((200,400,600),ranks))
            h+=f'<HorseSummary HorseCode="H{i}" Bib="{i}" DrawNumber="{i}"><Sections>{ss}</Sections></HorseSummary>'
        if bad:h=h.replace('HorseCode="H3"','HorseCode="H2"')
        return f'<RaceSummary EventDate="2022-10-29T00:00:00" RaceCode="R1"><Horses>{h}</Horses></RaceSummary>'.encode()
    def test_complete_and_duplicate(self):
        r=extract(self.field(),date(2022,10,29));self.assertEqual(r[1],200);self.assertEqual(len(r[2]),3)
        self.assertIsNone(extract(self.field(True),date(2022,10,29)))
    def test_prior_days_only(self):
        rows=[('A',0.,0.),('B',.5,.5),('C',1.,1.)]
        fields={date(2022,10,29):[('1',200,rows)],date(2022,10,30):[('2',200,rows)],date(2022,10,31):[('3',200,rows)]}
        x=evaluate(fields);self.assertEqual(x['one_prior_runners'],6);self.assertEqual(x['two_prior_runners'],3);self.assertEqual(x['complete_two_prior_fields'],1);self.assertEqual(x['two_prior_mae']['history'],0)
