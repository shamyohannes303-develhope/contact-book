import difflib
import json
import os
import re
import shutil
import subprocess

FILE_NAME = "contacts.json"

# --- Modern Terminal UI Helpers (ANSI Colors) ---
RESET = "\033[0m"
DIM = "\033[2m"

COVER = "\033[1;96m"        # Bold Cyan hardcover / spine
PAGE_RULE = "\033[96m"      # Cyan page dividers
NAME_COLOR = "\033[1;92m"     # Bold Green
PHONE_COLOR = "\033[1;93m"    # Bold Yellow
EMAIL_COLOR = "\033[1;95m"    # Bold Magenta
INDEX_COLOR = "\033[1;97m"    # Bold White index badges
WARN_COLOR = "\033[93m"       # Yellow warning
OK_COLOR = "\033[92m"         # Green confirmation
TITLE_COLOR = "\033[1;96m"    # Bold Cyan
EXIT_COLOR = "\033[1;91m"     # Bold Red
VOICE_COLOR = "\033[1;94m"    # Bold Blue


def load_contacts():
    if not os.path.exists(FILE_NAME):
        return {}
    try:
        with open(FILE_NAME, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {}
        normalized = {}
        for name, value in data.items():
            if isinstance(value, dict):
                normalized[name] = {
                    "phone": str(value.get("phone", "")).strip(),
                    "email": str(value.get("email", "")).strip(),
                }
            else:
                normalized[name] = {"phone": str(value).strip(), "email": ""}
        return normalized
    except (json.JSONDecodeError, OSError):
        return {}


def save_contacts(contacts):
    with open(FILE_NAME, "w", encoding="utf-8") as f:
        json.dump(contacts, f, indent=2, ensure_ascii=False)


def find_contact_key(contacts, name_query):
    """Return the exact stored key for a case-insensitive name match, or None."""
    target = name_query.strip().lower()
    for key in contacts:
        if key.strip().lower() == target:
            return key
    return None


def speak_text(text):
    """Read text aloud on macOS using `say` if available."""
    if shutil.which("say"):
        try:
            subprocess.run(["say", text], check=False)
        except OSError:
            pass


def listen_for_query(timeout=6, phrase_time_limit=7):
    """Listen via microphone and return recognized text, or None on silence/error."""
    try:
        import speech_recognition as sr
    except ImportError:
        print(f"{WARN_COLOR}SpeechRecognition is not installed.{RESET}")
        return "__NO_MIC__"

    recognizer = sr.Recognizer()
    recognizer.pause_threshold = 0.6
    try:
        with sr.Microphone() as source:
            print(f"{VOICE_COLOR}Listening... speak now.{RESET}")
            recognizer.adjust_for_ambient_noise(source, duration=0.4)
            audio = recognizer.listen(
                source, timeout=timeout, phrase_time_limit=phrase_time_limit
            )
    except sr.WaitTimeoutError:
        return None
    except Exception as exc:
        print(f"{WARN_COLOR}Microphone unavailable ({exc}).{RESET}")
        return "__NO_MIC__"

    print(f"{DIM}Recognizing speech...{RESET}")
    try:
        return recognizer.recognize_google(audio)
    except sr.UnknownValueError:
        return None
    except sr.RequestError as exc:
        print(f"{WARN_COLOR}Speech service error ({exc}).{RESET}")
        return "__NO_MIC__"


def extract_index_from_speech(transcript, max_index):
    """Extract a 1-based contact index like 'number 2', 'contact 3', or 'first'."""
    lower_q = transcript.lower()
    word_map = {
        "one": 1, "first": 1,
        "two": 2, "second": 2, "to": 2,
        "three": 3, "third": 3,
        "four": 4, "fourth": 4, "for": 4,
        "five": 5, "fifth": 5,
        "six": 6, "sixth": 6,
        "seven": 7, "seventh": 7,
        "eight": 8, "eighth": 8,
        "nine": 9, "ninth": 9,
        "ten": 10, "tenth": 10,
    }

    # Explicit "number/contact/entry/item X"
    m = re.search(r"\b(?:number|contact|entry|item|no|#)\s*(\d+)\b", lower_q)
    if m:
        idx = int(m.group(1))
        if 1 <= idx <= max_index:
            return idx

    # Digits alone or with "yes"
    m_digit = re.fullmatch(r"\s*(?:yes\s+)?(\d+)\s*", lower_q)
    if m_digit:
        idx = int(m_digit.group(1))
        if 1 <= idx <= max_index:
            return idx

    # Spoken number words after "number/contact" or "the X"
    for word, val in word_map.items():
        if re.search(rf"\b(?:number|contact|entry|item|the)\s+{word}\b", lower_q):
            if 1 <= val <= max_index:
                return val

    return None


def match_contact_from_speech(contacts, transcript, candidates_pool=None):
    """Find the best matching contact key from a natural-language phrase."""
    pool = candidates_pool if candidates_pool else list(contacts.keys())
    if not pool:
        return None

    cleaned = re.sub(r"[^a-z0-9\s@.]", " ", transcript.lower())
    cleaned = re.sub(
        r"\b(s|yes|yeah|yep|provide|me|give|what|is|the|my|for|of|phone|number|email|address|contact|contacts|show|find|lookup|look|up|search|delete|remove|edit|update|this|that|him|her|it|their|please|can|you|get|bring|out|pull|view|open|list)\b",
        " ",
        cleaned,
    )
    tokens = [t for t in cleaned.split() if len(t) >= 2]
    joined = " ".join(tokens).strip()

    # 1. Exact or substring match against stored contact names
    for key in pool:
        key_low = key.strip().lower()
        if key_low in transcript.lower() or (joined and joined in key_low):
            return key

    # 2. Token match against first/last name parts
    for key in pool:
        key_parts = [p for p in re.split(r"\s+", key.strip().lower()) if p]
        if any(part in tokens for part in key_parts):
            return key

    # 3. Looser fuzzy fallback for speech-to-text typos
    lower_keys = [k.lower() for k in pool]
    candidates = ([joined] if joined else []) + tokens
    for cand in candidates:
        matches = difflib.get_close_matches(cand, lower_keys, n=1, cutoff=0.55)
        if matches:
            return pool[lower_keys.index(matches[0])]

    return None


def add_contact(contacts):
    name = input("Enter name: ").strip()
    if not name:
        print(f"{WARN_COLOR}Name cannot be empty.{RESET}")
        return None
    phone = input("Enter phone: ").strip()
    email = input("Enter email: ").strip()
    contacts[name] = {"phone": phone, "email": email}
    save_contacts(contacts)
    print(f"{OK_COLOR}Contact saved.{RESET}")
    return name


def view_contacts(contacts):
    sorted_contacts = sorted(contacts.items(), key=lambda item: item[0].lower())
    print_contacts_book(sorted_contacts, title="OPEN BOOK — ALL CONTACTS (A–Z)", numbered=True)
    return [name for name, _ in sorted_contacts]


def search_contacts(contacts):
    query = input("Search name, phone, or email: ").strip()
    if not query:
        print(f"{WARN_COLOR}Please enter a search term.{RESET}")
        return []

    query_lower = query.lower()
    matches = [
        (name, info)
        for name, info in contacts.items()
        if query_lower in name.lower()
        or query_lower in str(info.get("phone", "")).lower()
        or query_lower in str(info.get("email", "")).lower()
    ]

    if matches:
        matches.sort(key=lambda item: item[0].lower())
        print_contacts_book(matches, title=f"SEARCH PAGE — '{query}'", numbered=True)
        return [name for name, _ in matches]
    else:
        print(f"{WARN_COLOR}Not found, the name is not saved in your contact.{RESET}")
        return []


def delete_contact(contacts, target_key=None):
    matched_key = target_key
    if not matched_key:
        name = input("Enter name to delete: ").strip()
        matched_key = find_contact_key(contacts, name)

    if matched_key and matched_key in contacts:
        confirm = input(
            f"{WARN_COLOR}Are you sure you want to delete '{matched_key.title()}'? (y/n):{RESET} "
        ).strip().lower()
        if confirm in ("y", "yes"):
            del contacts[matched_key]
            save_contacts(contacts)
            print(f"{OK_COLOR}Contact deleted.{RESET}")
            return True
        else:
            print(f"{DIM}Deletion cancelled.{RESET}")
            return False
    else:
        print(f"{WARN_COLOR}Not found, the name is not saved in your contact.{RESET}")
        return False


def edit_contact(contacts, target_key=None):
    matched_key = target_key
    if not matched_key:
        name = input("Enter name to edit: ").strip()
        matched_key = find_contact_key(contacts, name)

    if matched_key and matched_key in contacts:
        current = contacts[matched_key]
        phone = input(f"New phone [{current.get('phone', '')}]: ").strip()
        email = input(f"New email [{current.get('email', '')}]: ").strip()
        if phone:
            current["phone"] = phone
        if email:
            current["email"] = email
        save_contacts(contacts)
        print(f"{OK_COLOR}Contact updated.{RESET}")
        return matched_key
    else:
        print(f"{WARN_COLOR}Not found, the name is not saved in your contact.{RESET}")
        return None


def deliver_contact_lookup(contacts, matched_key, wants_phone=False, wants_email=False):
    info = contacts[matched_key]
    display_name = matched_key.strip().title()
    phone = info.get("phone", "").strip()
    email = info.get("email", "").strip()

    if wants_email and not wants_phone:
        speak_text(f"Okay, let me get you {display_name}'s email.")
        if email:
            print(f"{NAME_COLOR}{display_name}{RESET}: {EMAIL_COLOR}{email}{RESET}")
        else:
            print(f"{WARN_COLOR}No email saved for {display_name}.{RESET}")
    elif wants_phone and not wants_email:
        speak_text(f"Okay, let me get you {display_name}'s phone number.")
        if phone:
            print(f"{NAME_COLOR}{display_name}{RESET}: {PHONE_COLOR}{phone}{RESET}")
        else:
            print(f"{WARN_COLOR}No phone number saved for {display_name}.{RESET}")
    else:
        speak_text(f"Okay, let me pull up {display_name}'s contact.")
        print_contacts_book([(matched_key, info)], title=f"BOOKMARK — {display_name}", numbered=False)


def handle_voice_mode(contacts):
    """Continuous voice conversation loop (Option 7)."""
    greeting = "Hello, Sham and Nirmal, how can I help you today?"
    print(f"\n{VOICE_COLOR}{greeting}{RESET} {DIM}(Say 'menu' to return or 'exit' to quit){RESET}")
    speak_text(greeting)
    last_contact = None
    last_listed_keys = []

    while True:
        transcript = listen_for_query()

        if transcript == "__NO_MIC__":
            fallback = input(
                f"{VOICE_COLOR}Type a voice command (or press Enter to return to menu):{RESET} "
            ).strip()
            if not fallback:
                return None
            transcript = fallback
        elif not transcript:
            continue

        print(f"{VOICE_COLOR}Heard:{RESET} \"{transcript}\"")
        lower_q = transcript.lower()

        # --- Leave Voice Mode or Exit App ---
        if any(word in lower_q for word in ("exit", "quit", "goodbye", "bye")):
            return "exit"

        if any(phrase in lower_q for phrase in ("menu", "go back", "stop listening", "cancel voice", "close voice")):
            print(f"{DIM}Returning to main menu.{RESET}")
            speak_text("Returning to main menu.")
            return None

        # --- Menu commands by voice ---
        if any(phrase in lower_q for phrase in ("add contact", "add a contact", "new contact", "create contact")) or lower_q.strip() == "add":
            speak_text("Opening add contact.")
            added = add_contact(contacts)
            if added:
                last_contact = added
            continue

        view_triggers = (
            "view contact",
            "view my contact",
            "view your contact",
            "view the contact",
            "view all",
            "show all",
            "show contact",
            "show my contact",
            "list contact",
            "all contact",
            "open contact",
            "my contacts",
            "your contacts",
        )
        if any(phrase in lower_q for phrase in view_triggers) or (
            re.search(r"\b(view|contacts)\b", lower_q)
            and not any(
                w in lower_q
                for w in ("add", "search", "find", "delete", "remove", "edit", "update")
            )
        ):
            speak_text("Here are all your contacts. Say a name or number to pick one.")
            last_listed_keys = view_contacts(contacts)
            continue

        if any(word in lower_q for word in ("search", "find", "look up", "lookup")):
            speak_text("Opening search.")
            found_keys = search_contacts(contacts)
            if found_keys:
                last_listed_keys = found_keys
                last_contact = found_keys[0]
            continue

        if any(word in lower_q for word in ("delete", "remove")):
            idx = extract_index_from_speech(transcript, len(last_listed_keys)) if last_listed_keys else None
            target = last_listed_keys[idx - 1] if idx else match_contact_from_speech(contacts, transcript, last_listed_keys or None)
            if not target and any(p in lower_q for p in ("this", "that", "it", "him", "her")) and last_contact in contacts:
                target = last_contact
            if target:
                speak_text(f"Deleting {target.title()}. Please confirm.")
                deleted = delete_contact(contacts, target_key=target)
                if deleted:
                    last_listed_keys = [k for k in last_listed_keys if k != target]
                    if target == last_contact:
                        last_contact = None
            else:
                speak_text("Opening delete contact.")
                delete_contact(contacts)
            continue

        if any(word in lower_q for word in ("edit", "update", "change")):
            idx = extract_index_from_speech(transcript, len(last_listed_keys)) if last_listed_keys else None
            target = last_listed_keys[idx - 1] if idx else match_contact_from_speech(contacts, transcript, last_listed_keys or None)
            if not target and any(p in lower_q for p in ("this", "that", "it", "him", "her")) and last_contact in contacts:
                target = last_contact
            if target:
                speak_text(f"Editing {target.title()}.")
                edit_contact(contacts, target_key=target)
                last_contact = target
            else:
                speak_text("Opening edit contact.")
                updated = edit_contact(contacts)
                if updated:
                    last_contact = updated
            continue

        # --- Natural-language contact lookup (including pick from last viewed list) ---
        if not contacts:
            msg = "Your contact book is empty."
            print(f"{WARN_COLOR}{msg}{RESET}")
            speak_text(msg)
            continue

        wants_email = any(word in lower_q for word in ("email", "mail", "address"))
        wants_phone = any(word in lower_q for word in ("phone", "number", "mobile", "cell", "call"))

        matched_key = None
        if last_listed_keys:
            idx = extract_index_from_speech(transcript, len(last_listed_keys))
            if idx:
                matched_key = last_listed_keys[idx - 1]

        if not matched_key:
            matched_key = match_contact_from_speech(contacts, transcript, last_listed_keys or None)
        if not matched_key:
            matched_key = match_contact_from_speech(contacts, transcript)
        if not matched_key and any(p in lower_q for p in ("this", "that", "it", "him", "her", "their")) and last_contact in contacts:
            matched_key = last_contact

        if not matched_key:
            msg = "Sorry, I couldn't find that contact."
            print(f"{WARN_COLOR}{msg}{RESET}")
            speak_text(msg)
            continue

        last_contact = matched_key
        deliver_contact_lookup(contacts, matched_key, wants_phone=wants_phone, wants_email=wants_email)


def print_contacts_book(rows, title="OPEN BOOK", numbered=True):
    """Render contacts as an open two-page hardcover book spread."""
    if not rows:
        print(f"{WARN_COLOR}No contacts to display.{RESET}")
        return

    entries = []
    for i, (name, info) in enumerate(rows, start=1):
        clean_name = name.strip().title()
        phone = str(info.get("phone", "")).strip() or "-"
        email = str(info.get("email", "")).strip() or "-"
        entries.append((i, clean_name, phone, email))

    left_w = max(len("INDEX & NAME"), *(len(f"[{i}] {n}" if numbered else n) for i, n, _, _ in entries))
    right_w = max(len("PHONE & EMAIL"), *(len(f"{p}  •  {e}") for _, _, p, e in entries))
    total_w = left_w + right_w + 5

    print(f"\n{COVER}┏{'━' * total_w}┓{RESET}")
    print(f"{COVER}┃{RESET} {TITLE_COLOR}{title:^{total_w}}{RESET} {COVER}┃{RESET}")
    print(
        f"{COVER}┣{'─' * (left_w + 2)}┳{'─' * (right_w + 2)}┫{RESET}"
    )
    print(
        f"{COVER}┃{RESET} {NAME_COLOR}{'LEFT PAGE (NAME)':<{left_w}}{RESET} "
        f"{COVER}┃{RESET} {PHONE_COLOR}{'RIGHT PAGE (PHONE · EMAIL)':<{right_w}}{RESET} {COVER}┃{RESET}"
    )
    print(f"{PAGE_RULE}┠{'─' * (left_w + 2)}╂{'─' * (right_w + 2)}┨{RESET}")

    for idx, (num, clean_name, phone, email) in enumerate(entries):
        left_plain = f"[{num}] {clean_name}" if numbered else clean_name
        left_colored = (
            f"{INDEX_COLOR}[{num}]{RESET} {NAME_COLOR}{clean_name}{RESET}"
            if numbered
            else f"{NAME_COLOR}{clean_name}{RESET}"
        )
        pad_l = " " * max(0, left_w - len(left_plain))

        right_plain = f"{phone}  •  {email}"
        right_colored = f"{PHONE_COLOR}{phone}{RESET}  {DIM}•{RESET}  {EMAIL_COLOR}{email}{RESET}"
        pad_r = " " * max(0, right_w - len(right_plain))

        print(
            f"{COVER}┃{RESET} {left_colored}{pad_l} "
            f"{COVER}┃{RESET} {right_colored}{pad_r} {COVER}┃{RESET}"
        )
        if idx < len(entries) - 1:
            print(f"{PAGE_RULE}┠{'╌' * (left_w + 2)}╂{'╌' * (right_w + 2)}┨{RESET}")

    print(f"{COVER}┗{'━' * (left_w + 2)}┻{'━' * (right_w + 2)}┛{RESET}")


def print_menu(contact_count=0):
    left_items = [
        ("1.", "Add contact", NAME_COLOR),
        ("2.", "View contacts", TITLE_COLOR),
        ("3.", "Exit", EXIT_COLOR),
        ("4.", "Search contact", PHONE_COLOR),
    ]
    right_items = [
        ("5.", "Delete contact", WARN_COLOR),
        ("6.", "Edit contact", EMAIL_COLOR),
        ("7.", "Voice assistant", VOICE_COLOR),
        ("★", f"{contact_count} saved", DIM),
    ]

    left_w = max(len("CHAPTERS"), *(len(f"{n} {l}") for n, l, _ in left_items))
    right_w = max(len("ACTIONS & BOOK"), *(len(f"{n} {l}") for n, l, _ in right_items))
    total_w = left_w + right_w + 5

    print(f"\n{COVER}╔{'═' * total_w}╗{RESET}")
    print(f"{COVER}║{RESET} {TITLE_COLOR}{'SHAM & NIRMAL · CONTACT BOOK':^{total_w}}{RESET} {COVER}║{RESET}")
    print(f"{COVER}╠{'═' * (left_w + 2)}╦{'═' * (right_w + 2)}╣{RESET}")

    for i in range(max(len(left_items), len(right_items))):
        l_num, l_lbl, l_col = left_items[i]
        r_num, r_lbl, r_col = right_items[i]
        l_plain = f"{l_num} {l_lbl}"
        r_plain = f"{r_num} {r_lbl}"
        print(
            f"{COVER}║{RESET} {l_col}{l_plain:<{left_w}}{RESET} "
            f"{COVER}║{RESET} {r_col}{r_plain:<{right_w}}{RESET} {COVER}║{RESET}"
        )

    print(f"{COVER}╚{'═' * (left_w + 2)}╩{'═' * (right_w + 2)}╝{RESET}")


def main():
    contacts = load_contacts()
    print(f"{TITLE_COLOR}Welcome to Sham & Nirmal's Contact Book! ({len(contacts)} saved){RESET}")
    last_listed_keys = []

    while True:
        print_menu(len(contacts))
        choice = input(f"{TITLE_COLOR}Enter your choice (1-7):{RESET} ").strip()

        if choice == "1":
            add_contact(contacts)
        elif choice == "2":
            last_listed_keys = view_contacts(contacts)
        elif choice == "3":
            print(f"{EXIT_COLOR}Goodbye Sham & Nirmal!{RESET}")
            break
        elif choice == "4":
            last_listed_keys = search_contacts(contacts)
        elif choice == "5":
            delete_contact(contacts)
        elif choice == "6":
            edit_contact(contacts)
        elif choice == "7":
            action = handle_voice_mode(contacts)
            if action == "exit":
                print(f"{EXIT_COLOR}Goodbye Sham & Nirmal!{RESET}")
                speak_text("Goodbye Sham and Nirmal!")
                break
        else:
            if last_listed_keys and choice.isdigit():
                idx = int(choice)
                if 1 <= idx <= len(last_listed_keys):
                    deliver_contact_lookup(contacts, last_listed_keys[idx - 1])
                    continue
            print(f"{WARN_COLOR}Invalid choice. Please enter 1-7.{RESET}")


if __name__ == "__main__":
    main()