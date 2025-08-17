import io
import re
import random
import base64
import requests
import colorama
import logging
import aiohttp
import asyncio
import feedparser
import urllib.parse
import yfinance

import matplotlib.pyplot as plt
import pandas as pd

from dateutil.relativedelta import relativedelta
from matplotlib_inline.backend_inline import set_matplotlib_formats
from colorama import Back, Fore, Style
from dataclasses import dataclass
from typing import List, Dict, Tuple, Optional, Any
from company_information_scraper.app.utils import *
from company_information_scraper.app.settings import settings
from playwright.async_api import async_playwright, Browser, BrowserContext, Page, Locator
from datetime import datetime, timedelta


# Initialize Colorama for cross-platform compatibility
colorama.init()

# Instantiate Logger
logging.basicConfig(level = logging.INFO, format = "[%(name)s] - %(asctime)s - %(module)s - %(funcName)s - %(lineno)d - %(message)s", datefmt = "%d/%m/%Y %I:%M:%S %p", handlers=[logging.StreamHandler(), logging.FileHandler(filename = settings.log_file, mode='w', encoding='utf-8')])
logger = logging.getLogger("MODELS")

        
@dataclass
class Overview:
    """
    Orchestrator to manage Overview scraping, fallback APIs and related operations
    """
    company: str
    db_manager: DatabaseManager

    def __post_init__(self):
        """
        Instantiate Overview with the provided parameters
        """
        # Authentication states would be rotated
        self.authentication_states = [
            {
            'sites': ['glassdoor'],
            'proxy': "http://14ad2a1da701b:68666fb905@161.77.112.131:12323",
            'header': {
                    'sec-ch-ua': '"Chromium";v="131", "Not_A Brand";v="24"',
                    'sec-ch-ua-mobile': '?0',
                    'sec-ch-ua-platform': '"Linux"',
                    'upgrade-insecure-requests': '1',
                    'user-agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
                    'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
                    'sec-fetch-site': 'same-site',
                    'sec-fetch-mode': 'navigate',
                    'sec-fetch-user': '?1',
                    'sec-fetch-dest': 'document',
                    'accept-encoding': 'gzip, deflate, br, zstd',
                    'accept-language': 'en-US'
                },
            'auth_state': 'company_information_scraper/app/.auth/gd_state_1.json'
            }
        ]
    
        self.used_calls = 0
        self.base_url = "https://www.glassdoor.com"
        self.timeout = 150000

        self.browser: Browser = None
        self.context: BrowserContext = None
        self.page: Page = None

        self.bahivior_sim = HumanBehaviorSimulator()

        # Fallback API Configuration
        self.api_key = settings.rapid_api_key
        self.query_params = {
            "query": self.company,
            "limit": 1,
        }

        self.headers = {
            'x-app-id': '9da38c84-63ec-4167-b987-f07a8fd3d21b',
            'x-client-id': 'WpSCtxgRVtUWLO1905yPuj1lhu22',
            'x-api-key': settings.apyflux_api_key
        }

        self.request_endpoint = "https://gateway.apyflux.com/v1/company-search?"

    async def initialize_database_session(self):
        """
        Initialize the database manager session
        """
        await self.db_manager.initialize()

    
    async def get_by_api(self):
        """
        Returns company's overview by making a call to an external API
        """
        # get url-safe-query
        overview = None
        url_safe_query = urllib.parse.urlencode(self.query_params)
        timeout = aiohttp.ClientTimeout(total=30)
        endpoint_url = self.request_endpoint + url_safe_query

        # custom-summary-function
        def summarize(data):
            container = {}
            # extract general information
            container["status"] = data.get("status", '')
            container["request_id"] = data.get("request_id", '')
            container["query_parameters"] = data.get("parameters", {})

            # extract company information
            company_data = data.get("data", [{}])[0]
            container["company"] = {
                "company_id": company_data.get("company_id", ''),
                "name": company_data.get("name", ''),
                "company_link": company_data.get("company_link", ''),
                "rating": company_data.get("rating", ''),
                "review_count": company_data.get("review_count", ''),
                "salary_count": company_data.get("salary_count", ''),
                "job_count": company_data.get("job_count", ''),
                "headquarters_location": company_data.get("headquarters_location", ''),
                "logo": company_data.get("logo", ''),
                "company_size": company_data.get("company_size", ''),
                "company_size_category": company_data.get("company_size_category", ''),
                "company_description": company_data.get("company_description", ''),
                "industry": company_data.get("industry", ''),
                "website": company_data.get("website", ''),
                "company_type": company_data.get("company_type", ''),
                "revenue": company_data.get("revenue", ''),
                "year_founded": company_data.get("year_founded", ''),
                "stock": company_data.get("stock", ''),
                "ceo": company_data.get("ceo", ''),
                "ceo_rating": company_data.get("ceo_rating", ''),
                "business_outlook_rating": company_data.get("business_outlook_rating", ''),
                "career_opportunities_rating": company_data.get("career_opportunities_rating", ''),
                "compensation_and_benefits_rating": company_data.get("compensation_and_benefits_rating", ''),
                "culture_and_values_rating": company_data.get("culture_and_values_rating", ''),
                "diversity_and_inclusion_rating": company_data.get("diversity_and_inclusion_rating", ''),
                "recommend_to_friend_rating": company_data.get("recommend_to_friend_rating", ''),
                "senior_management_rating": company_data.get("senior_management_rating", ''),
                "work_life_balance_rating": company_data.get("work_life_balance_rating", ''),
            }

            # extract competitors
            container["competitors"] = [
                {"id": competitor.get("id", ''), "name": competitor.get("name", '')}
                for competitor in company_data.get("competitors", [])
            ]

            # extract office locations
            container["office_locations"] = [
                {"city": location.get("city", ''), "country": location.get("country", '')}
                for location in company_data.get("office_locations", [])
            ]

            # extract awards
            container["best_places_to_work_awards"] = [
                {"time_period": award.get("time_period", ''), "rank": award.get("rank", '')}
                for award in company_data.get("best_places_to_work_awards", [])
            ]

            # extract useful links
            container["useful_links"] = {
                "reviews_link": company_data.get("reviews_link", ''),
                "jobs_link": company_data.get("jobs_link", ''),
                "faq_link": company_data.get("faq_link", ''),
            }

            return container
        try:
            # get the calls aldready made to this API
            fetch_01 = Table(
                name = "overview_api",
                condition = {"api_name": "ov_api"}
            )
            self.used_calls = await self.database_manager.get_used_calls(table = fetch_01)

            async with aiohttp.ClientSession() as session:
                async with session.get(url = endpoint_url, headers = self.headers, timeout = timeout) as response:
                    data = await response.json()
                    logger.info(data)
                    overview = summarize(data)
            pass
        except Exception as e:
            logger.error(f"{Fore.RED}Failed to fetch overview response from fall back API => Error ({e}){Fore.RESET}")
        
        # Add to database | Update API Usage
        # Increment the used_calls
        self.used_calls += 1

        post_01 = Table(
            name = "overview_api",
            data = {"calls_made": self.used_calls},
            condition = {"api_name": "ov_api"}
        )

        await self.database_manager.update(post_01)

        return overview
    
    async def initialize_context(self):
        """
        Initialize playwright context with all the necessary configurations
        """
        playwright = await async_playwright().start()
        browser_args = [
            '--no-sandbox',
            '--disable-blink-features=AutomationControlled',
            '--disable-extensions',
            "--disable-infobars",
        ]

        launch_options = {
            "headless": False,
            "args": browser_args,
        }

        # Get a Two-Step-Randomized Authentication State
        auth_state = random.sample(self.authentication_states, k = len(self.authentication_states))[0]
        logger.info(auth_state)

        launch_options["proxy"] = {
            # Two-Step-Randomization
            "server": auth_state['proxy'],
            "username": settings.proxy_username,
            "password": settings.proxy_password,
        }

        # Two-Step-Randomization
        header = auth_state['header']


        self.browser = await playwright.chromium.launch(**launch_options, slow_mo=50)

        header['Connection'] = 'keep-alive'


        self.context = await self.browser.new_context(
            extra_http_headers=header,
            user_agent=header["user-agent"],
            viewport={"width": 1920, "height": 1080},
            locale = "en-US",
            timezone_id="Asia/Kolkata",
            storage_state= auth_state["auth_state"]
        )
        self.page = await self.context.new_page()

        # Add stealth modifications
        await self.context.add_init_script("""        
            //Webdriver Test
            Object.defineProperty(navigator, 'webdriver', {
                get: () => false,
            });
            //connection.rtt Test
            Object.defineProperty(navigator.connection, 'rtt', {
                get: () => 50,
            });
            //Plugins Length Test
            Object.defineProperty(navigator, 'plugins', {
                get: () => {
                    var ChromiumPDFPlugin = {};
                    ChromiumPDFPlugin.__proto__ = PluginArray.prototype;
                    return [ChromiumPDFPlugin];
                },
            });
            });
        """)
    
    async def company_search(self):
        """
        Perform company search on glassdoor and get the correct company's glassdoor page
        """
        # Navigate to glassdoor and initiate automated scraping
        await self.page.goto("https://www.glassdoor.com", timeout = self.timeout, wait_until = 'load')
        
        logger.info(f"Pre verification url : {self.page.url}")

        
        try:
            # First check for the elements => mandatory
            await self.page.wait_for_selector("button[data-test='search-button']", timeout=self.timeout, state='attached')
            await self.page.wait_for_selector("div[data-test='keyword-search-input-container']", timeout=self.timeout, state='attached')
            logger.info(f"{Fore.GREEN}Passed first check => selectors present")

            await asyncio.sleep(random.uniform(1.8, 2.4))

            # Reload Glassdoor - Prevent lazy loading      
            await self.page.reload(timeout=self.timeout, wait_until='networkidle')
            logger.info(f"{Fore.GREEN}Reloaded site to avoid un interactable elements")

            await asyncio.sleep(3)

            # Check for bad gateway
            refresh_count = 0
            while (refresh_count <= 3):
                bad_gateway = self.page.get_by_role("heading", name = "Bad gateway")
                if await bad_gateway.count() > 0:
                    await self.page.reload()
                    refresh_count += 1
                else:
                    break

            await asyncio.sleep(3)

            # Again wait until not verified
            await self.page.wait_for_selector("button[data-test='search-button']", timeout=self.timeout, state='attached')
            await self.page.wait_for_selector("div[data-test='keyword-search-input-container']", timeout=self.timeout, state='attached')
            logger.info(f"{Fore.GREEN}Passed final check => selectors present{Fore.RESET}")

        except Exception as e:
            logger.critical(f"{Fore.RED}Error - {e}{Fore.RESET}")

        await asyncio.sleep(random.uniform(2.8, 3.4))

        logger.info(f"Post Verification url: {self.page.url}")
        logger.info("Page has been loaded, starting automated scraping now ...")

        # 1st child extraction JS
        one_child_js = "el => el.childNodes[0].textContent.trim()"
        
        # Click the search box and make search
        search_box = self.page.locator("button[data-test='search-button']")
        count = await search_box.count()
        if await search_box.count() > 0:
            logger.info(count)
            # click the search box
            await search_box.click()
            await asyncio.sleep(random.uniform(1, 2))

            logger.info("Clicked search box")
            await asyncio.sleep(random.uniform(1, 1.8))
            await search_box.press_sequentially(self.company, delay = 150)
            logger.info(f"Typed {self.company}")

            # Look for the keyword search container => [focus on submit button]
            keyword_container = self.page.locator("div[data-test='keyword-search-input-container']")
            if await keyword_container.count() > 0:
                # Press Enter button
                await self.page.keyboard.press("Enter")

        # Check out the search results
        async def parse_results(page: Page)->List[Dict[str, Any]]:
            await self.page.wait_for_selector("div[class*='Results_container']")
            result_wrap = page.locator("div[class*='Results_container']")
            result = []
            if await result_wrap.count() > 0:
                company_module = result_wrap.locator("div[data-test='companies-module']")
                if await company_module.count() > 0:
                    # Get all the company's cards
                    company_cards = company_module.locator("div[data-test='company-card']")
                    card_count = await company_cards.count()
                    for i in range(card_count):
                        card = {}
                        company_card = company_cards.nth(i)
                        employer_container = company_card.locator("a div[class*='employerContainer']")
                        if await employer_container.count() > 0:
                            # Extract three criterias to judge validity
                            employer_name = employer_container.locator("div[class*='employerNameContainer']")
                            spans = employer_name.locator("span")
                            span_count = await spans.count()
                            # First Criteria - name, rating
                            if span_count > 0:
                                company_name = await spans.nth(0).inner_text()
                                card['company_name'] = company_name if company_name else ''
                                rating = await spans.nth(1).evaluate(one_child_js)
                                card['rating'] = float(rating) if rating else 0.0
                            # Second criteria - jobs, reviews, salaries
                            company_card_info = company_card.locator("div[class*='companyInfoContainer']")
                            if await company_card_info.count() > 0:
                                details_div = company_card_info.locator("div")
                                div_count = await details_div.count()
                                if div_count > 0: # In general => 3 [For simplicity => used a loop, this is a constant one O(1)]
                                    for j in range(div_count): 
                                        div = details_div.nth(j)
                                        # Extra check - ALways two spans
                                        spans = div.locator("span")
                                        if await spans.count() == 2:
                                            # Proceed ... 1st span => value, 2nd span => key
                                            value = await spans.nth(0).inner_text()
                                            if 'K' in value:
                                                value = float(value.strip().replace('K','')) * 1000
                                            else:
                                                value = float(value) if value else 0.0
                                            key = await spans.nth(1).inner_text()
                                            card[key] = value
                                            
                            result.append(card)
        
                    names = [k["company_name"] for k in result]
                    similarity_dict = get_cosine_similarity(self.company, names)
                    # Get the key with highest value => i.e. 1.0
                    max_key = max(similarity_dict, key = similarity_dict.get)
                    # Get the index of the key with highest value
                    index = list(similarity_dict.keys()).index(max_key)
                    selected_card = company_cards.nth(index)
                    await selected_card.click()
        
        await asyncio.sleep(random.uniform(2, 3))
        await parse_results(self.page)
    
    async def scrape(self):
        """
        Scrape company overview page
        """
        overview = {}

        # Overview scraping part is broken down into several modules
        async def scrape_module_1():
            """
            Scrape Logo, Name, company_link, company_size, headquarter location
            """
            nonlocal overview
            overview["company"] = {}

            # Verify whether we are doing scraping correctly by waiting for the emplyer header
            await self.page.wait_for_selector("div[class*='employerRatingContainer']", state='attached')

            header = self.page.locator("div[class*='employerRatingContainer']")
            if await header.count() > 0:
                img_element = header.locator("img")
                if await img_element.count() > 0:
                    img = await img_element.get_attribute("src")
                    overview["company"]["logo"] = img

            company_name = await self.page.locator("h1").inner_text()
            company_link =  self.page.url
            overview["company"]["name"] = company_name
            overview["company"]["company_link"] = company_link
            overview_div = self.page.locator('div[data-test="employerOverviewModule"]')

            if await overview_div.count() > 0:
                logger.info("Found the overview div container !")
                # Partially match a class
                company_details = overview_div.locator("ul[data-test='companyDetails']")
                if await company_details.count() > 0:
                    logger.info("Found the company details list !")
                    company_li = company_details.locator("li[class*='employerEntityContainer']")
                    items = await company_li.all_inner_texts()
                    # Refine the items
                    refined_items = []
                    for item in items:
                        if '-' in item and '/' not in item:
                            import re
                            match = re.search(r'[\[\(]([^\]\)]+)[\]\)]', item)
                            logger.info(match)
                            if match:
                                match = match.group(1)
                            refined_items.append(match)
                        else:
                            refined_items.append(item)

                    logger.info(items)
                    overview["company"]["website"], overview["company"]["headquarters_location"], overview["company"]["company_size"], overview["company"]['total_offices'], overview["company"]["stock"], overview["company"]["founded_at"], overview["company"]["revenue"], overview["company"]["industry"] = tuple(refined_items)

                    description_span = overview_div.locator("div span[data-test='employerDescription']")
                    description = None
                    if await description_span.count() > 0:
                        # Check for Read More button
                        import re
                        button = description_span.get_by_role("button", name=re.compile("read more", re.IGNORECASE))
                        if await button.count() > 0:
                            logger.info("Found read more button !")
                            await button.click()
                        # Extract Description
                        description = await description_span.inner_text()
                    overview["company"]["description"] = description if description else None
                
                # Get best places to work awards
                overview["best_places_to_work_awards"] = []
                bptw = overview_div.locator("div[class*='BPTWList']")
                if await bptw.count() > 0:
                    anchors = bptw.locator("a")
                    count = await anchors.count()
                    if count > 0:
                        for i in range(count):
                            anchor = anchors.nth(i)
                            year = await anchor.inner_text()
                            rank = bptw.locator("span").nth(i)
                            if await rank.count() > 0:
                                rank = await rank.inner_text()
                                if rank:
                                    rank = int(re.search(r'\d+', rank).group())
                                    award_details = {
                                        "time_period": year,
                                        "rank": rank
                                    }
                                    overview["best_places_to_work_awards"].append(award_details)
                                else:
                                    continue
                            else:
                                continue

        async def scrape_module_2():
            """
            Scrape review count, recomendation, CEO Approval and other ratings
            """
            nonlocal overview
            
            # Verify whether we are scraping correctly by waiting for the reviews module
            try:
                await self.page.wait_for_selector('div[data-test="employerReviewsModule"]')
            except Exception:
                pass

            # Extract review count, recomendation, CEO Approval
            review_div = self.page.locator('div[data-test="employerReviewsModule"]')
            if await review_div.count() > 0:
                rating = review_div.locator('div[data-test="rating-headline"] p')
                if await rating.count() > 0:
                    overview["company"]["rating"] = await rating.inner_text()
                else:
                    overview["company"]["rating"] = None

                approval = review_div.locator("p[data-test='recommendToFriend']")
                
                if await approval.count() > 0:
                    recommendation = await approval.inner_text()
                    overview["company"]["recommend_to_friend_rating"] = float(re.search(r'\d+', recommendation).group()) / 100
                else:
                    overview["company"]["recommend_to_friend_rating"] = None

                review_count = review_div.locator('p[data-test="review-count"]')

                if await review_count.count() > 0:
                    review_count = await review_count.inner_text()
                    match = int(re.search(r'\d+', review_count).group())
                    overview["company"]["review_count"] = match
                else:
                    overview["company"]["review_count"] = None

                ceo_overview = review_div.locator("div[data-test='ceo-overview']")
                
                # Extract ceo_image, ceo_name, ceo_approval
                if await ceo_overview.count() > 0:
                    ceo_image = ceo_overview.locator("div[data-type='image']")
                    if await ceo_image.count() > 0:
                        image_url = await ceo_image.get_attribute("image")
                        overview["company"]["ceo_image"] = image_url
                    ceo_details = ceo_overview.locator("div[class*='ceoDetails']")
                    if await ceo_details.count() > 0:
                        ceo_name = await ceo_details.locator("p").nth(0).inner_text()
                        ceo_approval = await ceo_details.locator("p").nth(1).inner_text()
                        if ceo_approval:
                            match = float(re.search(r'\d+', ceo_approval).group()) / 100
                            
                        overview["company"]["ceo"] = ceo_name if ceo_name else ''
                        overview["company"]["ceo_approval"] = match if match else ''
                
                # Get extra ratings and details
                extras = review_div.locator("div[data-test='industry-average-and-distribution']")
                if await extras.count() > 0:
                    stats = extras.locator("a[class*='review-overview_ratingContainer']")
                    if await stats.count() > 0:
                        rating_item = stats.locator("div[class*='ratingItem']")
                        rating_item_count = await rating_item.count()
                        for k in range(rating_item_count):
                            rating = rating_item.nth(k)
                            rating_keys = rating.locator("p").nth(1)
                            if await rating_keys.count() > 0:
                                rating_keys = await rating_keys.inner_text()

                            rating_fields = rating.locator("p").nth(0)
                            if await rating_fields.count() > 0:
                                rating_fields = await rating_fields.inner_texts()
                            # Refine rating_fields
                            rating_keys = [key.lower().strip().replace(' ', '_').replace('&', 'and').replace(',', '').replace('/', '_') for key in rating_keys if key.strip()]
                            ratings = dict(zip(rating_keys, rating_fields))
                            overview["company"]["additional_ratings"] = ratings
        
        async def scrape_module_3():
            """
            Scrape awards and accolades
            """
            nonlocal overview
            # Extract awards and accolades (if exist)
            awards_div = self.page.locator("div[data-test='employerAwardsModule']")
            if await awards_div.count() > 0:
                awards_ul = awards_div.locator("ul")
                if await awards_ul.count() > 0:
                    awards_li = awards_ul.locator("li")
                    if await awards_li.count() > 0:
                        awards = await awards_li.all_inner_texts()
                        awards = [award.lower().strip().replace("\xa0", ' ') for award in awards if award.strip()]
                        overview["awards_and_accolades"] = awards

        async def scrape_module_4():
            """
            Scrape Pledges and Certifications (if exist)
            """
            nonlocal overview

            # Extract pledges and certifications
            pledge_div = self.page.locator("div[data-test='pledgesAndCertificationsModule']")
            if await pledge_div.count() > 0:
                pledge_ul = pledge_div.locator("ul[data-test='pledgesAndCertificationsList']")
                if await pledge_ul.count() > 0:
                    pledge_list = await pledge_ul.locator("li").all_inner_texts()
                    pledge_list = [pledge.lower().strip().replace("\n", '') for pledge in pledge_list if pledge.strip()]
                    overview["pledge_and_certifications"] = pledge_list
        
        async def scrape_module_5():
            """
            Scrape all operating locations
            """
            async def extract_location():
                """
                Extract locations from location page
                """
                nonlocal overview

                # Verify whether we are scraping in the right direction or not  
                try:                              
                    await self.page.wait_for_selector("div[data-brandviews*='company-locations']")
                except Exception:
                    pass

                overview["locations"] = {}
                location_section = self.page.locator("div[data-brandviews*='company-locations']")
                if await location_section.count() > 0:
                    locations_headers = location_section.locator("div[class*='locationSectionHeaderWrapper']")
                    locations_count = await locations_headers.count()
                    if locations_count > 0:
                        for i in range(locations_count):
                            location_header= locations_headers.nth(i)
                            region_h2 = location_header.locator("h2")
                            if await region_h2.count() > 0:
                                region = await region_h2.inner_text()
                                overview["locations"][region] = []
                                
                                # Get corresponding address details
                                location_wrapper = location_section.locator("div[class*='locationWrapper']").nth(i)
                                if await location_wrapper.count() > 0:
                                    anchor_cards = location_wrapper.locator("a[class*='locationCardLink']")
                                    number_of_cards = await anchor_cards.count()
                                    if number_of_cards > 0:
                                        for j in range(number_of_cards):
                                            anchor_card = anchor_cards.nth(j)
                                            card_details = await anchor_card.inner_text()
                                            card_details = card_details.split("\n")
                                            address = {
                                                'city': card_details[0],
                                                'address': card_details[1]
                                            }
                                            overview["locations"][region].append(address) 

            aside = self.page.locator("aside[data-test='right-rail']")
            if await aside.count() > 0:
                location_container = aside.locator("div[data-test='RightRailLocationsContainer']")
                see_more_div = location_container.locator("div[data-test='rightRailLocationsSeeAll']")
                if await see_more_div.count() > 0:
                    anchor = see_more_div.locator("a")
                    if await anchor.count() > 0:
                        # Click the anchor
                        await anchor.click()
    
            await extract_location()
        

        # Deploy all the scraping sub modules
        await scrape_module_1()
        await scrape_module_2()
        await scrape_module_3()
        await scrape_module_4()
        await scrape_module_5()

        return overview

    async def scrape_overview(self):
        """
        Orchestrator to initiate automated overview scraping
        """
        # Initialize the context
        await self.initialize_context()

        # Perform company search => Open correct GD company page
        await self.company_search()

        # Scrape the overview page
        result = await self.scrape()

        # Close the context
        await self.page.close()
        return result
    
from enum import Enum
class StockPlotPeriod(Enum):
    """
    Duration for which the stock plot information needs to be fetched
    """
    weekly: str = 'W'
    monthly: str = 'M'
    yearly: str = 'Y'
    none: None = None

@dataclass
class Stock:
    """
    Data Structure for representing stock result
    """
    company: str
    base64: bool = False 
    download: bool = False
    period: str = 'M'

    @property
    def ticker(self)->str | None:
        """
        Ticker value of company
        """
        url = f"https://query1.finance.yahoo.com/v1/finance/search?q={self.company}"
        mock_header = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36"
        }
        try:
            response = requests.get(url, headers=mock_header)
            data = response.json()
            result = data.get("quotes", [])
            for each in result:
                if "symbol" in each and "shortname" in each:
                    return each["symbol"]      
        except Exception as e:
            raise e
        
        else:
            return None

    def __get_stock_data(self, ticker_object: str, period:str = '1d', interval: str = '1d'):
        """
        GET company's stock data based on specified parameters
        """
        # fetch data accoding to your need
        data = ticker_object.history(period = period, interval= interval)
        return data
    
                          
    def stock_data(self):
        """
        Get JSON-formatted stock data
        """
        ticker = self.ticker
        logger.warning(f"Ticker : {ticker}")
        ticker_object = yfinance.Ticker(ticker)

        # Get the latest insights
        latest_insights = self.__get_stock_data(ticker_object)

        # Check: Latest close price (If available)
        if(not latest_insights.empty and "Close" in latest_insights):
            latest_closing = float(latest_insights["Close"].iloc[-1]) # numpy64 -> float
        else:
            latest_closing = None

        # Get the weekly insights
        weekly_insights = self.__get_stock_data(ticker_object, period='1wk')

        # Get monthly stock insights (interval : 5d)
        monthly_insights = self.__get_stock_data(ticker_object, period = '1mo', interval = '1wk')

        # Get annual stock insights (interval : 1mo)
        annual_insights = self.__get_stock_data(ticker_object, period = '1y', interval = '1mo')
        

        def to_json_serializable(df: pd.DataFrame)->dict:
            ''' To convert the pandas dataframe to json serializable list of dicts '''
            # check if the data frame is empty
            if(df.empty):
                return []
            
            # Now, we will force every column to be converted into generic python object
            df = df.astype(object)

            if isinstance(df.index, pd.DatetimeIndex):
                df.index = df.index.strftime('%Y-%m-%d')

            for col in df.columns:
                # check column datatype if it is 'datetime'
                if pd.api.types.is_datetime64_any_dtype(df[col]):
                    # convert to string
                    df[col] = df[col].dt.strftime('%Y-%m-%d')
                elif pd.api.types.is_numeric_dtype(df[col]):
                    df[col] = df[col].apply(lambda x: float(x) if pd.notna(x) else None)
            data = df.to_dict(orient = "index")
            return data
        
        # For displaying the plot 
        if self.base64 and self.period:
            # Check for targeted insight
            logger.info(self.period)
            if self.period == StockPlotPeriod.weekly:
                target_insight = weekly_insights

            elif self.period == StockPlotPeriod.monthly:
                target_insight = monthly_insights

            elif self.period == StockPlotPeriod.yearly:
                target_insight = annual_insights
                
            else:
                target_insight = None
    
            logger.info(target_insight)
            plot = self.load_image(target_insight)
            
        else: plot = "..."

        return {
            'ticker': ticker,
            'close_price': latest_closing,
            'latest_insights': to_json_serializable(latest_insights),
            'weekly_insights': to_json_serializable(weekly_insights),
            'monthly_insights': to_json_serializable(monthly_insights),
            'annual_insights': to_json_serializable(annual_insights),
            'base_64_plot': plot
        }


    def load_image(self, target_insight: pd.DataFrame):
        """
        Loads image in binary base64 format. (Also downloads it if applicable)
        """
        
        if target_insight is None:
            return "..."
        
        set_matplotlib_formats('svg') # Highly scalable and optimized resolution

        # Get current day
        current_day = datetime.today()

        last_month_cred = format(current_day - relativedelta(months=1), "%B %Y")
        last_year = format(current_day - relativedelta(years=1), "%Y")

        ticker = self.ticker

        mapped_titles = {
            'W': f"Weekly Movement of {ticker} Stock",
            'M': f"Monthly Momentum: How {ticker} performed in {last_month_cred} ?",
            'Y': f"Year in Charts: {ticker} Stock Price Trends in {last_year}",
            'H': f"{ticker} Through the Ages: Full Stock Price History Since IPO"
        }

        mapped_X_labels = {
            'W': "Days",
            'M': "Week",
            'Y': "Months",
            'H': "Years",
        }
        
        fig, ax = plt.subplots(figsize=(15,8))

        target_insight['Close'].plot(
            ax=ax,
            title=mapped_titles.get(self.period, f"{ticker} Stock Trends")
        )

        ax.set_xlabel(mapped_X_labels.get(self.period, "Standard TimeFrame"))
        ax.set_ylabel("Stock Price (USD)")
        plt.tight_layout()
        plt.xticks(rotation=45)
        ax.legend(loc='best')

        if self.download:
            plt.savefig(f"{ticker}_stock_trends.svg", bbox_inches = "tight")

        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches='tight')
        buf.seek(0)
        plot_64 = base64.b64encode(buf.read()).decode('utf-8')
        plt.close(fig)

        return plot_64

class Review:
    """
    Data structure for representing reviews
    """
    

@dataclass
class News:
    """
    Manager class to manage news and related operations
    """
    company: str
    job_title: str
    limit: int = 10

    def __post_init__(self):
        """
        All abstracted initializations
        """
        # Pass RSS url
        self.query_params = {
            'q': f"\"{self.company.capitalize()}\""
        }
    def request_news(self):
        """
        Returns all company related news (RSS feed)
        """
        url_safe_query = urllib.parse.urlencode(self.query_params)
        url = f"https://news.google.com/rss/search?{url_safe_query}"
        feed = feedparser.parse(url)
        if feed.bozo == True:
            return None
        # news_list = []
        from bs4 import BeautifulSoup
        results = []

        for entry in feed.entries:
            

            # 2. Extract direct link from Google's redirect
            real_link = entry.link
            parsed_url = urllib.parse.urlparse(entry.link)
            if parsed_url.netloc == "news.google.com":
                path_parts = parsed_url.path.split("/")
                if "articles" in path_parts:
                    # Google sometimes hides the real link in the 'url=' param
                    query_params = urllib.parse.parse_qs(parsed_url.query)
                    if "url" in query_params:
                        real_link = query_params["url"][0]
                    else:
                        # Try appending to news.google.com direct link
                        real_link = f"https://news.google.com{parsed_url.path}"
            
            # 3. Handle missing author
            # author = entry.get("author", "not mentioned")
            
            results.append({
                "title": entry.title,
                "published_on": entry.published,
                # "author": author,
                "link": real_link,
            })
        
        return results


class Twitter:
    """
    Tweet Managment Via External APIs
    """
    def __init__(self, company: str, limit: int, database_manager: DatabaseManager, session: aiohttp.ClientSession):
        """All necessary post initializations"""
        # Different APIs, different configs
        self.company = company
        self.limit = limit

        # Some global params
        self.conn = None
        self.headers = None
        self.query_params = None
        self.endpoint = None
        self.db_manager = database_manager
        self.session = session
        self.used_calls = 0
        self.today = datetime.today()
        self.last_6_month = last_6_month = self.today - relativedelta(months=6)

    async def initialize_database_session(self):
        """
        Initialize database manager session
        """
        await self.db_manager.initialize()

    async def twt__1(self):
        """
        First twitter API to get tweets - Threshold : 500 requests / MO (twttr)
        """
        # First of all get the calls_made and max_threshold
        twt_table = Table(name = 'twitter_api', condition = {'api_name': 'twt__1'})
        self.used_calls = await self.db_manager.get_used_calls(table = twt_table)

        select_list = await self.db_manager.select(twt_table, select_column = ["total_calls"])

        max_calls = int(select_list[0]['total_calls']) # => Convert from asyncpg.Record -- to --> int()

        if self.used_calls >= max_calls:
            logger.exception("Maximum twttr_api api calls quota reached =, can't make more requests")
        else:
            logger.warning(f"Can make calls to twttr_api, calls_that_can_be_made = {max_calls - self.used_calls}")

        # Initialize API specific tuned settings
        self.endpoint = "https://twitter241.p.rapidapi.com/search-v2"

        self.headers = {
            "x-rapidapi-key": "7ee1c65373msh181b4a01f21d239p1e5ff7jsnc2f07e071e6d",
            "x-rapidapi-host": "twitter241.p.rapidapi.com"
        }

        self.query_params = {
            'type': 'Top',
            'count': self.limit,
            'query': f'{self.company} latest news -filter:retweets lang:en',
        }
        

        response = await self.session.get(url = self.endpoint, headers = self.headers, params = self.query_params)
        
        def summarize(json_data):
            tweets = []
            # Example for Twitter API v2-like structure (adapt for other APIs)
            # Traverse entries in timeline
            instructions = (
                json_data
                .get("result", {})
                .get("timeline", {})
                .get("instructions", [])
            )
            for instr in instructions:
                for entry in instr.get("entries", []):
                    content = entry.get("content", {})
                    # Only process tweet entries
                    if content.get("entryType") == "TimelineTimelineItem":
                        item_content = content.get("itemContent", {})
                        tweet_result = (
                            item_content.get("tweet_results", {})
                            .get("result", {})
                        )
                        tweet = tweet_result.get("tweet", tweet_result)
                        user_result = (
                            tweet.get("core", {})
                            .get("user_results", {})
                            .get("result", {})
                        )
                        # Extract media
                        media_list = []
                        entities = tweet.get("legacy", {}).get("entities", {})
                        for media in entities.get("media", []):
                            media_list.append({
                                "type": media.get("type"),
                                "url": media.get("media_url_https")
                            })
                        # Also check extended_entities for more media
                        for media in tweet.get("legacy", {}).get("extended_entities", {}).get("media", []):
                            media_list.append({
                                "type": media.get("type"),
                                "url": media.get("media_url_https")
                            })
                        # Build unified tweet dict
                        tweets.append({
                            "tweet_id": tweet.get("rest_id") or tweet.get("id_str"),
                            "created_at": tweet.get("legacy", {}).get("created_at"),
                            "text": tweet.get("legacy", {}).get("full_text"),
                            "media": media_list,
                            "likes": tweet.get("legacy", {}).get("favorite_count"),
                            "retweets": tweet.get("legacy", {}).get("retweet_count"),
                            "replies": tweet.get("legacy", {}).get("reply_count"),
                            "views": int(tweet.get("views", {}).get("count", 0)),
                            "source": tweet.get("source"),
                            "user": {
                                "user_id": user_result.get("rest_id"),
                                "username": user_result.get("core", {}).get("screen_name"),
                                "name": user_result.get("core", {}).get("name"),
                                "profile_pic_url": user_result.get("avatar", {}).get("image_url"),
                                "profile_banner_url": user_result.get("legacy", {}).get("profile_banner_url"),
                                "follower_count": user_result.get("legacy", {}).get("followers_count"),
                                "following_count": user_result.get("legacy", {}).get("friends_count"),
                                "description": user_result.get("legacy", {}).get("description"),
                                "external_url": (
                                    user_result.get("legacy", {}).get("entities", {})
                                    .get("url", {}).get("urls", [{}])[0].get("expanded_url", "")
                                )
                            }
                        })
            return tweets

        output_json = await response.json()
        logger.info(f"Raw tweet response -\n{output_json}")
        output = summarize(output_json)
    
        # Increment the used_calls
        self.used_calls += 1

        post_01 = Table(
            name = "twitter_api",
            data = {"calls_made": self.used_calls},
            condition = {"api_name": "twt__1"}
        )

        await self.db_manager.update(post_01)
        return output
    
    async def twt__2(self):
        """
        Second twitter API to get tweets - Threshold : 1000 requests / MO (twitter_api_unofficial, rapid api)
        """
        # First of all get the calls_made and max_threshold
        twt_table = Table(name = 'twitter_api', condition = {'api_name': 'twt__2'})
        self.used_calls = await self.db_manager.get_used_calls(table = twt_table)

        select_list = await self.db_manager.select(twt_table, select_column = ["total_calls"])

        max_calls = int(select_list[0]['total_calls']) # => Convert from asyncpg.Record -- to --> int()

        if self.used_calls >= max_calls:
            logger.exception("Maximum twttr_api api calls quota reached =, can't make more requests")
        else:
            logger.warning(f"Can make calls to twttr_api, calls_that_can_be_made = {max_calls - self.used_calls}")
        
        # Initialize API specific tuned settings
        self.endpoint = "https://twitter-api45.p.rapidapi.com/search.php"

        self.headers = {
            "x-rapidapi-key": "7ee1c65373msh181b4a01f21d239p1e5ff7jsnc2f07e071e6d",
            "x-rapidapi-host": "twitter-api45.p.rapidapi.com"
        }

        self.query_params = {
            "query": f'("{self.company}" OR "{self.company} inc") OR ("ceo of {self.company}" OR "{self.company} ceo") OR ("{self.job_title}" AND ("{self.company}" OR "{self.company} inc")) -filter:retweets lang:en',
            "search_type": "Top"
        }

        response = await self.session.get(url = self.endpoint, headers = self.headers, params = self.query_params)

        def extract_tweets(output_dict):
            tweets = []
            # traverse  through the timeline to extract tweets
            for tweet in output_dict.get("timeline", []):
                if tweet.get("type") == "tweet":
                    # extract tweet information
                    tweet_info = {
                        "tweet_id": tweet.get("tweet_id", ""),
                        "text": tweet.get("text", ""),
                        "created_at": tweet.get("created_at", ""),
                        "screen_name": tweet.get("screen_name", ""),
                        "source": tweet.get("source", ""),
                        "lang": tweet.get("lang", ""),
                        "conversation_id": tweet.get("conversation_id", ""),
                        "retweets": tweet.get("retweets", 0),
                        "replies": tweet.get("replies", 0),
                        "quotes": tweet.get("quotes", 0),
                        "favorites": tweet.get("favorites", 0),
                        "bookmarks": tweet.get("bookmarks", 0),
                        "views": tweet.get("views", "0"),
                        "hashtags": [hashtag.get("text") for hashtag in tweet.get("entities", {}).get("hashtags", [])],
                        "mentions": [
                            {
                                "id": mention.get("id_str", ""),
                                "name": mention.get("name", ""),
                                "screen_name": mention.get("screen_name", ""),
                            }
                            for mention in tweet.get("entities", {}).get("user_mentions", [])
                        ],
                        "urls": [
                            {
                                "url": url.get("url", ""),
                                "expanded_url": url.get("expanded_url", ""),
                                "display_url": url.get("display_url", ""),
                            }
                            for url in tweet.get("entities", {}).get("urls", [])
                        ],
                        "media": [
                            {
                                "type": media.get("type", ""),
                                "url": media.get("media_url_https", ""),
                                "video_info": media.get("video_info", {}),
                                "sizes": media.get("sizes", {}),
                            }
                            for media in tweet.get("entities", {}).get("media", [])
                        ],
                        "user_info": {
                            "screen_name": tweet.get("user_info", {}).get("screen_name", ""),
                            "name": tweet.get("user_info", {}).get("name", ""),
                            "description": tweet.get("user_info", {}).get("description", ""),
                            "followers_count": tweet.get("user_info", {}).get("followers_count", 0),
                            "friends_count": tweet.get("user_info", {}).get("friends_count", 0),
                            "verified": tweet.get("user_info", {}).get("verified", False),
                            "avatar": tweet.get("user_info", {}).get("avatar", ""),
                        },
                    }
                    tweets.append(tweet_info)
            return tweets
        
        output_json = await response.json()
        output = extract_tweets(output_json)

        # Increment the used_calls
        self.used_calls += 1

        post_01 = Table(
            name = "twitter_api",
            data = {"calls_made": self.used_calls},
            condition = {"api_name": "twt__2"}
        )

        await self.db_manager.update(post_01)
        return output_json

    async def twt__3(self):
        """
        Third twitter API to get tweets - Threshold : 300 requests / MO (twitter_aio, rapid api)
        """
        # First of all get the calls_made and max_threshold
        twt_table = Table(name = 'twitter_api', condition = {'api_name': 'twt__3'})
        self.used_calls = await self.db_manager.get_used_calls(table = twt_table)

        select_list = await self.db_manager.select(twt_table, select_column = ["total_calls"])

        max_calls = int(select_list[0]['total_calls']) # => Convert from asyncpg.Record -- to --> int()

        if self.used_calls >= max_calls:
            logger.exception("Maximum twttr_api api calls quota reached =, can't make more requests")
        else:
            logger.warning(f"Can make calls to twttr_api, calls_that_can_be_made = {max_calls - self.used_calls}")
        
        # Initialize API specific tuned settings
        search_filter = f'{self.company} latest news -filter:retweets lang:en'
        encoded_query = urllib.parse.quote(search_filter)
        self.endpoint = f"https://twitter-aio.p.rapidapi.com/search/{encoded_query}"

        self.headers = {
            "x-rapidapi-key": "7ee1c65373msh181b4a01f21d239p1e5ff7jsnc2f07e071e6d",
            "x-rapidapi-host": "twitter-aio.p.rapidapi.com"
        }

        last_6_month = self.last_6_month.strftime(format="%Y-%m-%d")

        from datetime import date
        import json
        filters =  {
            "lang": "en",
            "since": last_6_month,
            "until": date.today().isoformat()   
        }

        self.query_params = {"count": str(self.limit),"category":"Top", "filters": json.dumps(filters), "includeTimestamp":"true"}
        logger.info(self.query_params)
        response = await self.session.get(url = self.endpoint, headers = self.headers, params = self.query_params)

        def summarize(output_json):
            tweet_data = []
            # traverse through the timeline entries
            outer_entries = output_json.get("entries", [])
            for entry in outer_entries:
                # traverse inner entries
                entries = entry.get('entries', [])
                for entry in entries:
                    content = entry.get("content", {})
                    if content.get("entryType") == "TimelineTimelineItem":
                        item_content = content.get("itemContent", {})

                        if item_content.get("itemType") == "TimelineTweet":
                            tweet_result = item_content.get("tweet_results", {}).get("result", {})
                            tweet_legacy = tweet_result.get("legacy", {})
                            user_result = tweet_result.get("core", {}).get("user_results", {}).get("result", {})
                            user_legacy = user_result.get("legacy", {})

                            # Filter tweets based on creation date 
                            created_at = tweet_legacy.get("created_at", "")

                            # Extract tweet information
                            tweet_info = {
                                "tweet_id": tweet_legacy.get("id_str", ""),
                                "text": tweet_legacy.get("full_text", ""),
                                "created_at": created_at,
                                "conversation_id": tweet_legacy.get("conversation_id_str", ""),
                                "retweets": tweet_legacy.get("retweet_count", 0),
                                "replies": tweet_legacy.get("reply_count", 0),
                                "quotes": tweet_legacy.get("quote_count", 0),
                                "favorites": tweet_legacy.get("favorite_count", 0),
                                "lang": tweet_legacy.get("lang", ""),
                                "source": tweet_legacy.get("source", ""),
                                "hashtags": [hashtag.get("text") for hashtag in tweet_legacy.get("entities", {}).get("hashtags", [])],
                                "mentions": [
                                    {
                                        "id": mention.get("id_str", ""),
                                        "name": mention.get("name", ""),
                                        "screen_name": mention.get("screen_name", ""),
                                    }
                                    for mention in tweet_legacy.get("entities", {}).get("user_mentions", [])
                                ],
                                "urls": [
                                    {
                                        "url": url.get("url", ""),
                                        "expanded_url": url.get("expanded_url", ""),
                                        "display_url": url.get("display_url", ""),
                                    }
                                    for url in tweet_legacy.get("entities", {}).get("urls", [])
                                ],
                                "media": [
                                    {
                                        "type": media.get("type", ""),
                                        "url": media.get("media_url_https", ""),
                                        "sizes": media.get("sizes", {}),
                                    }
                                    for media in tweet_legacy.get("extended_entities", {}).get("media", [])
                                ],
                            }

                            # Extract user information
                            user_info = {
                                "user_id": user_legacy.get("id_str", ""),
                                "name": user_legacy.get("name", ""),
                                "screen_name": user_legacy.get("screen_name", ""),
                                "description": user_legacy.get("description", ""),
                                "followers_count": user_legacy.get("followers_count", 0),
                                "friends_count": user_legacy.get("friends_count", 0),
                                "statuses_count": user_legacy.get("statuses_count", 0),
                                "verified": user_legacy.get("verified", False),
                                "profile_image_url": user_legacy.get("profile_image_url_https", ""),
                                "profile_banner_url": user_legacy.get("profile_banner_url", ""),
                            }

                            # Combine tweet and user information
                            tweet_info["user_info"] = user_info
                            tweet_data.append(tweet_info)
            return tweet_data
        
        output_json = await response.json()
        output = summarize(output_json)

        # Increment the used_calls
        self.used_calls += 1

        post_01 = Table(
            name = "twitter_api",
            data = {"calls_made": self.used_calls},
            condition = {"api_name": "twt__3"}
        )

        await self.db_manager.update(post_01)
        return output
    
    async def twt__4(self):
        """
        Fourth twitter API to get tweets - Threshold : 500 requests / MO (old_bird, rapid api)
        """
        # First of all get the calls_made and max_threshold
        twt_table = Table(name = 'twitter_api', condition = {'api_name': 'twt__4'})
        self.used_calls = await self.db_manager.get_used_calls(table = twt_table)

        select_list = await self.db_manager.select(twt_table, select_column = ["total_calls"])

        max_calls = int(select_list[0]['total_calls']) # => Convert from asyncpg.Record -- to --> int()

        if self.used_calls >= max_calls:
            logger.exception("Maximum twt__4 api calls quota reached =, can't make more requests")
        else:
            logger.warning(f"Can make calls to twt__4, calls_that_can_be_made = {max_calls - self.used_calls}")
        
        # Initialize API specific tuned settings
        self.endpoint = "https://twitter154.p.rapidapi.com/search/search"

        self.headers = {
            "x-rapidapi-key": "7ee1c65373msh181b4a01f21d239p1e5ff7jsnc2f07e071e6d",
            "x-rapidapi-host": "twitter154.p.rapidapi.com"
        }

        self.query_params = {
            'query': f'{self.company} latest news -filter:retweets lang:en',
            'section': 'top',
            'min_retweets': 1,
            'min_likes': 1,
            'limit': self.limit,
            'start_date': self.last_6_month.strftime(format="%Y-%m-%d"),
            'language': 'en',
            'end_date': self.today.strftime(format="%Y-%m-%d")
        }

        response = await self.session.get(url = self.endpoint, headers = self.headers, params = self.query_params)
        
        def extract_tweets(output_dict):
            tweets = []
            tweet_key = output_dict.get('tweets', {})
            results = tweet_key.get('results', [])
            # Iterate through the results
            for tweet in results:
                # Extract tweet information
                tweet_info = {
                    "tweet_id": tweet.get("tweet_id", ""),
                    "creation_date": tweet.get("creation_date", ""),
                    "text": tweet.get("text", ""),
                    "language": tweet.get("language", ""),
                    "favorite_count": tweet.get("favorite_count", 0),
                    "retweet_count": tweet.get("retweet_count", 0),
                    "reply_count": tweet.get("reply_count", 0),
                    "quote_count": tweet.get("quote_count", 0),
                    "views": tweet.get("views", 0),
                    "video_view_count": tweet.get("video_view_count", None),
                    "source": tweet.get("source", ""),
                    "conversation_id": tweet.get("conversation_id", ""),
                    "in_reply_to_status_id": tweet.get("in_reply_to_status_id", None),
                    "quoted_status_id": tweet.get("quoted_status_id", None),
                    "expanded_url": tweet.get("expanded_url", ""),
                    "media": [],
                    "videos": [],
                }

                # Extract media information
                extended_entities = tweet.get("extended_entities", {}).get("media", [])
                for media in extended_entities:
                    media_info = {
                        "type": media.get("type", ""),
                        "url": media.get("media_url_https", ""),
                        "display_url": media.get("display_url", ""),
                        "expanded_url": media.get("expanded_url", ""),
                        "sizes": media.get("sizes", {}),
                        "video_info": media.get("video_info", {}),
                    }
                    if media_info["type"] == "video":
                        tweet_info["videos"].append(media_info)
                    else:
                        tweet_info["media"].append(media_info)

                # Extract user information
                user = tweet.get("user", {})
                user_info = {
                    "user_id": user.get("user_id", ""),
                    "username": user.get("username", ""),
                    "name": user.get("name", ""),
                    "creation_date": user.get("creation_date", ""),
                    "follower_count": user.get("follower_count", 0),
                    "following_count": user.get("following_count", 0),
                    "favourites_count": user.get("favourites_count", 0),
                    "listed_count": user.get("listed_count", 0),
                    "is_verified": user.get("is_verified", False),
                    "is_blue_verified": user.get("is_blue_verified", False),
                    "profile_pic_url": user.get("profile_pic_url", ""),
                    "profile_banner_url": user.get("profile_banner_url", ""),
                    "description": user.get("description", ""),
                    "external_url": user.get("external_url", ""),
                    "number_of_tweets": user.get("number_of_tweets", 0),
                    "location": user.get("location", ""),
                }

                # Combine tweet and user information
                tweet_info["user_info"] = user_info
                tweets.append(tweet_info)
            return tweets
        
        # Increment the used_calls
        self.used_calls += 1

        post_01 = Table(
            name = "twitter_api",
            data = {"calls_made": self.used_calls},
            condition = {"api_name": "twt__4"}
        )

        await self.db_manager.update(post_01)
        output_json = await response.json()
        output = extract_tweets(output_json)
        if not output:
            return output_json
        return output
    
    
    async def twt__5(self):
        """
        Fifth twitter API to get tweets - Threshold : 500 requests / MO (twitter_api, rapid api)
        """
        # First of all get the calls_made and max_threshold
        twt_table = Table(name = 'twitter_api', condition = {'api_name': 'twt__5'})
        self.used_calls = await self.db_manager.get_used_calls(table = twt_table)

        select_list = await self.db_manager.select(twt_table, select_column = ["total_calls"])

        max_calls = int(select_list[0]['total_calls']) # => Convert from asyncpg.Record -- to --> int()

        if self.used_calls >= max_calls:
            logger.exception("Maximum twt__5 api calls quota reached =, can't make more requests")
        else:
            logger.warning(f"Can make calls to twt__5, calls_that_can_be_made = {max_calls - self.used_calls}")
        
        # Initialize API specific tuned settings
        self.endpoint = "https://twitter283.p.rapidapi.com/Search"

        self.headers = {
            "x-rapidapi-key": "7ee1c65373msh181b4a01f21d239p1e5ff7jsnc2f07e071e6d",
            "x-rapidapi-host": "twitter283.p.rapidapi.com"
        }

        self.query_params = {"q":f"{self.company} latest news -filter:retweets lang:en","type":"Top","count":f"{self.limit}","safe_search":"true"}

        response = await self.session.get(url = self.endpoint, headers = self.headers, params = self.query_params)

        def summarize(json_data):
            tweets = []
            # Navigate to entries in the timeline
            entries = (
                json_data.get("data", {})
                .get("search_by_raw_query", {})
                .get("search_timeline", {})
                .get("timeline", {})
                .get("instructions", [])[0]
                .get("entries", [])
            )
            for entry in entries:
                content = entry.get("content", {})
                # Only process tweet entries
                if content.get("__typename") == "TimelineTimelineItem":
                    tweet_content = content.get("content", {})
                    tweet_results = tweet_content.get("tweet_results", {})
                    tweet = tweet_results.get("result", {})
                    legacy = tweet.get("legacy", {})
                    user_result = tweet.get("core", {}).get("user_results", {}).get("result", {})
                    # Media extraction
                    media = []
                    for m in legacy.get("extended_entities", {}).get("media", []):
                        media.append({
                            "type": m.get("type"),
                            "url": m.get("media_url_https")
                        })
                    # Unified format (like twt__2)
                    tweet_info = {
                        "tweet_id": tweet.get("rest_id", ""),
                        "text": legacy.get("full_text", ""),
                        "created_at": legacy.get("created_at", ""),
                        "retweets": legacy.get("retweet_count", 0),
                        "replies": legacy.get("reply_count", 0),
                        "quotes": legacy.get("quote_count", 0),
                        "favorites": legacy.get("favorite_count", 0),
                        "lang": legacy.get("lang", ""),
                        "source": legacy.get("source", ""),
                        "hashtags": [h.get("text") for h in legacy.get("entities", {}).get("hashtags", [])],
                        "mentions": [
                            {
                                "id": m.get("id_str", ""),
                                "name": m.get("name", ""),
                                "screen_name": m.get("screen_name", ""),
                            }
                            for m in legacy.get("entities", {}).get("user_mentions", [])
                        ],
                        "urls": [
                            {
                                "url": u.get("url", ""),
                                "expanded_url": u.get("expanded_url", ""),
                                "display_url": u.get("display_url", ""),
                            }
                            for u in legacy.get("entities", {}).get("urls", [])
                        ],
                        "media": media,
                        "user_info": {
                            "user_id": user_result.get("rest_id", ""),
                            "screen_name": user_result.get("core", {}).get("screen_name", ""),
                            "name": user_result.get("core", {}).get("name", ""),
                            "description": user_result.get("profile_bio", {}).get("description", ""),
                            "followers_count": user_result.get("relationship_counts", {}).get("followers", 0),
                            "friends_count": user_result.get("relationship_counts", {}).get("following", 0),
                            "verified": user_result.get("verification", {}).get("is_blue_verified", False),
                            "avatar": user_result.get("avatar", {}).get("image_url", ""),
                            "profile_banner_url": user_result.get("banner", {}).get("image_url", ""),
                            "website": user_result.get("website", {}).get("url", ""),
                        },
                    }
                    tweets.append(tweet_info)
            return tweets

        output_json = await response.json()


        # Increment the used_calls
        self.used_calls += 1

        post_01 = Table(
            name = "twitter_api",
            data = {"calls_made": self.used_calls},
            condition = {"api_name": "twt__5"}
        )

        await self.db_manager.update(post_01)
        output = summarize(output_json)
        return output

    async def get_tweets(self):
        """
        Main orchestrator to run twitter scraping and fallback API logic
        """
        # Note: Twitter scraping part => to be included in future

@dataclass
class Salary:
    """
    Orchestrator to get salary data and perform related operations
    """
    company: str
    job_title: str
    location: str
    db_manager: DatabaseManager

    def __post_init__(self):
        # Authentication states would be rotated
        self.authentication_states = [
            {
            'sites': ['glassdoor'],
            'proxy': "http://14ad2a1da701b:68666fb905@185.124.56.138:12323",
            'header': {
                    'sec-ch-ua': '"Chromium";v="131", "Not_A Brand";v="24"',
                    'sec-ch-ua-mobile': '?0',
                    'sec-ch-ua-platform': '"Linux"',
                    'upgrade-insecure-requests': '1',
                    'user-agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
                    'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
                    'sec-fetch-site': 'same-site',
                    'sec-fetch-mode': 'navigate',
                    'sec-fetch-user': '?1',
                    'sec-fetch-dest': 'document',
                    'accept-encoding': 'gzip, deflate, br, zstd',
                    'accept-language': 'en-US'
                },
            'auth_state': 'company_information_scraper/app/.auth/gd_state_1.json'
            }
        ]
    
        self.used_calls = 0
        self.base_url = "https://www.glassdoor.com"
        self.timeout = 150000

        self.browser: Browser = None
        self.context: BrowserContext = None
        self.page: Page = None

        self.bahivior_sim = HumanBehaviorSimulator()

        
    
    async def initialize_context(self):
        """
        Initialize playwright context with all the necessary configurations
        """
        playwright = await async_playwright().start()
        browser_args = [
            '--no-sandbox',
            '--disable-blink-features=AutomationControlled',
            '--disable-extensions',
            "--disable-infobars",
        ]

        launch_options = {
            "headless": False,
            "args": browser_args,
        }

        # Get a Two-Step-Randomized Authentication State
        auth_state = random.sample(self.authentication_states, k = len(self.authentication_states))[0]
        logger.info(auth_state)

        launch_options["proxy"] = {
            # Two-Step-Randomization
            "server": auth_state['proxy'],
            "username": settings.proxy_username,
            "password": settings.proxy_password,
        }

        # Two-Step-Randomization
        header = auth_state['header']


        self.browser = await playwright.chromium.launch(**launch_options, slow_mo=50)

        header['Connection'] = 'keep-alive'


        self.context = await self.browser.new_context(
            extra_http_headers=header,
            user_agent=header["user-agent"],
            viewport={"width": 1920, "height": 1080},
            locale = "en-US",
            timezone_id="Asia/Kolkata",
            storage_state= auth_state["auth_state"]
        )
        self.page = await self.context.new_page()

        # Add stealth modifications
        await self.context.add_init_script("""        
            //Webdriver Test
            Object.defineProperty(navigator, 'webdriver', {
                get: () => false,
            });
            //connection.rtt Test
            Object.defineProperty(navigator.connection, 'rtt', {
                get: () => 50,
            });
            //Plugins Length Test
            Object.defineProperty(navigator, 'plugins', {
                get: () => {
                    var ChromiumPDFPlugin = {};
                    ChromiumPDFPlugin.__proto__ = PluginArray.prototype;
                    return [ChromiumPDFPlugin];
                },
            });
            });
        """)
    
    async def company_search(self):
        """
        Perform company search on glassdoor and get the correct company's glassdoor page
        """
        # Navigate to glassdoor and initiate automated scraping
        await self.page.goto("https://www.glassdoor.com", timeout = self.timeout, wait_until = 'load')
        
        logger.info(f"Pre verification url : {self.page.url}")

        
        try:
            # First check for the elements
            await self.page.wait_for_selector("button[data-test='search-button']", timeout=self.timeout, state='attached')
            await self.page.wait_for_selector("div[data-test='keyword-search-input-container']", timeout=self.timeout, state='attached')
            logger.info(f"{Fore.GREEN}Passed first check => selectors present")

            await asyncio.sleep(random.uniform(1.8, 2.4))

            # Reload Glassdoor - Prevent lazy loading      
            await self.page.reload(timeout=self.timeout, wait_until='networkidle')
            logger.info(f"{Fore.GREEN}Reloaded site to avoid un interactable elements")

            # Again wait until not verified
            await self.page.wait_for_selector("button[data-test='search-button']", timeout=self.timeout, state='attached')
            await self.page.wait_for_selector("div[data-test='keyword-search-input-container']", timeout=self.timeout, state='attached')
            logger.info(f"{Fore.GREEN}Passed final check => selectors present{Fore.RESET}")

        except Exception as e:
            logger.critical(f"{Fore.RED}Error - {e}{Fore.RESET}")

        await asyncio.sleep(random.uniform(2.8, 3.4))

        logger.info(f"Post Verification url: {self.page.url}")
        logger.info("Page has been loaded, starting automated scraping now ...")

        # 1st child extraction JS
        one_child_js = "el => el.childNodes[0].textContent.trim()"
        
        # Click the search box and make search
        search_box = self.page.locator("button[data-test='search-button']")
        count = await search_box.count()
        if await search_box.count() > 0:
            logger.info(count)
            # click the search box
            await search_box.click()
            await asyncio.sleep(random.uniform(1, 2))

            logger.info("Clicked search box")
            await asyncio.sleep(random.uniform(1, 1.8))
            await search_box.press_sequentially(self.company, delay = 150)
            logger.info(f"Typed {self.company}")

            # Look for the keyword search container => [focus on submit button]
            keyword_container = self.page.locator("div[data-test='keyword-search-input-container']")
            if await keyword_container.count() > 0:
                # Press Enter button
                await self.page.keyboard.press("Enter")

        # Check out the search results
        async def parse_results(page: Page)->List[Dict[str, Any]]:
            result_wrap = page.locator("div[class*='Results_container']")
            result = []
            if await result_wrap.count() > 0:
                company_module = result_wrap.locator("div[data-test='companies-module']")
                if await company_module.count() > 0:
                    # Get all the company's cards
                    company_cards = company_module.locator("div[data-test='company-card']")
                    card_count = await company_cards.count()
                    for i in range(card_count):
                        card = {}
                        company_card = company_cards.nth(i)
                        employer_container = company_card.locator("a div[class*='employerContainer']")
                        if await employer_container.count() > 0:
                            # Extract three criterias to judge validity
                            employer_name = employer_container.locator("div[class*='employerNameContainer']")
                            spans = employer_name.locator("span")
                            span_count = await spans.count()
                            # First Criteria - name, rating
                            if span_count > 0:
                                company_name = await spans.nth(0).inner_text()
                                card['company_name'] = company_name if company_name else ''
                                rating = await spans.nth(1).evaluate(one_child_js)
                                card['rating'] = float(rating) if rating else 0.0
                            # Second criteria - jobs, reviews, salaries
                            company_card_info = company_card.locator("div[class*='companyInfoContainer']")
                            if await company_card_info.count() > 0:
                                details_div = company_card_info.locator("div")
                                div_count = await details_div.count()
                                if div_count > 0: # In general => 3 [For simplicity => used a loop, this is a constant one O(1)]
                                    for j in range(div_count): 
                                        div = details_div.nth(j)
                                        # Extra check - ALways two spans
                                        spans = div.locator("span")
                                        if await spans.count() == 2:
                                            # Proceed ... 1st span => value, 2nd span => key
                                            value = await spans.nth(0).inner_text()
                                            if 'K' in value:
                                                value = float(value.strip().replace('K','')) * 1000
                                            else:
                                                value = float(value) if value else 0.0
                                            key = await spans.nth(1).inner_text()
                                            card[key] = value
                                            
                            result.append(card)
        
                    names = [k["company_name"] for k in result]
                    similarity_dict = get_cosine_similarity(self.company, names)
                    # Get the key with highest value => i.e. 1.0
                    max_key = max(similarity_dict, key = similarity_dict.get)
                    # Get the index of the key with highest value
                    index = list(similarity_dict.keys()).index(max_key)
                    selected_card = company_cards.nth(index)
                    await selected_card.click()
        
        await asyncio.sleep(random.uniform(2, 3))
        await parse_results(self.page)


    async def initialize_environment(self):
        """
        Initialze the right environment needed to perform amooth & robust scraping
        """
        logger.info("Initializing salary environment")
        '[Step-1] : Go to the salaries tab'
        # Get the tab_module_container
        await self.page.wait_for_selector("div[class*='tabModuleContainer']")
        tab_module_container = self.page.locator("div[class*='tabModuleContainer']")
        logger.info("Found tab module container")

        if await tab_module_container.count() > 0:
            tab_row_locator = tab_module_container.locator("div[class*='tab-row_fitContent']")
            if await tab_row_locator.count() > 0:
                tab_columns = tab_row_locator.locator("div[class*='tab-row_TabWrapper']")
                tab_count = await tab_columns.count()
                logger.info(f"Total tabs => {tab_count}")
                if tab_count > 0:
                    # Traverse each tab and check the one which refers to Salaries
                    for i in range(tab_count):
                        selected_tab = tab_columns.nth(i)
                        sal_data_test = selected_tab.locator("div[data-test='ei-nav-salaries-link']")
                        if await sal_data_test.count() > 0:
                            logger.info("Found salaries tab at index =", i)
                            await selected_tab.click()
        

        '[Step-2] : Enter the job title and location in the split input field'
        await asyncio.sleep(random.uniform(2.8, 3.4))
        await self.page.wait_for_selector("div[class*='splitInputContainers']")
        logger.info("split containers loaded")

        # Get the salary list container
        salary_list_container = self.page.locator("section[data-test='salary-list-container']")
        if await salary_list_container.count() > 0:
            logger.info("Found the salary list container")
            # Get the split input container
            split_input_container = salary_list_container.locator("div[class*='splitInputContainers']")
            if await split_input_container.count() > 0:
                logger.info("Found the split input containers")

                # Get the job_title container
                job_title_input = split_input_container.locator("input[data-test='salary-search-jobtitle-input-input']")
                if await job_title_input.count() > 0:
                    await job_title_input.hover()
                    await asyncio.sleep(random.uniform(0.8, 1.5))
                    await job_title_input.click()
                    # Type in the job role
                    await job_title_input.press_sequentially("software engineer", delay=150)
                    # Get the auto complete suggestions
                    auto_complete_container = split_input_container.locator("div[class*='suggestionsListContainer']").nth(0)
                    if await auto_complete_container.count() > 0:
                        suggestions_ul = auto_complete_container.locator("ul")
                        if await suggestions_ul.count() == 1:
                            # Extract all autocomplete li
                            suggestions_li = suggestions_ul.locator("li[class*='suggestion-item']")
                            suggestion_count = await suggestions_li.count()
                            if suggestion_count > 0:
                                suggestions = await suggestions_li.all_inner_texts()
                                suggestions = [suggestion.strip().lower() for suggestion in suggestions if suggestion.strip()]
                                similarities = get_cosine_similarity('software engineer', suggestions)
                                logger.info(f"Job similarities - {similarities}")
                                correct_index = get_max_similarity_index(similarities)

                                # Click the suggestion corresponding to that index
                                self.job_title = await suggestions_li.nth(correct_index).inner_text()
                                await suggestions_li.nth(correct_index).click()

                                await asyncio.sleep(2)
                                logger.info(f"Cliked at {correct_index} suggestion !")
                                await asyncio.sleep(random.uniform(3, 5))
                                

                # Get the location container
                location_input = split_input_container.locator("input[data-test='salary-search-location-input-input']")
                if await location_input.count() > 0:
                    await location_input.hover()
                    await asyncio.sleep(random.uniform(0.8, 1.5))
                    await location_input.click()
                    # Type in the location
                    await location_input.press_sequentially("new york", delay = 150)
                    # Get the auto complete suggestions
                    auto_complete_container = split_input_container.locator("div[class*='suggestionsListContainer']").nth(1)
                    if await auto_complete_container.count() > 0:
                        logger.info("Found autocomplete container")
                        suggestions_ul = auto_complete_container.locator("ul")
                        if await suggestions_ul.count() == 1:
                            # Extract all autocomplete li
                            suggestions_li = suggestions_ul.locator("li[class*='suggestion-item']")
                            suggestion_count = await suggestions_li.count()
                            # logger.info(suggestion_count)
                            if suggestion_count > 0:
                                suggestions = await suggestions_li.all_inner_texts()
                                # logger.info(suggestions)
                                suggestions = [suggestion.strip().lower() for suggestion in suggestions if suggestion.strip()]
                                similarities = get_cosine_similarity('new york', suggestions)
                                logger.info(f"Location similarities - {similarities}")
                                correct_index = get_max_similarity_index(similarities)

                                # Click the suggestion corresponding to that index
                                self.location = await suggestions_li.nth(correct_index).inner_text()
                                await suggestions_li.nth(correct_index).click()

                                logger.info(f"Cliked at {correct_index} suggestion !")

                                await asyncio.sleep(3)
                                # Click the most similary Sgoc search item
                                sgoc_result_ul = salary_list_container.locator("ul[class*='SalariesBySgocList']")
                                await self.page.wait_for_selector("ul[class*='SalariesBySgocList']")

                                job_titles = []
                                if await sgoc_result_ul.count() > 0:
                                    sgoc_result_items = sgoc_result_ul.locator("li[class*='SalariesBySgocItem']")
                                    sgoc_result_item_count = await sgoc_result_items.count()
                                    if  sgoc_result_item_count > 0:
                                        for i in range(sgoc_result_item_count):
                                            sgoc_result_item = sgoc_result_items.nth(i)
                                            sgoc_item_anchor = sgoc_result_item.locator("a[class*='CardLink']")
                                            sgoc_job_title = sgoc_result_item.locator("div[class*='JobTitle']")
                                            if await sgoc_job_title.count() > 0:
                                                job_title = await sgoc_job_title.inner_text()
                                                job_titles.append(job_title)

                                        similarities = get_cosine_similarity(self.job_title, job_titles)
                                        index = get_max_similarity_index(similarities)
                                        logger.info(similarities)
                                        logger.info(index)
                                        selected_card = sgoc_result_items.nth(index)
                                        await selected_card.click()

    
    async def scrape(self):
        """
        Scrape Glassdoor company's salary page
        """
        salary = {}

        # The overall scraping is broken down into various sub modules

        async def scrape_module_1():
            """
            Scrapes company name and job title
            """
            nonlocal salary
            # Get company_name, job_title
            company_name_locator = self.page.locator("div[class*='nameAndRating']")
            await self.page.wait_for_selector("div[class*='nameAndRating']")

            if await company_name_locator.count() > 0:
                pcompany_name = company_name_locator.locator('p').nth(0)
                if await pcompany_name.count() > 0:
                    company_name = await pcompany_name.inner_text()
                salary["company_name"] = company_name if company_name else ''
                salary["job_title"] = self.job_title
                salary["location"] = self.location
        
        async def scrape_module_2():
            """
            Scrape confidence, total_pay_range, last_updated, salary_count 
            """
            nonlocal salary
            # Get the hero-sub-module section
            hero_sub_module = self.page.locator("section[data-test='hero-module']")
            try:
                await self.page.wait_for_selector("section[data-test='hero-module']")
            except Exception:
                pass

            if await hero_sub_module.count() > 0:
                logger.info("Found the hero sub module")

                # Get the total-pay-label
                total_pay_label = hero_sub_module.locator("div[data-test='total-pay-label-hero']")
                if await total_pay_label.count() > 0:
                    pay_range_locator = total_pay_label.locator("div[class*='PayRange']")
                    if await pay_range_locator.count() > 0:
                        pay_range_list = await pay_range_locator.all_inner_texts()
                        pay_range = ' '.join(pay_range_list)
                        salary['total_pay'] = pay_range
                
                # Get the rich text description
                hero_rich_text = hero_sub_module.locator("div[data-test='hero-rich-text-redesigned']")
                if await hero_rich_text.count() > 0:
                    logger.info("Found hero rich text")
                    rich_inline_text = hero_rich_text.locator("span[class*='inlineText']")
                    if await rich_inline_text.count() == 1:
                        # Extract the fields - confidence level, lat_updated, salary_count
                        fields = rich_inline_text.locator("span[class*='rich-text_text']")
                        if await fields.count() > 0:
                            # Get the confidence
                            confidence_level_locator = fields.nth(0).locator("span[class*='confidence']")
                            if await confidence_level_locator.count() > 0:
                                confidence = await confidence_level_locator.inner_text()
                                salary['condfidence'] = confidence if confidence else 'not confident'

                            # Get the last updated date
                            last_updated_locator = await fields.nth(1).inner_text()
                            pattern = r"[A-Za-z]{3}\s\d{1,2},\s\d{4}"
                            match = re.search(pattern, last_updated_locator)
                            if match:
                                date_str = match.group()
                                salary['last_updated'] = date_str
                            
                            # Get the salary_count
                            salary_count_locator = fields.nth(2)
                            if await salary_count_locator.count() == 1:
                                salary_count = await salary_count_locator.inner_text()
                                pattern = r"(\d+\.?\d*)([KMB]?)"
                                match = re.search(pattern, salary_count)
                                if match:
                                    number = float(match.group(1))
                                    suffix = match.group(2).upper()
                                    multiplier = {
                                        "": 1,
                                        "K": 1_000,
                                        "M": 1_000_000,
                                        "B": 1_000_000_000
                                    }.get(suffix, 1)

                                    salary_count = int(number * multiplier)

                                salary['salary_count'] = salary_count
        
        async def scrape_module_3():
            """
            Scrape pay breakdown
            """
            nonlocal salary
            # Get the "pay-breakdown"
            pay_breakdown_module = self.page.locator("section[data-test='breakdown-module']")
            try:
                await self.page.wait_for_selector("section[data-test='breakdown-module']")
            except Exception:
                pass
            salary['pay_breakdown'] = {}
            if await pay_breakdown_module.count() > 0:
                logger.info("Found the pay breakdown module !")
                additional_pay_breakdown = pay_breakdown_module.locator("div[data-test='additional-pay-breakdown']")
                if await additional_pay_breakdown.count() > 0:
                    # There will be two divs' - Graph & Blocks
                    legend_div = additional_pay_breakdown.locator("div[class*='LegendRedesigned']")
                    legend_count = await legend_div.count()
                    if legend_count == 1:
                        rows = legend_div.locator("div[class*='RowRedesigned']")
                        row_count = await rows.count()
                        if row_count > 0:
                            for i in range(row_count):
                                row = rows.nth(i)

                                # Get pay_type and contribution_percentage
                                pay_type_locator = row.locator("div[class*='PayType']")
                                if await pay_type_locator.count() > 0:
                                    pay_type = await pay_type_locator.inner_text()
                                    salary['pay_breakdown'][pay_type] = {}
                                
                                perc_locator = row.locator("div[class*='PercentOfPay']")
                                if await perc_locator.count() > 0:
                                    percentage = await perc_locator.inner_text()
                                    salary['pay_breakdown'][pay_type]['percentage'] = percentage

                                # Extract range and median
                                median_section = row.locator("div[class*='Median']")
                                if await median_section.count() == 1:
                                    range_locator = median_section.locator("div[class*='Range']")
                                    if await range_locator.count() > 0:
                                        salary_range = await range_locator.inner_text()
                                        salary['pay_breakdown'][pay_type]['range'] = salary_range
                                    
                                    # Get the median
                                    median_locator = median_section.locator("span[class*='MedianText']")
                                    if await median_locator.count() > 0:
                                        median_pay = await median_locator.inner_text()
                                        salary['pay_breakdown'][pay_type]['median'] = median_pay



        async def scrape_module_4():
            """
            Scrape salary data by demography
            """
            nonlocal salary

            # Sub-nested function to 
            async def select_demographic_criteria(demographics_section: Locator, option: Optional[int] = None)->Tuple[int, Optional[str]]:
                """
                Opens the demographic criteria popover, selects the demographic criteria (if ```option``` specified) and returns the number of popover items and the criteria selected in the form of a ```tuple```
                """
                item_count = 0
                # Select the options
                criteria_selector = demographics_section.locator("div[class*='filter-chip_FilterChip']")
                if await criteria_selector.count() > 0:
                    logger.info("Found the criteria selector")
                    # Click the criteria selector
                    await criteria_selector.hover()
                    await asyncio.sleep(random.uniform(0.8, 1.5))
                    await criteria_selector.click()

                    # Checkout the popover_section
                    popover_section = self.page.locator("section[class*='DataDropdown']")
                    if await popover_section.count() == 1:
                        logger.info("Found the popover section")
                        data_select_values = popover_section.locator("ul[data-test='data-select-values']")
                        if await data_select_values.count() == 1:
                            data_select_item = data_select_values.locator("li")
                            item_count = await data_select_item.count()
                            logger.info(item_count)

                            if option is not None:
                                to_be_clicked =  data_select_item.nth(option)
                                if await to_be_clicked.count() > 0:
                                    await to_be_clicked.hover()
                                    await asyncio.sleep(1)
                                    await to_be_clicked.click()
                                    await asyncio.sleep(random.uniform(2, 3))
                                    # Now get the criteria_value
                                    criteria_value = await criteria_selector.inner_text()
                                    logger.info(criteria_value)
                                    return item_count, criteria_value
                            else:
                                await criteria_selector.click()
                return item_count, None
            

            # ----------- Get the salaries by demography -----------
            demographics_section = self.page.locator("div[data-test='salaries-by-demographic']")
            try:
                await self.page.wait_for_selector("div[data-test='salaries-by-demographic']")
            except Exception:
                pass

            if await demographics_section.count() > 0:
                salary['demographics'] = {}
                
                item_count, _ = await select_demographic_criteria(demographics_section)
                for i in range(item_count):
                    # Get by criteria
                    _, criteria = await select_demographic_criteria(demographics_section, i)
                    salary['demographics'][criteria] = []

                    # Get each table entry
                    entries = demographics_section.locator("div[class*='demographics_Tbody']")
                    entry_count = await entries.count()
                    if entry_count > 0:
                        for k in range(entry_count):
                            entry = entries.nth(k)
                            data = {}
                            # Get the race/ethnicity
                            criteria_value = entry.locator("div").nth(0)
                            criteria_value = await criteria_value.inner_text()
                            data[criteria] = criteria_value

                            # Get the salaries submitted
                            submission_div = entry.locator("div").nth(1)
                            if await submission_div.count() > 0:
                                submissions = await submission_div.inner_text()
                                if '\u2014' in submissions:
                                    submissions = 0
                                else:
                                    match = re.search(r'\d+', submissions)
                                    if match:
                                        submissions = int(match.group())
                                data['salaries_submitted'] = submissions if submissions else 0

                            # Get the average base pay
                            avg_base_pay_div = entry.locator("div").nth(2)
                            if await avg_base_pay_div.count() > 0:
                                avg_base_pay = await avg_base_pay_div.inner_text()
                                data['average_base_pay'] = avg_base_pay.replace('\n', '')
                                
                            # Add teh data to salary result
                            salary['demographics'][criteria].append(data)
                
                    await asyncio.sleep(random.uniform(2.4, 3.8))
    
        async def scrape_module_5():
            """
            Scrape all salary related faqs
            """
            nonlocal salary
            # Get the Salaries FAQ
            faq_section = self.page.locator("section[data-test='faq-details-module']")
            try:
                await self.page.wait_for_selector("section[data-test='faq-details-module']")
            except Exception:
                pass

            salary['faq'] = []
            if await faq_section.count() > 0:
                logger.info("Found FAQ section")
                accordation_wrapper = faq_section.locator("div[class*='AccordionWrapper']")
                if await accordation_wrapper.count() > 0:
                    accordation_sections = accordation_wrapper.locator("div[class*='AccordionSection']")
                    accordation_count = await accordation_sections.count()
                    for i in range(accordation_count):
                        accordation_item = accordation_sections.nth(i)
                        record = {}
                        header = accordation_item.locator("div[data-test='accordion-header']")
                        if await header.count() > 0:
                            header = await header.inner_text()
                            record['header'] = header

                        body_locator = accordation_item.locator("div[data-test='accordion-body']")
                        if await body_locator.count() > 0:
                            body = body_locator.locator("div[class*='AccordionBody']")
                            ol = body.locator("ol")
                            span = body.locator("span")

                            # Check for ol presence 
                            if await ol.count() > 0:
                                li = ol.locator("li")
                                li_count = await li.count()
                                logger.info(li_count)
                                if li_count > 0:
                                    body = await li.all_inner_texts()
                                    record['content'] = body
                                else:
                                    record['content'] = []

                            # Check for span presence
                            elif await span.count() > 0:
                                body = await body.inner_text()
                                record['content'] = body

                        salary['faq'].append(record)

        # Deploy all the modules
        await scrape_module_1()
        await scrape_module_2()
        await scrape_module_3()
        await scrape_module_4()
        await scrape_module_5()

        return salary



    async def scrape_salaries(self):
        """
        Orchestrator to initiate automated salary scraping
        """
        # Initialize the context
        await self.initialize_context()

        # Perform company search => Open correct GD company page
        await self.company_search()
        

        # Initalize the salary environment
        await self.initialize_environment()

        # Scrape the salry page
        result = await self.scrape()

        # Close the context
        await self.page.close()
        return result

@dataclass 
class Review:
    """
    Orchestrator class to scrape reviews
    """
    company: str
    job_title: str
    location: str
    page_limit: int
    db_manager: DatabaseManager

    def __post_init__(self):
        # Authentication states would be rotated
        self.authentication_states = [
            {
            'sites': ['glassdoor'],
            'proxy': "http://14ad2a1da701b:68666fb905@185.124.56.138:12323",
            'header': {
                    'sec-ch-ua': '"Chromium";v="131", "Not_A Brand";v="24"',
                    'sec-ch-ua-mobile': '?0',
                    'sec-ch-ua-platform': '"Linux"',
                    'upgrade-insecure-requests': '1',
                    'user-agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
                    'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
                    'sec-fetch-site': 'same-site',
                    'sec-fetch-mode': 'navigate',
                    'sec-fetch-user': '?1',
                    'sec-fetch-dest': 'document',
                    'accept-encoding': 'gzip, deflate, br, zstd',
                    'accept-language': 'en-US'
                },
            'auth_state': 'company_information_scraper/app/.auth/gd_state_1.json'
            }
        ]
    
        self.used_calls = 0
        self.base_url = "https://www.glassdoor.com"
        self.timeout = 150000

        self.browser: Browser = None
        self.context: BrowserContext = None
        self.page: Page = None

        self.bahivior_sim = HumanBehaviorSimulator()

        
    
    async def initialize_context(self):
        """
        Initialize playwright context with all the necessary configurations
        """
        playwright = await async_playwright().start()
        browser_args = [
            '--no-sandbox',
            '--disable-blink-features=AutomationControlled',
            '--disable-extensions',
            "--disable-infobars",
        ]

        launch_options = {
            "headless": False,
            "args": browser_args,
        }

        # Get a Two-Step-Randomized Authentication State
        auth_state = random.sample(self.authentication_states, k = len(self.authentication_states))[0]
        logger.info(auth_state)

        launch_options["proxy"] = {
            # Two-Step-Randomization
            "server": auth_state['proxy'],
            "username": settings.proxy_username,
            "password": settings.proxy_password,
        }

        # Two-Step-Randomization
        header = auth_state['header']


        self.browser = await playwright.chromium.launch(**launch_options, slow_mo=50)

        header['Connection'] = 'keep-alive'


        self.context = await self.browser.new_context(
            extra_http_headers=header,
            user_agent=header["user-agent"],
            viewport={"width": 1920, "height": 1080},
            locale = "en-US",
            timezone_id="Asia/Kolkata",
            storage_state= auth_state["auth_state"]
        )
        self.page = await self.context.new_page()

        # Add stealth modifications
        await self.context.add_init_script("""        
            //Webdriver Test
            Object.defineProperty(navigator, 'webdriver', {
                get: () => false,
            });
            //connection.rtt Test
            Object.defineProperty(navigator.connection, 'rtt', {
                get: () => 50,
            });
            //Plugins Length Test
            Object.defineProperty(navigator, 'plugins', {
                get: () => {
                    var ChromiumPDFPlugin = {};
                    ChromiumPDFPlugin.__proto__ = PluginArray.prototype;
                    return [ChromiumPDFPlugin];
                },
            });
            });
        """)
    
    async def company_search(self):
        """
        Perform company search on glassdoor and get the correct company's glassdoor page
        """
        # Navigate to glassdoor and initiate automated scraping
        await self.page.goto("https://www.glassdoor.com", timeout = self.timeout, wait_until = 'load')
        
        logger.info(f"Pre verification url : {self.page.url}")

        
        try:
            # First check for the elements
            await self.page.wait_for_selector("button[data-test='search-button']", timeout=self.timeout, state='attached')
            await self.page.wait_for_selector("div[data-test='keyword-search-input-container']", timeout=self.timeout, state='attached')
            logger.info(f"{Fore.GREEN}Passed first check => selectors present")

            await asyncio.sleep(random.uniform(1.8, 2.4))

            # Reload Glassdoor - Prevent lazy loading      
            await self.page.reload(timeout=self.timeout, wait_until='networkidle')
            logger.info(f"{Fore.GREEN}Reloaded site to avoid un interactable elements")

            # Again wait until not verified
            await self.page.wait_for_selector("button[data-test='search-button']", timeout=self.timeout, state='attached')
            await self.page.wait_for_selector("div[data-test='keyword-search-input-container']", timeout=self.timeout, state='attached')
            logger.info(f"{Fore.GREEN}Passed final check => selectors present{Fore.RESET}")

        except Exception as e:
            logger.critical(f"{Fore.RED}Error - {e}{Fore.RESET}")

        await asyncio.sleep(random.uniform(2.8, 3.4))

        logger.info(f"Post Verification url: {self.page.url}")
        logger.info("Page has been loaded, starting automated scraping now ...")

        # 1st child extraction JS
        one_child_js = "el => el.childNodes[0].textContent.trim()"
        
        # Click the search box and make search
        search_box = self.page.locator("button[data-test='search-button']")
        count = await search_box.count()
        if await search_box.count() > 0:
            logger.info(count)
            # click the search box
            await search_box.click()
            await asyncio.sleep(random.uniform(1, 2))

            logger.info("Clicked search box")
            await asyncio.sleep(random.uniform(1, 1.8))
            await search_box.press_sequentially(self.company, delay = 150)
            logger.info(f"Typed {self.company}")

            # Look for the keyword search container => [focus on submit button]
            keyword_container = self.page.locator("div[data-test='keyword-search-input-container']")
            if await keyword_container.count() > 0:
                # Press Enter button
                await self.page.keyboard.press("Enter")

        # Check out the search results
        async def parse_results(page: Page)->List[Dict[str, Any]]:
            result_wrap = page.locator("div[class*='Results_container']")
            result = []
            if await result_wrap.count() > 0:
                company_module = result_wrap.locator("div[data-test='companies-module']")
                if await company_module.count() > 0:
                    # Get all the company's cards
                    company_cards = company_module.locator("div[data-test='company-card']")
                    card_count = await company_cards.count()
                    for i in range(card_count):
                        card = {}
                        company_card = company_cards.nth(i)
                        employer_container = company_card.locator("a div[class*='employerContainer']")
                        if await employer_container.count() > 0:
                            # Extract three criterias to judge validity
                            employer_name = employer_container.locator("div[class*='employerNameContainer']")
                            spans = employer_name.locator("span")
                            span_count = await spans.count()
                            # First Criteria - name, rating
                            if span_count > 0:
                                company_name = await spans.nth(0).inner_text()
                                card['company_name'] = company_name if company_name else ''
                                rating = await spans.nth(1).evaluate(one_child_js)
                                card['rating'] = float(rating) if rating else 0.0
                            # Second criteria - jobs, reviews, salaries
                            company_card_info = company_card.locator("div[class*='companyInfoContainer']")
                            if await company_card_info.count() > 0:
                                details_div = company_card_info.locator("div")
                                div_count = await details_div.count()
                                if div_count > 0: # In general => 3 [For simplicity => used a loop, this is a constant one O(1)]
                                    for j in range(div_count): 
                                        div = details_div.nth(j)
                                        # Extra check - ALways two spans
                                        spans = div.locator("span")
                                        if await spans.count() == 2:
                                            # Proceed ... 1st span => value, 2nd span => key
                                            value = await spans.nth(0).inner_text()
                                            if 'K' in value:
                                                value = float(value.strip().replace('K','')) * 1000
                                            else:
                                                value = float(value) if value else 0.0
                                            key = await spans.nth(1).inner_text()
                                            card[key] = value
                                            
                            result.append(card)
        
                    names = [k["company_name"] for k in result]
                    similarity_dict = get_cosine_similarity(self.company, names)
                    # Get the key with highest value => i.e. 1.0
                    max_key = max(similarity_dict, key = similarity_dict.get)
                    # Get the index of the key with highest value
                    index = list(similarity_dict.keys()).index(max_key)
                    selected_card = company_cards.nth(index)
                    await selected_card.click()
        
        await asyncio.sleep(random.uniform(2, 3))
        await parse_results(self.page)
    
    async def initialize_environment(self):
        """
        Initialze the right environment needed to perform amooth & robust scraping
        """
        logger.info("Initializing salary environment")
        '[Step-1] : Go to the reviews tab'
        # Get the tab_module_container
        try:
            await self.page.wait_for_selector("div[class*='tabModuleContainer']")
        except:
            pass
        tab_module_container = self.page.locator("div[class*='tabModuleContainer']")
        logger.info("Found tab module container")

        if await tab_module_container.count() > 0:
            tab_row_locator = tab_module_container.locator("div[class*='tab-row_fitContent']")
            if await tab_row_locator.count() > 0:
                tab_columns = tab_row_locator.locator("div[class*='tab-row_TabWrapper']")
                tab_count = await tab_columns.count()
                logger.info(f"Total tabs => {tab_count}")
                if tab_count > 0:
                    # Traverse each tab and check the one which refers to Salaries
                    for i in range(tab_count):
                        selected_tab = tab_columns.nth(i)
                        rvw_data_test = selected_tab.locator("div[data-test='ei-nav-reviews-link']")
                        if await rvw_data_test.count() > 0:
                            logger.info("Found reviews tab at index =", i)
                            await selected_tab.click()
        

        '[Step-2] : Enter the job title and location in the split input field'
        await asyncio.sleep(random.uniform(2.8, 3.4))
        await self.page.wait_for_selector("div[class*='splitInputContainers']")
        logger.info("split containers loaded")

        # Get the salary list container
        salary_list_container = self.page.locator("section[data-test='salary-list-container']")
        if await salary_list_container.count() > 0:
            logger.info("Found the salary list container")
            # Get the split input container
            split_input_container = salary_list_container.locator("div[class*='splitInputContainers']")
            if await split_input_container.count() > 0:
                logger.info("Found the split input containers")

                # Get the job_title container
                job_title_input = split_input_container.locator("input[data-test='salary-search-jobtitle-input-input']")
                if await job_title_input.count() > 0:
                    await job_title_input.hover()
                    await asyncio.sleep(random.uniform(0.8, 1.5))
                    await job_title_input.click()
                    # Type in the job role
                    await job_title_input.press_sequentially("software engineer", delay=150)
                    # Get the auto complete suggestions
                    auto_complete_container = split_input_container.locator("div[class*='suggestionsListContainer']").nth(0)
                    if await auto_complete_container.count() > 0:
                        suggestions_ul = auto_complete_container.locator("ul")
                        if await suggestions_ul.count() == 1:
                            # Extract all autocomplete li
                            suggestions_li = suggestions_ul.locator("li[class*='suggestion-item']")
                            suggestion_count = await suggestions_li.count()
                            if suggestion_count > 0:
                                suggestions = await suggestions_li.all_inner_texts()
                                suggestions = [suggestion.strip().lower() for suggestion in suggestions if suggestion.strip()]
                                similarities = get_cosine_similarity('software engineer', suggestions)
                                logger.info(f"Job similarities - {similarities}")
                                correct_index = get_max_similarity_index(similarities)

                                # Click the suggestion corresponding to that index
                                self.job_title = await suggestions_li.nth(correct_index).inner_text()
                                await suggestions_li.nth(correct_index).click()

                                await asyncio.sleep(2)
                                logger.info(f"Cliked at {correct_index} suggestion !")
                                await asyncio.sleep(random.uniform(3, 5))
                                

                # Get the location container
                location_input = split_input_container.locator("input[data-test='salary-search-location-input-input']")
                if await location_input.count() > 0:
                    await location_input.hover()
                    await asyncio.sleep(random.uniform(0.8, 1.5))
                    await location_input.click()
                    # Type in the location
                    await location_input.press_sequentially("new york", delay = 150)
                    # Get the auto complete suggestions
                    auto_complete_container = split_input_container.locator("div[class*='suggestionsListContainer']").nth(1)
                    if await auto_complete_container.count() > 0:
                        logger.info("Found autocomplete container")
                        suggestions_ul = auto_complete_container.locator("ul")
                        if await suggestions_ul.count() == 1:
                            # Extract all autocomplete li
                            suggestions_li = suggestions_ul.locator("li[class*='suggestion-item']")
                            suggestion_count = await suggestions_li.count()
                            # logger.info(suggestion_count)
                            if suggestion_count > 0:
                                suggestions = await suggestions_li.all_inner_texts()
                                # logger.info(suggestions)
                                suggestions = [suggestion.strip().lower() for suggestion in suggestions if suggestion.strip()]
                                similarities = get_cosine_similarity('new york', suggestions)
                                logger.info(f"Location similarities - {similarities}")
                                correct_index = get_max_similarity_index(similarities)

                                # Click the suggestion corresponding to that index
                                self.location = await suggestions_li.nth(correct_index).inner_text()
                                await suggestions_li.nth(correct_index).click()

                                logger.info(f"Cliked at {correct_index} suggestion !")

                                await asyncio.sleep(3)
                                
    
    async def scrape(self):
        """
        Scrape glassdoor company reviews page
        """
        reviews = {}

        # Verify whether we are going in the correct direction or not
        await self.page.wait_for_selector("main[class*='infosite-layout_mainContent']")

        # Get the main review section (sliding section)
        review_main = self.page.locator("main[class*='infosite-layout_mainContent']")

        # Reviews scraping is decomposed to several sub modules which together contribute to the overal scraping procedure
        async def scrape_module_1():
            """
            Scrape overall sentiment
            """
            nonlocal reviews, review_main
            reviews["sentiment"] = {}
            # Check for the availability of main
            if await review_main.count() > 0:
                sentiment_highlight = review_main.locator("div[data-test*='reviewHighlightsModule']")
                # Check if this section is also present
                if await sentiment_highlight.count() > 0:
                    # Get the highlight container
                    highlight_container = sentiment_highlight.locator("div[class*='hightlightContainer']")
                    # Check for the availability of highlight container
                    if await highlight_container.count() > 0:
                        # Traverse each highlight section individually
                        highlight_section_column = highlight_container.locator("div[class*='highlightSectionColumn']")
                        column_count = await highlight_section_column.count()

                        if column_count > 0:
                            # Resolve the pros => First Column
                            pros_column = highlight_section_column.nth(0)
                            if await pros_column.count() > 0:
                                ul = pros_column.locator("ul")
                                if await ul.count() > 0:
                                    # Resolve the corresponding li tags
                                    li = ul.locator("li")
                                    if await li.count() > 0:
                                        pros = await li.all_inner_texts()
                                        pros = [p.lower().strip().replace('"', '').replace("\xa0", '') for p in pros if p.strip()]
                                        reviews["sentiment"]["pros"] = pros
                        
                            # Resolve the cons => Second Column
                            cons_column = highlight_section_column.nth(1)
                            if await cons_column.count() > 0:
                                ul = cons_column.locator("ul")
                                if await ul.count() > 0:
                                    # Resolve the corresponding li tags
                                    li = ul.locator("li")
                                    if await li.count() > 0:
                                        cons = await li.all_inner_texts()
                                        cons = [c.lower().strip().replace('"', '').replace("\xa0", '') for c in cons if c.strip()]
                                        reviews["sentiment"]["cons"] = pros
        
        async def scrape_module_2():
            """
            Scrape reviews by job title & location
            """
            nonlocal reviews, review_main
            reviews["reviews"] = {}
            review_count_string = review_main.locator("div[class*='reviewCountSortBar'] div[class*='reviewCount'] span")
            if await review_count_string.count() > 0:
                review_count = await review_count_string.inner_text()
                match = re.search(r'([\d,]+)\s+reviews\s+of\s+([\d,]+)', review_count)
                if match:
                    review_count = match.group(2)
                    reviews["reviews"]["review_count"] = review_count

            # Pagination
            page_count = 1
            max_crawlings = self.page_limit # (say)

            # Get today and six months ago
            today = datetime.today()
            six_months_ago = today - relativedelta(months=6)

            # Traverse all review cards individually
            reviews["reviews"]["data"] = []

            # Set the next page crawling to True
            crawl_to_next_page = True

            while(page_count <= self.page_limit):
                try:
                    try:
                        # Verify whether the reviews feed is visible or not
                        await self.page.wait_for_selector("div[id*='ReviewsFeed']")
                    except Exception:
                        break

                    review_feed = review_main.locator("div[id*='ReviewsFeed']")
                    if await review_feed.count() > 0:
                        ol = review_feed.locator("ol[class*='ReviewsList']")
                        cards = ol.locator("li")
                        card_count = await cards.count()
                        if card_count > 0:
                            for i in range(card_count):
                                card = cards.nth(i)
                                data = {}
                                container = card.locator("div[data-test='review-details-container']")
                                if await container.count() > 0:
                                    # Get Top container - rating | date
                                    top_container = container.locator("div[class*='reviewTopContainer']")
                                    if await top_container.count() > 0:
                                        # Explore both top left and top right container
                                        top_left = top_container.locator("div[class*='reviewTopLeftContainer']")
                                        if await top_left.count() > 0:
                                            review_rating = await top_left.locator("div[class*='review-rating'] span").inner_text()
                                            data["rating"] = review_rating
                                        top_right = top_container.locator("div[class*='reviewTopRightContainer']")
                                        if await top_right.count() > 0:
                                            review_date = await top_right.locator("span[class*='timestamp']").inner_text()
                                            # Convert the review date to python datetime object => strptime
                                            python_date_time = datetime.strptime(review_date, "%b %d, %Y")
                                            # Check if the date is greater than 6 months
                                            if six_months_ago <= python_date_time <= today:
                                                data["date"] = review_date
                                            else:
                                                continue
                                
                                review_detail_container = card.locator("div[class*='review-details']")

                                # Get review title
                                review_title_locator = review_detail_container.locator("a[data-test='review-details-title-link'] h3")
                                if await review_title_locator.count() > 0:
                                    review_title = await review_title_locator.inner_text()
                                    data["title"] = review_title
                                
                                # Get review role
                                role_locator = review_detail_container.locator("span[data-test='review-avatar-label']")
                                if await role_locator.count() > 0:
                                    role = await role_locator.inner_text()
                                    data["role"] = role
                                    
                                
                                # Get employment_status and work location => review tags
                                status_location = review_detail_container.locator("div[class*='tagsContainer']")
                                if await status_location.count() > 0:
                                    # Extract the tags
                                    tags = status_location.locator("div[data-test='review-avatar-tag']")
                                    tag_count = await tags.count()
                                    if tag_count > 0:
                                        data["tags"] = await tags.all_inner_texts()

                                # Get pros and cons
                                pros_locator = review_detail_container.locator("p[class*='review-text']")
                                if await pros_locator.count() > 0:
                                    pros = pros_locator.locator("span[data-test='review-text-PROS']")
                                    if await pros.count() > 0:
                                        pros = await pros.inner_text()
                                        data["pros"] = pros
                                    
                                cons_locator = review_detail_container.locator("p[class*='review-text']")
                                if await cons_locator.count() > 0:
                                    cons = cons_locator.locator("span[data-test='review-text-CONS']")
                                    if await cons.count() > 0:
                                        cons = await cons.inner_text()
                                        data["cons"] = cons
                                
                                # Get helpful count
                                helpful_count_locator = review_detail_container.locator("span[class*='helpfulCountText']")
                                if await helpful_count_locator.count() > 0:
                                    helpful_count = await helpful_count_locator.inner_text()
                                    data["helpful_count"] = int(helpful_count)

                                reviews["reviews"]["data"].append(data)
                            
                            pagination_container = review_main.locator("div[class*='paginationContainer']")
                            if await pagination_container.count() > 0:
                                page_list = pagination_container.locator("ol[data-test='page-list']")
                                if await page_list.count() > 0:
                                    # Look for the next page button
                                    next_page_button = page_list.locator("button[data-test='next-page']")
                                    if await next_page_button.count() > 0:
                                        # Click the button
                                        await next_page_button.click()
                                        page_count += 1 # Increment the page count
                                await asyncio.sleep(5)
                            
                            else:
                                break
                        else:
                            break  
                    else:
                        break
                
                except Exception as e:
                    logger.warning("Exiting while loop ...")
                    break



        async def scrape_module_3():
            """
            Scrape reviews FAQs
            """
            nonlocal reviews, review_main
            # Get review FAQs
            faq_locator = review_main.locator("div[data-test='reviews-faq']")
            reviews["reviews"]["faq"] = []
            if await faq_locator.count() > 0:
                accordation_container = faq_locator.locator("div[class*='AccordionContainer'][role='complementary']")
                if await accordation_container.count() > 0:
                    ul = accordation_container.locator("ul")
                    if await ul.count() > 0:
                        li = ul.locator('li')
                        li_count = await li.count()

                        if li_count > 0:
                            for j in range(li_count):
                                faq_record = {}
                                target_li = li.nth(j)

                                # Get accordation button
                                accordation_button = target_li.get_by_role("button")
                                if await accordation_button.count() > 0:
                                    # Click the button to expand the solution
                                    await accordation_button.click()
                                    await asyncio.sleep(random.uniform(2, 3))
                                
                                # If the button is aldready clicked ...
                                faq_title = accordation_button.locator("span")
                                if await faq_title.count() > 0:
                                    faq_title = await faq_title.inner_text()
                                    faq_record["header"] = faq_title.capitalize().strip()
                                
                                # Get the answer
                                answer_locator = target_li.locator("span[class*='accordion-item_ShowChildren']")
                                if await answer_locator.count() > 0:
                                    answer = await answer_locator.inner_text()
                                    faq_record["content"] = answer 
                                
                                # Collapse the accordation
                                await accordation_button.click()
                                    
                                reviews["reviews"]["faq"].append(faq_record)
                    

        # Deploy all the sub modules in order
        await scrape_module_1()
        await scrape_module_2()
        await scrape_module_3()

        return reviews
    
    async def scrape_reviews(self):
        """
        Orchestrator to initiate automated reviews scraping
        """
        # Initialize the context
        await self.initialize_context()

        # Perform company search => Open correct GD company page
        await self.company_search()
        

        # Initalize the salary environment
        await self.initialize_environment()

        # Scrape the salry page
        result = await self.scrape()

        # Close the context
        await self.page.close()
        return result