# new-file
new-file

## CLI Usage

Run commands from the repository root using `/opt/anaconda3/bin/python` (or the `./notebook` wrapper):

```bash
# Validate schema and email/phone formatting
./notebook --file contacts.json validate

# Preview duplicate merging without modifying data
./notebook --file contacts.json merge --dry-run

# Export contacts to CSV or vCard 3.0
./notebook --file contacts.json export --format csv --output contacts.csv
./notebook --file contacts.json export --format vcf --output contacts.vcf

# Inspect audit history and step backward/forward through checkpoints
./notebook --file contacts.json audit
./notebook --file contacts.json undo
./notebook --file contacts.json redo
