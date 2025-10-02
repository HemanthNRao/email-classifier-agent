from __future__ import print_function
from gmail_service import GmailService


if __name__ == '__main__':
    gmail_service = GmailService("client_secret.json")

    messages = gmail_service.search_messages()

    if not messages:
        print("No matching messages found.")
    else:
        print(f"Found {len(messages)} matching messages.")
        label_id = gmail_service.create_or_get_label("e-voting and annual meetings")

        for msg in messages:
            details = gmail_service.get_message_details(msg['id'])
            print(f"From: {details.get('From')} | Subject: {details.get('Subject')}")
            gmail_service.move_to_trash(msg['id'])
