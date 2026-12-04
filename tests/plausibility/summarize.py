import json, sys, collections
r = json.load(open(sys.argv[1], encoding='utf8'))
flt = sys.argv[2] if len(sys.argv) > 2 else ''
by = collections.OrderedDict()
for x in r:
    if flt and flt not in x['key'] and flt != x['crop']:
        continue
    by.setdefault(x['id'], []).append(x)
for k, xs in by.items():
    npass = sum(x['pass'] for x in xs)
    vals = []
    for x in xs:
        v = x['value']
        vals.append(('%s/%s:' % (x['paramset'][:4], x['variant'])) + ('ERR' if v is None else '%.3g' % v) + ('' if x['pass'] else '!'))
    print('%-12s %2d/%2d win=%s  %s' % (k, npass, len(xs), xs[0]['window'], ' '.join(vals)))
