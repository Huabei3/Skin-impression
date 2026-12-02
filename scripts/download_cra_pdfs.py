# -*- coding: utf-8 -*-
"""
CRA Article PDF 下载 + 播客摘要生成 v3.0
- 批量下载 3 个月内所有 CRA alert 文章
- Cookie 持久化（Cloudflare + 机构登录 session）
- 优先原生 PDF（带原始文件名），fallback 到 page.pdf() 渲染
- 文件名格式：YYYY_MM_%d_CRA_{full_title}.pdf
- 每积累 8 篇新文章自动生成播客摘要 md
"""
import imaplib
import email
from email.header import decode_header
from email.utils import parsedate_to_datetime
import re
import os
import sys
import time
import json
from datetime import datetime, timedelta
from html import unescape
from bs4 import BeautifulSoup

if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ========== 配置 ==========
EMAIL = "kenzie123@foxmail.com"
PASSWORD = "noojwgljejlabcdj"
IMAP_SERVER = "imap.qq.com"
IMAP_PORT = 993
OUTPUT_DIR = r"D:\work\reference\CRA"
SUBJECT_KEYWORD = "New Articles Alert: Color Research & Application"
SINCE_DAYS = 90  # 最近多少天

COOKIE_DIR = os.path.join(OUTPUT_DIR, ".cookies")
PODCAST_TRACKER = os.path.join(OUTPUT_DIR, ".podcast_tracker.json")
PODCAST_BATCH_SIZE = 8

os.makedirs(COOKIE_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ========== 工具函数 ==========

def clean_filename(name):
    return re.sub(r'[\\/*?:"<>|]', '_', name)

def sanitize_title(title, max_len=120):
    """清理标题用于文件名"""
    cleaned = re.sub(r'[^\w\s\u4e00-\u9fff\-–—,;()\[\]]', '', title)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].rsplit(' ', 1)[0]
    return cleaned

def load_podcast_tracker():
    if os.path.exists(PODCAST_TRACKER):
        with open(PODCAST_TRACKER, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"summarized_ids": [], "pending_ids": [], "batch_count": 0}

def save_podcast_tracker(tracker):
    with open(PODCAST_TRACKER, 'w', encoding='utf-8') as f:
        json.dump(tracker, f, indent=2, ensure_ascii=False)

def save_cookies(context, label="wiley_session"):
    cookies = context.cookies()
    cookie_file = os.path.join(COOKIE_DIR, f"{label}.json")
    with open(cookie_file, 'w', encoding='utf-8') as f:
        json.dump(cookies, f, indent=2)
    return cookie_file

def load_cookies(context, label="wiley_session"):
    cookie_file = os.path.join(COOKIE_DIR, f"{label}.json")
    if not os.path.exists(cookie_file):
        return False
    try:
        with open(cookie_file, 'r', encoding='utf-8') as f:
            cookies = json.load(f)
        context.add_cookies(cookies)
        return True
    except:
        return False

def extract_article_info(html_body):
    """从邮件 HTML 提取文章元信息"""
    html_body = unescape(html_body)
    soup = BeautifulSoup(html_body, 'html.parser')
    
    title_elem = soup.select_one('.issue-item__title h5, .issue-item__title')
    title = title_elem.get_text(strip=True) if title_elem else "Unknown"
    
    authors_elem = soup.select_one('.loa-authors-trunc, .comma__list')
    authors_raw = authors_elem.get_text(strip=True) if authors_elem else ""
    authors_raw = re.sub(r'\s+', ' ', authors_raw).strip()
    # 按逗号分拆作者
    author_list = [a.strip() for a in authors_raw.split(',') if a.strip()]
    
    separator_p = soup.select_one('p.rlist--inline.separator')
    article_id_raw = ""
    if separator_p:
        m = re.search(r'(e?\d{5})', separator_p.get_text(strip=True))
        if m:
            article_id_raw = m.group(1)
    
    article_id = article_id_raw.lstrip('e')
    
    pub_date = ""
    m = re.search(r'First Published:\s*(\d{1,2}\s+\w+\s+\d{4})', html_body)
    if m:
        pub_date = m.group(1)
    
    article_type = ""
    m = re.search(r'<p[^>]*>([A-Z\s]+(?:ARTICLE|COMMUNICATION|REVIEW|LETTER))</p>', html_body)
    if m:
        article_type = m.group(1).strip()
    
    return {
        'title': title,
        'authors': author_list,
        'authors_raw': authors_raw,
        'article_id_raw': article_id_raw,
        'article_id': article_id,
        'pub_date': pub_date,
        'article_type': article_type,
    }

def scrape_author_affiliations(page):
    """
    从 Wiley 文章页面抓取作者机构信息
    返回: list of {name, affiliation, country}
    """
    results = []
    try:
        # Wiley 文章页面的作者信息通常在 .loa-info 或 meta 标签中
        # 先尝试获取 affiliation meta
        affs = page.evaluate("""() => {
            const metas = document.querySelectorAll('meta[name="dc.creator"], meta[name="citation_author"]');
            const affiliations = document.querySelectorAll('.affiliation, .affil, [class*="affiliation"]');
            const result = {authors: [], affs: []};
            
            // 从 meta 提取作者
            document.querySelectorAll('meta[name="citation_author"]').forEach(m => {
                result.authors.push(m.getAttribute('content'));
            });
            
            // 从 meta 提取机构
            document.querySelectorAll('meta[name="citation_author_institution"]').forEach(m => {
                result.affs.push(m.getAttribute('content'));
            });
            
            // 也尝试从页面文本提取
            document.querySelectorAll('.loa-info li, .author-info, [class*="author"]').forEach(el => {
                const text = el.innerText?.trim();
                if (text && text.length > 3 && text.length < 200) {
                    result.affs.push(text);
                }
            });
            
            return result;
        }""")
        
        authors_meta = affs.get('authors', [])
        affs_meta = affs.get('affs', [])
        
        # 合并
        for i, author_name in enumerate(authors_meta):
            info = {'name': author_name, 'affiliation': '', 'country': ''}
            if i < len(affs_meta):
                aff_text = affs_meta[i]
                info['affiliation'] = aff_text
                # 简单国别推断
                info['country'] = guess_country(aff_text)
            results.append(info)
        
    except Exception as e:
        pass
    
    return results

def guess_country(text):
    """从文本中推断国别"""
    country_map = {
        'China': ['china', 'chinese', 'beijing', 'shanghai', 'zhejiang', 'hangzhou', 'nanjing', 'guangzhou', 'shenzhen', 'wuhan', 'tianjin', 'china'],
        'USA': ['usa', 'united states', 'america', 'california', 'new york', 'boston', 'chicago', 'stanford', 'mit', 'harvard', 'berkeley', 'pennsylvania'],
        'UK': ['uk', 'united kingdom', 'england', 'london', 'leeds', 'manchester', 'oxford', 'cambridge', 'loughborough', 'leeds'],
        'Japan': ['japan', 'tokyo', 'osaka', 'kyoto', 'chiba'],
        'Korea': ['korea', 'seoul', 'busan'],
        'Germany': ['germany', 'deutschland', 'berlin', 'munich', 'darmstadt'],
        'France': ['france', 'paris', 'lyon'],
        'Italy': ['italy', 'rome', 'milan', 'turin'],
        'Spain': ['spain', 'españa', 'madrid', 'barcelona'],
        'Canada': ['canada', 'toronto', 'vancouver', 'montreal'],
        'Australia': ['australia', 'sydney', 'melbourne'],
        'India': ['india', 'delhi', 'mumbai', 'bangalore'],
        'Taiwan': ['taiwan', 'taipei'],
        'Singapore': ['singapore'],
        'Switzerland': ['switzerland', 'zurich'],
        'Netherlands': ['netherlands', 'amsterdam', 'delft'],
        'Sweden': ['sweden', 'stockholm'],
        'Turkey': ['turkey', 'istanbul', 'ankara'],
        'Brazil': ['brazil', 'brasil', 'são paulo'],
        'Slovenia': ['slovenia', 'ljubljana'],
        'Croatia': ['croatia', 'zagreb'],
        'Serbia': ['serbia', 'belgrade'],
        'Finland': ['finland', 'helsinki'],
        'Norway': ['norway', 'oslo'],
    }
    
    text_lower = text.lower()
    for country, keywords in country_map.items():
        for kw in keywords:
            if kw in text_lower:
                return country
    return "待查"

def build_filename(art, month_counter):
    """
    构造文件名：YYYY_MM_%d_CRA_{title}.pdf
    month_counter: 当月第几篇
    """
    # 尝试从 pub_date 提取年月
    pub = art.get('pub_date', '')
    year = datetime.now().strftime('%Y')
    month = datetime.now().strftime('%m')
    
    if pub:
        try:
            dt = datetime.strptime(pub, '%d %B %Y')
            year = dt.strftime('%Y')
            month = dt.strftime('%m')
        except:
            pass
    
    title_part = sanitize_title(art.get('title', 'Unknown'), 100)
    return f"{year}_{month}_{month_counter:02d}_CRA_{title_part}.pdf"

def build_podcast_filename(tracker):
    """构造播客摘要文件名：YYYY_MM_%d_CRA_podcast_abstract.md"""
    now = datetime.now()
    return f"{now.strftime('%Y_%m')}_{tracker['batch_count']:02d}_CRA_podcast_abstract.md"

def generate_podcast_md(articles, output_dir, tracker):
    """生成播客摘要 md，含作者国别+机构"""
    filename = build_podcast_filename(tracker)
    md_path = os.path.join(output_dir, filename)
    
    lines = []
    lines.append(f"# CRA 论文播客摘要 #{tracker['batch_count']}")
    lines.append(f"")
    lines.append(f"> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append(f"> 论文数量：{len(articles)} 篇")
    lines.append(f"> 来源：Color Research & Application (Wiley)")
    lines.append(f"")
    lines.append(f"---")
    lines.append(f"")
    
    for i, art in enumerate(articles, 1):
        title = art.get('title', 'Unknown')
        lines.append(f"## 第 {i} 篇：{title}")
        lines.append(f"")
        lines.append(f"| 属性 | 内容 |")
        lines.append(f"|------|------|")
        lines.append(f"| 文章编号 | {art.get('article_id_raw', 'N/A')} |")
        lines.append(f"| DOI | `10.1002/col.{art.get('article_id', 'N/A')}` |")
        lines.append(f"| 发表日期 | {art.get('pub_date', 'N/A')} |")
        lines.append(f"| 文章类型 | {art.get('article_type', 'N/A')} |")
        lines.append(f"| PDF 文件 | {art.get('filename', 'N/A')} |")
        lines.append(f"")
        
        # 作者信息（含国别+机构）
        lines.append(f"### 作者信息")
        lines.append(f"")
        authors = art.get('authors', [])
        affiliations = art.get('affiliations', [])
        
        if affiliations:
            lines.append(f"| 作者 | 机构 | 国别 |")
            lines.append(f"|------|------|------|")
            for aff in affiliations:
                name = aff.get('name', '')
                inst = aff.get('affiliation', '')
                country = aff.get('country', '待查')
                lines.append(f"| {name} | {inst[:60] if inst else '待查'} | {country} |")
        elif authors:
            lines.append(f"| 作者 | 机构 | 国别 |")
            lines.append(f"|------|------|------|")
            for a in authors:
                lines.append(f"| {a} | 待查 | 待查 |")
        
        lines.append(f"")
        
        # 内容概要
        lines.append(f"### 内容概要")
        lines.append(f"")
        lines.append(f"**关键词提取**（基于标题）：")
        # 简单关键词提取
        title_words = re.findall(r'[\w\u4e00-\u9fff]+', title)
        keywords = [w for w in title_words if len(w) > 2 and w.lower() not in 
                    ['the', 'and', 'for', 'with', 'its', 'are', 'was', 'from', 'that', 'this', 'have', 'been']]
        lines.append(f"- {', '.join(keywords[:8])}")
        lines.append(f"")
        lines.append(f"> 📝 详细摘要请参考原文 PDF，此处为自动生成框架。建议手动补充 3-5 句核心发现。")
        lines.append(f"")
        lines.append(f"---")
        lines.append(f"")
    
    # 播客脚本框架
    lines.append(f"## 🎙️ 播客脚本框架")
    lines.append(f"")
    lines.append(f"### 开场白（~30秒）")
    lines.append(f"欢迎收听本期 CRA 论文速递。我是 Kenzie，今天为大家带来 {len(articles)} 篇色彩研究与应用领域的最新论文。")
    lines.append(f"")
    
    for i, art in enumerate(articles, 1):
        title = art.get('title', 'Unknown')
        authors = ', '.join(art.get('authors', [])[:3])
        lines.append(f"### 第 {i} 篇（~60-90秒）")
        lines.append(f"**标题**：{title}")
        if authors:
            lines.append(f"**作者**：{authors} 等")
        lines.append(f"**内容要点**：（待填充——请阅读原文后补充 3-4 个关键发现）")
        lines.append(f"**作者背景**：（待填充——请补充第一作者所在机构和研究背景）")
        lines.append(f"")
    
    lines.append(f"### 结尾（~15秒）")
    lines.append(f"以上就是本期 CRA 论文速递的全部内容。如果你对某篇论文感兴趣，可以在 shownotes 中找到 DOI 链接。感谢收听，下期再见！")
    
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    
    print(f"\n{'='*60}")
    print(f"[Podcast] Generated: {filename}")
    print(f"[Podcast] Path: {md_path}")
    return md_path

# ========== 主流程 ==========
def main():
    print("=" * 60)
    print("CRA Article Downloader + Podcast Generator v3.0")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"Searching since: {(datetime.now() - timedelta(days=SINCE_DAYS)).strftime('%Y-%m-%d')}")
    print("=" * 60)
    
    # ---- 1. IMAP 提取文章 ----
    print("\n[1/5] Connecting to QQ IMAP...")
    mail = imaplib.IMAP4_SSL(IMAP_SERVER, IMAP_PORT)
    mail.login(EMAIL, PASSWORD)
    mail.select("INBOX")
    
    since_date_str = (datetime.now() - timedelta(days=SINCE_DAYS)).strftime("%d-%b-%Y")
    status, messages = mail.search(None, f'(SUBJECT "{SUBJECT_KEYWORD}" SINCE {since_date_str})')
    
    if status != "OK":
        print("  ERROR: Search failed")
        mail.logout()
        return
    
    email_ids = messages[0].split()
    print(f"  Found {len(email_ids)} emails in last {SINCE_DAYS} days")
    
    if len(email_ids) == 0:
        print("  No emails. Exiting.")
        mail.logout()
        return
    
    all_articles = {}
    article_order = []
    
    for i, eid in enumerate(email_ids):
        status, msg_data = mail.fetch(eid, "(RFC822)")
        if status != "OK":
            continue
        
        msg = email.message_from_bytes(msg_data[0][1])
        
        subject, encoding = decode_header(msg["Subject"])[0]
        if isinstance(subject, bytes):
            subject = subject.decode(encoding or "utf-8", errors="replace")
        
        html_body = ""
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() == "text/html":
                    try:
                        payload = part.get_payload(decode=True)
                        charset = part.get_content_charset() or "utf-8"
                        html_body = payload.decode(charset, errors="replace")
                    except:
                        pass
        else:
            try:
                payload = msg.get_payload(decode=True)
                charset = msg.get_content_charset() or "utf-8"
                html_body = payload.decode(charset, errors="replace")
            except:
                pass
        
        if not html_body:
            continue
        
        info = extract_article_info(html_body)
        art_id = info['article_id_raw']
        
        if art_id and art_id not in all_articles:
            info['email_subject'] = subject
            all_articles[art_id] = info
            article_order.append(art_id)
    
    mail.logout()
    
    # 去重后
    articles_list = [all_articles[aid] for aid in article_order]
    print(f"\n[2/5] {len(articles_list)} unique articles (deduplicated)")
    
    # ---- 2. 确定哪些需要下载 ----
    # 当月计数器：扫描已有文件确定从几开始
    existing_files = [f for f in os.listdir(OUTPUT_DIR) if f.endswith('.pdf')]
    
    # 检测疑似摘要的 PDF（<500KB 且没有 Introduction 文本）
    def is_suspect_abstract_pdf(filepath):
        """检测 PDF 是否可能只是摘要页渲染版"""
        try:
            size = os.path.getsize(filepath)
            if size > 500 * 1024:  # >500KB，大概率是全文
                return False
            with open(filepath, 'rb') as fh:
                data = fh.read()
            pages = len(re.findall(rb'/Type\s*/Page[^s]', data))
            has_intro = b'introduction' in data.lower()
            # 如果 <500KB 且 <10页 且没有 Introduction → 疑似摘要
            return size < 500 * 1024 and pages < 10 and not has_intro
        except:
            return False
    
    # 按年月分组计数已有文件
    month_counters = {}
    for f in existing_files:
        m = re.match(r'(\d{4})_(\d{2})_(\d{2})_CRA_', f)
        if m:
            ym = f"{m.group(1)}_{m.group(2)}"
            seq = int(m.group(3))
            month_counters[ym] = max(month_counters.get(ym, 0), seq)
    
    # 检查哪些文章需要下载
    to_download = []
    redownload_count = 0  # 需要重下的（之前是摘要版）
    
    for art in articles_list:
        pub = art.get('pub_date', '')
        year = datetime.now().strftime('%Y')
        month = datetime.now().strftime('%m')
        if pub:
            try:
                dt = datetime.strptime(pub, '%d %B %Y')
                year = dt.strftime('%Y')
                month = dt.strftime('%m')
            except:
                pass
        
        ym = f"{year}_{month}"
        art_id = art['article_id_raw']
        
        # 检查是否已存在（按 article_id 匹配）
        existing_match = None
        for f in existing_files:
            if art_id in f and f.startswith(f"{year}_{month}_"):
                existing_match = f
                break
        
        if existing_match:
            art['filename'] = existing_match
            full_path = os.path.join(OUTPUT_DIR, existing_match)
            # 检查是否是摘要版，如果是则标记重下
            if is_suspect_abstract_pdf(full_path):
                print(f"  [REDOWNLOAD] {existing_match} looks like abstract-only ({os.path.getsize(full_path)/1024:.0f}KB)")
                art['_redownload'] = True
                if ym not in month_counters:
                    month_counters[ym] = 0
                month_counters[ym] += 1
                art['_month_seq'] = month_counters[ym]
                art['_ym'] = ym
                to_download.append(art)
                redownload_count += 1
        else:
            if ym not in month_counters:
                month_counters[ym] = 0
            month_counters[ym] += 1
            art['_month_seq'] = month_counters[ym]
            art['_ym'] = ym
            art['_redownload'] = False
            to_download.append(art)
    
    print(f"  Already exists: {len(articles_list) - len(to_download)}")
    print(f"  To download: {len(to_download)}")
    
    # ---- 3. Playwright 浏览器 ----
    print(f"\n[3/5] Setting up browser...")
    
    from playwright.sync_api import sync_playwright
    from playwright_stealth import Stealth
    
    stealth = Stealth()
    CHROME_PATH = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"
    
    downloaded_count = 0
    failed_count = 0
    new_downloads = []  # 新下载的文章（用于播客跟踪）
    
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(
                executable_path=CHROME_PATH,
                headless=True,
                args=['--disable-blink-features=AutomationControlled', '--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu']
            )
        except:
            browser = p.chromium.launch(
                headless=True,
                args=['--disable-blink-features=AutomationControlled', '--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu']
            )
        
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1366, "height": 768},
            locale="en-US",
            accept_downloads=True,
        )
        stealth.apply_stealth_sync(context)
        
        # Cookie 持久化
        cookie_loaded = load_cookies(context)
        if not cookie_loaded:
            page = context.new_page()
            page.goto("https://onlinelibrary.wiley.com", wait_until="domcontentloaded", timeout=60000)
            for _ in range(10):
                time.sleep(10)
                if 'Just a moment' not in page.title():
                    break
            save_cookies(context)
            page.close()
        
        # ---- 4. 下载 PDF + 抓取作者机构 ----
        print(f"\n[4/5] Downloading {len(to_download)} PDFs...")
        
        for i, art in enumerate(to_download):
            print(f"\n  [{i+1}/{len(to_download)}] {art['title'][:80]}")
            
            doi = f"10.1002/col.{art['article_id']}"
            article_url = f"https://onlinelibrary.wiley.com/doi/{doi}"
            
            filename = build_filename(art, art['_month_seq'])
            filepath = os.path.join(OUTPUT_DIR, filename)
            
            # 如果是重下载，先删旧文件
            if art.get('_redownload') and art.get('filename'):
                old_path = os.path.join(OUTPUT_DIR, art['filename'])
                if os.path.exists(old_path) and old_path != filepath:
                    os.remove(old_path)
                    print(f"    Deleted old: {art['filename']}")
            
            # 避免重复（万一）
            if os.path.exists(filepath):
                art['filename'] = filename
                new_downloads.append(art)
                continue
            
            try:
                page = context.new_page()
                page.goto(article_url, wait_until="domcontentloaded", timeout=60000)
                time.sleep(5)
                
                for _ in range(6):
                    if 'Just a moment' not in page.title():
                        break
                    time.sleep(10)
                
                # 抓取作者机构信息
                affiliations = scrape_author_affiliations(page)
                if affiliations:
                    art['affiliations'] = affiliations
                    # 打印作者国别
                    countries = set(a.get('country', '?') for a in affiliations)
                    print(f"    Authors: {len(affiliations)}, Countries: {', '.join(c for c in countries if c != '待查')}")
                
                # 尝试原生 PDF 下载
                native_ok = False
                
                # 方法 A: 在文章页点击 PDF 按钮（最可靠）
                print(f"    [Method A] Clicking PDF button on article page...")
                if not native_ok:
                    # 先回到文章摘要页
                    page.goto(article_url, wait_until="domcontentloaded", timeout=60000)
                    time.sleep(5)
                    for _ in range(6):
                        if 'Just a moment' not in page.title():
                            break
                        time.sleep(10)
                    
                    # 找 PDF 下载按钮
                    pdf_selectors = [
                        'a.coolBar__ctrl.pdf-download',
                        'a[title="PDF"]',
                        'a[title="ePDF"]',
                        'a[href*="/doi/pdfdirect/"]',
                        'a[href*="/doi/pdf/"]',
                        'a[href*="/doi/epdf/"]',
                        'a.pdf-download',
                        'a:has-text("PDF")',
                    ]
                    
                    for sel in pdf_selectors:
                        try:
                            elem = page.locator(sel).first
                            if elem.count() > 0:
                                href = elem.get_attribute('href')
                                if href:
                                    target = href if href.startswith('http') else f"https://onlinelibrary.wiley.com{href}"
                                    print(f"    Found PDF link: {target[:120]}")
                                    try:
                                        with page.expect_download(timeout=120000) as dl_info:
                                            page.goto(target, wait_until="commit", timeout=60000)
                                        download = dl_info.value
                                        download.save_as(filepath)
                                        size_kb = os.path.getsize(filepath) / 1024
                                        if size_kb > 80:
                                            print(f"    OK (native via button): {filename} ({size_kb:.1f} KB)")
                                            native_ok = True
                                            downloaded_count += 1
                                    except:
                                        pass
                                    break
                        except:
                            continue
                
                # 方法 B: 直接 goto 各种 PDF 端点
                if not native_ok:
                    pdf_urls = [
                        f"https://onlinelibrary.wiley.com/doi/pdfdirect/{doi}",
                        f"https://onlinelibrary.wiley.com/doi/pdf/{doi}",
                        f"https://onlinelibrary.wiley.com/doi/epdf/{doi}",
                    ]
                    
                    for pdf_url in pdf_urls:
                        if native_ok:
                            break
                        try:
                            print(f"    [Method B] Trying: {pdf_url.split('/')[-2]}...")
                            with page.expect_download(timeout=120000) as dl_info:
                                page.goto(pdf_url, wait_until="commit", timeout=60000)
                            download = dl_info.value
                            download.save_as(filepath)
                            size_kb = os.path.getsize(filepath) / 1024
                            if size_kb > 80:
                                print(f"    OK (native): {filename} ({size_kb:.1f} KB)")
                                native_ok = True
                                downloaded_count += 1
                        except:
                            pass
                
                # 方法 C: 如果 pdfdirect 返回 HTML（Cloudflare 拦截），
                #         尝试在同一个 page 内等验证通过后再试
                if not native_ok:
                    try:
                        page.goto(f"https://onlinelibrary.wiley.com/doi/pdfdirect/{doi}", 
                                  wait_until="commit", timeout=30000)
                        # 检查是否被 Cloudflare 拦截
                        for wait_round in range(8):
                            time.sleep(10)
                            content = page.content()
                            if 'cf-challenge' in content.lower() or 'Just a moment' in page.title():
                                print(f"    [Method C] Cloudflare on pdfdirect, waiting... ({wait_round+1}/8)")
                            else:
                                # 验证通过，检查内容
                                ct = page.evaluate("() => document.contentType")
                                if ct == 'application/pdf' or page.url.endswith('.pdf'):
                                    page.pdf(path=filepath, format='A4')
                                    size_kb = os.path.getsize(filepath) / 1024
                                    if size_kb > 100:
                                        print(f"    OK (native via Cloudflare wait): {filename} ({size_kb:.1f} KB)")
                                        native_ok = True
                                        downloaded_count += 1
                                else:
                                    # 再试 expect_download
                                    try:
                                        with page.expect_download(timeout=30000) as dl_info:
                                            page.reload()
                                        download = dl_info.value
                                        download.save_as(filepath)
                                        size_kb = os.path.getsize(filepath) / 1024
                                        if size_kb > 80:
                                            print(f"    OK (native retry): {filename} ({size_kb:.1f} KB)")
                                            native_ok = True
                                            downloaded_count += 1
                                    except:
                                        pass
                                break
                    except:
                        pass
                
                # Fallback: page.pdf() 渲染（仅当所有 native 方法都失败）
                if not native_ok:
                    print(f"    [Fallback] page.pdf() rendering full article...")
                    # 注意：渲染的是文章全文页（/doi/full/），不是摘要页（/doi/）
                    full_url = f"https://onlinelibrary.wiley.com/doi/full/{doi}"
                    page.goto(full_url, wait_until="domcontentloaded", timeout=60000)
                    time.sleep(8)
                    
                    # 等 Cloudflare
                    for _ in range(6):
                        if 'Just a moment' not in page.title():
                            break
                        time.sleep(10)
                    
                    page.emulate_media(media="print")
                    try:
                        page.wait_for_load_state("networkidle", timeout=30000)
                    except:
                        pass
                    time.sleep(3)
                    
                    page.pdf(path=filepath, format='A4', print_background=True,
                             margin={'top': '0.5in', 'bottom': '0.5in', 'left': '0.5in', 'right': '0.5in'},
                             prefer_css_page_size=True)
                    
                    size_kb = os.path.getsize(filepath) / 1024
                    if size_kb > 80:
                        print(f"    OK (rendered full): {filename} ({size_kb:.1f} KB)")
                        downloaded_count += 1
                    else:
                        print(f"    FAILED: too small ({size_kb:.1f} KB)")
                        os.remove(filepath)
                        failed_count += 1
                        page.emulate_media(media="screen")
                        page.close()
                        continue
                    
                    page.emulate_media(media="screen")
                
                art['filename'] = filename
                new_downloads.append(art)
                
                # 每下载一篇就更新 cookie
                save_cookies(context)
                page.close()
                
            except Exception as e:
                print(f"    ERROR: {e}")
                failed_count += 1
            
            time.sleep(3)
        
        save_cookies(context)
        browser.close()
    
    # ---- 5. 播客摘要生成 ----
    print(f"\n[5/5] Checking podcast queue...")
    
    tracker = load_podcast_tracker()
    
    # 收集所有已下载但未汇总的文章
    all_downloaded_ids = set()
    for f in os.listdir(OUTPUT_DIR):
        m = re.match(r'\d{4}_\d{2}_\d{2}_CRA_', f)
        if m and f.endswith('.pdf'):
            # 从文章列表中找到对应的 article_id
            for art in articles_list:
                if art.get('filename') == f:
                    all_downloaded_ids.add(art['article_id_raw'])
    
    # 标记新文章
    for art_id in all_downloaded_ids:
        if art_id not in tracker['summarized_ids'] and art_id not in tracker['pending_ids']:
            tracker['pending_ids'].append(art_id)
    
    pending_count = len(tracker['pending_ids'])
    print(f"  Pending articles for podcast: {pending_count}")
    
    if pending_count >= PODCAST_BATCH_SIZE:
        # 收集这些文章的完整信息
        podcast_articles = []
        ids_to_summarize = tracker['pending_ids'][:PODCAST_BATCH_SIZE]
        
        for art_id in ids_to_summarize:
            if art_id in all_articles:
                art = all_articles[art_id]
                # 补充 affiliations（如果之前抓取了）
                if 'affiliations' not in art:
                    art['affiliations'] = []
                podcast_articles.append(art)
        
        if podcast_articles:
            tracker['batch_count'] += 1
            generate_podcast_md(podcast_articles, OUTPUT_DIR, tracker)
            
            # 移动已汇总的 ID
            for art_id in ids_to_summarize:
                tracker['pending_ids'].remove(art_id)
                tracker['summarized_ids'].append(art_id)
            tracker['last_summary'] = datetime.now().isoformat()
            
            print(f"  Podcast generated! Remaining pending: {len(tracker['pending_ids'])}")
    
    save_podcast_tracker(tracker)
    
    # ---- 总结 ----
    print(f"\n{'='*60}")
    print(f"Summary:")
    print(f"  Downloaded: {downloaded_count}")
    print(f"  Failed: {failed_count}")
    print(f"  Already existed: {len(articles_list) - len(to_download)}")
    print(f"  Podcast pending: {len(tracker['pending_ids'])}")
    print(f"  Podcast batches: {tracker['batch_count']}")
    print(f"  Cookie cache: {COOKIE_DIR}")
    print(f"  Output: {OUTPUT_DIR}")

if __name__ == "__main__":
    main()
