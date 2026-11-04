import os
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

SCOPES = ['https://www.googleapis.com/auth/calendar.events']

def get_calendar_service():
    creds = None
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists('credentials.json'): return None
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
    return build('calendar', 'v3', credentials=creds)

def schedule_calendar_event(user_email, topic, start_time):
    service = get_calendar_service()
    if not service: return False
    
    event = {
        'summary': f'Study Buddy: {topic}',
        'start': {'dateTime': f"{start_time}:00", 'timeZone': 'Asia/Kolkata'},
        'end': {'dateTime': f"{start_time}:00", 'timeZone': 'Asia/Kolkata'}, 
        'attendees': [{'email': user_email}] if user_email else [],
        'reminders': {
            'useDefault': False,
            'overrides': [{'method': 'email', 'minutes': 60}, {'method': 'popup', 'minutes': 10}],
        },
    }
    try:
        service.events().insert(calendarId='primary', body=event).execute()
        return True
    except: return False