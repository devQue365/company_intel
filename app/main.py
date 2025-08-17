import logging
from fastapi import FastAPI, Header
from fastapi.responses import JSONResponse
from company_information_scraper.app.models import *
from company_information_scraper.app.utils import *

logger = logging.getLogger()

app = FastAPI()

# Instantiate Database Manager
db_manager = DatabaseManager(db_url=settings.db_url)

timeout = aiohttp.ClientTimeout(total = 10)
session = aiohttp.ClientSession(timeout=timeout)

@app.get("/", status_code=200)
async def welcome():
    """
    The root page that is to be to be shown
    """
    return {
        "message": "Welcome to company_autometa API, Created by Author. Devansh Rathore"
    }

@app.get("/overview", status_code = 200)
async def get_overview(company_name: str):
    """
    Returns the overview of the specified company
    """
    overview = Overview(company = company_name, db_manager = db_manager)
    await overview.initialize_database_session()
    response = await overview.scrape_overview()
    return JSONResponse({
        "data": response
    }, status_code=200)

@app.get("/review", status_code=200, description="GET the company's glassdoor reviews")
async def get_reviews(company_name: str, job_title: str, location: str, page_limit: int = 5):
    """
    Returns Glassdoor posted reviews of the target company
    """
    review = Review(company_name, job_title, location, page_limit, db_manager)
    result = await review.scrape_reviews()
    return {
        "data": result
    }

@app.get("/stocks", status_code=200, description="GET the company's stock data")
def get_stocks(company_name: str, base64: bool = False, download: bool = False, period: StockPlotPeriod = StockPlotPeriod.monthly):
    """
    Retrieves company's stock data
    """
    stock = Stock(company_name, base64, download, period)
    # result = stock.stock_data()
    result = stock.stock_data()
    logger.info(f"Data = {result}")
    return JSONResponse({
        "data": result
    }, status_code=200)

@app.get("/news", status_code=200, description="GET a mix of company's latest insights and spiced up critics vision about the company.")
async def get_news(company_name: str, job_title: str, limit: int = 10):
    """
    Returns a mix of spicy, critical, favorable news related to the company
    """
    news = News(company = company_name, job_title=job_title, limit = limit)
    news_response = news.request_news()
    return {
        'data': news_response
    }

@app.get("/salary", status_code=200, description="GET the salary data based on the specified paramters")
async def get_salary(company_name: str, job_title: str, location: str):
    """
    Returns company's salary data influenced by the specified job and location
    """
    salary = Salary(company_name, job_title, location, db_manager)
    result = await salary.scrape_salaries()
    return {
        'data': result
    }


@app.get("/offices", status_code=200, description="GET the company's office locations limited by the specified location.")
async def get_working_locations(company_name: str, location: str):
    """
    Returns company's office locations based on the specified location parameter
    """
    return {
        "locations": "under construction"
    }

@app.get("/tweets", status_code=200, description="GET company's latest tweets")
async def get_tweets(company_name: str, limit: int = 5):
    """
    Returns company's latest tweets (Also include tweets based on job title)
    """
    twt = Twitter(company=company_name, limit = limit, database_manager=db_manager, session = session)
    await twt.initialize_database_session()
    response =  await twt.twt__5()
    return {
        "tweets": response
    }