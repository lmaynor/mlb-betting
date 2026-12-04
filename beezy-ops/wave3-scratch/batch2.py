import json
from ghsearch import search

queries = [
    ('"against the spread" accuracy filename:README.md', 10),
    ('"ATS" "accuracy" betting filename:README.md', 10),
    ('"AUC" golf filename:README.md', 8),
    ('roc_auc_score wnba', 8),
    ('"ROC AUC" esports OR dota OR cs2 filename:README.md', 8),
    ('"AUC 0.7" betting OR odds OR prediction', 8),
    ('"market" "AUC" odds filename:README.md', 8),
    ('roc_auc_score "closing" odds', 8),
]
log = open('batch2_log.jsonl','w')
for q, pp in queries:
    r = search(q, pp, ["repository","path"])
    print('###', q, '| total:', r.get('total'), r.get('error',''))
    for i in r.get('items', []):
        print('   ', i['repo'], '::', i['path'])
    log.write(json.dumps({'q': q, 'r': r})+'\n')
log.close()
