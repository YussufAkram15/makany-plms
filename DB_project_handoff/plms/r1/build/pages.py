import sys, json, subprocess, re
pdf, cfgp = sys.argv[1], sys.argv[2]
check = '--check' in sys.argv
n = int(re.search(r'Pages:\s+(\d+)', subprocess.run(['pdfinfo', pdf], capture_output=True, text=True).stdout).group(1))
heads = []
heads = json.load(open(cfgp.replace('config.json', 'headings.json')))
found = {}
for pg in range(3, n + 1):
    txt = subprocess.run(['pdftotext', '-f', str(pg), '-l', str(pg), '-layout', pdf, '-'], capture_output=True, text=True).stdout
    lines = [l.strip() for l in txt.splitlines()]
    for h in heads:
        if h not in found and h in lines:
            found[h] = str(pg)
cfg = json.load(open(cfgp))
missing = [h for h in heads if h not in found]
if check:
    bad = {h: (cfg['pages'].get(h), found.get(h)) for h in heads if cfg['pages'].get(h) != found.get(h)}
    print('pages', n, 'mismatch' if bad else 'ok', bad if bad else '')
else:
    cfg['pages'] = found
    json.dump(cfg, open(cfgp, 'w'), indent=2)
    print('pages', n, 'missing', missing)
