import hashlib, re, urllib.request, http.cookiejar, sys

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'

def solve_pow(challenge, difficulty):
    r = '0' * difficulty
    nonce = 0
    while True:
        h = hashlib.sha256((challenge + str(nonce)).encode('utf-8')).hexdigest()
        if h.startswith(r):
            return nonce
        nonce += 1

def fetch(url, cookie=None):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    if cookie:
        req.add_header('Cookie', cookie)
    return urllib.request.urlopen(req, timeout=60)

url = 'https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8963096/pdf/'
html = fetch(url).read().decode('utf-8', 'ignore')
print('first len', len(html))
m_chal = re.search(r'POW_CHALLENGE\s*=\s*"([^"]+)"', html)
m_diff = re.search(r'POW_DIFFICULTY\s*=\s*"([^"]+)"', html)
m_cookie = re.search(r'POW_COOKIE_NAME\s*=\s*"([^"]+)"', html)
print('challenge found', bool(m_chal), 'diff', m_diff.group(1) if m_diff else None, 'cookie', m_cookie.group(1) if m_cookie else None)
challenge = m_chal.group(1)
diff = int(m_diff.group(1))
nonce = solve_pow(challenge, diff)
print('nonce', nonce)
cookie = '%s=%s,%s' % (m_cookie.group(1), challenge, nonce)
print('cookie', cookie)
data = fetch(url, cookie).read()
print('second len', len(data), 'head', data[:8])
if data[:4] == b'%PDF':
    open(r'C:\Users\17762\AppData\Local\Temp\test_pmc.pdf','wb').write(data)
    print('PDF SAVED')
else:
    print(data[:500])
