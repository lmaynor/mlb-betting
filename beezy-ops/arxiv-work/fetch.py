import urllib.request, urllib.parse, xml.etree.ElementTree as ET, json, time, re
UA="Beezy Research (beezy.fyi; research@beezy.fyi)"
NS={'a':'http://www.w3.org/2005/Atom'}
def fetch(q, maxr=100):
    url="https://export.arxiv.org/api/query?"+urllib.parse.urlencode({'search_query':q,'start':0,'max_results':maxr,'sortBy':'submittedDate','sortOrder':'descending'})
    req=urllib.request.Request(url, headers={'User-Agent':UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        data=r.read()
    root=ET.fromstring(data)
    out=[]
    for e in root.findall('a:entry', NS):
        title=' '.join(e.find('a:title',NS).text.split())
        summ=' '.join(e.find('a:summary',NS).text.split()) if e.find('a:summary',NS) is not None else ''
        published=e.find('a:published',NS).text[:10]
        updated=e.find('a:updated',NS).text[:10]
        aid=e.find('a:id',NS).text
        authors=[a.find('a:name',NS).text for a in e.findall('a:author',NS)]
        cats=[c.get('term') for c in e.findall('a:category',NS)]
        out.append({'id':aid,'title':title,'summary':summ,'published':published,'updated':updated,'authors':authors,'categories':cats,'query':q})
    return out

queries={
 'NFL_all':'all:NFL',
 'NFL_full':'all:"National Football League"',
 'american_football':'all:"american football"',
 'NFL_props':'all:NFL AND (all:props OR all:betting OR all:odds OR all:parlay OR all:correlation)',
 'NFL_kalman_wp':'all:NFL AND (all:"win probability" OR all:Kalman OR all:totals OR all:prediction)',
}
allpapers={}
counts={}
for name,q in queries.items():
    try:
        res=fetch(q,100)
    except Exception as ex:
        res=[]; print(name,"ERR",ex)
    counts[name]=len(res)
    for p in res:
        key=p['id'].split('/')[-1]
        if key not in allpapers:
            allpapers[key]=p; allpapers[key]['queries']=[name]
        else:
            allpapers[key]['queries'].append(name)
    print(name,len(res))
    time.sleep(3)
papers=sorted(allpapers.values(), key=lambda x: x['published'], reverse=True)
print("unique",len(papers))
print("date range", papers[-1]['published'] if papers else None, "to", papers[0]['published'] if papers else None)
json.dump({'counts':counts,'papers':papers}, open('arxiv_nfl_raw.json','w'), indent=1)
for p in papers[:80]:
    print(p['published'], p['id'].split('/')[-1], p['title'][:120])
