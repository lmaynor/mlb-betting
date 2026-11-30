import json
from ghsearch import search

queries = [
    ('"ROC AUC" ufc', 8),
    ('"AUC" ufc filename:README.md', 10),
    ('"roc_auc" mma', 8),
    ('"AUC" mma filename:README.md', 10),
    ('roc_auc_score tennis', 8),
    ('"ROC AUC" tennis filename:README.md', 10),
    ('roc_auc_score moneyline', 8),
    ('"ROC AUC" betting filename:README.md', 10),
]
log = open('batch1_log.jsonl','w')
for q, pp in queries:
    r = search(q, pp, ["repository","path"])
    print('###', q, '| total:', r.get('total'), r.get('error',''))
    for i in r.get('items', []):
        print('   ', i['repo'], '::', i['path'])
    log.write(json.dumps({'q': q, 'r': r})+'\n')
log.close()
