import urllib.request, urllib.parse, xml.etree.ElementTree as ET, json, time
UA="Beezy Research (beezy.fyi; research@beezy.fyi)"
NS={'a':'http://www.w3.org/2005/Atom'}
def fetch(q, maxr=100):
    url="https://export.arxiv.org/api/query?"+urllib.parse.urlencode({'search_query':q,'start':0,'max_results':maxr,'sortBy':'submittedDate','sortOrder':'descending'})
    req=urllib.request.Request(url, headers={'User-Agent':UA})
    with urllib.request.urlopen(req, timeout=60) as r: data=r.read()
    root=ET.fromstring(data); out=[]
    for e in root.findall('a:entry', NS):
        out.append({'id':e.find('a:id',NS).text,'title':' '.join(e.find('a:title',NS).text.split()),'summary':' '.join(e.find('a:summary',NS).text.split()) if e.find('a:summary',NS) is not None else '','published':e.find('a:published',NS).text[:10],'updated':e.find('a:updated',NS).text[:10],'authors':[a.find('a:name',NS).text for a in e.findall('a:author',NS)],'categories':[c.get('term') for c in e.findall('a:category',NS)]})
    return out
queries={
 'nfl_football':'all:"NFL football"',
 'nfl_betting_odds':'all:NFL AND (all:betting OR all:odds OR all:gambling OR all:"sportsbook" OR all:"point spread")',
 'nfl_props_totals':'all:NFL AND (all:"player props" OR all:totals OR all:parlay OR all:correlation)',
 'nfl_wp_ep':'all:"american football" AND (all:"win probability" OR all:"expected points" OR all:EPA)',
 'nfl_playbyplay':'all:NFL AND (all:"play-by-play" OR all:playcalling OR all:"play-calling" OR all:quarterback)',
 'nfl_injury':'all:NFL AND (all:injury OR all:injuries OR all:concussion OR all:availability)',
 'nfl_kalman_forecast':'all:NFL AND (all:Kalman OR all:forecasting OR all:"state space")',
 'nfl_market':'all:"National Football League" AND (all:market OR all:efficient OR all:prediction OR all:forecast)',
}
allp={}; counts={}
# load first fetch
prev=json.load(open('arxiv_nfl_raw.json'))
for p in prev['papers']:
    k=p['id'].split('/')[-1]; allp[k]=p
for name,q in queries.items():
    try: res=fetch(q,100)
    except Exception as ex: res=[]; print(name,"ERR",ex)
    counts[name]=len(res); print(name,len(res))
    for p in res:
        k=p['id'].split('/')[-1]
        if k not in allp: allp[k]=p
    time.sleep(3)
# relevance filter
sports_terms=['football','quarterback','touchdown','nfl ','nfl,','nfl.','national football league','super bowl','tight end','wide receiver','running back','play-by-play','expected points','pass rush','linebacker','cornerback','draft pick','field goal']
def is_sports(p):
    t=(p['title']+' '+p['summary']).lower()
    if 'non-fermi' in t or 'nonfermi' in t or 'kondo' in t or 'quantum critical' in t or 'nerve fiber' in t or 'glaucoma' in t: return False
    return any(term in t for term in sports_terms) or 'nfl' in p['title'].lower()
papers=[p for p in allp.values() if is_sports(p)]
papers=sorted(papers, key=lambda x: x['published'], reverse=True)
print("sports-filtered unique",len(papers))
recent=[p for p in papers if p['published']>='2024-11-11']
print("last 24m (2024-11-11+)",len(recent))
json.dump({'counts2':counts,'papers':papers,'recent':recent}, open('arxiv_nfl_sports.json','w'), indent=1)
for p in recent:
    print(p['published'], p['id'].split('/')[-1], "|", p['title'][:130], "|", ', '.join(p['authors'][:2]))
