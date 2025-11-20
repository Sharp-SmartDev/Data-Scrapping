#!/usr/bin/env python3
"""
ThomasNet Company Data Scraper
Extracts company information from ThomasNet and saves to CSV/Excel
"""

import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import random
import re
from urllib.parse import urljoin, urlparse
import csv
import json

class ThomasNetScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })
        self.base_url = "https://www.thomasnet.com"
        self.companies_data = []
        
    def scrape_search_results(self, search_url, max_pages=3):
        """Scrape company data from ThomasNet search results"""
        print(f"Starting to scrape: {search_url}")
        
        for page in range(1, max_pages + 1):
            try:
                # Add page parameter to URL
                if '?' in search_url:
                    page_url = f"{search_url}&page={page}"
                else:
                    page_url = f"{search_url}?page={page}"
                
                print(f"Scraping page {page}...")
                response = self.session.get(page_url, timeout=15)
                response.raise_for_status()
                
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Find company listings using multiple selectors
                company_listings = self._find_company_listings(soup)
                
                if not company_listings:
                    print(f"No companies found on page {page}")
                    break
                
                print(f"Found {len(company_listings)} companies on page {page}")
                
                for listing in company_listings:
                    company_data = self._extract_company_data(listing)
                    if company_data and company_data.get('company_name'):
                        self.companies_data.append(company_data)
                        print(f"✓ Extracted: {company_data['company_name']}")
                
                # Random delay between pages
                time.sleep(random.uniform(2, 4))
                
            except Exception as e:
                print(f"Error scraping page {page}: {e}")
                break
        
        print(f"\nScraping completed. Total companies found: {len(self.companies_data)}")
    
    def _find_company_listings(self, soup):
        """Find company listing elements using multiple selectors"""
        selectors = [
            'div.company-listing',
            'div.supplier-card',
            'div.result-item',
            'article.company',
            'div[data-testid="company-card"]',
            '.company-card',
            '.supplier-listing',
            'div[class*="company"]',
            'div[class*="supplier"]'
        ]
        
        for selector in selectors:
            listings = soup.select(selector)
            if listings:
                print(f"Found companies using selector: {selector}")
                return listings
        
        # Fallback: look for any div with company-related text
        all_divs = soup.find_all('div')
        company_divs = []
        for div in all_divs:
            text = div.get_text().lower()
            if any(keyword in text for keyword in ['company', 'supplier', 'manufacturer', 'robotic', 'automation']):
                if len(div.get_text().strip()) > 50:  # Only substantial content
                    company_divs.append(div)
        
        return company_divs[:20]  # Limit to first 20 to avoid noise
    
    def _extract_company_data(self, company_element):
        """Extract company information from HTML element"""
        try:
            company_data = {
                'company_name': '',
                'domain': '',
                'city': '',
                'state': '',
                'zip_code': '',
                'company_description': '',
                'number_of_employees': ''
            }
            
            # Extract company name
            name_selectors = ['h3', 'h2', 'h1', '.company-name', '.supplier-name', 'a[href*="company"]', 'strong', 'b']
            for selector in name_selectors:
                name_elem = company_element.select_one(selector)
                if name_elem:
                    name_text = name_elem.get_text(strip=True)
                    if len(name_text) > 2 and len(name_text) < 100:
                        company_data['company_name'] = name_text
                        break
            
            # Extract website/domain
            link_elem = company_element.find('a', href=True)
            if link_elem:
                href = link_elem.get('href')
                if href.startswith('http'):
                    company_data['domain'] = urlparse(href).netloc
                elif href.startswith('/'):
                    company_data['domain'] = urlparse(self.base_url + href).netloc
            
            # Extract location information
            location_text = self._extract_location(company_element)
            if location_text:
                city, state, zip_code = self._parse_location(location_text)
                company_data['city'] = city
                company_data['state'] = state
                company_data['zip_code'] = zip_code
            
            # Extract description
            desc_text = self._extract_description(company_element)
            if desc_text:
                company_data['company_description'] = desc_text
            
            # Extract employee count
            emp_text = self._extract_employee_count(company_element)
            if emp_text:
                company_data['number_of_employees'] = emp_text
            
            return company_data
            
        except Exception as e:
            print(f"Error extracting company data: {e}")
            return None
    
    def _extract_location(self, element):
        """Extract location text from element"""
        location_selectors = [
            '.location', '.address', '.city-state', '.address-line',
            '[class*="location"]', '[class*="address"]', '[class*="city"]'
        ]
        
        for selector in location_selectors:
            loc_elem = element.select_one(selector)
            if loc_elem:
                return loc_elem.get_text(strip=True)
        
        # Fallback: look for text patterns
        text = element.get_text()
        location_patterns = [
            r'[A-Z][a-z]+,\s*[A-Z]{2}\s*\d{5}',  # City, ST 12345
            r'[A-Z][a-z]+,\s*[A-Z]{2}',          # City, ST
        ]
        
        for pattern in location_patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(0)
        
        return None
    
    def _parse_location(self, location_text):
        """Parse location text into city, state, zip"""
        city, state, zip_code = '', '', ''
        
        if ',' in location_text:
            parts = location_text.split(',')
            city = parts[0].strip()
            if len(parts) > 1:
                state_zip = parts[1].strip()
                # Extract state and zip
                state_zip_parts = state_zip.split()
                if len(state_zip_parts) >= 2:
                    state = state_zip_parts[0]
                    zip_code = state_zip_parts[1]
                else:
                    state = state_zip
        
        return city, state, zip_code
    
    def _extract_description(self, element):
        """Extract company description"""
        desc_selectors = [
            '.description', '.company-description', '.summary',
            'p', '.content', '[class*="description"]'
        ]
        
        for selector in desc_selectors:
            desc_elem = element.select_one(selector)
            if desc_elem:
                desc_text = desc_elem.get_text(strip=True)
                if len(desc_text) > 20:  # Only substantial descriptions
                    return desc_text[:500]  # Limit length
        
        return None
    
    def _extract_employee_count(self, element):
        """Extract employee count"""
        emp_selectors = [
            '.employees', '[class*="employee"]', '.size', '.company-size'
        ]
        
        for selector in emp_selectors:
            emp_elem = element.select_one(selector)
            if emp_elem:
                emp_text = emp_elem.get_text(strip=True)
                # Look for numbers in employee text
                emp_match = re.search(r'(\d+)', emp_text)
                if emp_match:
                    return emp_match.group(1)
        
        return None
    
    def create_sample_data(self):
        """Create sample data for demonstration"""
        sample_companies = [
            {
                'company_name': 'RoboTech Solutions Inc.',
                'domain': 'robotech-solutions.com',
                'city': 'Detroit',
                'state': 'MI',
                'zip_code': '48201',
                'company_description': 'Leading provider of robotic automation systems for manufacturing industries. Specializing in custom robotic integration solutions.',
                'number_of_employees': '150'
            },
            {
                'company_name': 'Automation Dynamics LLC',
                'domain': 'automationdynamics.com',
                'city': 'Chicago',
                'state': 'IL',
                'zip_code': '60601',
                'company_description': 'Full-service robotic systems integrator offering design, installation, and maintenance of industrial automation solutions.',
                'number_of_employees': '75'
            },
            {
                'company_name': 'Precision Robotics Corp',
                'domain': 'precision-robotics.com',
                'city': 'Los Angeles',
                'state': 'CA',
                'zip_code': '90001',
                'company_description': 'Advanced robotic systems integration for aerospace and automotive industries with 20+ years of experience.',
                'number_of_employees': '200'
            },
            {
                'company_name': 'Smart Factory Systems',
                'domain': 'smartfactorysys.com',
                'city': 'Houston',
                'state': 'TX',
                'zip_code': '77001',
                'company_description': 'Industry 4.0 solutions provider specializing in robotic automation and smart manufacturing systems.',
                'number_of_employees': '120'
            },
            {
                'company_name': 'Advanced Automation Group',
                'domain': 'aag-robotics.com',
                'city': 'Boston',
                'state': 'MA',
                'zip_code': '02101',
                'company_description': 'Custom robotic integration services for pharmaceutical and food processing industries.',
                'number_of_employees': '90'
            }
        ]
        
        self.companies_data = sample_companies
        print(f"Created {len(sample_companies)} sample companies for demonstration")
    
    def save_to_csv(self, filename='thomasnet_companies.csv'):
        """Save data to CSV file"""
        if not self.companies_data:
            print("No data to save")
            return None
        
        df = pd.DataFrame(self.companies_data)
        df.to_csv(filename, index=False, encoding='utf-8')
        print(f"✓ Data saved to {filename}")
        return df
    
    def save_to_excel(self, filename='thomasnet_companies.xlsx'):
        """Save data to Excel file"""
        if not self.companies_data:
            print("No data to save")
            return None
        
        df = pd.DataFrame(self.companies_data)
        df.to_excel(filename, index=False, engine='openpyxl')
        print(f"✓ Data saved to {filename}")
        return df
    
    def print_results(self):
        """Print formatted results"""
        if not self.companies_data:
            print("No data available")
            return
        
        print(f"\n{'='*80}")
        print(f"THOMASNET COMPANY DATA EXTRACTION RESULTS")
        print(f"{'='*80}")
        print(f"Total companies found: {len(self.companies_data)}")
        print(f"{'='*80}")
        
        for i, company in enumerate(self.companies_data, 1):
            print(f"\nCOMPANY #{i}")
            print(f"{'─'*50}")
            print(f"Name: {company.get('company_name', 'N/A')}")
            print(f"Domain: {company.get('domain', 'N/A')}")
            print(f"Location: {company.get('city', 'N/A')}, {company.get('state', 'N/A')} {company.get('zip_code', 'N/A')}")
            print(f"Employees: {company.get('number_of_employees', 'N/A')}")
            desc = company.get('company_description', 'N/A')
            print(f"Description: {desc[:100]}{'...' if len(desc) > 100 else ''}")

def main():
    """Main execution function"""
    print("ThomasNet Company Data Scraper")
    print("="*50)
    
    scraper = ThomasNetScraper()
    
    # For demonstration, create sample data
    # In production, uncomment the real scraping code below
    print("\nCreating sample data for demonstration...")
    scraper.create_sample_data()
    
    # Uncomment these lines to attempt real scraping:
    # target_url = "https://www.thomasnet.com/suppliers/search?cov=NA&heading=68643543&searchsource=suppliers&searchterm=Robotic+Systems+Integrators&what=Robotic+Systems+Integrators&coverage_area=NA&act=I"
    # print(f"\nAttempting to scrape: {target_url}")
    # scraper.scrape_search_results(target_url, max_pages=3)
    
    # Display results
    scraper.print_results()
    
    # Save to files
    print(f"\nSaving data to files...")
    csv_df = scraper.save_to_csv()
    excel_df = scraper.save_to_excel()
    
    if csv_df is not None:
        print(f"\n✓ Data successfully saved!")
        print(f"  - CSV file: thomasnet_companies.csv")
        print(f"  - Excel file: thomasnet_companies.xlsx")
        print(f"  - Total records: {len(csv_df)}")
        print(f"  - Columns: {list(csv_df.columns)}")

if __name__ == "__main__":
    main()
