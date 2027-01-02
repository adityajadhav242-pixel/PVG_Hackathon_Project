"""Fixed, role-specific answers for the offline chatbot demo."""

DEMO_CHAT_RESPONSES: dict[str, dict[str, str]] = {
    "admin": {
        "What is the official fee and deadline for Scholarship S1?": (
            "Demo record: Scholarship S1 has an official fee of ₹500 and a deadline of "
            "10 January 2027. It is for PVG-G01 (Class A)."
        ),
        "Which demo messages have changed scholarship details?": (
            "In the seeded demo: M3 changes the fee to ₹750, M4 changes the deadline to "
            "15 January 2027, and M6 removes the deadline. The official fee is ₹500 and "
            "the official deadline is 10 January 2027."
        ),
        "How many students and groups are in the demo data?": (
            "The seeded demo contains 5 students and 5 groups: Class A, Class B, Class C, "
            "Hostel, and Friends."
        ),
    },
    "student": {
        "What is the official fee and deadline for Scholarship S1?": (
            "Demo record: Scholarship S1 has an official fee of ₹500 and a deadline of "
            "10 January 2027. It is for PVG-G01 (Class A)."
        ),
        "Is message M3's fee correct?": (
            "No. In the seeded demo, message M3 says ₹750, while the official fee is ₹500. "
            "Use Check a scholarship message to compare a message with the office record."
        ),
        "What should I do if a forwarded message looks wrong?": (
            "Use Check a scholarship message with the message ID, compare it with the "
            "office record, then choose Report a wrong message to notify the college office."
        ),
    },
}

DEMO_CHAT_FALLBACK = (
    "This demo assistant uses fixed answers. Please choose one of the suggested questions "
    "shown below the chat."
)


def answer_demo_question(role: str, message: str) -> str:
    answers = DEMO_CHAT_RESPONSES.get(role, {})
    normalized_message = " ".join(message.casefold().strip().rstrip(" ?!.").split())
    for question, answer in answers.items():
        normalized_question = " ".join(question.casefold().strip().rstrip(" ?!.").split())
        if normalized_message == normalized_question:
            return answer
    return DEMO_CHAT_FALLBACK
