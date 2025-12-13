import os
import requests
import json
from collections import defaultdict

NOTION_API_KEY = os.getenv("NOTION_API_KEY")
DATABASE_ID = os.getenv("DATABASE_ID")

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
TELEGRAM_TOPIC_ID = os.getenv("TELEGRAM_TOPIC_ID")


def send_to_telegram(message: str):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"

    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "message_thread_id": int(TELEGRAM_TOPIC_ID),
        "text": message,
        "parse_mode": "Markdown"
    }

    response = requests.post(url, json=payload)
    if not response.ok:
        raise Exception(f"Telegram send error: {response.text}")

    print("Message sent successfully.")


def fetch_all_tasks():
    url = f"https://api.notion.com/v1/databases/{DATABASE_ID}/query"

    headers = {
        "Authorization": f"Bearer {NOTION_API_KEY}",
        "Notion-Version": "2022-06-28",
        "Content-Type": "application/json"
    }

    all_results = []
    payload = {"page_size": 100}  # max page size

    while True:
        response = requests.post(url, json=payload, headers=headers)
        data = response.json()

        all_results.extend(data.get("results", []))

        if not data.get("has_more"):
            break

        payload["start_cursor"] = data["next_cursor"]

    return {"results": all_results}


# Only use two types of state for now: "🔴" (Overdue tasks) and "🟡" (Tasks for today)
# The remaining types are commented out for now.
# EMOJI_ORDER = ["⚪️", "🔴", "🟡", "🔵", "🟣", "🟢"]
EMOJI_ORDER = ["🔴", "🟡"]
# ⚪️ No deadline
# 🔴 Overdue tasks
# 🟡 Tasks for today
# 🔵 Tasks for tomorrow
# 🟣 Upcoming tasks
# 🟢 Completed tasks


def build_daily_status(notion_data: dict) -> str:
    """
    Build daily team status report based on Notion 'State' formula.
    Only considers overdue tasks and tasks for today for now.
    Each task may have multiple assignees.
    """
    team_stats = defaultdict(lambda: defaultdict(int))

    for page in notion_data.get("results", []):
        props = page.get("properties", {})

        # --- Extract assignees ---
        people = props.get("Assignee", {}).get("people", [])
        assignee_names = []

        for p in people:
            name = p.get("name") or p.get(
                "person", {}).get("email") or "Unknown"
            assignee_names.append(name)

        if not assignee_names:
            assignee_names = ["Unassigned"]

        # --- Extract State ---
        state_string = props.get("State", {}).get(
            "formula", {}).get("string", "")
        if not state_string:
            continue

        emoji = state_string.split(" ")[0]

        if emoji not in EMOJI_ORDER:
            continue

        # Count for each assigned member
        for member in assignee_names:
            team_stats[member][emoji] += 1

    # --- if no tasks assigned for any team member today, return a message ---
    if not team_stats:
        return (
            "📊 Daily Team Status\n\n"
            "🔴 Overdue tasks | 🟡 Tasks for today\n\n"
            "No overdue tasks or tasks assigned for any team member today 🎉\n\n"
            "[Open in Notion](https://www.notion.so/shkholikov/ITHINK-TEAM-3c5a8e5e795248518acefb147e0d0cac)"
        )

    # --- Build final formatted message ---
    lines = []
    lines.append("📊 Daily Team Status")
    lines.append("")
    # lines.append(
    #     "⚪️ No deadline | 🔴 Overdue tasks | 🟡 Tasks for today | 🔵 Tasks for tomorrow | 🟣 Upcoming tasks | 🟢 Completed tasks")
    lines.append("🔴 Overdue tasks | 🟡 Tasks for today")
    lines.append("")

    for member in sorted(team_stats.keys()):
        counts = team_stats[member]
        stats_str = " ".join(f"{counts.get(e, 0)}{e}" for e in EMOJI_ORDER)
        lines.append(f"{member} — {stats_str}")

    lines.append("")
    lines.append(
        "[Open in Notion](https://www.notion.so/shkholikov/ITHINK-TEAM-3c5a8e5e795248518acefb147e0d0cac)")

    return "\n".join(lines)


if __name__ == "__main__":
    # Fetch fresh data from Notion API
    notion_data = fetch_all_tasks()
    status_message = build_daily_status(notion_data)

    # send daily status to telegram
    send_to_telegram(status_message)
