import datetime as dt, email.utils, unittest
from collector import update as u
ID=next(iter(u.IDS))
OTHER=next(i for i in u.IDS if i!=ID)
NOW=int(dt.datetime(2026,12,26,12,tzinfo=u.UTC).timestamp())
def date(t): return email.utils.formatdate(t,usegmt=True)
def jumps(n=3): return [{'system_id':ID,'ship_jumps':n}]
def kills(n=1): return [{'system_id':ID,'npc_kills':10,'ship_kills':n,'pod_kills':2}]
def mail(i,t,typ=u.PALADIN,alliance=u.ALLIANCE,system=ID,npc=False):
    return {'killmail_id':i,'solar_system_id':system,'killmail_time':u.iso(t),
            'victim':{'alliance_id':alliance,'ship_type_id':typ},'zkb':{'npc':npc,'totalValue':10}}
class TestCollector(unittest.TestCase):
    def test_cached_hour_deduplicates_and_zero_for_omitted(self):
        state={}
        for offset in range(24):
            end=NOW-offset*u.HOUR
            for _ in range(2):
                u.ingest_hour(state,'jumps',jumps(),date(end),NOW)
                u.ingest_hour(state,'kills',kills(),date(end),NOW)
        r=u.rollup(state,NOW)
        self.assertEqual(r['hours'],{'jumps':24,'kills':24})
        self.assertEqual(r['last_complete']['systems'][str(ID)],{'jumps':72,'npc':240,'ships':24,'pods':48})
        self.assertEqual(r['last_complete']['systems'][str(OTHER)]['jumps'],0)
    def test_missing_hour_is_not_zero(self):
        state={}
        for offset in range(24):
            end=NOW-offset*u.HOUR
            u.ingest_hour(state,'jumps',jumps(),date(end),NOW)
            if offset!=5:u.ingest_hour(state,'kills',kills(),date(end),NOW)
        r=u.rollup(state,NOW)
        self.assertEqual(r['hours']['kills'],23)
        self.assertIsNone(r['last_complete'])
    def test_previous_complete_retained(self):
        state={}
        for offset in range(24):
            for kind,data in [('jumps',jumps()),('kills',kills())]:u.ingest_hour(state,kind,data,date(NOW-offset*u.HOUR),NOW)
        old=u.rollup(state,NOW)['last_complete']
        t=NOW+4*u.HOUR
        u.ingest_hour(state,'jumps',jumps(),date(t),t)
        u.ingest_hour(state,'kills',kills(),date(t),t)
        r=u.rollup(state,t)
        self.assertLess(r['hours']['jumps'],24)
        self.assertEqual(r['last_complete'],old)
    def test_invalid_esi(self):
        with self.assertRaises(ValueError):u.ingest_hour({},'jumps',[],date(NOW),NOW)
    def test_three_calendar_months(self):
        t=int(dt.datetime(2027,3,1,12,tzinfo=u.UTC).timestamp())
        self.assertEqual(u.months(t-30*u.DAY,t),[(2027,1),(2027,2),(2027,3)])
    def test_month_filters_dedup_weights_and_cutoff(self):
        t=NOW-600
        records=[mail(1,t),mail(2,t,28661,npc=True),mail(3,t,670),mail(4,t,alliance=1),mail(5,t,system=1),mail(6,NOW-100),mail(7,NOW-31*u.DAY)]
        calls=[]
        def fake(url):calls.append(url);return records,{}
        r=u.collect_month(NOW,fake,lambda t:None)
        self.assertEqual(len(calls),2)
        self.assertEqual(r['count'],3)
        s=r['systems'][str(ID)]
        self.assertEqual((s['paladin'],s['marauder'],s['npcOnly'],s['pressure']),(1,1,1,7.15))
        self.assertEqual(r['systems'][str(OTHER)]['month'],0)
        self.assertEqual(r['end'],NOW-300)
    def test_pagination(self):
        t=NOW-600
        def fake(url):
            if '/month/12/' not in url:return [],{}
            if '/page/1/' in url:return [mail(i,t) for i in range(200)],{}
            if '/page/2/' in url:return [mail(200,t)],{}
            raise AssertionError('unexpected page')
        self.assertEqual(u.collect_month(NOW,fake,lambda t:None)['count'],201)
    def test_bad_response_not_zero(self):
        with self.assertRaises(ValueError):u.collect_month(NOW,lambda url:({'error':'blocked'},{}),lambda t:None)
    def test_page_cap_not_complete(self):
        with self.assertRaisesRegex(ValueError,'page limit'):
            u.collect_month(NOW,lambda url:([mail(i,NOW-600) for i in range(200)],{}),lambda t:None)
if __name__=='__main__':unittest.main()
