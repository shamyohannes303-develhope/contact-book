contacts = {}

while True:
    print("\n--- Contact Book ---")
    print("1. Add contact")
    print("2. View contacts")
    print("3. Exit")
    print("4. Search contact")
    print("5. Delete contact")

    choice = input("Enter your choice (1-5): ").strip()

    if choice == "1":
        name = input("Enter name: ").strip()
        phone = input("Enter phone: ").strip()
        email = input("Enter email: ").strip()
        contacts[name] = {"phone": phone, "email": email}
        print(f"{name} added.")

    elif choice == "2":
        if not contacts:
            print("No contacts saved yet.")
        else:
            for name, info in contacts.items():
                print(f"{name}: Phone: {info['phone']}, Email: {info['email']}")

    elif choice == "3":
        print("Goodbye!")
        break

    elif choice == "4":
        name = input("Enter name to search: ").strip()
        if name in contacts:
            info = contacts[name]
            print(f"{name}: Phone: {info['phone']}, Email: {info['email']}")
        else:
            print("Contact not found.")

    elif choice == "5":
        name = input("Enter name to delete: ").strip()
        if name in contacts:
            del contacts[name]
            print(f"{name} has been deleted.")
        else:
            print("Contact not found.")

    else:
        print("Invalid choice. Please enter 1, 2, 3, 4, or 5.")