# mail_service.py

import base64
import os
from typing import Dict, Any, List
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

class GoogleMailProcessor:
    """
    Manages all interactions with the Google Gmail API: authentication,
    message retrieval, detail fetching, labeling, and trashing.
    """
    SCOPES = ['https://www.googleapis.com/auth/gmail.modify']
    USER_ID = 'me'

    def __init__(self, credentials_file: str = "client_secret.json", token_file: str = "token.json"):
        """Initializes the Gmail service, handling authentication."""
        self.service = self._authenticate(credentials_file, token_file)

    # --- Authentication Methods ---
    def _authenticate(self, credentials_file:str= "client_secret.json", token_file="token.json"):
        # ... (Your original _authenticate logic goes here) ...
        creds = None
        if os.path.exists(token_file):
            print("Using existing token.json file")
            creds = Credentials.from_authorized_user_file(token_file, self.SCOPES)

        if not creds or not creds.valid:
            print("Creds are available")
            if creds and creds.expired and creds.refresh_token:
                print("Creds are invalid refreshing the creds")
                creds.refresh(Request())
            else:
                print("Recreating creds")
                flow = InstalledAppFlow.from_client_secrets_file(credentials_file, self.SCOPES)
                creds = flow.run_local_server(port=0)

            with open(token_file, 'w') as token:
                token.write(creds.to_json())

        return build('gmail', 'v1', credentials=creds)

    # --- Retrieval Methods ---
    def fetch_unread_messages(self) -> List[Dict[str, Any]]:
        try:
            results = self.service.users().messages().list(userId=self.USER_ID, q='is:unread in:inbox').execute()
            messages = results.get('messages', [])
            if not messages:
                print("No unread messages found.")
            else:
                print(f"Found {len(messages)} unread messages.")
            return messages
        except Exception as e:
            print(f"An error occurred while retrieving messages: {e}")
            return []

    def get_message_details(self, msg_id):
        """Get details of a single message"""
        msg = self.service.users().messages().get(userId=self.USER_ID, id=msg_id, format='full').execute()
        headers = msg['payload']['headers']
        details = {'id': msg_id}
        for header in headers:
            name = header['name']
            if name in ['From', 'Subject', 'Date']:
                details[name] = header['value']

        body_content = ""
        # Check if the message has multiple parts (e.g., text/plain and text/html)
        if 'parts' in msg['payload']:
            for part in msg['payload']['parts']:
                # Prefer the 'text/plain' part for readability
                if part['mimeType'] == 'text/plain':
                    data = part['body'].get('data')
                    if data:
                        # Decode the base64-encoded body content
                        body_content = base64.urlsafe_b64decode(data).decode('utf-8')
                        break  # Stop after finding the first plain text part
        else:
            # Handle simple messages without multiple parts
            data = msg['payload']['body'].get('data')
            if data:
                body_content = base64.urlsafe_b64decode(data).decode('utf-8')

        details['Body'] = body_content
        return details

    # --- Action Methods ---
    def create_or_get_label(self, label_name: str) -> str:
        labels = self.service.users().labels().list(userId=self.USER_ID).execute().get('labels', [])
        for label in labels:
            if label['name'].lower() == label_name.lower():
                return label['id']

        new_label = self.service.users().labels().create(userId=self.USER_ID, body={'name': label_name}).execute()
        return new_label['id']

    def apply_label(self, msg_id: str, label_id: str):
        """Applies a label and removes the UNREAD status."""
        self.service.users().messages().modify(
            userId=self.USER_ID,
            id=msg_id,
            body={'addLabelIds': [label_id]}
        ).execute()

    def move_to_trash(self, mail_id: str):
        """Moves a message to trash."""
        self.service.users().messages().trash(
            userId=self.USER_ID,
            id=mail_id
        ).execute()
        print(f"Deleted message ID: {mail_id}")
