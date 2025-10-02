import json
from typing import TypedDict, Dict

# Import dependencies
from ..prompts.classification_prompts import HIGH_LEVEL_CLASSIFIER_PROMPT
from ..services.gmail_api import GoogleMailProcessor
from ..services.llm_tools import LLMUtility
from ..utils import utils


# --- State Definition ---
class EmailState(TypedDict):
    """Defines the state structure for an email in the LangGraph workflow."""
    email_id: str
    subject: str
    sender: str
    body: str
    category: str
    final_label: str
    action: str
    justification: str


# --- Node Implementation Class ---
class EmailClassificationNodes:
    """
    Container class for all LangGraph node functions.
    Instantiated with a GoogleMailProcessor for final actions.
    """

    def __init__(self, gmail_service: GoogleMailProcessor):
        self.gmail_service = gmail_service

    # --- Node Methods (Classification Logic) ---
    def fetch_high_level_category(self, emailState: EmailState):

        email_subject = emailState.get("subject", "")
        email_sender = emailState.get("sender", "")

        prompt = f"{HIGH_LEVEL_CLASSIFIER_PROMPT}\n<input>\nSubject: {email_subject}\nSender: {email_sender}\n</input>"

        print("Processing email with subject:", email_subject)
        try:
            # Assuming the LLM client returns a response object with a content attribute
            llm_response_content = LLMUtility.chat_with_llm(model_name="llama3:8b", prompt=prompt)
            print("Debug: LLM response content", llm_response_content)
            response_json = json.loads(llm_response_content)
            justification = response_json.get("justification", "No justification provided.")
            category = response_json.get("category", "Other")

            print("Justification:", justification)
            print("Category:", category)

            # Return the category to be used by the LangGraph state
            return {"category": category, "justification": justification, "action": "label"}

        except json.JSONDecodeError as e:
            print(f"Error parsing JSON from LLM: {e}")
            print(f"LLM Response: {llm_response_content}")
            return {"category": "Other", "justification": f"JSON parsing error: {e}", "action": "skip"}

        except Exception as e:
            print(f"An unexpected error occurred during LLM invocation: {e}")
            return {"category": "Other", "justification": f"Unexpected error: {e}", "action": "skip"}

    def process_bank_mails_node(self, email_state: EmailState):
        print("Processing Bank Emails\n")
        category = email_state.get("category", "Other")
        email_subject = email_state.get("subject", "")
        email_sender = email_state.get("sender", "")

        # This prompt is highly specific to the task of extraction
        prompt = f"""
            You are an expert at extracting financial information from emails.
            Analyze the following email subject and sender to extract the bank name.

            Email Subject:
            {email_subject}

            Email Sender:
            {email_sender}

            Instructions:
            - Identify the bank's name (e.g., "ICICI", "HDFC", "SBI", "Kotak").

            Your output MUST follow this exact JSON schema:
            ```
                json: {{
            "bank_name": "Identified Bank Name"
            }}``` 
            - Do not include any additional text, explanations, or conversational filler outside of the JSON object
        """

        try:
            print(f"Debug: Prompt sending to LLM\n{prompt}\n")
            llm_response_content = LLMUtility.chat_with_llm(model_name="llama3:8b", prompt=prompt)
            print("Debug: LLM call is successful")
            print("Debug: LLM response content", llm_response_content)
            if isinstance(llm_response_content, str):
                llm_json_response = utils.extract_and_parse_json(llm_response_content)
            else:
                llm_json_response = llm_response_content
            data = json.loads(llm_json_response)
            bank_name = data.get("bank_name", "Unknown").upper()

            if bank_name != "Unknown":
                print("Bank name extraction failed, skipping email.")
                return {"category": "Other", "justification": "Bank name extraction failed.", "action": "skip"}
            if category == "Bank Statements":
                final_label = f"Banking/{bank_name}/Monthly-Statements"
            elif category == "Credict card Statements or Credict card Transactions":
                final_label = f"Banking/{bank_name}/Credict-Card-Statements"
            else:
                final_label = "Wrong Category"

            return {"final_label": final_label, "action": "label"}

        except Exception as e:
            print(f"An unexpected error occurred during LLM invocation: {e}")
            return {"category": "Other", "justification": f"Unexpected error: {e}", "action": "skip"}

    def process_mutual_fund_mails_node(self, email_state: EmailState):
        print("Processing MF Emails\n")
        category = email_state.get("category", "Other")
        email_subject = email_state.get("subject", "")
        email_sender = email_state.get("sender", "")

        # Prompt is focused on distinguishing between two related categories
        prompt = f"""
        <system>
        You are an expert financial email classifier. Your task is to accurately determine if an email subject relates to a mutual fund's portfolio disclosure or an expense ratio update.

        Output must follow this JSON schema:
        ```
            json: {{
          "justification": "A brief explanation for the classification.",
          "final_label": "Investments/Mutual-Funds-Portfolio-Disclosure" | "Investments/Mutual-Funds-Expense-Ratio-Update" | "Other"
            }}```
        </system>

        <categories>
        - Investment/MF-portfolio-disclosure
        - Investment/MF-expenses-ratio-update
        </categories>

        <input>
        Subject: {email_subject}
        </input>
        """

        try:
            llm_response_content = LLMUtility.chat_with_llm(model_name="llama3:8b", prompt=prompt)
            if isinstance(llm_response_content, str):
                llm_json_response = utils.extract_and_parse_json(llm_response_content)
            else:
                llm_json_response = llm_response_content
            response_json = json.loads(llm_json_response)

            final_label = response_json.get("final_label", "Failed_to_Categorize")
            justification = response_json.get("justification", "")

            print(f"Mutual fund email classified as: {final_label} | Reason: {justification}")
            return {"final_label": final_label, "action": "label"}

        except json.JSONDecodeError as e:
            print(f"Error parsing JSON from LLM for subject: {email_subject}")
            return {"final_label": "Other", "justification": f"Unexpected error: {e}", "action": "label"}
        except Exception as e:
            print(f"An unexpected error occurred during LLM invocation: {e}")
            return {"final_label": "Other", "justification": f"Unexpected error: {e}", "action": "skip"}

    def process_groww_margin_node(self, email_state: EmailState):
        print("Processing Grow Margin Statement Emails\n")
        email_subject = email_state.get("subject", "")

        # The subject is always "Report: Daily Margin Statement"
        try:
            if "report: daily margin statement" in email_subject.lower():
                print(f"Subject '{email_subject}' is a Groww margin statement. Deleting.")
                return {"action": "delete"}
            else:
                print("Not a Groww margin statement.")
                return {"action": "skip"}
        except json.JSONDecodeError as e:
            print(f"Error parsing JSON from LLM for subject: {email_subject}")
            return {"final_label": "Other", "justification": f"Unexpected error: {e}", "action": "label"}
        except Exception as e:
            print(f"An unexpected error occurred during LLM invocation: {e}")
            return {"final_label": "Other", "justification": f"Unexpected error: {e}", "action": "skip"}

    def process_stock_market_spam_mails_node(self, email_state: EmailState):
        print("Processing Stock Market Spam Emails\n")
        email_subject = email_state.get("subject", "")
        final_label = "Investments/Stock Market Spams"
        print(f"Subject '{email_subject}' is classified as stock market spam mail, labelling it as {final_label}")
        return {"final_label": final_label, "action": "delete"}

    def process_contract_notes_node(self, email_state: EmailState):
        print("Processing Contract Note Emails\n")
        email_subject = email_state.get("subject", "")

        prompt = f"""
            <system>
            You are an expert at identifying emails related to contract notes and trade confirmations from Groww, Upstocks or Zerodha.
            Don't consider trades confirmations from NSE/BSE
            Your task is to classify the email subject as 'Investments/Contract-Notes' or 'Other'.

            Output must be a JSON object with the keys 'justification' and 'final_label'.
            </system>


            <input>
            Subject: {email_subject}
            </input>

            Output JSON schema:
            ```
            json: {{
              "justification": "A brief explanation for the classification.",
              "final_label": "Investments/Contract-Notes" | "Other"
            }}
            ```
            """

        try:
            print("Calling LLM with Prompt")
            llm_response_content = LLMUtility.chat_with_llm(model_name="llama3:8b", prompt=prompt)
            print("LLM Response for contract note email", llm_response_content)
            if isinstance(llm_response_content, str):
                llm_json_response = utils.extract_and_parse_json(llm_response_content)
            else:
                llm_json_response = llm_response_content
            final_label = llm_json_response.get("final_label", "Other")
            print(f"Contract note email classified as: {final_label}")
            return {"final_label": final_label, "action": "skip"}

        except json.JSONDecodeError as e:
            print(f"Error parsing JSON from LLM for subject: {email_subject}")
            return {"final_label": "Other", "justification": f"Unexpected error: {e}", "action": "label"}
        except Exception as e:
            print(f"An unexpected error occurred during LLM invocation: {e}")
            return {"final_label": "Other", "justification": f"Unexpected error: {e}", "action": "skip"}

    def process_balance_mails_node(self, email_state: EmailState):
        print("Processing NSE/BSE balance Emails\n")
        email_subject = email_state.get("subject", "")
        email_sender = email_state.get("sender", "")

        # Look for common sender domains and keywords
        if ("nse" in email_sender.lower() or "bse" in email_sender.lower()) and \
                ("balance" in email_subject.lower() or "securities" in email_subject.lower()):

            # Exclude trade confirmations as per your original plan
            if "trade executed" in email_subject.lower():
                print("Trade confirmation found, skipping.")
                return {"final_label": "Other"}

            print("Classifying as Investments/Balance-Spams")
            return {"final_label": "Investments/Balance-Spams", "action": "delete"}
        else:
            print(
                f"This given email with subject '{email_subject}' not comes under 'Investments/Balance-Spams' category, Skiping this email")
            return {"final_label": "Other", "action": "skip"}

        # Optional: If the simple check fails, use an LLM as a fallback
        # This adds robustness but also cost.
        # If a mail says "Your Holdings Report" with a generic sender, the LLM can catch it.

        # llm = get_llm_model(...)
        # prompt = f"""
        # <system>
        # You are an expert at identifying emails regarding fund and security balances from exchanges like NSE or BSE.
        # Classify the subject as 'Investments/Balance-Spams' if it is a balance report, or 'Other' if not.

        # Output must be a JSON object with a 'final_label' key.
        # </system>

        # <input>
        # Subject: {email_subject}
        # Sender: {email_sender}
        # </input>
        # """

        # try:
        #     llm_response_content = llm.invoke(prompt).content.strip()
        #     response_json = json.loads(llm_response_content)
        #     final_label = response_json.get("final_label", "Other")
        #     return {"final_label": final_label, "action":"label"}
        # except Exception:
        #     return {"final_label": "Failed_to_Categorize", "action":"skip"}

    def critic_action(self, email_state: EmailState):
        action = email_state.get("action", "skip")
        subject = email_state.get("subject", "")
        label = email_state.get("final_label", "Other")
        sender = email_state.get("sender", "")
        if action == "skip":
            print(f"Skipping email with subject: {subject}")
            return {"action": "skip"}
        else:
            # Check the lable is suitable or not
            prompt = f"""
            <system>
                You are a meticulous Critic AI. Your sole function is to evaluate the output of a Classification LLM based on given state which contains final label and email subject. Your goal is to determine if the label is acceptable or requires correction.
            </system>

            <instructions>
                Analyze the email subject: "{subject}", sender: "{sender}" and the proposed label: "{label}". If the label accurately reflects the content of the email subject, respond with a JSON object indicating approval. If the label is inappropriate or does not align with the email subject, suggest a more fitting label from the predefined categories. Your response must strictly adhere to the following JSON schema:

                {{
                    "is_label_correct": "true" | "false",
                    "criticism": "A concise reason for the 'is_correct' decision. If correct, state 'labelling is accurate and schema compliant.' If incorrect, state the primary errors in the labelling.",
                    "suggested_label": "The corrected label if 'is_label_correct' is false, otherwise repeat the original label."
                }}

                Available Labels:
                1. Banking/ICICI/Monthly-Statements
                2. Banking/HDFC/Monthly-Statements
                3. Banking/Kotak/Monthly-Statements
                4. Banking/ICICI/Credict-Card-Statements
                5. Banking/HDFC/Credict-Card-Statements
                6. Banking/SBI/Credict-Card-Statements
                7. Investments/Stock Market Spams
                8. Investments/Balance-Spams
                9. Investments/Contract-Notes
                10. Investment/MF-portfolio-disclosure
                11. Investment/MF-expenses-ratio-update
                12. Other

                Important:
                - Do not include any text outside of the JSON object.
                - Ensure the JSON is well-formed and parsable.
                - If unsure about the label's accuracy, default to "Other".
            </instructions>

            <examples>
                ###Example 1
                Subject: ICICI Bank Credit Card Statement for the period August 21 2025 to September 20 2025
                Proposed Label: Banking/ICICI/Credict-Card-Statements
                {{
                    "is_label_correct": "true",
                    "criticism": "labelling is accurate and schema compliant.",
                    "suggested_label": "Banking/ICICI/Credict-Card-Statements"
                }}

                ###Example 2
                Subject: Funds / Securities Balance
                Proposed Label: Investments/Balance-Spams
                {{
                    "is_label_correct": "true",
                    "criticism": "labelling is accurate and schema compliant.",
                    "suggested_label": "Investments/Balance-Spams"
                }}

                ###Example 3
                Subject: Transactions In Your Demat Account
                Proposed Label: Other
                {{
                    "is_label_correct": "true",
                    "criticism": "labelling is accurate and schema compliant.",
                    "suggested_label": "Other"
                }}

                ###Example 4
                Subject: Your Mutual Fund Portfolio Disclosure
                Proposed Label: Investment/MF-portfolio-disclosure
                {{
                    "is_label_correct": "true",
                    "criticism": "labelling is accurate and schema compliant.",
                    "suggested_label": "Investment/MF-portfolio-disclosure"
                }}

                ###Example 5
                Subject: Report: Bank Account Statement Aug-25
                Proposed Label: Banking/HDFC/Monthly-Statements
                {{
                    "is_label_correct": "false",
                    "criticism": "The proposed label specifies 'HDFC' without evidence from the subject. The bank name is missing, making the label overly specific and potentially inaccurate.",
                    "suggested_label": "Banking/Kotak/Monthly-Statements"
                }}

                ###Example 6
                Subject: 32nd Annual General Meeting ('AGM') of Madhav Infra Projects Limited is scheduled to be held on Friday, September 26, 2025, at 11:30 A.M. (IST) through two-way Video Conferencing ('VC') facility / Other Audio-Visual Means ('OAVM'),
                Proposed Label: Investments/Stock Market Spams
                {{
                    "is_label_correct": "true",
                    "criticism": "labelling is accurate and schema compliant.",
                    "suggested_label": "Investments/Stock Market Spams"
                }}

            </examples>
            """
            # print("Prompt for Critiquing the label", prompt)
            # print(f"Critiquing label '{label}' for subject: {subject}")
            try:
                llm_response_content = LLMUtility.chat_with_llm(model_name="llama3:8b", prompt=prompt)
                print("Debug: LLM response content", llm_response_content)
                if isinstance(llm_response_content, str):
                    llm_json_response = utils.extract_and_parse_json(llm_response_content)
                else:
                    llm_json_response = llm_response_content

                is_label_correct = llm_json_response.get("is_label_correct", "false").lower() == "true"
                criticism = llm_json_response.get("criticism", "")
                suggested_label = llm_json_response.get("suggested_label", label)

                if is_label_correct:
                    print(f"Label '{label}' is correct for subject: {subject}. Reason: {criticism}")
                    return {"action": "label", "final_label": label}
                else:
                    print(
                        f"Label '{label}' is incorrect for subject: {subject}. Suggested correction: '{suggested_label}'. Reason: {criticism}")
                    return {"action": "rety"}
            except Exception as e:
                print(f"An unexpected error occurred during LLM invocation: {e}")
            return {"action": "skip", "label_name": label}

    def label_or_delete_mail(self, email_state: EmailState):
        action = email_state.get("action", "skip")
        mail_id = email_state.get("email_id", None)
        label_name = email_state.get("final_label", "Unknown")
        subject = email_state.get("subject", "")
        print("Label Name", label_name)
        print("Debug: mail id", mail_id, "action", action)
        if mail_id:
            label_id = self.gmail_service.create_or_get_label(label_name)
            print("Debug: label id", label_id)
            if action == "label" and label_name != "Unknown":
                print(f"Started labeling for mail with id: {mail_id} and label {label_name} and label id {label_id}")
                self.gmail_service.apply_label(mail_id, label_id)
            elif action == "delete":
                self.gmail_service.move_to_trash(mail_id)


# --- LangGraph Router (Outside the class, for convenience) ---
def route_email_category(email_state:EmailState):
    category = email_state.get("category", "Other")
    if category == "Bank Statements" or category == "Credict card Statements or Credict card Transactions":
        return "bank_mails"
    elif category == "Mutual funds portfolio disclosure" or category == "Mutual fund expense ratio update":
        return "mutual_fund_mails"
    elif category == "Contract Notes":
        return "contract_note"
    elif category == "Funds/Security Balance from NSE or BSE":
        return "nse_bse_spam_mails"
    elif category == "Groww margin statements":
        return "grow_margin_statements"
    elif category == "Stock Market spam mails":
        return "process_stock_market_spam_mails"
    elif category == "Other":
        return "other"