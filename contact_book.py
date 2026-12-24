import json

FILE_NAME = "contacts.json"


def load_contacts():
    try:
        with open(FILE_NAME, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_contacts(contacts):
    with open(FILE_NAME, "w", encoding="utf-8") as f:
        json.dump(contacts, f, indent=2)


def main():
    contacts = load_contacts()

    while True:
        print("\n--- Contact Book ---")
        print("1. Add contact")
        print("2. View contacts")
        print("3. Exit")
        print("4. Search contact")
        print("5. Delete contact")
        print("6. Edit contact")

        choice = input("Enter your choice (1-6): ").strip()

        if choice == "1":
            name = input("Enter name: ").strip().lower()
            phone = input("Enter phone: ").strip()
            if not name or not phone:
                print("Name and phone cannot be empty.")
            elif name in contacts:
                print("Contact already exists. Use option 6 to edit.")
            else:
                contacts[name] = phone
                save_contacts(contacts)
                print(f"{name} has been added.")

        elif choice == "2":
            if not contacts:
                print("No contacts saved.")
            else:
                for name, phone in contacts.items():
                    print(f"{name}: {phone}")

        elif choice == "3":
            print("Goodbye!")
            break

        elif choice == "4":
            query = input("Enter name to search: ").strip().lower()
            if not query:
                print("Search term cannot be empty.")
            else:
                matches = {k: v for k, v in contacts.items() if query in k}
                if matches:
                    for name, phone in matches.items():
                        print(f"{name}: {phone}")
                else:
                    print("Contact not found.")

        elif choice == "5":
            name = input("Enter name to delete: ").strip().lower()
            if name in contacts:
                del contacts[name]
                save_contacts(contacts)
                print(f"{name} has been deleted.")
            else:
                print("Contact not found.")

        elif choice == "6":
            name = input("Enter name to edit: ").strip().lower()
            if not name:
                print("Name cannot be empty.")
            elif name in contacts:
                new_phone = input("Enter new phone (leave blank to keep): ").strip()
                if new_phone:
                    contacts[name] = new_phone
                    save_contacts(contacts)
                    print(f"{name} has been updated.")
                else:
                    print("No changes made.")
            else:
                print("Contact not found.")

        else:
            print("Invalid choice. Please enter 1, 2, 3, 4, 5, or 6.")


if __name__ == "__main__":
    main()