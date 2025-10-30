"""Enhanced Credly badge scraper using Selenium with database integration."""

import time
import asyncio
from datetime import datetime
from typing import Dict, Optional
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service
from .config import config
from .database import db

class CredlyBadgeScraper:
    """Enhanced scraper for extracting certification details from Credly badge URLs."""
    
    def __init__(self):
        self.driver = None
        self._setup_driver()
    
    def _setup_driver(self):
        """Setup Chrome WebDriver with appropriate options."""
        chrome_options = Options()
        chrome_options.add_argument("--headless")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--window-size=1920,1080")
        chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")
        
        service = Service(ChromeDriverManager().install())
        self.driver = webdriver.Chrome(service=service, options=chrome_options)
    
    async def scrape_and_analyze_badge(self, url: str) -> Dict[str, any]:
        """
        Scrape certification details and calculate points with database storage.
        
        Args:
            url: Credly badge URL
            
        Returns:
            Dictionary containing all certification details and point analysis
        """
        # Check if we have cached data
        cached_data = await db.get_certification(url)
        if cached_data and self._is_cache_valid(cached_data):
            return self._format_cached_response(cached_data)
        
        # Scrape fresh data
        scraped_data = self.scrape_badge(url)
        
        if scraped_data.get('error'):
            return scraped_data
        
        # Calculate points and reasoning
        points, reasoning = config.calculate_points(
            scraped_data.get('cert_name', ''),
            scraped_data.get('issuer', '')
        )
        
        # Enhance data with point calculation
        enhanced_data = {
            **scraped_data,
            'points': points,
            'reasoning': reasoning,
            'analysis_timestamp': datetime.now().isoformat()
        }
        
        # Store in database
        await db.store_certification(enhanced_data)
        
        return enhanced_data
    
    def scrape_badge(self, url: str) -> Dict[str, Optional[str]]:
        """
        Scrape certification details from a Credly badge URL.
        
        Args:
            url: Credly badge URL
            
        Returns:
            Dictionary containing cert_name, issuer, expiration_date, and is_expired
        """
        try:
            print(f"Scraping badge: {url}")
            self.driver.get(url)
            wait = WebDriverWait(self.driver, 15)
            
            # Wait for page to load
            time.sleep(5)
            
            # Extract certification name
            cert_name = self._extract_cert_name(wait)
            print(f"Extracted cert name: {cert_name}")
            
            # Extract issuer
            issuer = self._extract_issuer(wait)
            print(f"Extracted issuer: {issuer}")
            
            # Extract expiration information
            expiration_date, is_expired = self._extract_expiration_info(wait)
            print(f"Expiration info - Date: {expiration_date}, Expired: {is_expired}")
            
            return {
                "cert_name": cert_name,
                "issuer": issuer,
                "expiration_date": expiration_date,
                "is_expired": is_expired,
                "url": url,
                "scraped_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            print(f"Error scraping badge: {str(e)}")
            return {
                "cert_name": None,
                "issuer": None,
                "expiration_date": None,
                "is_expired": None,
                "url": url,
                "error": str(e),
                "scraped_at": datetime.now().isoformat()
            }
    
    def _extract_cert_name(self, wait: WebDriverWait) -> Optional[str]:
        """Extract certification name from the page."""
        selectors = [
            "h1.cr-standard-grid-container__title",
            "h1[data-cy='badge-title']",
            ".badge-title",
            "h1.badge-name",
            ".cr-standard-grid-container__title",
            "h1",
            ".badge-details h1"
        ]
        
        for selector in selectors:
            try:
                element = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, selector)))
                text = element.text.strip()
                if text and len(text) > 3:  # Basic validation
                    return text
            except (TimeoutException, NoSuchElementException):
                continue
        
        # Fallback: try to extract from page title
        try:
            title = self.driver.title
            if "Credly" in title and "|" in title:
                return title.split("|")[0].strip()
        except:
            pass
        
        return None
    
    def _extract_issuer(self, wait: WebDriverWait) -> Optional[str]:
        """Extract issuer information from the page."""
        selectors = [
            ".cr-standard-grid-container__subtitle",
            "[data-cy='badge-issuer']",
            ".badge-issuer",
            ".issuer-name",
            ".badge-issuer-name",
            ".organization-name"
        ]
        
        for selector in selectors:
            try:
                element = self.driver.find_element(By.CSS_SELECTOR, selector)
                text = element.text.strip()
                if text and len(text) > 2:
                    return text
            except NoSuchElementException:
                continue
        
        # Try to find issuer in meta tags
        try:
            meta_elements = self.driver.find_elements(By.TAG_NAME, "meta")
            for meta in meta_elements:
                if meta.get_attribute("property") == "og:site_name":
                    return meta.get_attribute("content")
        except:
            pass
        
        # Try to extract from URL or page content
        try:
            page_source = self.driver.page_source.lower()
            common_issuers = ["aws", "amazon", "microsoft", "google", "hashicorp", "cisco", "vmware", "oracle"]
            for issuer in common_issuers:
                if issuer in page_source:
                    return issuer.upper()
        except:
            pass
        
        return None
    
    def _extract_expiration_info(self, wait: WebDriverWait) -> tuple[Optional[str], Optional[bool]]:
        """Extract expiration date and status."""
        try:
            page_text = self.driver.page_source.lower()
            
            # Check for expired indicators
            expired_indicators = [
                "expired", "no longer valid", "has expired", "certificate expired",
                "badge expired", "certification expired"
            ]
            is_expired = any(indicator in page_text for indicator in expired_indicators)
            
            # Check for valid/active indicators
            valid_indicators = ["valid", "active", "current", "earned"]
            is_valid = any(indicator in page_text for indicator in valid_indicators)
            
            # If we found valid indicators but no expired indicators, assume it's active
            if is_valid and not is_expired:
                is_expired = False
            
            # Try to find specific expiration date
            expiration_selectors = [
                "[data-cy='expiration-date']",
                ".expiration-date",
                ".expires-on",
                ".valid-until",
                ".expiry-date"
            ]
            
            expiration_date = None
            for selector in expiration_selectors:
                try:
                    element = self.driver.find_element(By.CSS_SELECTOR, selector)
                    expiration_date = element.text.strip()
                    if expiration_date:
                        break
                except NoSuchElementException:
                    continue
            
            # If no specific date found, look for date patterns in text
            if not expiration_date:
                import re
                date_patterns = [
                    r'\b(?:expires?|expiration|valid until):?\s*(\w+\s+\d{1,2},?\s+\d{4})',
                    r'\b(?:expires?|expiration|valid until):?\s*(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{4})',
                    r'\b(\w+\s+\d{1,2},?\s+\d{4})\s*(?:expir|valid)',
                    r'\b(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{4})\s*(?:expir|valid)'
                ]
                
                for pattern in date_patterns:
                    match = re.search(pattern, page_text, re.IGNORECASE)
                    if match:
                        expiration_date = match.group(1)
                        break
            
            return expiration_date, is_expired
            
        except Exception as e:
            print(f"Error extracting expiration info: {str(e)}")
            return None, None
    
    def _is_cache_valid(self, cached_data: Dict, max_age_hours: int = 24) -> bool:
        """Check if cached data is still valid."""
        try:
            updated_at = datetime.fromisoformat(cached_data.get('updated_at', ''))
            age_hours = (datetime.now() - updated_at).total_seconds() / 3600
            return age_hours < max_age_hours
        except:
            return False
    
    def _format_cached_response(self, cached_data: Dict) -> Dict:
        """Format cached data for response."""
        return {
            "cert_name": cached_data.get('cert_name'),
            "issuer": cached_data.get('issuer'),
            "expiration_date": cached_data.get('expiration_date'),
            "is_expired": bool(cached_data.get('is_expired')),
            "points": cached_data.get('points'),
            "reasoning": cached_data.get('reasoning'),
            "url": cached_data.get('url'),
            "cached": True,
            "last_updated": cached_data.get('updated_at')
        }
    
    def close(self):
        """Close the WebDriver."""
        if self.driver:
            self.driver.quit()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

# Test function for development
async def test_scraper():
    """Test function for the scraper."""
    scraper = CredlyBadgeScraper()
    
    test_urls = [
        "https://www.credly.com/badges/e192db17-f8c5-46aa-8f99-8a565223f1d6",
        "https://www.credly.com/badges/90ee2ee9-f6cf-4d9b-8a52-f631d8644d58"
    ]
    
    try:
        for url in test_urls:
            print(f"\nTesting URL: {url}")
            result = await scraper.scrape_and_analyze_badge(url)
            print(f"Result: {result}")
    finally:
        scraper.close()

if __name__ == "__main__":
    asyncio.run(test_scraper())