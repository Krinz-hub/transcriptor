from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from src import site_html as site

router = APIRouter()


@router.get("/healthz")
def health():
    return {"ok": True}


@router.get("/ads.txt")
def ads_txt():
    if not site.VERIFY:
        raise HTTPException(404)
    return PlainTextResponse(site.ADS_TXT)


@router.get("/", response_class=HTMLResponse)
def home():
    return site.home()


@router.get("/studio", response_class=HTMLResponse)
def studio():
    return site.studio()


@router.get("/privacy", response_class=HTMLResponse)
@router.get("/terms", response_class=HTMLResponse)
def policy(request: Request):
    return site.policy(request.url.path == "/privacy")
