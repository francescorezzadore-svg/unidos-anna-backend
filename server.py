from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
import fastapi
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import time
import asyncio
from pathlib import Path
from pydantic import BaseModel
from typing import Optional
import requests
from fastapi.middleware.cors import CORSMiddleware

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

EXCHANGE_RATE_API_KEY = os.environ.get('EXCHANGE_RATE_API_KEY', '')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


api_router = APIRouter(prefix="/api")


class ExchangeRateResponse(BaseModel):
    base: str
    target: str
    rate: float
    last_updated_unix: int
    cached: bool


# Simple in-memory cache for exchange rate
_rate_cache: dict = {"data": None, "fetched_at": 0}
_CACHE_TTL_SECONDS = 30 * 60  # 30 min


def _fetch_rate_sync(base: str = "EUR", target: str = "USD") -> dict:
    # Abbiamo inserito la tua chiave direttamente nel link:
    url = f"https://v6.exchangerate-api.com/v6/6280bd25a5a44bea030d83cb/pair/{base}/{target}"
    
    r = requests.get(url, timeout=10)
    r.raise_for_status()
    payload = r.json()
    if payload.get("result") != "success":
        raise RuntimeError(f"ExchangeRate API error: {payload}")
    return payload


@api_router.get("/")
async def root():
    return {"message": "Unidos por Anna API"}


@api_router.get("/exchange-rate", response_model=ExchangeRateResponse)
async def exchange_rate(base: str = "EUR", target: str = "USD"):
    base = base.upper()
    target = target.upper()
    now = int(time.time())

    cached = _rate_cache["data"]
    if (
        cached
        and cached.get("base") == base
        and cached.get("target") == target
        and (now - _rate_cache["fetched_at"]) < _CACHE_TTL_SECONDS
    ):
        return ExchangeRateResponse(
            base=cached["base"],
            target=cached["target"],
            rate=cached["rate"],
            last_updated_unix=cached["last_updated_unix"],
            cached=True,
        )

    try:
        payload = await asyncio.to_thread(_fetch_rate_sync, base, target)
    except Exception as e:
        logger.exception("Failed to fetch exchange rate")
        if cached and cached.get("base") == base and cached.get("target") == target:
            return ExchangeRateResponse(
                base=cached["base"],
                target=cached["target"],
                rate=cached["rate"],
                last_updated_unix=cached["last_updated_unix"],
                cached=True,
            )
        raise HTTPException(status_code=502, detail=f"Exchange rate fetch failed: {e}")

    rate = float(payload["conversion_rate"])
    last_updated = int(payload.get("time_last_update_unix", now))
    _rate_cache["data"] = {
        "base": base,
        "target": target,
        "rate": rate,
        "last_updated_unix": last_updated,
    }
    _rate_cache["fetched_at"] = now

    return ExchangeRateResponse(
        base=base, target=target, rate=rate, last_updated_unix=last_updated, cached=False
    )


@api_router.get("/campaign")
async def campaign():
    """Static campaign metadata so the front-end can be language/agnostic."""
    return {
        "name": "Unidos por Anna",
        "donation_url": "https://unidosxanna.donando.cl/causa/UnidosporAnna-5890",
        "platform": "Donando",
        "platform_url": "https://donando.cl",
    }


app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
