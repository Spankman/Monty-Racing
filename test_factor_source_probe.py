from research import factor_source_probe as p


def test_probe_records_reachability_and_hits_without_network():
    def fetch(url):
        if 'racingandsports.com/horse' in url:
            return 200, 'text/html', b'Sectional Times 600m 400m 200m'
        if url.endswith('.pdf'):
            return 200, 'application/pdf', b'%PDF-1.4'
        return 403, 'text/html', b''
    files, report = p.probe(fetch, delay=0)
    assert report['S2_rns_results_sectionals']['reachable'] == '2/2'
    assert all(report['S2_rns_results_sectionals']['rows'][0]['field_hits'].values())
    assert report['S1_ra_racebook_stewards']['reachable'] == '0/3'
    assert report['S6_rwwa_stewards']['rows'][0]['pdf'] is True
    assert any(name.endswith('report.json') for name in files)
