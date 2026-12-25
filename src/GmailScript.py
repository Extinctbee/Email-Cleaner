import json

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
import database
import time
from googleapiclient.errors import HttpError


SCOPES = ['https://www.googleapis.com/auth/gmail.modify']




def login(service):
    
    return service.users().getProfile(userId='me').execute()
# Execute a request with exponential backoff for rate limits
def execute_with_backoff(request, max_retries=5):
  for attempt in range(max_retries):
    try:
      return request.execute()
    except HttpError as e:
      if e.resp.status in (403, 429) and (
          "rateLimitExceeded" in str(e)
          or "userRateLimitExceeded" in str(e)
          or e.resp.status == 429
      ):
        wait = 2**attempt  # 1s, 2s, 4s, 8s, 16s
        print(f"Rate limit hit. Waiting {wait}s before retry...")
        time.sleep(wait)
      else:
        raise
  raise Exception("Max retries exceeded due to Gmail API rate limits.")

def scan_inbox_by_batches(service, max_pages=10):
    sender_counts = {}
    page_token = None
    pages_scanned = 0

    def callback(request_id, response, exception):
        if exception is not None:
            return
        headers = response.get('payload', {}).get('headers', [])
        for header in headers:
            if header['name'] == 'From':
                sender = header['value']
                sender_counts[sender] = sender_counts.get(sender, 0) + 1
    
    print("Starting inbox scan...")
    
    while pages_scanned < max_pages:
        results = service.users().messages().list(
            userId='me', 
            q='category:promotions',
            maxResults=100, 
            pageToken=page_token
        ).execute()
        
        
        messages = results.get('messages', [])
        if not messages:
            break

        batch = service.new_batch_http_request(callback=callback)
        for msg in messages:
            batch.add(service.users().messages().get(userId='me', id=msg['id'], format='metadata', metadataHeaders=['From']))
        
        batch.execute()
        
        page_token = results.get('nextPageToken')
        pages_scanned += 1
        print(f"Scanned page {pages_scanned}")
        time.sleep(1)  # Small delay to avoid hitting rate limits
        
        if not page_token:
            break
            
    return sender_counts

def trash_email(service, message_id):
    try:
        service.users().messages().trash(userId='me', id=message_id).execute()
        print(f"Trashed: {message_id}")
    except Exception as e:
        print(f"Error: {e}")

def trash_emails_from_sender(service, sender_email , start_date=None, end_date=None):
    trashed = 0
    page_token = None
    
    while True:

        query = f'from:{sender_email} category:promotions'
        if start_date and end_date:
            start = start_date.replace("-", "/")
            end = end_date.replace("-", "/")
            query += f' after:{start} before:{end}' 

        results = service.users().messages().list(
            userId='me',
            q= query
            ,
            maxResults=100,
            pageToken=page_token
        ).execute()
        messages = results.get('messages', [])
        if not messages:
            break
        batch = service.new_batch_http_request()
        for msg in messages:
            batch.add(service.users().messages().trash(userId='me', id=msg['id']))
            trashed += 1
        batch.execute()
        page_token = results.get('nextPageToken')
        if not page_token:
            break
   
    return trashed

def delete_emails_from_sender(service, sender_email , start_date=None, end_date=None):
    deleted = 0
    page_token = None

    def callback(request_id, response, exception):
        nonlocal deleted
        if exception is None:
            deleted += 1
        else:
            print(f"Delete failed: {exception}")

    while True:
        query = f'from:{sender_email} category:promotions'
        if start_date and end_date:
            start = start_date.replace("-", "/")
            end = end_date.replace("-", "/")
            query += f' after:{start} before:{end}' 

        results = service.users().messages().list(
            userId='me',
            q= query
            ,
            maxResults=100,
            pageToken=page_token
        ).execute()
        messages = results.get('messages', [])
        if not messages:
            break
        batch = service.new_batch_http_request(callback=callback)
        for msg in messages:
            batch.add(service.users().messages().delete(userId='me', id=msg['id']))
        batch.execute()
        page_token = results.get('nextPageToken')
        if not page_token:
            break
   
    return deleted

def filter_by_date(service, start_date, end_date):
    start_date = start_date.replace("-", "/")
    end_date = end_date.replace("-", "/")
    # Gmail API uses the format YYYY/MM/DD for date filtering, so we replace "-" with "/"
    # The query will filter emails that are after the start_date and before the end_date, and also in the promotions category.
    query = f'after:{start_date} before:{end_date} category:promotions'
    senders_counts = {}
    
   

    page_token = None
    ''' Loop through pages of results with the pageToken parameter until 
    
    there are no more pages left. This allows us to retrieve all messages that match the query.
    '''
     # Process the results from the batch request
    def callback(request_id, response, exception):
        if exception is not None:
            return
        headers = response.get('payload', {}).get('headers', [])
        for header in headers:
            if header['name'] == 'From':
                sender = header['value']
                senders_counts[sender] = senders_counts.get(sender, 0) + 1
               
    while True:            
        results = service.users().messages().list(
            userId='me', 
            q=query, 
             pageToken=page_token,
             maxResults=100
             ).execute()
       
        
        page_messages = results.get('messages', [])
       
        if not page_messages:
            break

        batch = service.new_batch_http_request(callback=callback)                                    
        for msg in page_messages:
            batch.add(service.users().messages().get(userId='me', id=msg['id'], format='metadata', metadataHeaders=['From']))
        batch.execute()
        page_token = results.get('nextPageToken')

        if not page_token:
            break

        
        

    return senders_counts


def build_service(creds):
    return build('gmail', 'v1', credentials=creds)

def save_creds(email, creds):
    database.save_token(email, creds.to_json())

def load_creds(email):
    token = database.get_token(email)
    try:
        return Credentials.from_authorized_user_info(json.loads(token)) if token else None
    except ValueError:  # old rows hold a pickle filename; user signs in again
        return None
