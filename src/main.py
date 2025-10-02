import time
from langgraph.graph import StateGraph, START, END

from src.core.nodes import EmailClassificationNodes, EmailState, route_email_category
from src.services.gmail_api import GoogleMailProcessor



class WorkflowManager:
    """Manages the overall email processing workflow, dependencies, and execution."""

    def __init__(self, credentials_file: str = "client_secret.json"):
        # 1. Initialize dependencies
        self.gmail_processor = GoogleMailProcessor(credentials_file)
        # 2. Initialize nodes, passing the processor for the final action node
        self.nodes = EmailClassificationNodes(self.gmail_processor)
        # 3. Compile the graph
        self.graph = self._compile_graph()

    def _compile_graph(self):
        """Defines and compiles the LangGraph state machine."""
        print("Compiling Email Classification Graph...")
        email_graph = StateGraph(EmailState)

        # Add nodes
        email_graph.add_node("high_level_classification", self.nodes.fetch_high_level_category)
        email_graph.add_node("bank_mails", self.nodes.process_bank_mails_node)
        email_graph.add_node("mutual_fund_mails", self.nodes.process_mutual_fund_mails_node)
        email_graph.add_node("grow_margin_statements", self.nodes.process_groww_margin_node)
        email_graph.add_node("contract_note_node", self.nodes.process_contract_notes_node)
        email_graph.add_node("nse_bse_nodes", self.nodes.process_balance_mails_node)
        email_graph.add_node("stock_market_spam_mail_node", self.nodes.process_stock_market_spam_mails_node)
        email_graph.add_node("process_node", self.nodes.label_or_delete_mail)
        # email_graph.add_node("critic_action_node", critic_action)

        # Add conditional edges
        email_graph.add_conditional_edges(
            "high_level_classification",  # The source node
            route_email_category,  # The conditional function
            {  # A dictionary mapping outcomes to nodes
                "bank_mails": "bank_mails",
                "mutual_fund_mails": "mutual_fund_mails",
                "grow_margin_statements": "grow_margin_statements",
                "contract_note": "contract_note_node",
                "nse_bse_spam_mails": "nse_bse_nodes",
                "process_stock_market_spam_mails": "stock_market_spam_mail_node",
                "other": END,
            })

        email_graph.add_edge(START, "high_level_classification")
        email_graph.add_edge("bank_mails", "process_node")
        email_graph.add_edge("mutual_fund_mails", "process_node")
        email_graph.add_edge("grow_margin_statements", "process_node")
        email_graph.add_edge("contract_note_node", "process_node")
        email_graph.add_edge("nse_bse_nodes", "process_node")
        email_graph.add_edge("stock_market_spam_mail_node", "process_node")

        # TODO: Re-enable the critic node after testing.
        # email_graph.add_conditional_edges(
        #     "critic_action_node",
        #     lambda emailState: emailState.get("action", "skip"),
        #     {
        #         "label": "process_node",
        #         "rety": "high_level_classification",
        #         "delete": "process_node",
        #         "skip": END,
        #     }
        # )

        email_graph.add_edge("process_node", END)

        compiled_graph = email_graph.compile()
        print("Graph Compiled.")
        return compiled_graph

    def _create_email_state(self, email_details) -> EmailState:
        """Helper to structure email details into the LangGraph state."""
        return {
        "email_id":email_details.get("id"),
        "subject":email_details.get("Subject"),
        "sender": email_details.get("From"),
        "body": email_details.get("Body")
    }

    def start_classification(self):
        """The main execution loop."""
        print("Starting Email Classification Workflow...")

        emails = self.gmail_processor.fetch_unread_messages()

        for email in emails:
            mail_id = email.get('id')
            mail_details = self.gmail_processor.get_message_details(mail_id)
            subject = mail_details.get('Subject')
            print(f"\n--- Processing Mail with subject: {subject} ---")


            initial_state = self._create_email_state(mail_details)

            print(f"Invoking graph for subject: {initial_state['subject']}...")
            try:
                self.graph.invoke(initial_state)
            except Exception as e:
                print(f"ERROR: Graph failed for email {mail_id}: {e}")

            time.sleep(5)

        print("\nWorkflow finished processing all unread emails.")


if __name__ == "__main__":
    manager = WorkflowManager(credentials_file="/Users/hemanth/Documents/PersonalProjects/email-classifier-2/client_secret.json")
    manager.start_classification()