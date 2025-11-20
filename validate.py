#!/usr/bin/env python3
"""
Validate generated JSON files against schemas.
"""

import json
import sys
from pathlib import Path
try:
    from jsonschema import validate, ValidationError
except ImportError:
    print("Installing jsonschema...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "jsonschema", "--quiet"])
    from jsonschema import validate, ValidationError


def validate_json_file(json_path: Path, schema_path: Path) -> bool:
    """Validate a JSON file against a schema."""
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        with open(schema_path, 'r', encoding='utf-8') as f:
            schema = json.load(f)

        validate(instance=data, schema=schema)
        return True
    except ValidationError as e:
        print(f"Validation error in {json_path.name}:")
        print(f"  {e.message}")
        return False
    except Exception as e:
        print(f"Error validating {json_path.name}: {e}")
        return False


def main():
    """Main validation function."""
    base_dir = Path(__file__).parent
    schema_dir = base_dir / "schema"
    output_dir = base_dir / "output"

    monster_schema = schema_dir / "monster.schema.json"
    spell_schema = schema_dir / "spell.schema.json"

    # Validate a sample of files
    print("Validating sample monster files...")
    monster_files = list((output_dir / "srd5.1" / "monsters").glob("*.json"))[:5]
    valid_count = 0
    for monster_file in monster_files:
        if validate_json_file(monster_file, monster_schema):
            valid_count += 1
            print(f"  ✓ {monster_file.name}")
        else:
            print(f"  ✗ {monster_file.name}")

    print(f"\nMonsters validated: {valid_count}/{len(monster_files)}")

    print("\nValidating sample spell files...")
    spell_files = list((output_dir / "srd5.1" / "spells").glob("*.json"))[:5]
    valid_count = 0
    for spell_file in spell_files:
        if validate_json_file(spell_file, spell_schema):
            valid_count += 1
            print(f"  ✓ {spell_file.name}")
        else:
            print(f"  ✗ {spell_file.name}")

    print(f"\nSpells validated: {valid_count}/{len(spell_files)}")

    # Check totals
    total_monsters = len(list((output_dir / "srd5.1" / "monsters").glob("*.json"))) + \
                    len(list((output_dir / "srd5.2.1" / "monsters").glob("*.json")))
    total_spells = len(list((output_dir / "srd5.1" / "spells").glob("*.json"))) + \
                  len(list((output_dir / "srd5.2.1" / "spells").glob("*.json")))

    print(f"\n=== Summary ===")
    print(f"Total monsters generated: {total_monsters}")
    print(f"Total spells generated: {total_spells}")


if __name__ == "__main__":
    main()
