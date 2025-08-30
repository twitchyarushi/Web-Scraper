import time
import random
import json
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


website = "https://www.amazon.ae/Sony-Wh-1000Xm4-Cancelling-Bluetooth-Headphones/dp/B08F4XTS93/?_encoding=UTF8&pd_rd_w=nLYlj&content-id=amzn1.sym.231b7ea0-8455-44e3-b7e8-ef790ad82f4d%3Aamzn1.symc.9b8fba90-e74e-4690-b98f-edc36fe735a6&pf_rd_p=231b7ea0-8455-44e3-b7e8-ef790ad82f4d&pf_rd_r=RJC10A8V9V11A2HX22N4&pd_rd_wg=sZIt4&pd_rd_r=11c0d832-d4e2-4c68-8f23-82e833c60229&ref_=pd_hp_d_btf_ci_mcx_mr_ca_id_hp_d&th=1"
chromedriver_path = r'C:\Users\Lenovo\Desktop\scrape\chromedriver-win64\chromedriver.exe'
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36']

HEADLESS = False

with open('urls.txt', 'r') as f:
    urls = [line.strip() for line in f if line.strip()]

def get_driver():
    user_agent = random.choice(USER_AGENTS)
    options = webdriver.ChromeOptions()
    if HEADLESS:
        options.add_argument('--headless')
    options.add_argument(f'user-agent={user_agent}')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    # Suppress common warnings and deprecation messages
    options.add_argument('--log-level=3')  # Only show fatal errors
    options.add_argument('--silent')
    options.add_argument('--disable-logging')
    options.add_argument('--disable-gpu-logging')
    options.add_argument('--disable-software-rasterizer')
    options.add_experimental_option('excludeSwitches', ['enable-logging'])
    options.add_experimental_option('useAutomationExtension', False)
    return webdriver.Chrome(service=Service(chromedriver_path), options=options)

def extract_price(driver, wait):
    """Return a price string from an Amazon PDP.
    
    Amazon sometimes renders the full price inside an `.a-offscreen` element
    for screen readers, but other times only renders split parts under
    `.a-price-symbol`, `.a-price-whole`, `.a-price-fraction` inside an
    `aria-hidden="true"` container. This function handles both.
    """
    
    # 1) Try common full-price elements first (fast path)
    full_price_selectors = [
        '#corePriceDisplay_desktop_feature_div .a-offscreen',
        '#apex_desktop .a-offscreen',
        '#corePrice_feature_div .a-offscreen',
        'span.a-price > span.a-offscreen',
        'span.a-price.a-text-price span.a-offscreen',
    ]
    for selector in full_price_selectors:
        try:
            elem = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, selector)))
            text = (elem.get_attribute('innerText') or elem.text or '').strip()
            if text and any(ch.isdigit() for ch in text):
                return text
        except Exception:
            continue
    
    # 2) Reconstruct from visible split parts (aria-hidden container)
    # Try the most likely price blocks first
    container_selectors = [
        '#corePriceDisplay_desktop_feature_div',
        '#apex_desktop',
        '#corePrice_feature_div',
    ]
    
    def reconstruct_from_parts(root):
        try:
            currency_el = root.find_element(By.CSS_SELECTOR, '.a-price .a-price-symbol')
            whole_el = root.find_element(By.CSS_SELECTOR, '.a-price .a-price-whole')
            # fraction can be missing, default to 00
            fraction_els = root.find_elements(By.CSS_SELECTOR, '.a-price .a-price-fraction')
            fraction = fraction_els[0].text.strip() if fraction_els else '00'
            currency = currency_el.text.strip()
            whole = re.sub(r'[^0-9]', '', whole_el.text)
            if whole:
                return f"{currency} {whole}.{fraction}"
        except Exception:
            return None
        return None
    
    for container_sel in container_selectors:
        try:
            container = driver.find_element(By.CSS_SELECTOR, container_sel)
            price_text = reconstruct_from_parts(container)
            if price_text:
                return price_text
        except Exception:
            continue
    
    # 3) As a very broad fallback, look for any visible price widget on the page
    try:
        for price_wrapper in driver.find_elements(By.CSS_SELECTOR, 'span.a-price'):
            try:
                text = (
                    price_wrapper.find_element(By.CSS_SELECTOR, '.a-offscreen').text
                )
                text = text.strip()
                if text and any(ch.isdigit() for ch in text):
                    return text
            except Exception:
                # Try reconstructing
                try:
                    currency = price_wrapper.find_element(By.CSS_SELECTOR, '.a-price-symbol').text.strip()
                    whole = price_wrapper.find_element(By.CSS_SELECTOR, '.a-price-whole').text.strip()
                    whole = re.sub(r'[^0-9]', '', whole)
                    fraction_nodes = price_wrapper.find_elements(By.CSS_SELECTOR, '.a-price-fraction')
                    fraction = fraction_nodes[0].text.strip() if fraction_nodes else '00'
                    if whole:
                        return f"{currency} {whole}.{fraction}"
                except Exception:
                    continue
    except Exception:
        pass
    
    # 4) Final fallback to original selectors
    price_selectors = [
        (By.ID, 'priceblock_ourprice'),
        (By.ID, 'priceblock_dealprice'),
        (By.ID, 'priceblock_saleprice'),
        (By.CSS_SELECTOR, 'span.a-size-medium.a-color-price.priceBlockBuyingPriceString'),
        (By.ID, 'price_inside_buybox'),
        (By.ID, 'newBuyBoxPrice'),
        (By.ID, 'tp_price_block_total_price_ww'),
        (By.ID, 'sns-base-price'),
        (By.CSS_SELECTOR, '#buyNewSection .a-color-price'),
    ]
    
    for by, selector in price_selectors:
        try:
            price_elem = wait.until(EC.presence_of_element_located((by, selector)))
            price = price_elem.text.strip()
            if price:
                return price
        except:
            continue
    
    return None


def extract_amazon_product(driver):
    data = {}
    wait = WebDriverWait(driver, 20)

    # 1. Try to extract from JSON-LD (structured data)
    try:
        script = driver.find_element(By.XPATH, '//script[@type="application/ld+json"]')
        json_text = script.get_attribute('innerHTML')
        product_json = json.loads(json_text)
        data['title'] = product_json.get('name')
        brand_text = product_json.get('brand', {}).get('name') if isinstance(product_json.get('brand'), dict) else product_json.get('brand')
        if brand_text:
            # Remove "Visit the" and "Store" parts from brand text
            brand_text = re.sub(r'^Visit the\s+', '', brand_text)
            brand_text = re.sub(r'\s+Store$', '', brand_text)
        data['brand'] = brand_text
        data['gtin'] = product_json.get('gtin13') or product_json.get('gtin') or product_json.get('gtin8') or product_json.get('gtin12')
        data['sku'] = product_json.get('sku')
        data['description'] = product_json.get('description')
        data['image_urls'] = product_json.get('image') if isinstance(product_json.get('image'), list) else [product_json.get('image')] if product_json.get('image') else None
        # Price from JSON-LD
        data['price'] = product_json.get('offers', {}).get('price') if product_json.get('offers') else None
    except Exception as e:
        # Fallback to None if JSON-LD is not available
        data['title'] = None
        data['brand'] = None
        data['gtin'] = None
        data['sku'] = None
        data['description'] = None
        data['image_urls'] = None
        data['price'] = None

    # 2. Title (fallback)
    if not data['title']:
        try:
            data['title'] = wait.until(EC.presence_of_element_located((By.ID, 'productTitle'))).text.strip()
        except:
            data['title'] = None

    # 3. Brand (fallback)
    if not data['brand']:
        try:
            data['brand'] = driver.find_element(By.ID, 'bylineInfo').text.strip()
        except:
            data['brand'] = None

    # 4. Description enhancement with bullet points
    try:
        # Extract bullet points from the "About this item" section
        bullets = driver.find_elements(By.XPATH, '//ul[@class="a-unordered-list a-vertical a-spacing-mini"]/li/span')
        bullet_texts = [b.text.strip() for b in bullets if b.text.strip()]
        
        # If we have bullet points, add them to the description
        if bullet_texts and not data.get('description'):
            data['description'] = 'Product Features:\n' + '\n'.join([f"• {bullet}" for bullet in bullet_texts])
        elif bullet_texts and data.get('description'):
            # Append bullets to existing description
            data['description'] = data['description'] + '\n\nProduct Features:\n' + '\n'.join([f"• {bullet}" for bullet in bullet_texts])
    except:
        pass

    # 5. ASIN
    try:
        data['asin'] = driver.find_element(By.XPATH, '//input[@id="ASIN"]').get_attribute('value')
    except:
        data['asin'] = None

    # 6. Category / Breadcrumb
    try:
        crumbs = driver.find_elements(By.XPATH, '//ul[contains(@class, "a-unordered-list a-horizontal a-size-small")]/li/span/a')
        data['category'] = ' > '.join([c.text.strip() for c in crumbs if c.text.strip()])
    except:
        data['category'] = None

    # 7. Price (use robust extraction)
    data['price'] = extract_price(driver, wait) or data.get('price')

    # 8. Model Number, GTIN, SKU, etc. from product details table
    details = {}
    
    # Try multiple table selectors for different Amazon page layouts
    table_selectors = [
        '//table[@id="productDetails_techSpec_section_1"]//tr',
        '//table[@id="productDetails_detailBullets_sections1"]//tr',
        '//table[@id="productDetails_techSpec_section_2"]//tr',
        '//table[@id="productDetails_detailBullets_sections2"]//tr',
        '//div[@id="detailBullets_feature_div"]//li',
        '//div[@id="feature-bullets"]//li',
        '//div[contains(@class, "productDetails")]//tr',
        '//div[contains(@class, "detailBullets")]//li'
    ]
    
    # Special handling for detailBullets_feature_div (newer Amazon layout)
    try:
        detail_bullets = driver.find_elements(By.CSS_SELECTOR, '#detailBullets_feature_div .a-list-item')
        for bullet in detail_bullets:
            try:
                text = bullet.text.strip()
                if ':' in text:
                    # Split on first colon to separate label and value
                    parts = text.split(':', 1)
                    if len(parts) == 2:
                        key = parts[0].strip().lower()
                        value = parts[1].strip()
                        details[key] = value
            except:
                continue
    except:
        pass
    
    for selector in table_selectors:
        try:
            elements = driver.find_elements(By.XPATH, selector)
            if elements:
                for elem in elements:
                    try:
                        if elem.tag_name == 'tr':
                            # Table row format
                            key_elem = elem.find_element(By.TAG_NAME, 'th')
                            value_elem = elem.find_element(By.TAG_NAME, 'td')
                            key = key_elem.text.strip().lower()
                            value = value_elem.text.strip()
                        else:
                            # List item format (detail bullets)
                            text = elem.text.strip()
                            if ':' in text:
                                key, value = text.split(':', 1)
                                key = key.strip().lower()
                                value = value.strip()
                            else:
                                continue
                        details[key] = value
                    except:
                        continue
                if details:  # If we found data, break
                    break
        except:
            continue
    
    # Model Number - try multiple field names
    data['model_number'] = (
        details.get('model number', None) or
        details.get('model', None) or
        details.get('product identifier', None) or
        details.get('item model number', None)
    )
    
    # GTIN (UPC/EAN/ISBN) - Multiple fallback strategies
    if not data.get('gtin'):
        # 1. Try product details table
        data['gtin'] = (
            details.get('upc', None) or 
            details.get('ean', None) or 
            details.get('isbn-13', None) or
            details.get('isbn', None) or
            details.get('gtin', None) or
            details.get('gtin-13', None) or
            details.get('gtin-12', None) or
            details.get('gtin-8', None)
        )
        
        # 2. Try to extract from product images (many show UPC/EAN codes)
        if not data.get('gtin'):
            try:
                # Look for images that might contain GTIN
                gtin_images = driver.find_elements(By.CSS_SELECTOR, 'img[alt*="UPC"], img[alt*="EAN"], img[alt*="barcode"], img[alt*="GTIN"]')
                for img in gtin_images:
                    alt_text = img.get_attribute('alt') or ''
                    # Extract numbers that look like GTINs (12-13 digits)
                    gtin_match = re.search(r'(\d{12,13})', alt_text)
                    if gtin_match:
                        data['gtin'] = gtin_match.group(1)
                        break
            except:
                pass
        
        # 3. Try to find GTIN in page text
        if not data.get('gtin'):
            try:
                page_text = driver.page_source
                # Look for common GTIN patterns
                gtin_patterns = [
                    r'UPC[:\s]*(\d{12,13})',
                    r'EAN[:\s]*(\d{12,13})',
                    r'GTIN[:\s]*(\d{12,13})',
                    r'(\d{12,13})',  # Any 12-13 digit number
                ]
                for pattern in gtin_patterns:
                    match = re.search(pattern, page_text, re.IGNORECASE)
                    if match:
                        data['gtin'] = match.group(1)
                        break
            except:
                pass
    
    # SKU - Multiple fallback strategies
    if not data.get('sku'):
        # 1. Try product details table
        data['sku'] = (
            details.get('item model number', None) or
            details.get('model number', None) or
            details.get('sku', None) or
            details.get('product code', None) or
            details.get('item number', None)
        )
        
        # 2. Try to extract from URL (ASIN for Amazon)
        if not data.get('sku'):
            try:
                url = driver.current_url
                # Extract ASIN from Amazon URL
                asin_match = re.search(r'/dp/([A-Z0-9]{10})', url)
                if asin_match:
                    data['sku'] = asin_match.group(1)
            except:
                pass
        
        # 3. Try to find SKU in page text
        if not data.get('sku'):
            try:
                page_text = driver.page_source
                # Look for common SKU patterns
                sku_patterns = [
                    r'SKU[:\s]*([A-Z0-9\-_]+)',
                    r'Product Code[:\s]*([A-Z0-9\-_]+)',
                    r'Item Number[:\s]*([A-Z0-9\-_]+)',
                    r'Model[:\s]*([A-Z0-9\-_]+)',
                ]
                for pattern in sku_patterns:
                    match = re.search(pattern, page_text, re.IGNORECASE)
                    if match:
                        data['sku'] = match.group(1)
                        break
            except:
                pass
    # Product Dimensions - try multiple field names
    data['dimensions'] = (
        details.get('product dimensions', None) or
        details.get('dimensions', None) or
        details.get('size', None)
    )
    
    # Size / Weight / Volume
    data['size_weight_volume'] = (
        details.get('item weight', None) or 
        details.get('weight', None) or
        details.get('product dimensions', None) or
        details.get('dimensions', None)
    )
    # Pack Size / Quantity
    data['pack_size'] = details.get('size', None) or details.get('quantity', None)
    # Colour / Variant / Flavour
    data['variant'] = details.get('color', None) or details.get('flavour', None)

    # 9. Description (try fallback)
    if not data.get('description'):
        try:
            desc_elem = wait.until(EC.presence_of_element_located((By.ID, 'productDescription')))
            data['description'] = desc_elem.text.strip()
        except:
            data['description'] = None

    # 10. Image URLs (fallback)
    if not data.get('image_urls'):
        try:
            images = driver.find_elements(By.XPATH, '//img[@id="landingImage"] | //div[@id="altImages"]//img')
            data['image_urls'] = [img.get_attribute('src') for img in images if img.get_attribute('src')]
        except:
            data['image_urls'] = None

    # 11. Product URL
    data['url'] = driver.current_url

    return data

def extract_carrefour_product(driver):
    data = {}
    try:
        # Find the JSON-LD script tag
        script = driver.find_element(By.XPATH, '//script[@type="application/ld+json"]')
        json_text = script.get_attribute('innerHTML')
        product_json = json.loads(json_text)
        data['title'] = product_json.get('name')
        data['brand'] = product_json.get('brand')
        data['sku'] = product_json.get('sku')
        data['description'] = product_json.get('description')
        data['image_urls'] = [product_json.get('image')] if product_json.get('image') else None
        data['price'] = product_json.get('offers', {}).get('price')
        data['currency'] = product_json.get('offers', {}).get('priceCurrency')
        data['availability'] = product_json.get('offers', {}).get('availability')
        data['url'] = driver.current_url
    except Exception as e:
        print(f"Error extracting JSON-LD: {e}")
        data['title'] = None
        data['brand'] = None
        data['sku'] = None
        data['description'] = None
        data['image_urls'] = None
        data['price'] = None
        data['currency'] = None
        data['availability'] = None
        data['url'] = driver.current_url
    return data

def extract_noon_product(driver):
    data = {}
    wait = WebDriverWait(driver, 20)
    
    # Initialize all fields
    data['title'] = None
    data['brand'] = None
    data['sku'] = None
    data['description'] = None
    data['image_urls'] = None
    data['price'] = None
    data['currency'] = None
    # data['availability'] = None  # Removed as per user request
    data['url'] = driver.current_url
    
    # 1. Try to extract from JSON-LD (structured data) first
    try:
        scripts = driver.find_elements(By.XPATH, '//script[@type="application/ld+json"]')
        for script in scripts:
            try:
                json_text = script.get_attribute('innerHTML')
                product_json = json.loads(json_text)
                if product_json.get('@type') == 'Product' or product_json.get('name'):
                    data['title'] = product_json.get('name') or data['title']
                    brand_text = product_json.get('brand', {}).get('name') if isinstance(product_json.get('brand'), dict) else product_json.get('brand')
                    if brand_text:
                        # Remove "Visit the" and "Store" parts from brand text
                        brand_text = re.sub(r'^Visit the\s+', '', brand_text)
                        brand_text = re.sub(r'\s+Store$', '', brand_text)
                    data['brand'] = brand_text or data['brand']
                    data['sku'] = product_json.get('sku') or data['sku']
                    data['description'] = product_json.get('description') or data['description']
                    # Handle image URLs
                    if product_json.get('image'):
                        if isinstance(product_json.get('image'), list):
                            data['image_urls'] = product_json.get('image')
                        else:
                            data['image_urls'] = [product_json.get('image')]
                    # Handle price
                    if product_json.get('offers'):
                        if isinstance(product_json.get('offers'), list) and len(product_json.get('offers')) > 0:
                            offer = product_json.get('offers')[0]
                        else:
                            offer = product_json.get('offers')
                        data['price'] = offer.get('price') or data['price']
                        data['currency'] = offer.get('priceCurrency') or data['currency']
                    break
            except Exception as e:
                continue
    except Exception as e:
        print(f"JSON-LD extraction failed: {e}")
    
    # 2. Title extraction - using the actual selector found
    if not data['title'] or data['title'] == 'noon':
        title_selectors = [
            'span.ProductTitle_title__vjUBn',  # Actual selector found
            'h1[data-qa="pdp-title"]',
            'h1[class*="title"]',
            'h1[class*="product"]',
            'h1[class*="pdp"]',
            'h1',
            '[data-qa="product-title"]',
            '[class*="product-title"]',
            '[class*="pdp-title"]',
            '[data-testid="product-title"]',
            '.product-title',
            '.pdp-title'
        ]
        for selector in title_selectors:
            try:
                title_elem = driver.find_element(By.CSS_SELECTOR, selector)
                title_text = title_elem.text.strip()
                if title_text and title_text.lower() != 'noon' and len(title_text) > 3:
                    data['title'] = title_text
                    break
            except:
                continue
    
    # 3. Brand extraction - more specific selectors
    if not data['brand']:
        brand_selectors = [
            'span.BrandStoreCtaV2_textContent__6tPjk.BrandStoreCtaV2_brandStoreText__vHbsJ',  # Specific Noon brand selector
            '[data-qa="pdp-brandName"]',
            '[class*="brand"]',
            '[class*="manufacturer"]',
            'span[class*="brand"]',
            'div[class*="brand"]',
            '[data-testid="brand"]',
            '.brand-name',
            '.manufacturer',
            'span[class*="BrandStoreCtaV2"]',  # Alternative brand selector
            '[class*="BrandStoreCtaV2"]'
        ]
        for selector in brand_selectors:
            try:
                brand_elem = driver.find_element(By.CSS_SELECTOR, selector)
                brand_text = brand_elem.text.strip()
                if brand_text and brand_text.lower() != 'noon':
                    data['brand'] = brand_text
                    break
            except:
                continue
    
    # 4. Price extraction - using the actual selector found
    if not data['price'] or '\n' in str(data['price']):
        price_selectors = [
            'span.PriceOfferV2_priceNowText__fk5kK',  # Actual selector found
            '[data-qa="pdp-price"]',
            '[class*="price"]',
            '[class*="amount"]',
            'span[class*="price"]',
            'div[class*="price"]',
            '[data-testid="price"]',
            '[class*="currency"]',
            '.price',
            '.amount'
        ]
        for selector in price_selectors:
            try:
                price_elem = driver.find_element(By.CSS_SELECTOR, selector)
                price_text = price_elem.text.strip()
                # Clean up price text - extract only the numeric price
                if price_text and any(char.isdigit() for char in price_text):
                    # Look for price patterns like "547.00" or "AED 547.00"
                    price_match = re.search(r'(\d+\.?\d*)', price_text.replace('\n', ' '))
                    if price_match:
                        data['price'] = price_match.group(1)
                        break
            except:
                continue
    
    # 5. Image URLs extraction - more comprehensive
    if not data['image_urls']:
        try:
            # Look for product images with multiple strategies
            image_selectors = [
                'img[data-qa="pdp-image-img"]',
                'img[class*="product"]',
                'img[class*="pdp"]',
                'img[alt*="product"]',
                'img[src*="product"]',
                '.product-image img',
                '.pdp-image img',
                '[data-qa="pdp-image"] img',
                '.image-gallery img',
                '.product-gallery img'
            ]
            images = []
            for selector in image_selectors:
                try:
                    img_elems = driver.find_elements(By.CSS_SELECTOR, selector)
                    for img in img_elems:
                        src = img.get_attribute('src')
                        if src and ('noon.com' in src or 'cdn.noon' in src) and src not in images:
                            images.append(src)
                except:
                    continue
            
            # If no images found with specific selectors, try a broader approach
            if not images:
                try:
                    all_images = driver.find_elements(By.TAG_NAME, 'img')
                    for img in all_images:
                        src = img.get_attribute('src')
                        alt = img.get_attribute('alt') or ''
                        if (src and ('noon.com' in src or 'cdn.noon' in src) and 
                            ('product' in alt.lower() or 'image' in alt.lower()) and 
                            src not in images):
                            images.append(src)
                except:
                    pass
            
            if images:
                data['image_urls'] = images
        except Exception as e:
            print(f"Image extraction failed: {e}")
    
    # 6. Description and bullet points extraction from highlights
    highlights_content = []
    try:
        # Multiple selectors for highlights to ensure we catch them
        highlight_selectors = [
            '.OverviewTab_highlightsCtr__ElEp2 ul li',
            '.OverviewTab_highlightsCtr_ELeP2 ul li',  # Alternative spelling
            '[class*="highlights"] ul li',
            '[class*="OverviewTab"] ul li',
            'section[class*="highlights"] ul li',
            '.highlights ul li',
            '.product-highlights ul li',
            '[data-qa="highlights"] ul li',
            '[data-testid="highlights"] ul li',
            'ul[class*="highlights"] li',
            'ul[class*="OverviewTab"] li'
        ]
        
        for selector in highlight_selectors:
            try:
                highlight_lis = driver.find_elements(By.CSS_SELECTOR, selector)
                if highlight_lis:
                    for li in highlight_lis:
                        txt = li.text.strip()
                        if txt and len(txt) > 3:  # Only add meaningful text
                            highlights_content.append(txt)
                    if highlights_content:  # If we found highlights, break
                        break
            except Exception as e:
                continue
        
        # If no highlights found with specific selectors, try a broader approach
        if not highlights_content:
            try:
                # Look for any list items that might contain highlights
                all_lis = driver.find_elements(By.CSS_SELECTOR, 'ul li')
                for li in all_lis:
                    txt = li.text.strip()
                    # Check if this looks like a highlight (contains keywords or is in a highlights section)
                    if (txt and len(txt) > 10 and 
                        any(keyword in txt.lower() for keyword in ['display', 'battery', 'charge', 'resistant', 'design', 'comfort', 'super', 'turbo', 'mAh', 'W', 'certification'])):
                        highlights_content.append(txt)
            except Exception as e:
                pass
                
    except Exception as e:
        print(f"Highlights extraction failed: {e}")
    
    if highlights_content:
        # Create a comprehensive description that includes highlights
        highlights_text = ' '.join([f"• {point}" for point in highlights_content])
        if data.get('description'):
            data['description'] = f"{data['description']}\n\nHighlights:\n{highlights_text}"
        else:
            data['description'] = f"Product Highlights:\n{highlights_text}"
    else:
        # fallback to previous description logic
        desc_selectors = [
            '[data-qa="pdp-description-text"]',
            '[class*="description"]',
            '[class*="details"]',
            '[class*="product-description"]',
            '.product-description',
            '.pdp-description',
            '[data-testid="description"]',
            '.description',
            '.product-details'
        ]
        for selector in desc_selectors:
            try:
                desc_elem = driver.find_element(By.CSS_SELECTOR, selector)
                desc_text = desc_elem.text.strip()
                if desc_text and desc_text != 'Item as shown\n80%' and len(desc_text) > 10:
                    data['description'] = desc_text
                    break
            except:
                continue
    
    # 7. SKU extraction from URL or page
    if not data['sku']:
        # Try to extract from URL first (this should work for noon.com)
        try:
            url = driver.current_url
            sku_match = re.search(r'/([A-Z0-9]+)/p/', url)
            if sku_match:
                data['sku'] = sku_match.group(1)
        except:
            pass
        
        # Try to find SKU in page content if not found in URL
        if not data['sku']:
            sku_selectors = [
                '[data-qa="sku"]',
                '[class*="sku"]',
                '[class*="product-id"]',
                '[class*="item-number"]',
                '[class*="product-code"]'
            ]
            for selector in sku_selectors:
                try:
                    sku_elem = driver.find_element(By.CSS_SELECTOR, selector)
                    if sku_elem.text.strip():
                        data['sku'] = sku_elem.text.strip()
                        break
                except:
                    continue
    
    # 8. Currency detection
    if not data['currency']:
        # Try to detect from price or page content
        try:
            price_text = data.get('price', '')
            if 'AED' in str(price_text) or 'د.إ' in str(price_text):
                data['currency'] = 'AED'
            elif 'USD' in str(price_text) or '$' in str(price_text):
                data['currency'] = 'USD'
            elif 'SAR' in str(price_text):
                data['currency'] = 'SAR'
            else:
                # Default to AED for noon.com UAE
                data['currency'] = 'AED'
        except:
            data['currency'] = 'AED'
    
    return data

for url in urls:
    print(f'Processing: {url}')
    driver = get_driver()
    try:
        driver.get(url)
        time.sleep(random.uniform(2, 5))
        if 'amazon.ae' in url:
            product = extract_amazon_product(driver)
            print(json.dumps(product, ensure_ascii=False, indent=2))
        elif 'carrefouruae.com' in url:
            product = extract_carrefour_product(driver)
            print(json.dumps(product, ensure_ascii=False, indent=2))
        elif 'noon.com' in url:
            product = extract_noon_product(driver)
            print(json.dumps(product, ensure_ascii=False, indent=2))
        else:
            print('  Unsupported site.')
    except Exception as e:
        print(f'  Error: {e}')
    finally:
        driver.quit()

    time.sleep(random.uniform(2, 5)) 
