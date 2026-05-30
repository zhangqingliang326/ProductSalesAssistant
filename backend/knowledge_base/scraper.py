"""
Web scraping - extract product info from Lenovo official site and JD
Enhanced: extracts JSON data from <script> tags, better structured data parsing
Uses Playwright for JS-rendered pages with httpx fallback
"""
import re
import json
import asyncio
import httpx
from bs4 import BeautifulSoup
from typing import Optional
from urllib.parse import urlparse

_PLAYWRIGHT_AVAILABLE = False
try:
    from playwright.async_api import async_playwright
    _PLAYWRIGHT_AVAILABLE = True
except ImportError:
    pass


def scrape_url(url: str) -> dict:
    """
    Scrape product info from a URL.
    Supports: lenovo.com.cn, jd.com
    Returns: {title, content, source, price, specs}
    """
    parsed = urlparse(url)
    domain = parsed.netloc.lower()

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    try:
        with httpx.Client(follow_redirects=True, timeout=30, headers=headers) as client:
            resp = client.get(url)
            resp.encoding = "utf-8"
            html = resp.text
    except Exception as e:
        return {"error": f"抓取失败: {str(e)}"}

    soup = BeautifulSoup(html, "lxml")

    # Remove scripts and styles
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()

    if "lenovo.com.cn" in domain:
        return _scrape_lenovo(soup, url, html)
    elif "jd.com" in domain:
        return _scrape_jd(soup, url, html)
    else:
        return _scrape_generic(soup, url, html)


def _extract_json_from_scripts(html: str) -> list[dict]:
    """Extract JSON objects embedded in <script> tags"""
    results = []
    # Find all script tags with potential JSON data
    patterns = [
        r'window\.__INITIAL_STATE__\s*=\s*({.*?});',
        r'window\.__data__\s*=\s*({.*?});',
        r'window\.productInfo\s*=\s*({.*?});',
        r'window\.__NUXT__\s*=\s*({.*?});',
        r'window\.__NEXT_DATA__\s*=\s*({.*?});',
        r'var\s+product\s*=\s*({.*?});',
        r'var\s+data\s*=\s*({.*?});',
    ]
    for pattern in patterns:
        matches = re.findall(pattern, html, re.DOTALL)
        for match in matches:
            try:
                obj = json.loads(match)
                results.append(obj)
            except (json.JSONDecodeError, ValueError):
                pass

    # Also look for JSON-LD structured data
    ld_pattern = r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>'
    for match in re.findall(ld_pattern, html, re.DOTALL | re.IGNORECASE):
        try:
            obj = json.loads(match)
            results.append(obj)
        except (json.JSONDecodeError, ValueError):
            pass

    return results


def _safe_get(d: dict, *keys, default=""):
    """Safely get nested dict value"""
    current = d
    for key in keys:
        if isinstance(current, dict) and key in current:
            current = current[key]
        else:
            return default
    return current if current else default


def _format_spec_list(specs: list[tuple]) -> str:
    """Format spec key-value pairs into text"""
    return "\n".join(f"{k}: {v}" for k, v in specs if k and v)


def _scrape_lenovo(soup, url: str, raw_html: str = "") -> dict:
    """Scrape Lenovo official site product page — enhanced with JSON extraction"""
    # Try extracting from embedded JSON first (richer data)
    json_data_list = _extract_json_from_scripts(raw_html or str(soup))

    title = ""
    price = ""
    specs = []
    descriptions = []

    for jd in json_data_list:
        # Try common Lenovo JSON structures
        t = _safe_get(jd, "productName") or _safe_get(jd, "name") or _safe_get(jd, "title")
        if t and not title:
            title = str(t)

        p = _safe_get(jd, "price") or _safe_get(jd, "minPrice") or _safe_get(jd, "salePrice")
        if p and not price:
            price = str(p)

        # Look for specs in various JSON structures
        spec_dict = (
            _safe_get(jd, "specs") or
            _safe_get(jd, "parameters") or
            _safe_get(jd, "productSpec") or
            _safe_get(jd, "attribute")
        )
        if isinstance(spec_dict, dict):
            for k, v in spec_dict.items():
                if isinstance(v, (str, int, float)):
                    specs.append((str(k), str(v)))

        # Look for description
        desc = (
            _safe_get(jd, "description") or
            _safe_get(jd, "productDesc") or
            _safe_get(jd, "intro")
        )
        if desc and len(desc) > 10:
            descriptions.append(str(desc))

    # Fallback: HTML extraction
    if not title:
        title_tag = soup.find("h1") or soup.find("title")
        if title_tag:
            title = title_tag.get_text(strip=True)

    if not price:
        price_tag = soup.find(class_=re.compile("price", re.I))
        if price_tag:
            price = price_tag.get_text(strip=True)

    if not specs:
        spec_tables = soup.find_all("table")
        for table in spec_tables:
            rows = table.find_all("tr")
            for row in rows:
                cells = row.find_all(["td", "th"])
                if len(cells) >= 2:
                    key = cells[0].get_text(strip=True)
                    val = cells[1].get_text(strip=True)
                    if key and val and len(val) < 200:
                        specs.append((key, val))

        spec_lists = soup.find_all(class_=re.compile("spec|param|配置|规格", re.I))
        for sl in spec_lists:
            items = sl.find_all("li") or sl.find_all("div")
            for item in items:
                text = item.get_text(strip=True)
                if text and ":" in text and len(text) < 200:
                    parts = text.split(":", 1)
                    specs.append((parts[0].strip(), parts[1].strip()))

    if not descriptions:
        desc_sections = soup.find_all(class_=re.compile("desc|feature|detail|intro|产品介绍|卖点", re.I))
        for sec in desc_sections:
            text = sec.get_text(separator="\n", strip=True)
            if text and len(text) > 20:
                descriptions.append(text[:1000])

    # Build content
    content_parts = []
    if title:
        content_parts.append(f"产品名称: {title}")
    if price:
        content_parts.append(f"价格: {price}")
    if specs:
        content_parts.append("规格参数:\n" + _format_spec_list(specs[:40]))
    if descriptions:
        content_parts.append("产品介绍:\n" + "\n".join(descriptions[:5]))

    if not content_parts:
        body = soup.find("body")
        text = body.get_text(separator="\n", strip=True) if body else ""
        content_parts.append(text[:3000])

    return {
        "title": title or "联想产品",
        "content": "\n\n".join(content_parts)[:8000],
        "source": "联想官网",
        "url": url,
    }


def _scrape_jd(soup, url: str, raw_html: str = "") -> dict:
    """Scrape JD product page — enhanced with JSON extraction"""
    json_data_list = _extract_json_from_scripts(raw_html or str(soup))

    title = ""
    price = ""
    specs = []
    description = ""
    reviews_summary = ""

    # Try JSON data first
    for jd in json_data_list:
        # JD product data is often in a specific structure
        product = (
            _safe_get(jd, "product") or
            _safe_get(jd, "productInfo") or
            _safe_get(jd, "item") or
            jd if isinstance(jd, dict) else {}
        )
        if isinstance(product, dict):
            t = _safe_get(product, "name") or _safe_get(product, "skuName") or _safe_get(product, "title")
            if t and not title:
                title = str(t)

            p = (
                _safe_get(product, "price") or
                _safe_get(product, "salePrice") or
                _safe_get(product, "jprice")
            )
            if p and not price:
                price = str(p)

            # Specs from product attributes
            attrs = (
                _safe_get(product, "attributes") or
                _safe_get(product, "specs") or
                _safe_get(product, "param")
            )
            if isinstance(attrs, list):
                for attr in attrs:
                    if isinstance(attr, dict):
                        k = _safe_get(attr, "name") or _safe_get(attr, "key") or _safe_get(attr, "attributeName")
                        v = _safe_get(attr, "value") or _safe_get(attr, "attributeValue")
                        if k and v:
                            specs.append((str(k), str(v)))

            # Description
            desc = _safe_get(product, "desc") or _safe_get(product, "introduction") or _safe_get(product, "detail")
            if desc and len(str(desc)) > 10:
                description = str(desc)[:3000]

    # Fallback: HTML extraction
    if not title:
        title_tag = soup.find("div", class_=re.compile("sku-name", re.I))
        if title_tag:
            title = title_tag.get_text(strip=True)
        if not title:
            title_tag = soup.find("title")
            if title_tag:
                title = title_tag.get_text(strip=True)

    if not price:
        price_tag = soup.find("span", class_=re.compile("price", re.I))
        if price_tag:
            price = price_tag.get_text(strip=True)
        if not price:
            price_meta = soup.find("meta", property="product:price:amount")
            if price_meta:
                price = price_meta.get("content", "")

    if not specs:
        param_items = soup.find_all(class_=re.compile("parameter|itemprop|ProductParam", re.I))
        for item in param_items:
            rows = item.find_all("li") or item.find_all("tr") or item.find_all("div")
            for row in rows:
                text = row.get_text(strip=True)
                if text and ":" in text and len(text) < 200:
                    parts = text.split(":", 1)
                    specs.append((parts[0].strip(), parts[1].strip()))

        # Also try itemprop pattern
        for item in soup.find_all(attrs={"itemprop": True}):
            prop = item.get("itemprop", "")
            val = item.get_text(strip=True)
            if prop and val and len(val) < 200:
                specs.append((prop, val))

    if not description:
        desc_tag = soup.find("div", class_=re.compile("detail|desc|content|parameter", re.I))
        if desc_tag:
            description = desc_tag.get_text(separator="\n", strip=True)[:5000]

    comment_tag = soup.find("div", class_=re.compile("comment|review", re.I))
    if comment_tag:
        reviews_summary = comment_tag.get_text(separator="\n", strip=True)[:1500]

    content_parts = []
    if title:
        content_parts.append(f"产品名称: {title}")
    if price:
        content_parts.append(f"价格: {price}")
    if specs:
        content_parts.append("规格参数:\n" + _format_spec_list(specs[:40]))
    if description:
        content_parts.append(f"商品详情:\n{description}")
    if reviews_summary:
        content_parts.append(f"用户评价摘要:\n{reviews_summary}")

    if not content_parts:
        body = soup.find("body")
        text = body.get_text(separator="\n", strip=True) if body else ""
        content_parts.append(text[:5000])

    return {
        "title": title or "京东商品",
        "content": "\n\n".join(content_parts)[:8000],
        "source": "京东",
        "url": url,
    }


def _scrape_generic(soup, url: str, raw_html: str = "") -> dict:
    """Generic fallback scraper"""
    json_data_list = _extract_json_from_scripts(raw_html or str(soup))

    title = ""
    for jd in json_data_list:
        t = _safe_get(jd, "title") or _safe_get(jd, "name") or _safe_get(jd, "headline")
        if t:
            title = str(t)
            break

    if not title:
        title_tag = soup.find("title") or soup.find("h1")
        if title_tag:
            title = title_tag.get_text(strip=True)

    body = soup.find("body")
    text = body.get_text(separator="\n", strip=True) if body else ""
    text = re.sub(r'\n{3,}', '\n\n', text)

    content_parts = []
    if title:
        content_parts.append(f"页面标题: {title}")
    if text:
        content_parts.append(text[:5000])

    return {
        "title": title or "网页内容",
        "content": "\n\n".join(content_parts)[:8000],
        "source": f"网页({urlparse(url).netloc})",
        "url": url,
    }


# ============ Playwright-based scraping (JS-rendered pages) ============

async def _scrape_with_playwright(url: str) -> dict:
    """Scrape using Playwright - renders JS, extracts deep content"""
    if not _PLAYWRIGHT_AVAILABLE:
        return {"error": "Playwright 未安装，请运行: playwright install chromium"}

    parsed = urlparse(url)
    domain = parsed.netloc.lower()

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--no-sandbox',
                '--disable-dev-shm-usage',
            ]
        )
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="zh-CN",
            viewport={"width": 1920, "height": 1080},
            timezone_id="Asia/Shanghai",
            extra_http_headers={
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            }
        )
        # Remove webdriver flag
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            delete navigator.__proto__.webdriver;
        """)

        page = await context.new_page()

        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            # Wait for network to settle (dynamic content)
            await page.wait_for_load_state("networkidle", timeout=10000)
        except Exception:
            pass  # Continue even if timeout

        # Scroll down to trigger lazy loading
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight / 3)")
        await page.wait_for_timeout(500)
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight * 2 / 3)")
        await page.wait_for_timeout(500)
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await page.wait_for_timeout(1000)

        # Extract page content
        html = await page.content()
        title = await page.title()

        # Try to get structured data from page
        structured = await page.evaluate("""() => {
            const result = {};
            // Try common JS object patterns
            for (const key of ['__INITIAL_STATE__', '__data__', 'productInfo', '__NUXT__', '__NEXT_DATA__', 'product']) {
                if (window[key]) result[key] = window[key];
            }
            // Get all JSON-LD
            const ldScripts = document.querySelectorAll('script[type="application/ld+json"]');
            result['jsonLd'] = [];
            ldScripts.forEach(s => {
                try { result['jsonLd'].push(JSON.parse(s.textContent)); } catch(e) {}
            });
            // Meta tags
            result['meta'] = {};
            document.querySelectorAll('meta[property], meta[name]').forEach(m => {
                const k = m.getAttribute('property') || m.getAttribute('name');
                const v = m.getAttribute('content');
                if (k && v) result['meta'][k] = v;
            });
            return result;
        }""")

        # Extract visible text (deep content) - smarter extraction targeting content areas
        visible_text = await page.evaluate("""() => {
            const sections = [];

            // Helper to extract text from elements matching selectors
            function extractSelectors(selectors) {
                selectors.forEach(sel => {
                    document.querySelectorAll(sel).forEach(el => {
                        const text = el.innerText?.trim();
                        if (text && text.length > 20) sections.push(text);
                    });
                });
            }

            // Lenovo product pages - target main content
            if (window.location.hostname.includes('lenovo.com.cn')) {
                extractSelectors([
                    '.product-content', '.product-detail', '.product-intro',
                    '.spec-table', '.parameter-table', '.feature-list',
                    'article', '.news-content', '.article-content',
                    '.product-advantage', '.selling-points',
                    '[class*="detail"]', '[class*="intro"]',
                    '[class*="spec"]', '[class*="param"]', '[class*="配置"]', '[class*="规格"]'
                ]);
            }

            // JD product pages - target product details
            if (window.location.hostname.includes('jd.com')) {
                extractSelectors([
                    '.detail', '.product-intro', '.p-parameter',
                    '.summary', '.spec-list', '.parameter',
                    '[class*="detail"]', '[class*="param"]', '[class*="spec"]',
                    '[class*="content"]', '[class*="desc"]',
                    'table'
                ]);
            }

            // Generic: try to get main content area
            if (sections.length === 0) {
                const mainSelectors = ['main', 'article', '.content', '#content', '.main-content'];
                for (const sel of mainSelectors) {
                    const el = document.querySelector(sel);
                    if (el) {
                        const text = el.innerText?.trim();
                        if (text && text.length > 50) {
                            sections.push(text);
                            break;
                        }
                    }
                }
            }

            // If still nothing, get body text but heavily filter
            if (sections.length === 0) {
                const clone = document.body.cloneNode(true);
                // Remove noise elements aggressively
                const noiseSelectors = [
                    'script', 'style', 'noscript', 'iframe',
                    'nav', 'header', 'footer', '[role="navigation"]', '[role="banner"]', '[role="contentinfo"]',
                    '.header', '.nav', '.navbar', '.menu', '.sidebar', '.footer',
                    '.recommend', '.related', '.you-may-like', '.guess-you-like',
                    '.breadcrumb', '.crumb', '[class*="recommend"]', '[class*="related"]',
                    '[class*="breadcrumb"]', '[class*="crumb"]',
                    '.location', '.address', '[class*="location"]', '[class*="address"]',
                    '.shortcut', '.top-bar', '.header-bar',
                    '[style*="display:none"]', '[style*="visibility:hidden"]', '[hidden]'
                ];
                clone.querySelectorAll(noiseSelectors.join(',')).forEach(el => el.remove());
                const text = clone.innerText?.trim();
                if (text && text.length > 50) sections.push(text);
            }

            return sections.join('\\n\\n---\\n\\n');
        }""")

        await browser.close()

        # Parse with BeautifulSoup
        soup = BeautifulSoup(html, "lxml")

        # Now use the same extraction logic as the HTML scraper
        if "lenovo.com.cn" in domain:
            return _scrape_lenovo_rendered(soup, url, html, structured, visible_text)
        elif "jd.com" in domain:
            return _scrape_jd_rendered(soup, url, html, structured, visible_text)
        else:
            return _scrape_generic_rendered(soup, url, html, structured, visible_text)


def _scrape_lenovo_rendered(soup, url, raw_html, structured, visible_text) -> dict:
    """Lenovo extraction with Playwright-rendered data"""
    title = ""
    price = ""
    specs = []
    descriptions = []

    # Use structured data from JS
    for key in ["__INITIAL_STATE__", "__data__", "productInfo", "__NUXT__", "__NEXT_DATA__"]:
        jd = structured.get(key, {})
        t = _safe_get(jd, "productName") or _safe_get(jd, "name") or _safe_get(jd, "title")
        if t and not title:
            title = str(t)
        p = _safe_get(jd, "price") or _safe_get(jd, "minPrice") or _safe_get(jd, "salePrice")
        if p and not price:
            price = str(p)

        spec_dict = (
            _safe_get(jd, "specs") or _safe_get(jd, "parameters") or
            _safe_get(jd, "productSpec") or _safe_get(jd, "attribute") or
            _safe_get(jd, "specification")
        )
        if isinstance(spec_dict, dict):
            for k, v in spec_dict.items():
                if isinstance(v, (str, int, float)) and str(v).strip():
                    specs.append((str(k), str(v)))

        desc = _safe_get(jd, "description") or _safe_get(jd, "productDesc") or _safe_get(jd, "intro")
        if desc and len(str(desc)) > 10:
            descriptions.append(str(desc)[:2000])

    # JSON-LD fallback
    if not title and structured.get("jsonLd"):
        for ld in structured["jsonLd"]:
            if isinstance(ld, dict):
                t = ld.get("name") or ld.get("headline")
                if t:
                    title = str(t)
                    break

    # Meta fallback
    if not title:
        title = structured.get("meta", {}).get("og:title", "") or structured.get("meta", {}).get("title", "")

    # Visible text as ultimate fallback (deeper than soup)
    if not title:
        title_tag = soup.find("h1")
        if title_tag:
            title = title_tag.get_text(strip=True)

    if not price:
        price = structured.get("meta", {}).get("product:price:amount", "")

    # Extract specs from visible text if still empty
    if not specs and visible_text:
        for line in visible_text.split("\n"):
            line = line.strip()
            if ":" in line and len(line) < 200 and len(line) > 3:
                parts = line.split(":", 1)
                if len(parts) == 2 and parts[0].strip() and parts[1].strip():
                    specs.append((parts[0].strip(), parts[1].strip()))

    if not descriptions and visible_text:
        descriptions.append(visible_text[:6000])

    content_parts = []
    if title:
        content_parts.append(f"产品名称: {title}")
    if price:
        content_parts.append(f"价格: {price}")
    if specs:
        content_parts.append("规格参数:\n" + _format_spec_list(specs[:50]))
    if descriptions:
        content_parts.append("产品介绍:\n" + "\n".join(descriptions[:5]))

    return {
        "title": title or "联想产品",
        "content": "\n\n".join(content_parts)[:10000],
        "source": "联想官网(JS渲染)",
        "url": url,
    }


def _scrape_jd_rendered(soup, url, raw_html, structured, visible_text) -> dict:
    """JD extraction with Playwright-rendered data"""
    title = ""
    price = ""
    specs = []
    description = ""

    for key in ["__INITIAL_STATE__", "__data__", "productInfo", "__NUXT__", "__NEXT_DATA__", "product"]:
        jd = structured.get(key, {})
        product = (
            _safe_get(jd, "product") or _safe_get(jd, "productInfo") or
            _safe_get(jd, "item") or jd if isinstance(jd, dict) else {}
        )
        if isinstance(product, dict):
            t = _safe_get(product, "name") or _safe_get(product, "skuName") or _safe_get(product, "title")
            if t and not title:
                title = str(t)
            p = _safe_get(product, "price") or _safe_get(product, "salePrice") or _safe_get(product, "jprice")
            if p and not price:
                price = str(p)

            attrs = _safe_get(product, "attributes") or _safe_get(product, "specs") or _safe_get(product, "param")
            if isinstance(attrs, list):
                for attr in attrs:
                    if isinstance(attr, dict):
                        k = _safe_get(attr, "name") or _safe_get(attr, "key") or _safe_get(attr, "attributeName")
                        v = _safe_get(attr, "value") or _safe_get(attr, "attributeValue")
                        if k and v:
                            specs.append((str(k), str(v)))

            desc = _safe_get(product, "desc") or _safe_get(product, "introduction") or _safe_get(product, "detail")
            if desc and len(str(desc)) > 10:
                description = str(desc)[:5000]

    # JSON-LD fallback
    if not title and structured.get("jsonLd"):
        for ld in structured["jsonLd"]:
            if isinstance(ld, dict):
                t = ld.get("name") or ld.get("headline")
                if t:
                    title = str(t)
                    break

    # Meta fallback
    if not title:
        title = structured.get("meta", {}).get("og:title", "")
    if not price:
        price = structured.get("meta", {}).get("product:price:amount", "")

    # Visible text extraction
    if not title:
        title_tag = soup.find("div", class_=re.compile("sku-name", re.I))
        if title_tag:
            title = title_tag.get_text(strip=True)

    if not specs and visible_text:
        for line in visible_text.split("\n"):
            line = line.strip()
            if ":" in line and len(line) < 200 and len(line) > 3:
                parts = line.split(":", 1)
                if len(parts) == 2 and parts[0].strip() and parts[1].strip():
                    specs.append((parts[0].strip(), parts[1].strip()))

    if not description and visible_text:
        description = visible_text[:8000]

    content_parts = []
    if title:
        content_parts.append(f"产品名称: {title}")
    if price:
        content_parts.append(f"价格: {price}")
    if specs:
        content_parts.append("规格参数:\n" + _format_spec_list(specs[:50]))
    if description:
        content_parts.append(f"商品详情:\n{description}")

    return {
        "title": title or "京东商品",
        "content": "\n\n".join(content_parts)[:10000],
        "source": "京东(JS渲染)",
        "url": url,
    }


def _scrape_generic_rendered(soup, url, raw_html, structured, visible_text) -> dict:
    """Generic extraction with Playwright-rendered data"""
    title = ""
    for key in ["__INITIAL_STATE__", "__data__", "__NUXT__", "__NEXT_DATA__"]:
        jd = structured.get(key, {})
        t = _safe_get(jd, "title") or _safe_get(jd, "name") or _safe_get(jd, "headline")
        if t:
            title = str(t)
            break

    if not title:
        title = structured.get("meta", {}).get("og:title", "")
    if not title:
        title_tag = soup.find("title") or soup.find("h1")
        if title_tag:
            title = title_tag.get_text(strip=True)

    text = visible_text if visible_text else ""
    text = re.sub(r'\n{3,}', '\n\n', text)

    content_parts = []
    if title:
        content_parts.append(f"页面标题: {title}")
    if text:
        content_parts.append(text[:8000])

    return {
        "title": title or "网页内容",
        "content": "\n\n".join(content_parts)[:10000],
        "source": f"网页({urlparse(url).netloc},JS渲染)",
        "url": url,
    }


def scrape_url(url: str, use_playwright: bool = True) -> dict:
    """
    Scrape product info from a URL.
    Supports: lenovo.com.cn, jd.com
    Uses Playwright for JS-rendered pages (primary), httpx as fallback.
    Returns: {title, content, source, price, specs}
    """
    parsed = urlparse(url)
    domain = parsed.netloc.lower()

    # Try Playwright first for deeper content extraction
    if use_playwright and _PLAYWRIGHT_AVAILABLE:
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result = loop.run_until_complete(_scrape_with_playwright(url))
                if result.get("content") and len(result.get("content", "")) > 100:
                    return result
            finally:
                loop.close()
        except Exception:
            pass  # Fall through to httpx

    # Fallback: httpx + BeautifulSoup
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    try:
        with httpx.Client(follow_redirects=True, timeout=30, headers=headers) as client:
            resp = client.get(url)
            resp.encoding = "utf-8"
            html = resp.text
    except Exception as e:
        return {"error": f"抓取失败: {str(e)}"}

    soup = BeautifulSoup(html, "lxml")

    # Remove scripts and styles
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()

    if "lenovo.com.cn" in domain:
        return _scrape_lenovo(soup, url, html)
    elif "jd.com" in domain:
        return _scrape_jd(soup, url, html)
    else:
        return _scrape_generic(soup, url, html)
