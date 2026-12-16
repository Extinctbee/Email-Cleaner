
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from google_auth_oauthlib.flow import Flow

from . import database
from . import GmailScript as gmail
import os
from fastapi import Form
from typing import List
import json
from pathlib import Path

app = FastAPI()
# No fallback: a guessable secret lets anyone forge a session cookie
app.add_middleware(SessionMiddleware, secret_key=os.environ["SESSION_SECRET"])

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")

SCOPES = ['https://www.googleapis.com/auth/gmail.modify']
REDIRECT_URI = os.getenv("REDIRECT_URI", "http://localhost:8000/callback")

credentials_info = json.loads(os.getenv("GOOGLE_CREDENTIALS"))


database.init_db()

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/login")
async def login(request: Request):
    flow = Flow.from_client_config(credentials_info, scopes=SCOPES, redirect_uri=REDIRECT_URI)
    auth_url, state = flow.authorization_url(prompt='consent', access_type='offline')
    request.session['state'] = state
    return RedirectResponse(auth_url)

@app.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/")

@app.get("/callback")
async def callback(request: Request):
    state = request.session.get('state')
    flow = Flow.from_client_config(credentials_info, scopes=SCOPES, redirect_uri=REDIRECT_URI, state=state)
    authorization_response = str(request.url).replace("http://", "https://")
    flow.fetch_token(authorization_response=authorization_response)

    creds = flow.credentials
    service = gmail.build_service(creds)
    profile = gmail.login(service)
    email = profile['emailAddress']

    gmail.save_creds(email, creds)

    request.session['email'] = email
    return RedirectResponse("/dashboard")

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request):
    email = request.session.get('email')
    if not email:
        return RedirectResponse("/")
    creds = gmail.load_creds(email)
    if not creds:
        request.session.clear()
        return RedirectResponse("/")
    service = gmail.build_service(creds)
    raw_data = gmail.scan_inbox_by_batches(service, max_pages=10)

    senders = [
        {"email": sender, "count": count}
        for sender, count in sorted(raw_data.items(), key=lambda x: x[1], reverse=True)
    ]
    total = sum(s["count"] for s in senders)

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "email": email,
        "senders": senders,
        "total": total,
        "sender_count": len(senders)
    })

@app.post("/trash")
async def trash_senders(request: Request, senders: List[str] = Form(...), start_date: str = Form(None), end_date: str = Form(None)):
    email = request.session.get('email')
    if not email:
        return RedirectResponse("/")

    creds = gmail.load_creds(email)
    if not creds:
        request.session.clear()
        return RedirectResponse("/", status_code=303)
    service = gmail.build_service(creds)

    total_trashed = 0
    for sender in senders:
        total_trashed += gmail.trash_emails_from_sender(service, sender , start_date, end_date)

    return RedirectResponse(f"/dashboard?trashed={total_trashed}", status_code=303)

@app.post("/delete")
async def delete_senders(request: Request, senders: List[str] = Form(...), start_date: str = Form(None), end_date: str = Form(None)):
    email = request.session.get('email')
    if not email:
        return RedirectResponse("/")

    creds = gmail.load_creds(email)
    if not creds:
        request.session.clear()
        return RedirectResponse("/", status_code=303)
    service = gmail.build_service(creds)

    total_deleted = 0
    for sender in senders:
        total_deleted += gmail.delete_emails_from_sender(service, sender , start_date, end_date)

    return RedirectResponse(f"/dashboard?deleted={total_deleted}", status_code=303)
#allows user to filter emails by date range
@app.post("/filter")
async def filter_date(request: Request, start_date: str = Form(...), end_date: str = Form(...)):
    email = request.session.get('email')
    if not email:
        return RedirectResponse("/")

    creds = gmail.load_creds(email)
    if not creds:
        request.session.clear()
        return RedirectResponse("/", status_code=303)
    service = gmail.build_service(creds)
    #puts the filtered emails into messages variable
    sender_counts = gmail.filter_by_date(service, start_date, end_date)
    
    sorted_senders = sorted(sender_counts.items(), key=lambda x: x[1], reverse=True)
    
    
    #renders the dashboard template with the filtered senders and their email counts, along with the total number of emails and the date range used for filtering
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "email": email,
        "senders": [{"email": sender, "count": count} for sender, count in sorted_senders],
        "total": sum(sender_counts.values()),
        "sender_count": len(sender_counts),
        "start_date": start_date,
        "end_date": end_date
    })