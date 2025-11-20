# SRD to JSON Parser

This project parses D&D SRD 5.1 and SRD 5.2.1 HTML files and converts them to structured JSON format according to provided schemas.

## Overview

- **Total Monsters**: 522 (from both SRD 5.1 and 5.2.1)
- **Total Spells**: 656 (from both SRD 5.1 and 5.2.1)
- **Total JSON Files**: 1,178

## Structure

```
.
├── input/              # Input HTML files
│   └── pdf-to-html/
│       ├── srd5.1/     # SRD 5.1 HTML files
│       │   ├── monsters/
│       │   └── spells/
│       └── srd5.2.1/   # SRD 5.2.1 HTML files
│           ├── monsters/
│           └── spells/
├── schema/             # JSON schemas
│   ├── monster.schema.json
│   └── spell.schema.json
├── output/             # Generated JSON files
│   ├── srd5.1/
│   │   ├── monsters/   # 2014 edition monsters
│   │   └── spells/     # 2014 edition spells
│   └── srd5.2.1/
│       ├── monsters/   # 2024 edition monsters
│       └── spells/     # 2024 edition spells
├── parser.py           # Main parser script
├── validate.py         # Validation script
└── README.md
```

## Usage

### Running the Parser

```bash
python3 parser.py
```

This will:
1. Parse all HTML files from `input/pdf-to-html/`
2. Extract monster and spell data according to the schemas
3. Generate JSON files in the `output/` directory

### Validating Output

```bash
python3 validate.py
```

This will validate a sample of generated JSON files against the schemas.

## Data Format

### Monsters

Each monster JSON file includes:
- **Metadata**: Edition (2014/2024), source (SRD 5.1/5.2.1), timestamp
- **Basic Info**: Name, size, type, alignment
- **Combat Stats**: AC, HP, speed, ability scores
- **Features**: Traits, actions, reactions, legendary actions
- **Challenge**: CR and XP values

### Spells

Each spell JSON file includes:
- **Metadata**: Edition (2014/2024), source (SRD 5.1/5.2.1), timestamp
- **Basic Info**: Name, level, school
- **Casting**: Casting time, range, components, duration
- **Description**: Full spell description
- **Higher Levels**: Effects when cast at higher levels

## Features

- Parses both SRD 5.1 (2014 edition) and SRD 5.2.1 (2024 edition) formats
- Handles different HTML structures for each edition
- Validates output against JSON schemas
- Properly handles:
  - Ability scores and modifiers
  - Skills and saving throws
  - Damage resistances, immunities, and vulnerabilities
  - Spell components and casting information
  - Monster traits and actions

## Dependencies

- Python 3.7+
- beautifulsoup4
- lxml
- jsonschema (for validation)

Install dependencies:
```bash
pip install beautifulsoup4 lxml jsonschema
```

## Notes

- Monster edition metadata: `"2014"` for SRD 5.1, `"2024"` for SRD 5.2.1
- Monster source metadata: `"SRD 5.1"` or `"SRD 5.2.1"`
- All timestamps are in ISO 8601 format (UTC)
- File names are sanitized to avoid filesystem issues
