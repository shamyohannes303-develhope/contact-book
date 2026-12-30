import copy
import csv
import difflib
import json
import os
import re
import shutil
import subprocess
import time
from datetime import date, datetime
from contact_agent import run_contact_agent
from contact_graph import briefing as graph_briefing
FILE_NAME = "contacts.json"
EXPORT_DIR = "exports"

# --- Modern Terminal UI Helpers (ANSI Colors) ---
RESET = "\033[0m"
DIM = "\033[2m"

COVER = "\033[1;96m"        # Bold Cyan hardcover / spine
PAGE_RULE = "\033[96m"      # Cyan page dividers
NAME_COLOR = "\033[1;92m"     # Bold Green
PHONE_COLOR = "\033[1;93m"    # Bold Yellow
EMAIL_COLOR = "\033[1;95m"    # Bold Magenta
META_COLOR = "\033[94m"       # Blue tags / birthdays / notes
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
                    "tag": str(value.get("tag", "")).strip(),
                    "birthday": str(value.get("birthday", "")).strip(),
                    "note": str(value.get("note", "")).strip(),
                }
            else:
                normalized[name] = {
                    "phone": str(value).strip(),
                    "email": "",
                    "tag": "",
                    "birthday": "",
                    "note": "",
                }
        return normalized
    except (json.JSONDecodeError, OSError):
        return {}


def save_contacts(contacts):
    with open(FILE_NAME, "w", encoding="utf-8") as f:
        json.dump(contacts, f, indent=2, ensure_ascii=False)


def push_undo(undo_stack, contacts, label):
    undo_stack.append((label, copy.deepcopy(contacts)))
    if len(undo_stack) > 25:
        undo_stack.pop(0)


def undo_last_action(contacts, undo_stack, speak=False):
    if not undo_stack:
        msg = "Nothing to undo."
        print(f"{WARN_COLOR}{msg}{RESET}")
        if speak:
            speak_text(msg)
        return False
    label, snapshot = undo_stack.pop()
    contacts.clear()
    contacts.update(snapshot)
    save_contacts(contacts)
    msg = f"Undid: {label}."
    print(f"{OK_COLOR}{msg}{RESET}")
    if speak:
        speak_text(msg)
    return True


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


def normalize_phone(phone):
    return re.sub(r"\D", "", str(phone or ""))


def parse_birthday_mmdd(birthday_str):
    s = (birthday_str or "").strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%m-%d", "%m/%d", "%d/%m"):
        try:
            dt = datetime.strptime(s, fmt)
            return (dt.month, dt.day)
        except ValueError:
            continue
    return None


def upcoming_birthday_reminders(contacts, window_days=7):
    today = date.today()
    reminders = []
    for name, info in contacts.items():
        mmdd = parse_birthday_mmdd(info.get("birthday", ""))
        if not mmdd:
            continue
        month, day = mmdd
        try:
            candidate = date(today.year, month, day)
        except ValueError:
            continue
        if candidate < today:
            try:
                candidate = date(today.year + 1, month, day)
            except ValueError:
                continue
        delta = (candidate - today).days
        if 0 <= delta <= window_days:
            reminders.append((delta, name.strip().title(), info.get("birthday", "")))
    reminders.sort(key=lambda x: x[0])
    return reminders


def animate_book_open(title="OPENING CONTACT BOOK"):
    """Brief animated cover-opening sequence in the terminal."""
    frames = [
        f"{COVER}  ╔══════════════╗\n  ║  CONTACT BK  ║\n  ╚══════════════╝{RESET}",
        f"{COVER} ╔══════╗╔══════╗\n ║  BK  ║║  CT  ║\n ╚══════╝╚══════╝{RESET}",
        f"{COVER}╔═══════╗╔═══════╗\n║  PAGE ║║  PAGE ║\n╚═══════╝╚═══════╝{RESET}",
    ]
    print()
    for frame in frames:
        print(frame)
        time.sleep(0.14)
        lines = frame.count("\n") + 1
        print(f"\033[{lines}A\r", end="")
    print(f"{TITLE_COLOR}✦ {title} ✦{RESET}")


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

    m = re.search(r"\b(?:number|contact|entry|item|no|#)\s*(\d+)\b", lower_q)
    if m:
        idx = int(m.group(1))
        if 1 <= idx <= max_index:
            return idx

    m_digit = re.fullmatch(r"\s*(?:yes\s+)?(\d+)\s*", lower_q)
    if m_digit:
        idx = int(m_digit.group(1))
        if 1 <= idx <= max_index:
            return idx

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
        r"\b(s|yes|yeah|yep|provide|me|give|what|is|the|my|for|of|phone|number|email|address|contact|contacts|show|find|lookup|look|up|search|delete|remove|edit|update|this|that|him|her|it|their|please|can|you|get|bring|out|pull|view|open|list|qr|code|share|card)\b",
        " ",
        cleaned,
    )
    tokens = [t for t in cleaned.split() if len(t) >= 2]
    joined = " ".join(tokens).strip()

    for key in pool:
        key_low = key.strip().lower()
        if key_low in transcript.lower() or (joined and joined in key_low):
            return key

    for key in pool:
        key_parts = [p for p in re.split(r"\s+", key.strip().lower()) if p]
        if any(part in tokens for part in key_parts):
            return key

    lower_keys = [k.lower() for k in pool]
    candidates = ([joined] if joined else []) + tokens
    for cand in candidates:
        matches = difflib.get_close_matches(cand, lower_keys, n=1, cutoff=0.55)
        if matches:
            return pool[lower_keys.index(matches[0])]

    return None


def add_contact(contacts, undo_stack=None):
    name = input("Enter name: ").strip()
    if not name:
        print(f"{WARN_COLOR}Name cannot be empty.{RESET}")
        return None
    phone = input("Enter phone: ").strip()
    email = input("Enter email: ").strip()
    tag = input("Tag (e.g. Work, Family, Gym, VIP) [optional]: ").strip()
    birthday = input("Birthday (YYYY-MM-DD or MM-DD) [optional]: ").strip()
    note = input("Note [optional]: ").strip()

    if undo_stack is not None:
        push_undo(undo_stack, contacts, f"add '{name}'")

    contacts[name] = {
        "phone": phone,
        "email": email,
        "tag": tag,
        "birthday": birthday,
        "note": note,
    }
    save_contacts(contacts)
    print(f"{OK_COLOR}Contact saved.{RESET}")
    return name


def voice_add_contact(contacts, undo_stack=None):
    """Hands-free voice interview to add a contact (with typed fallback)."""
    def ask_voice(prompt_text, spoken_prompt, allow_skip=False):
        speak_text(spoken_prompt)
        transcript = listen_for_query(timeout=7, phrase_time_limit=8)
        if transcript and transcript != "__NO_MIC__":
            print(f"{VOICE_COLOR}Heard:{RESET} \"{transcript}\"")
            val = transcript.strip()
            if allow_skip and val.lower() in ("skip", "none", "no"):
                return ""
            return val
        suffix = " (or press Enter to skip)" if allow_skip else ""
        return input(f"{prompt_text}{suffix}: ").strip()

    name = ask_voice("Enter name", "What is the contact's name?")
    if not name:
        print(f"{WARN_COLOR}Name cannot be empty. Cancelled.{RESET}")
        return None

    phone_raw = ask_voice("Enter phone", "What is their phone number?", allow_skip=True)
    phone = re.sub(r"[^\d+\-\s()]", "", phone_raw).strip() if phone_raw else ""

    email_raw = ask_voice("Enter email", "What is their email address?", allow_skip=True)
    email = (
        email_raw.replace(" at ", "@").replace(" dot ", ".").replace(" ", "").lower()
        if email_raw
        else ""
    )

    tag = ask_voice("Tag", "Any tag, like work, family, or VIP?", allow_skip=True)
    birthday = ask_voice("Birthday", "Any birthday, or say skip?", allow_skip=True)
    note = ask_voice("Note", "Any short note, or say skip?", allow_skip=True)

    if undo_stack is not None:
        push_undo(undo_stack, contacts, f"voice-add '{name}'")

    contacts[name] = {
        "phone": phone,
        "email": email,
        "tag": tag,
        "birthday": birthday,
        "note": note,
    }
    save_contacts(contacts)
    print(f"{OK_COLOR}Saved '{name.title()}' by voice.{RESET}")
    speak_text(f"Saved {name}.")
    return name


def view_contacts(contacts, tag_filter=None):
    items = contacts.items()
    if tag_filter:
        tf = tag_filter.strip().lower()
        items = [(k, v) for k, v in items if str(v.get("tag", "")).lower() == tf]
    sorted_contacts = sorted(items, key=lambda item: item[0].lower())
    title = (
        f"OPEN BOOK — TAG: {tag_filter.upper()}"
        if tag_filter
        else "OPEN BOOK — ALL CONTACTS (A–Z)"
    )
    animate_book_open("CHAPTER II — CONTACTS")
    print_contacts_book(sorted_contacts, title=title, numbered=True)
    return [name for name, _ in sorted_contacts]


def search_contacts(contacts):
    query = input("Search name, phone, email, tag, or note: ").strip()
    if not query:
        print(f"{WARN_COLOR}Please enter a search term.{RESET}")
        return []

    q = query.lower()
    matches = [
        (name, info)
        for name, info in contacts.items()
        if q in name.lower()
        or q in str(info.get("phone", "")).lower()
        or q in str(info.get("email", "")).lower()
        or q in str(info.get("tag", "")).lower()
        or q in str(info.get("note", "")).lower()
    ]

    if matches:
        matches.sort(key=lambda item: item[0].lower())
        print_contacts_book(matches, title=f"SEARCH PAGE — '{query}'", numbered=True)
        return [name for name, _ in matches]
    print(f"{WARN_COLOR}Not found, the name is not saved in your contact.{RESET}")
    return []


def delete_contact(contacts, target_key=None, undo_stack=None):
    matched_key = target_key
    if not matched_key:
        name = input("Enter name to delete: ").strip()
        matched_key = find_contact_key(contacts, name)

    if matched_key and matched_key in contacts:
        confirm = input(
            f"{WARN_COLOR}Are you sure you want to delete '{matched_key.title()}'? (y/n):{RESET} "
        ).strip().lower()
        if confirm in ("y", "yes"):
            if undo_stack is not None:
                push_undo(undo_stack, contacts, f"delete '{matched_key}'")
            del contacts[matched_key]
            save_contacts(contacts)
            print(f"{OK_COLOR}Contact deleted.{RESET}")
            return True
        print(f"{DIM}Deletion cancelled.{RESET}")
        return False
    print(f"{WARN_COLOR}Not found, the name is not saved in your contact.{RESET}")
    return False


def edit_contact(contacts, target_key=None, undo_stack=None):
    matched_key = target_key
    if not matched_key:
        name = input("Enter name to edit: ").strip()
        matched_key = find_contact_key(contacts, name)

    if matched_key and matched_key in contacts:
        current = contacts[matched_key]
        phone = input(f"New phone [{current.get('phone', '')}]: ").strip()
        email = input(f"New email [{current.get('email', '')}]: ").strip()
        tag = input(f"New tag [{current.get('tag', '')}]: ").strip()
        birthday = input(f"New birthday [{current.get('birthday', '')}]: ").strip()
        note = input(f"New note [{current.get('note', '')}]: ").strip()

        if undo_stack is not None:
            push_undo(undo_stack, contacts, f"edit '{matched_key}'")

        if phone:
            current["phone"] = phone
        if email:
            current["email"] = email
        if tag:
            current["tag"] = tag
        if birthday:
            current["birthday"] = birthday
        if note:
            current["note"] = note

        save_contacts(contacts)
        print(f"{OK_COLOR}Contact updated.{RESET}")
        return matched_key
    print(f"{WARN_COLOR}Not found, the name is not saved in your contact.{RESET}")
    return None


def build_vcard(name, info):
    display = name.strip().title()
    phone = info.get("phone", "").strip()
    email = info.get("email", "").strip()
    note_parts = [p for p in (info.get("tag", ""), info.get("note", "")) if p]
    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"FN:{display}",
    ]
    if phone:
        lines.append(f"TEL;TYPE=CELL:{phone}")
    if email:
        lines.append(f"EMAIL:{email}")
    if note_parts:
        lines.append(f"NOTE:{' | '.join(note_parts)}")
    lines.append("END:VCARD")
    return "\n".join(lines)


def build_compact_card(name, info):
    """Compact MECARD payload so terminal QR codes stay small and scannable."""
    display = name.strip().title().replace(";", " ")
    phone = re.sub(r"[^\d+]", "", info.get("phone", "") or "")
    email = (info.get("email", "") or "").strip().replace(";", "")
    parts = [f"N:{display}"]
    if phone:
        parts.append(f"TEL:{phone}")
    if email:
        parts.append(f"EMAIL:{email}")
    return "MECARD:" + ";".join(parts) + ";"


def render_qr_halfblocks(matrix, quiet_zone=2):
    """Crisp, compact QR renderer using Unicode half-blocks for phone cameras."""
    size = len(matrix)
    pad = quiet_zone
    total = size + pad * 2

    def cell(r, c):
        ir, ic = r - pad, c - pad
        if 0 <= ir < size and 0 <= ic < size:
            return bool(matrix[ir][ic])
        return False

    bg = "\033[47m"
    fg = "\033[30m"
    reset = "\033[0m"
    lines = []
    for r in range(0, total, 2):
        row_chars = []
        for c in range(total):
            top = cell(r, c)
            bot = cell(r + 1, c) if r + 1 < total else False
            if top and bot:
                row_chars.append(f"{fg}{bg}█{reset}")
            elif top and not bot:
                row_chars.append(f"{fg}{bg}▀{reset}")
            elif not top and bot:
                row_chars.append(f"{fg}{bg}▄{reset}")
            else:
                row_chars.append(f"{bg} {reset}")
        lines.append("".join(row_chars))
    return "\n".join(lines)


def share_qr_card(contacts, target_key=None):
    """Render a compact, camera-scannable QR business card in the terminal."""
    if not contacts:
        print(f"{WARN_COLOR}Your contact book is empty.{RESET}")
        return

    matched_key = target_key
    if not matched_key:
        name = input("Enter name for QR business card: ").strip()
        matched_key = find_contact_key(contacts, name)
        if not matched_key:
            matches = difflib.get_close_matches(
                name.lower(), [k.lower() for k in contacts], n=1, cutoff=0.55
            )
            if matches:
                keys = list(contacts.keys())
                matched_key = keys[[k.lower() for k in keys].index(matches[0])]

    if not matched_key or matched_key not in contacts:
        print(f"{WARN_COLOR}Contact not found.{RESET}")
        return

    try:
        import qrcode
    except ImportError:
        print(f"{WARN_COLOR}Install 'qrcode': python3 -m pip install qrcode{RESET}")
        return

    payload = build_compact_card(matched_key, contacts[matched_key])
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=1,
        border=1,
    )
    qr.add_data(payload)
    qr.make(fit=True)

    display_name = matched_key.strip().title()
    print(f"\n{TITLE_COLOR}QR BUSINESS CARD — {display_name}{RESET}")
    print(render_qr_halfblocks(qr.modules, quiet_zone=2))
    print(f"{DIM}Tip: zoom out slightly (Cmd -) if the Terminal pane is narrow.{RESET}")

    try:
        os.makedirs(EXPORT_DIR, exist_ok=True)
        img = qr.make_image(fill_color="black", back_color="white")
        safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", display_name.lower())
        out_path = os.path.join(EXPORT_DIR, f"qr_{safe_name}.png")
        img.save(out_path)
        print(f"{OK_COLOR}Saved backup image: {out_path}{RESET}")
    except Exception:
        pass


def detect_and_merge_duplicates(contacts, undo_stack=None):
    """Find fuzzy name / matching phone / matching email duplicates and offer merge."""
    keys = list(contacts.keys())
    pairs = []
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = keys[i], keys[j]
            ia, ib = contacts[a], contacts[b]
            pa, pb = normalize_phone(ia.get("phone")), normalize_phone(ib.get("phone"))
            ea, eb = ia.get("email", "").lower().strip(), ib.get("email", "").lower().strip()
            ratio = difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()
            reason = None
            if pa and pb and pa == pb:
                reason = "same phone"
            elif ea and eb and ea == eb:
                reason = "same email"
            elif ratio >= 0.78:
                reason = f"similar name ({int(ratio * 100)}%)"
            if reason:
                pairs.append((a, b, reason))

    if not pairs:
        print(f"{OK_COLOR}No duplicate contacts detected.{RESET}")
        return

    print(f"\n{WARN_COLOR}Found {len(pairs)} potential duplicate pair(s):{RESET}")
    for a, b, reason in pairs:
        print(f"  • {NAME_COLOR}{a.title()}{RESET}  <->  {NAME_COLOR}{b.title()}{RESET}  {DIM}({reason}){RESET}")
        ans = input(f"Merge '{b.title()}' into '{a.title()}'? (y/n): ").strip().lower()
        if ans in ("y", "yes") and a in contacts and b in contacts:
            if undo_stack is not None:
                push_undo(undo_stack, contacts, f"merge '{b}' into '{a}'")
            for field in ("phone", "email", "tag", "birthday", "note"):
                if not contacts[a].get(field) and contacts[b].get(field):
                    contacts[a][field] = contacts[b][field]
            del contacts[b]
            save_contacts(contacts)
            print(f"{OK_COLOR}Merged into '{a.title()}'.{RESET}")


def export_contacts(contacts):
    """Export contacts to CSV and vCard (.vcf) in ./exports."""
    if not contacts:
        print(f"{WARN_COLOR}No contacts to export.{RESET}")
        return
    os.makedirs(EXPORT_DIR, exist_ok=True)
    csv_path = os.path.join(EXPORT_DIR, "contacts.csv")
    vcf_path = os.path.join(EXPORT_DIR, "contacts.vcf")

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Name", "Phone", "Email", "Tag", "Birthday", "Note"])
        for name, info in sorted(contacts.items(), key=lambda x: x[0].lower()):
            writer.writerow([
                name.strip().title(),
                info.get("phone", ""),
                info.get("email", ""),
                info.get("tag", ""),
                info.get("birthday", ""),
                info.get("note", ""),
            ])

    with open(vcf_path, "w", encoding="utf-8") as f:
        for name, info in sorted(contacts.items(), key=lambda x: x[0].lower()):
            f.write(build_vcard(name, info) + "\n")

    print(f"{OK_COLOR}Exported to {csv_path} and {vcf_path}{RESET}")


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


def _agent_reply(prompt, contacts, undo_stack):
    def _push(label):
        if undo_stack is not None:
            push_undo(undo_stack, contacts, label)
    return run_contact_agent(prompt, contacts, save_contacts, _push)

def handle_voice_mode(contacts, undo_stack):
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

        if any(word in lower_q for word in ("exit", "quit", "goodbye", "bye")):
            return "exit"

        if any(phrase in lower_q for phrase in ("menu", "go back", "stop listening", "cancel voice", "close voice")):
            print(f"{DIM}Returning to main menu.{RESET}")
            speak_text("Returning to main menu.")
            return None

        if "undo" in lower_q:
            undo_last_action(contacts, undo_stack, speak=True)
            continue

        if any(phrase in lower_q for phrase in ("qr", "business card", "share card")):
            target = match_contact_from_speech(contacts, transcript, last_listed_keys or None) or last_contact
            speak_text("Generating QR business card.")
            share_qr_card(contacts, target_key=target)
            continue

        if "duplicate" in lower_q or "merge" in lower_q:
            speak_text("Checking for duplicates.")
            detect_and_merge_duplicates(contacts, undo_stack=undo_stack)
            continue

        if "export" in lower_q:
            speak_text("Exporting contacts.")
            export_contacts(contacts)
            continue

        if any(phrase in lower_q for phrase in ("add contact", "add a contact", "new contact", "create contact")) or lower_q.strip() == "add":
            added = voice_add_contact(contacts, undo_stack=undo_stack)
            if added:
                last_contact = added
            continue

        view_triggers = (
            "view contact", "view my contact", "view your contact", "view the contact",
            "view all", "show all", "show contact", "show my contact", "list contact",
            "all contact", "open contact", "my contacts", "your contacts",
        )
        if any(phrase in lower_q for phrase in view_triggers) or (
            re.search(r"\b(view|contacts)\b", lower_q)
            and not any(w in lower_q for w in ("add", "search", "find", "delete", "remove", "edit", "update"))
        ):
            tag_match = re.search(r"\b([a-z]+)\s+contacts?\b", lower_q)
            tag_filter = None
            if tag_match and tag_match.group(1) not in ("my", "your", "all", "view", "show", "open"):
                candidate_tag = tag_match.group(1)
                if any(v.get("tag", "").lower() == candidate_tag for v in contacts.values()):
                    tag_filter = candidate_tag
            speak_text("Here are your contacts. Say a name or number to pick one.")
            last_listed_keys = view_contacts(contacts, tag_filter=tag_filter)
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
                deleted = delete_contact(contacts, target_key=target, undo_stack=undo_stack)
                if deleted:
                    last_listed_keys = [k for k in last_listed_keys if k != target]
                    if target == last_contact:
                        last_contact = None
            else:
                speak_text("Opening delete contact.")
                delete_contact(contacts, undo_stack=undo_stack)
            continue

        if any(word in lower_q for word in ("edit", "update", "change")):
            idx = extract_index_from_speech(transcript, len(last_listed_keys)) if last_listed_keys else None
            target = last_listed_keys[idx - 1] if idx else match_contact_from_speech(contacts, transcript, last_listed_keys or None)
            if not target and any(p in lower_q for p in ("this", "that", "it", "him", "her")) and last_contact in contacts:
                target = last_contact
            if target:
                speak_text(f"Editing {target.title()}.")
                edit_contact(contacts, target_key=target, undo_stack=undo_stack)
                last_contact = target
            else:
                speak_text("Opening edit contact.")
                updated = edit_contact(contacts, undo_stack=undo_stack)
                if updated:
                    last_contact = updated
            continue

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
        meta_bits = []
        if info.get("tag"):
            meta_bits.append(f"#{info['tag']}")
        if info.get("birthday"):
            meta_bits.append(f"bday:{info['birthday']}")
        if info.get("note"):
            meta_bits.append(info["note"])
        meta = " | ".join(meta_bits)
        entries.append((i, clean_name, phone, email, meta))

    left_w = max(
        len("LEFT PAGE (NAME)"),
        *(len(f"[{i}] {n}" if numbered else n) for i, n, _, _, _ in entries),
    )
    right_w = max(
        len("RIGHT PAGE (PHONE · EMAIL · META)"),
        *(len(f"{p}  •  {e}" + (f"  [{m}]" if m else "")) for _, _, p, e, m in entries),
    )
    total_w = left_w + right_w + 5

    print(f"\n{COVER}┏{'━' * total_w}┓{RESET}")
    print(f"{COVER}┃{RESET} {TITLE_COLOR}{title:^{total_w}}{RESET} {COVER}┃{RESET}")
    print(f"{COVER}┣{'─' * (left_w + 2)}┳{'─' * (right_w + 2)}┫{RESET}")
    print(
        f"{COVER}┃{RESET} {NAME_COLOR}{'LEFT PAGE (NAME)':<{left_w}}{RESET} "
        f"{COVER}┃{RESET} {PHONE_COLOR}{'RIGHT PAGE (PHONE · EMAIL · META)':<{right_w}}{RESET} {COVER}┃{RESET}"
    )
    print(f"{PAGE_RULE}┠{'─' * (left_w + 2)}╂{'─' * (right_w + 2)}┨{RESET}")

    for idx, (num, clean_name, phone, email, meta) in enumerate(entries):
        left_plain = f"[{num}] {clean_name}" if numbered else clean_name
        left_colored = (
            f"{INDEX_COLOR}[{num}]{RESET} {NAME_COLOR}{clean_name}{RESET}"
            if numbered
            else f"{NAME_COLOR}{clean_name}{RESET}"
        )
        pad_l = " " * max(0, left_w - len(left_plain))

        meta_plain = f"  [{meta}]" if meta else ""
        right_plain = f"{phone}  •  {email}{meta_plain}"
        right_colored = (
            f"{PHONE_COLOR}{phone}{RESET}  {DIM}•{RESET}  {EMAIL_COLOR}{email}{RESET}"
            + (f"  {META_COLOR}[{meta}]{RESET}" if meta else "")
        )
        pad_r = " " * max(0, right_w - len(right_plain))

        print(
            f"{COVER}┃{RESET} {left_colored}{pad_l} "
            f"{COVER}┃{RESET} {right_colored}{pad_r} {COVER}┃{RESET}"
        )
        if idx < len(entries) - 1:
            print(f"{PAGE_RULE}┠{'╌' * (left_w + 2)}╂{'╌' * (right_w + 2)}┨{RESET}")

    print(f"{COVER}┗{'━' * (left_w + 2)}┻{'━' * (right_w + 2)}┛{RESET}")


def print_menu(contact_count=0, undo_count=0):
    left_items = [
        ("1.", "Add contact", NAME_COLOR),
        ("2.", "View contacts", TITLE_COLOR),
        ("3.", "Exit", EXIT_COLOR),
        ("4.", "Search contact", PHONE_COLOR),
        ("5.", "Delete contact", WARN_COLOR),
    ]
    right_items = [
        ("6.", "Edit contact", EMAIL_COLOR),
        ("7.", "Voice assistant", VOICE_COLOR),
        ("8.", "Share QR card", META_COLOR),
        ("9.", f"Undo ({undo_count})", OK_COLOR),
        ("10.", "Duplicates / Export", DIM),
    ]

    left_w = max(len("CHAPTERS"), *(len(f"{n} {l}") for n, l, _ in left_items))
    right_w = max(len("TOOLS & VOICE"), *(len(f"{n} {l}") for n, l, _ in right_items))
    total_w = left_w + right_w + 5

    print(f"\n{COVER}╔{'═' * total_w}╗{RESET}")
    print(f"{COVER}║{RESET} {TITLE_COLOR}{f'SHAM & NIRMAL · CONTACT BOOK ({contact_count} saved)':^{total_w}}{RESET} {COVER}║{RESET}")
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
def _extract_contact_fields(contact) -> dict[str, str]:
    import json
    contacts_map = {}
    try:
        from pathlib import Path as _Path; _base = _Path(__file__).resolve().parent / "contacts.json"; raw = json.loads((_base if _base.exists() else _Path("contacts.json")).read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            contacts_map = {str(k).strip().lower(): v for k, v in raw.items() if isinstance(v, dict)}
    except Exception:
        pass
    name, info = "-", None
    if isinstance(contact, tuple) and len(contact) == 2:
        name = str(contact[0] or "-").strip() or "-"
        info = contact[1] if isinstance(contact[1], dict) else contacts_map.get(name.lower())
    elif isinstance(contact, dict):
        if any(k in contact for k in ("phone", "email", "birthday", "tag", "note", "bday", "role")):
            info = contact
            name = str(contact.get("name") or "-").strip() or "-"
        elif len(contact) == 1:
            k, v = next(iter(contact.items()))
            name = str(k or "-").strip() or "-"
            info = v if isinstance(v, dict) else contacts_map.get(name.lower())
    elif isinstance(contact, str):
        name = contact.strip() or "-"
        info = contacts_map.get(name.lower())
    if not isinstance(info, dict):
        return {"name": name, "phone": "-", "email": "-", "tag": "-", "birthday": "-", "role": "-"}
    return {
        "name": str(info.get("name") or name or "-").strip() or "-",
        "phone": str(info.get("phone") or "").strip() or "-",
        "email": str(info.get("email") or "").strip() or "-",
        "tag": str(info.get("tag") or "").strip() or "-",
        "birthday": str(info.get("birthday") or info.get("bday") or "").strip() or "-",
        "role": str(info.get("role") or info.get("note") or "").strip() or "-",
    }

def print_contacts_grid(
    contacts: list[dict],
    title: str = "CONTACTS TABLE",
    sort_by: str = "name",
    separate_rows: bool = True,
) -> None:
    headers = ["#", "Name", "Phone", "Email", "Tag", "Birthday", "Role"]
    parsed = [_extract_contact_fields(c) for c in contacts]

    key_map = {
        "name": lambda item: item["name"].lower(),
        "phone": lambda item: item["phone"].lower(),
        "email": lambda item: item["email"].lower(),
        "birthday": lambda item: item["birthday"].lower(),
        "tag": lambda item: item["tag"].lower(),
    }
    ordered = sorted(parsed, key=key_map.get(sort_by, key_map["name"]))

    rows = [
        [
            str(idx),
            item["name"],
            item["phone"],
            item["email"],
            item["tag"],
            item["birthday"],
            item["role"],
        ]
        for idx, item in enumerate(ordered, start=1)
    ]

    widths = [
        max(len(h), *(len(r[i]) for r in rows)) if rows else len(h)
        for i, h in enumerate(headers)
    ]

    def border(left: str, mid: str, right: str) -> str:
        return left + mid.join("─" * (w + 2) for w in widths) + right

    header_cells = "│".join(
        f"\033[45;97m {h:^{w}} \033[0m" for h, w in zip(headers, widths)
    )

    print(f"\n{title}")
    print(border("┌", "┬", "┐"))
    print(f"│{header_cells}│")

    if rows:
        print(border("├", "┼", "┤"))
        for i, r in enumerate(rows):
            line = "│".join(f" {val:^{w}} " for val, w in zip(r, widths))
            print(f"│{line}│")
            if separate_rows and i < len(rows) - 1:
                print(border("├", "┼", "┤"))
    else:
        print(border("├", "┼", "┤"))
        print("│" + " No contacts to display ".center(sum(widths) + len(widths) * 3 - 1) + "│")

    print(border("└", "┴", "┘"))
def main():
    contacts = load_contacts()
    undo_stack = []
    print(f"{TITLE_COLOR}Welcome to Sham & Nirmal's Contact Book! ({len(contacts)} saved){RESET}")

    reminders = upcoming_birthday_reminders(contacts, window_days=7)
    if reminders:
        print(f"{META_COLOR}Upcoming birthdays (next 7 days):{RESET}")
        for days, person, bday in reminders:
            when = "today!" if days == 0 else f"in {days} day(s)"
            print(f"  ★ {NAME_COLOR}{person}{RESET} ({bday}) — {when}")

    last_listed_keys = []

    while True:
        print_menu(len(contacts), len(undo_stack))
        print(f"{DIM}{graph_briefing(contacts)}{RESET}")
        choice = input(f"{TITLE_COLOR}Enter your choice (1-10):{RESET} ").strip()

        if choice == "1":
            add_contact(contacts, undo_stack=undo_stack)
        elif choice == "2":
            tag = input("Filter by tag (or press Enter for all): ").strip().lower()
            filtered = (
                [c for c in contacts if tag in str(c.get("meta", "")).lower() or tag == str(c.get("tag", "")).lower()]
                if tag else contacts
            )
            sort_choice = input("Sort by (name/phone/email/birthday/tag, Enter=name): ").strip().lower() or "name"
            title = f"OPEN BOOK - TAG: {tag}" if tag else "OPEN BOOK - CONTACTS"
            print_contacts_grid(filtered, title=title, sort_by=sort_choice, separate_rows=True)
        elif choice == "3":
            print(f"{EXIT_COLOR}Goodbye Sham & Nirmal!{RESET}")
            break
        elif choice == "4":
            last_listed_keys = search_contacts(contacts)
        elif choice == "5":
            delete_contact(contacts, undo_stack=undo_stack)
        elif choice == "6":
            edit_contact(contacts, undo_stack=undo_stack)
        elif choice == "7":
            action = handle_voice_mode(contacts, undo_stack)
            if action == "exit":
                print(f"{EXIT_COLOR}Goodbye Sham & Nirmal!{RESET}")
                speak_text("Goodbye Sham and Nirmal!")
                break
        elif choice == "8":
            share_qr_card(contacts)
        elif choice == "9":
            undo_last_action(contacts, undo_stack, speak=False)
        elif choice == "10":
            sub = input("Type 'd' for duplicates/merge or 'e' for CSV+vCard export: ").strip().lower()
            if sub == "d":
                detect_and_merge_duplicates(contacts, undo_stack=undo_stack)
            elif sub == "e":
                export_contacts(contacts)
            else:
                print(f"{WARN_COLOR}Cancelled.{RESET}")
        else:
            if last_listed_keys and choice.isdigit():
                idx = int(choice)
                if 1 <= idx <= len(last_listed_keys):
                    deliver_contact_lookup(contacts, last_listed_keys[idx - 1])
                    continue
            print(f"{WARN_COLOR}Invalid choice. Please enter 1-10.{RESET}")


if __name__ == "__main__":
    main()