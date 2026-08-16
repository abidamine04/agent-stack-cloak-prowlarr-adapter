from __future__ import annotations

import asyncio
import hmac
import json
import os
import time
import urllib.request
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from playwright.async_api import async_playwright

CLOAK_CDP_URL = os.getenv(
    "CLOAK_CDP_URL",
    "http://cloakbrowser:9222",
).rstrip("/")

ADAPTER_API_KEY = os.getenv("CLOAK_ADAPTER_API_KEY", "")

ALLOWED_HOSTS = {
    host.strip().lower().rstrip(".")
    for host in os.getenv(
        "CLOAK_ALLOWED_HOSTS",
        "prowlarr.servarr.com,1337x.to",
    ).split(",")
    if host.strip()
}

MAX_TIMEOUT_MS = min(
    max(int(os.getenv("CLOAK_MAX_TIMEOUT_MS", "120000")), 10000),
    180000,
)

WAIT_AFTER_LOAD_SECONDS = min(
    max(float(os.getenv("CLOAK_WAIT_AFTER_LOAD_SECONDS", "5")), 0),
    30,
)

browser_lock = asyncio.Lock()

app = FastAPI(
    title="CloakBrowser Prowlarr Adapter",
    docs_url=None,
    redoc_url=None,
)


def host_allowed(hostname: str | None) -> bool:
    if not hostname:
        return False

    hostname = hostname.lower().rstrip(".")

    return any(
        hostname == allowed or hostname.endswith(f".{allowed}")
        for allowed in ALLOWED_HOSTS
    )


def validate_url(value: str) -> str:
    parsed = urlparse(value)

    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only HTTP and HTTPS URLs are supported")

    if parsed.username or parsed.password:
        raise ValueError("Credentials in URLs are forbidden")

    if not host_allowed(parsed.hostname):
        raise ValueError(f"Host is not allowlisted: {parsed.hostname}")

    return value


def authorized(request: Request) -> bool:
    if not ADAPTER_API_KEY:
        return True

    supplied = request.headers.get("X-Cloak-Api-Key", "")
    return hmac.compare_digest(supplied, ADAPTER_API_KEY)


def timestamp_ms() -> int:
    return int(time.time() * 1000)


def error_response(message: str, started: int, status_code: int = 500) -> JSONResponse:
    return JSONResponse(
        {
            "status": "error",
            "message": message,
            "startTimestamp": started,
            "endTimestamp": timestamp_ms(),
            "version": "cloak-prowlarr-0.1.0",
        },
        status_code=status_code,
    )


@app.get("/")
async def root() -> dict:
    return {
        "msg": "CloakBrowser Prowlarr adapter is ready!",
        "version": "0.1.0",
    }


@app.get("/health")
async def health() -> JSONResponse:
    def check_cdp() -> dict:
        with urllib.request.urlopen(
            f"{CLOAK_CDP_URL}/json/version",
            timeout=5,
        ) as response:
            return json.load(response)

    try:
        version = await asyncio.to_thread(check_cdp)
        return JSONResponse(
            {
                "ok": True,
                "browser": version.get("Browser"),
                "cdp": True,
            }
        )
    except Exception as exc:
        return JSONResponse(
            {
                "ok": False,
                "cdp": False,
                "error": type(exc).__name__,
            },
            status_code=503,
        )


@app.post("/v1")
async def flaresolverr_compatible(request: Request) -> JSONResponse:
    started = timestamp_ms()

    if not authorized(request):
        return error_response("Unauthorized", started, 401)

    try:
        payload = await request.json()
    except Exception:
        return error_response("Invalid JSON body", started, 400)

    command = str(payload.get("cmd", ""))

    if command != "request.get":
        return error_response(
            f"Unsupported command: {command}",
            started,
            400,
        )

    try:
        target_url = validate_url(str(payload.get("url", "")))
    except ValueError as exc:
        return error_response(str(exc), started, 403)

    requested_timeout = int(payload.get("maxTimeout") or MAX_TIMEOUT_MS)
    timeout_ms = min(max(requested_timeout, 10000), MAX_TIMEOUT_MS)

    async with browser_lock:
        page = None

        try:
            async with async_playwright() as playwright:
                browser = await playwright.chromium.connect_over_cdp(
                    CLOAK_CDP_URL,
                    timeout=10000,
                )

                if not browser.contexts:
                    return error_response(
                        "CloakBrowser has no browser context",
                        started,
                    )

                context = browser.contexts[0]
                page = await context.new_page()

                navigation = await page.goto(
                    target_url,
                    wait_until="domcontentloaded",
                    timeout=timeout_ms,
                )

                await asyncio.sleep(WAIT_AFTER_LOAD_SECONDS)

                final_url = page.url
                validate_url(final_url)

                html = await page.content()
                user_agent = await page.evaluate("navigator.userAgent")
                cookies = await context.cookies([final_url])

                status = navigation.status if navigation else 200
                headers = (
                    await navigation.all_headers()
                    if navigation is not None
                    else {}
                )

                solution = {
                    "url": final_url,
                    "status": status,
                    "headers": headers,
                    "response": html,
                    "cookies": cookies,
                    "userAgent": user_agent,
                }

                return JSONResponse(
                    {
                        "status": "ok",
                        "message": "",
                        "solution": solution,
                        "startTimestamp": started,
                        "endTimestamp": timestamp_ms(),
                        "version": "cloak-prowlarr-0.1.0",
                    }
                )

        except Exception as exc:
            return error_response(
                f"{type(exc).__name__}: {exc}",
                started,
            )

        finally:
            if page is not None:
                try:
                    await page.close()
                except Exception:
                    pass
