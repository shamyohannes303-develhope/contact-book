import json
import os

FILE_NAME = "contacts.json"

# --- Modern Terminal UI Helpers (ANSI Colors) ---
RESET = "\033[0m"
DIM = "\033[2m"

BORDER = "\033[96m"          # Cyan frame
NAME_COLOR = "\033[1;92m"     # Bold Green
PHONE_COLOR = "\033[1;93m"    # Bold Yellow
EMAIL_COLOR = "\033[1;95m"    # Bold Magenta
WARN_COLOR = "\033[93m"       # Yellow warning
OK_COLOR = "\033[92m"         # Green confirmation
TITLE_COLOR = "\033[1;96m"    # Bold Cyan
EXIT_COLOR = "\033[1;91m"     # Bold Red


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


def print_contact(name, info):
    phone = info.get("phone", "") or "-"
    email = info.get("email", "") or "-"
    print(
        f"{NAME_COLOR}{name.title()}{RESET} | "
        f"{PHONE_COLOR}{phone}{RESET} | "
        f"{EMAIL_COLOR}{email}{RESET}"
    )


def print_contacts_table(rows, title="Contacts"):
    """Render each contact in its own horizontal row inside a color-coded box."""
    if not rows:
        print(f"{WARN_COLOR}No contacts to display.{RESET}")
        return

    formatted = []
    for name, info in rows:
        clean_name = name.strip().title()
        phone = str(info.get("phone", "")).strip() or "-"
        email = str(info.get("email", "")).strip() or "-"
        formatted.append((clean_name, phone, email))

    name_w = max(len("NAME"), *(len(r[0]) for r in formatted))
    phone_w = max(len("PHONE"), *(len(r[1]) for r in formatted))
    email_w = max(len("EMAIL"), *(len(r[2]) for r in formatted))

    top = f"{BORDER}╔{'═' * (name_w + 2)}╦{'═' * (phone_w + 2)}╦{'═' * (email_w + 2)}╗{RESET}"
    mid = f"{BORDER}╠{'═' * (name_w + 2)}╬{'═' * (phone_w + 2)}╬{'═' * (email_w + 2)}╣{RESET}"
    row_sep = f"{BORDER}╟{'─' * (name_w + 2)}╫{'─' * (phone_w + 2)}╫{'─' * (email_w + 2)}╢{RESET}"
    bot = f"{BORDER}╚{'═' * (name_w + 2)}╩{'═' * (phone_w + 2)}╩{'═' * (email_w + 2)}╝{RESET}"

    print(f"\n{TITLE_COLOR}{title}{RESET} {DIM}({len(formatted)}){RESET}")
    print(top)
    print(
        f"{BORDER}║{RESET} {NAME_COLOR}{'NAME':<{name_w}}{RESET} "
        f"{BORDER}║{RESET} {PHONE_COLOR}{'PHONE':<{phone_w}}{RESET} "
        f"{BORDER}║{RESET} {EMAIL_COLOR}{'EMAIL':<{email_w}}{RESET} {BORDER}║{RESET}"
    )
    print(mid)

    for idx, (clean_name, phone, email) in enumerate(formatted):
        print(
            f"{BORDER}║{RESET} {NAME_COLOR}{clean_name:<{name_w}}{RESET} "
            f"{BORDER}║{RESET} {PHONE_COLOR}{phone:<{phone_w}}{RESET} "
            f"{BORDER}║{RESET} {EMAIL_COLOR}{email:<{email_w}}{RESET} {BORDER}║{RESET}"
        )
        if idx < len(formatted) - 1:
            print(row_sep)

    print(bot)


def print_menu():
    items = [
        ("1.", "Add contact", NAME_COLOR),
        ("2.", "View contacts", TITLE_COLOR),
        ("3.", "Exit", DIM),
        ("4.", "Search contact", PHONE_COLOR),
        ("5.", "Delete contact", WARN_COLOR),
        ("6.", "Edit contact", EMAIL_COLOR),
    ]
    title_text = "CONTACT BOOK"
    content_w = max(
        len(title_text),
        *(len(f"{num} {label}") for num, label, _ in items),
    )
    inner_w = content_w + 2

    print(f"\n{BORDER}╔{'═' * inner_w}╗{RESET}")
    print(f"{BORDER}║{RESET} {TITLE_COLOR}{title_text:^{content_w}}{RESET} {BORDER}║{RESET}")
    print(f"{BORDER}╠{'═' * inner_w}╣{RESET}")
    for num, label, color in items:
        plain = f"{num} {label}"
        print(f"{BORDER}║{RESET} {color}{plain:<{content_w}}{RESET} {BORDER}║{RESET}")
    print(f"{BORDER}╚{'═' * inner_w}╝{RESET}")


def main():
    contacts = load_contacts()
    print(f"{TITLE_COLOR}Welcome to Sham & Nirmal's Contact Book! ({len(contacts)} saved){RESET}")

    while True:
        print_menu()
        choice = input(f"{TITLE_COLOR}Enter your choice (1-6):{RESET} ").strip()

        if choice == "1":
            name = input("Enter name: ").strip()
            if not name:
                print(f"{WARN_COLOR}Name cannot be empty.{RESET}")
                continue
            phone = input("Enter phone: ").strip()
            email = input("Enter email: ").strip()
            contacts[name] = {"phone": phone, "email": email}
            save_contacts(contacts)
            print(f"{OK_COLOR}Contact saved.{RESET}")

        elif choice == "2":
            sorted_contacts = sorted(contacts.items(), key=lambda item: item[0].lower())
            print_contacts_table(sorted_contacts, title="All Contacts (A–Z)")

        elif choice == "3":
            print(f"{EXIT_COLOR}Goodbye Sham & Nirmal!{RESET}")
            break

        elif choice == "4":
            query = input("Search name, phone, or email: ").strip()
            if not query:
                print(f"{WARN_COLOR}Please enter a search term.{RESET}")
                continue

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
                print_contacts_table(matches, title=f"Search Results for '{query}'")
            else:
                print(
                    f"{WARN_COLOR}Not found, the name is not saved in your contact.{RESET}"
                )

        elif choice == "5":
            name = input("Enter name to delete: ").strip()
            matched_key = find_contact_key(contacts, name)
            if matched_key:
                confirm = input(
                    f"{WARN_COLOR}Are you sure you want to delete '{matched_key.title()}'? (y/n):{RESET} "
                ).strip().lower()
                if confirm in ("y", "yes"):
                    del contacts[matched_key]
                    save_contacts(contacts)
                    print(f"{OK_COLOR}Contact deleted.{RESET}")
                else:
                    print(f"{DIM}Deletion cancelled.{RESET}")
            else:
                print(
                    f"{WARN_COLOR}Not found, the name is not saved in your contact.{RESET}"
                )

        elif choice == "6":
            name = input("Enter name to edit: ").strip()
            matched_key = find_contact_key(contacts, name)
            if matched_key:
                current = contacts[matched_key]
                phone = input(f"New phone [{current.get('phone', '')}]: ").strip()
                email = input(f"New email [{current.get('email', '')}]: ").strip()
                if phone:
                    current["phone"] = phone
                if email:
                    current["email"] = email
                save_contacts(contacts)
                print(f"{OK_COLOR}Contact updated.{RESET}")
            else:
                print(
                    f"{WARN_COLOR}Not found, the name is not saved in your contact.{RESET}"
                )

        else:
            print(f"{WARN_COLOR}Invalid choice. Please enter 1-6.{RESET}")


if __name__ == "__main__":
    main()