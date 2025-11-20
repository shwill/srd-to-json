#!/usr/bin/env python3
"""
SRD HTML to JSON Parser
Parses D&D SRD 5.1 and 5.2.1 HTML files and converts them to JSON according to the provided schemas.
"""

import os
import json
import re
from datetime import datetime
from pathlib import Path
from bs4 import BeautifulSoup
from typing import Dict, List, Optional, Any
import glob


class SRDParser:
    """Base parser for SRD HTML files."""

    def __init__(self, edition: str, source: str):
        self.edition = edition  # "2014" or "2024"
        self.source = source  # "SRD 5.1" or "SRD 5.2.1"
        self.timestamp = datetime.utcnow().isoformat() + "Z"

    def clean_text(self, text: str) -> str:
        """Clean and normalize text."""
        if not text:
            return ""
        # Replace various dash characters with standard hyphen
        text = re.sub(r'[‑—–−]', '-', text)
        # Remove extra whitespace
        text = ' '.join(text.split())
        return text.strip()

    def parse_ability_score(self, score: int) -> Dict[str, int]:
        """Calculate ability modifier from score."""
        modifier = (score - 10) // 2
        return {
            "score": score,
            "modifier": modifier
        }


class MonsterParser(SRDParser):
    """Parser for monster stat blocks."""

    def parse_monster_files(self, html_dir: str) -> List[Dict]:
        """Parse all monster HTML files in a directory."""
        monsters = []

        # Find all .htm files in the directory
        files_dir = os.path.join(html_dir, "*_files")
        htm_files = []
        for pattern in [files_dir + "/*.htm", files_dir + "/*.html"]:
            htm_files.extend(glob.glob(pattern))

        if not htm_files:
            # Try alternative pattern
            htm_files = glob.glob(os.path.join(html_dir, "*.htm"))
            htm_files.extend(glob.glob(os.path.join(html_dir, "*.html")))

        print(f"Found {len(htm_files)} HTML files to parse")

        # Group files that belong to the same monster
        monster_groups = self.group_monster_files(htm_files)

        for monster_files in monster_groups:
            try:
                monster = self.parse_monster(monster_files)
                if monster and monster.get("monster", {}).get("name"):
                    monsters.append(monster)
                    print(f"Parsed: {monster['monster']['name']}")
            except Exception as e:
                print(f"Error parsing monster from {monster_files[0]}: {e}")

        return monsters

    def group_monster_files(self, htm_files: List[str]) -> List[List[str]]:
        """Group HTML files that belong to the same monster."""
        # Sort files numerically
        htm_files.sort(key=lambda x: int(re.search(r'part(\d+)', x).group(1)) if re.search(r'part(\d+)', x) else 0)

        # Simple approach: read each file and check if it contains a monster name (h2 or h4 tag)
        # Files with monster names start a new group, others are added to current group
        groups = []
        current_group = []

        for file_path in htm_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    soup = BeautifulSoup(f.read(), 'html.parser')

                    # Check if this file starts a new monster
                    has_monster_name = soup.find('h2') or soup.find('h4')

                    if has_monster_name:
                        # Start a new group
                        if current_group:
                            groups.append(current_group)
                        current_group = [file_path]
                    else:
                        # Add to current group
                        if current_group:
                            current_group.append(file_path)
            except Exception as e:
                print(f"Error reading {file_path}: {e}")

        if current_group:
            groups.append(current_group)

        return groups

    def parse_monster(self, file_paths: List[str]) -> Optional[Dict]:
        """Parse a monster from one or more HTML files."""
        # Combine HTML from all files
        combined_html = ""
        for file_path in file_paths:
            with open(file_path, 'r', encoding='utf-8') as f:
                combined_html += f.read()

        soup = BeautifulSoup(combined_html, 'html.parser')

        # Try to find monster name
        name_tag = soup.find('h2') or soup.find('h4')
        if not name_tag:
            return None

        name = self.clean_text(name_tag.get_text())

        # Skip if this is not a monster page (e.g., appendix, section headers)
        # Also skip if name is too long (likely a trait description)
        if not name or len(name) > 50 or name.lower() in ['monsters', 'actions', 'traits', 'legendary actions', 'spell descriptions', 'reactions', 'bonus actions']:
            return None

        # Skip if name ends with a period (likely a trait description)
        if name.endswith('.'):
            return None

        monster_data = {
            "monster": {
                "meta": {
                    "url": "",
                    "timestamp": self.timestamp,
                    "sourceVersion": "1.0.0",
                    "edition": self.edition,
                    "source": self.source,
                    "tags": None,
                    "habitat": None
                },
                "name": name
            }
        }

        # Parse the stat block based on edition
        if self.edition == "2024":
            self.parse_2024_statblock(soup, monster_data["monster"])
        else:
            self.parse_2014_statblock(soup, monster_data["monster"])

        return monster_data

    def parse_2014_statblock(self, soup: BeautifulSoup, monster: Dict):
        """Parse SRD 5.1 (2014) monster stat block."""
        text_content = soup.get_text()

        # Parse size, type, and alignment (first paragraph after name)
        type_line = soup.find('p', class_='s1')
        if type_line:
            type_text = self.clean_text(type_line.get_text())
            self.parse_type_line(type_text, monster)

        # Parse AC
        ac_match = re.search(r'Armor Class\s+(\d+)(?:\s*\(([^)]+)\))?', text_content, re.IGNORECASE)
        if ac_match:
            monster["armor"] = {
                "ac": int(ac_match.group(1)),
                "type": ac_match.group(2) if ac_match.group(2) else None,
                "notes": None
            }

        # Parse HP
        hp_match = re.search(r'Hit Points\s+(\d+)\s*\(([^)]+)\)', text_content, re.IGNORECASE)
        if hp_match:
            monster["hitPoints"] = {
                "hp": int(hp_match.group(1)),
                "formula": self.clean_text(hp_match.group(2))
            }

        # Parse Speed
        speed_match = re.search(r'Speed\s+(.+?)(?=\n|$)', text_content, re.IGNORECASE)
        if speed_match:
            monster["speed"] = self.parse_speed(speed_match.group(1))

        # Parse Ability Scores
        abilities = self.parse_abilities_2014(soup, text_content)
        if abilities:
            monster["abilities"] = abilities

        # Parse Saving Throws
        saves_match = re.search(r'Saving Throws\s+(.+?)(?=\n|Skills|Damage|Condition|Senses|Languages|Challenge)', text_content, re.IGNORECASE)
        if saves_match and monster.get("abilities"):
            self.parse_saves(saves_match.group(1), monster["abilities"])

        # Parse Skills
        skills_match = re.search(r'Skills\s+(.+?)(?=\n|Damage|Condition|Senses|Languages|Challenge)', text_content, re.IGNORECASE)
        if skills_match:
            monster["skills"] = self.parse_skills(skills_match.group(1))

        # Parse resistances, immunities, vulnerabilities
        self.parse_damage_modifiers(text_content, monster)

        # Parse Senses
        senses_match = re.search(r'Senses\s+(.+?)(?=\n|Languages|Challenge)', text_content, re.IGNORECASE)
        if senses_match:
            monster["senses"] = self.parse_list(senses_match.group(1))

        # Parse Languages
        lang_match = re.search(r'Languages\s+(.+?)(?=\n|Challenge)', text_content, re.IGNORECASE)
        if lang_match:
            monster["languages"] = self.parse_list(lang_match.group(1))

        # Parse CR
        cr_match = re.search(r'Challenge\s+([\d/]+)\s*\(([,\d]+)\s*XP\)', text_content, re.IGNORECASE)
        if cr_match:
            monster["challengeRating"] = {
                "rating": self.parse_cr(cr_match.group(1)),
                "xp": int(cr_match.group(2).replace(',', ''))
            }

        # Parse traits, actions, reactions, legendary actions
        self.parse_abilities_and_actions(soup, monster)

    def parse_2024_statblock(self, soup: BeautifulSoup, monster: Dict):
        """Parse SRD 5.2.1 (2024) monster stat block."""
        text_content = soup.get_text()

        # Parse size, type, and alignment
        type_line = soup.find('p', class_='s2')
        if type_line:
            type_text = self.clean_text(type_line.get_text())
            self.parse_type_line(type_text, monster)

        # Parse AC and Initiative
        ac_match = re.search(r'AC\s+(\d+)(?:\s*\(([^)]+)\))?\s+Initiative\s+([+-]?\d+)', text_content, re.IGNORECASE)
        if ac_match:
            monster["armor"] = {
                "ac": int(ac_match.group(1)),
                "type": ac_match.group(2) if ac_match.group(2) else None,
                "notes": None
            }
            monster["initiative"] = int(ac_match.group(3))

        # Parse HP
        hp_match = re.search(r'HP\s+(\d+)\s*\(([^)]+)\)', text_content, re.IGNORECASE)
        if hp_match:
            monster["hitPoints"] = {
                "hp": int(hp_match.group(1)),
                "formula": self.clean_text(hp_match.group(2))
            }

        # Parse Speed
        speed_match = re.search(r'Speed\s+(.+?)(?=\n|MOD SAVE|Str)', text_content, re.IGNORECASE)
        if speed_match:
            monster["speed"] = self.parse_speed(speed_match.group(1))

        # Parse Ability Scores from table
        abilities = self.parse_abilities_2024(soup, text_content)
        if abilities:
            monster["abilities"] = abilities

        # Parse Skills
        skills_match = re.search(r'Skills\s+(.+?)(?=\n|Senses|Languages|CR)', text_content, re.IGNORECASE)
        if skills_match:
            monster["skills"] = self.parse_skills(skills_match.group(1))

        # Parse Senses
        senses_match = re.search(r'Senses\s+(.+?)(?=\n|Languages|CR)', text_content, re.IGNORECASE)
        if senses_match:
            monster["senses"] = self.parse_list(senses_match.group(1))

        # Parse Languages
        lang_match = re.search(r'Languages\s+(.+?)(?=\n|CR)', text_content, re.IGNORECASE)
        if lang_match:
            monster["languages"] = self.parse_list(lang_match.group(1))

        # Parse CR
        cr_match = re.search(r'CR\s+([\d/]+)\s*\(XP\s+([,\d]+)', text_content, re.IGNORECASE)
        if cr_match:
            monster["challengeRating"] = {
                "rating": self.parse_cr(cr_match.group(1)),
                "xp": int(cr_match.group(2).replace(',', ''))
            }

        # Parse proficiency bonus
        pb_match = re.search(r'PB\s+\+(\d+)', text_content, re.IGNORECASE)
        if pb_match:
            monster["proficiencyBonus"] = int(pb_match.group(1))

        # Parse traits, actions, reactions, legendary actions
        self.parse_abilities_and_actions(soup, monster)

    def parse_type_line(self, text: str, monster: Dict):
        """Parse the size, type, subtype, and alignment line."""
        # Example: "Large aberration, lawful evil"
        # Example: "Medium humanoid (elf), neutral evil"
        match = re.match(r'(Tiny|Small|Medium|Large|Huge|Gargantuan)\s+(\w+)(?:\s*\(([^)]+)\))?,?\s*(.*)', text, re.IGNORECASE)
        if match:
            monster["size"] = match.group(1).capitalize()
            monster["type"] = match.group(2).capitalize()
            monster["subType"] = match.group(3) if match.group(3) else None
            monster["alignment"] = match.group(4).strip() if match.group(4) else None

    def parse_speed(self, speed_text: str) -> Dict[str, int]:
        """Parse speed values."""
        speed = {}
        speed_text = self.clean_text(speed_text)

        # Split by comma
        parts = speed_text.split(',')
        for part in parts:
            part = part.strip().lower()
            # Extract movement type and value
            match = re.match(r'(walk|fly|swim|burrow|climb)?\s*(\d+)\s*ft', part)
            if match:
                move_type = match.group(1) if match.group(1) else 'walk'
                speed[move_type] = int(match.group(2))
            elif re.match(r'^\d+\s*ft', part):
                # Default to walk speed
                match = re.match(r'(\d+)\s*ft', part)
                if match:
                    speed['walk'] = int(match.group(1))

        return speed if speed else None

    def parse_abilities_2014(self, soup: BeautifulSoup, text: str) -> Optional[Dict]:
        """Parse ability scores for 2014 format."""
        # Try to find the ability scores table
        # Format: STR   DEX  CON  INT   WIS  CHA
        #         21 (+5) 9 (-1) 15 (+2) 18 (+4) 15 (+2) 18 (+4)

        ability_pattern = r'STR\s+DEX\s+CON\s+INT\s+WIS\s+CHA\s+(\d+)\s*\([+-]?\d+\)\s*(\d+)\s*\([+-]?\d+\)\s*(\d+)\s*\([+-]?\d+\)\s*(\d+)\s*\([+-]?\d+\)\s*(\d+)\s*\([+-]?\d+\)\s*(\d+)\s*\([+-]?\d+\)'
        match = re.search(ability_pattern, text, re.IGNORECASE)

        if match:
            return {
                "strength": self.parse_ability_score(int(match.group(1))),
                "dexterity": self.parse_ability_score(int(match.group(2))),
                "constitution": self.parse_ability_score(int(match.group(3))),
                "intelligence": self.parse_ability_score(int(match.group(4))),
                "wisdom": self.parse_ability_score(int(match.group(5))),
                "charisma": self.parse_ability_score(int(match.group(6)))
            }

        return None

    def parse_abilities_2024(self, soup: BeautifulSoup, text: str) -> Optional[Dict]:
        """Parse ability scores for 2024 format (from table)."""
        # The 2024 format uses a table structure
        # Try to extract from table cells
        table = soup.find('table')
        if table:
            cells = table.find_all('td')
            scores = {}

            for cell in cells:
                cell_text = self.clean_text(cell.get_text())
                # Look for ability abbreviation and score
                match = re.match(r'(Str|Dex|Con|Int|Wis|Cha)\s*(\d+)', cell_text, re.IGNORECASE)
                if match:
                    ability = match.group(1).lower()
                    score = int(match.group(2))

                    # Map abbreviation to full name
                    ability_map = {
                        'str': 'strength',
                        'dex': 'dexterity',
                        'con': 'constitution',
                        'int': 'intelligence',
                        'wis': 'wisdom',
                        'cha': 'charisma'
                    }

                    full_name = ability_map.get(ability)
                    if full_name:
                        scores[full_name] = self.parse_ability_score(score)

                        # Try to find save bonus in next cells
                        # This is a simplified approach
                        save_match = re.search(r'([+-]\d+).*?([+-]\d+)', cell_text)
                        if save_match and len(save_match.groups()) >= 2:
                            save_bonus = int(save_match.group(2))
                            scores[full_name]["save"] = {
                                "bonus": save_bonus,
                                "proficiency": "proficient" if save_bonus != scores[full_name]["modifier"] else "none"
                            }

            if len(scores) == 6:
                return scores

        # Fallback to text parsing
        return self.parse_abilities_2014(soup, text)

    def parse_saves(self, saves_text: str, abilities: Dict):
        """Parse saving throw bonuses."""
        # Example: "Con +6, Int +8, Wis +6"
        saves_text = self.clean_text(saves_text)

        ability_map = {
            'str': 'strength', 'dex': 'dexterity', 'con': 'constitution',
            'int': 'intelligence', 'wis': 'wisdom', 'cha': 'charisma'
        }

        for part in saves_text.split(','):
            match = re.match(r'(Str|Dex|Con|Int|Wis|Cha)\s*([+-]?\d+)', part.strip(), re.IGNORECASE)
            if match:
                ability = ability_map.get(match.group(1).lower())
                bonus = int(match.group(2))

                if ability and ability in abilities:
                    abilities[ability]["save"] = {
                        "bonus": bonus,
                        "proficiency": "proficient" if bonus != abilities[ability]["modifier"] else "none"
                    }

    def parse_skills(self, skills_text: str) -> Optional[Dict]:
        """Parse skill bonuses."""
        skills = {}
        skills_text = self.clean_text(skills_text)

        # Split by comma and parse each skill
        for part in skills_text.split(','):
            match = re.match(r'([A-Za-z\s]+?)\s*([+-]?\d+)', part.strip())
            if match:
                skill_name = match.group(1).strip().lower()
                bonus = int(match.group(2))

                skills[skill_name] = {
                    "bonus": bonus,
                    "proficiency": "proficient"  # We can't determine expertise from bonus alone
                }

        return skills if skills else None

    def parse_damage_modifiers(self, text: str, monster: Dict):
        """Parse damage resistances, immunities, and vulnerabilities."""
        # Damage Resistances
        res_match = re.search(r'Damage Resistances\s+(.+?)(?=\n|Damage Immunities|Damage Vulnerabilities|Condition|Senses|Languages|Challenge)', text, re.IGNORECASE)
        if res_match:
            monster["damageResistances"] = self.parse_list(res_match.group(1))

        # Damage Immunities
        imm_match = re.search(r'Damage Immunities\s+(.+?)(?=\n|Damage Vulnerabilities|Condition|Senses|Languages|Challenge)', text, re.IGNORECASE)
        if imm_match:
            monster["damageImmunities"] = self.parse_list(imm_match.group(1))

        # Damage Vulnerabilities
        vuln_match = re.search(r'Damage Vulnerabilities\s+(.+?)(?=\n|Damage|Condition|Senses|Languages|Challenge)', text, re.IGNORECASE)
        if vuln_match:
            monster["damageVulnerabilities"] = self.parse_list(vuln_match.group(1))

        # Condition Immunities
        cond_match = re.search(r'Condition Immunities\s+(.+?)(?=\n|Senses|Languages|Challenge)', text, re.IGNORECASE)
        if cond_match:
            monster["conditionImmunities"] = self.parse_list(cond_match.group(1))

    def parse_list(self, text: str) -> List[str]:
        """Parse a comma-separated list."""
        text = self.clean_text(text)
        if text in ['-', '—', '–']:
            return []
        items = [item.strip() for item in text.split(',')]
        return [item for item in items if item]

    def parse_cr(self, cr_text: str) -> float:
        """Convert CR text to number."""
        cr_text = cr_text.strip()
        if '/' in cr_text:
            num, denom = cr_text.split('/')
            return float(num) / float(denom)
        return float(cr_text)

    def parse_abilities_and_actions(self, soup: BeautifulSoup, monster: Dict):
        """Parse traits, actions, reactions, legendary actions."""
        text_content = soup.get_text()

        # Find all bold text that could be trait/action names
        bold_elements = soup.find_all(['b', 'strong']) + soup.find_all(class_=['s3', 's1'])

        traits = []
        actions = []
        reactions = []
        legendary_actions = []
        legendary_intro = None

        current_section = None

        # Look for section headers
        for elem in soup.find_all(['h3', 'h4', 'p']):
            elem_text = self.clean_text(elem.get_text())
            if elem_text.lower() in ['actions', 'action']:
                current_section = 'actions'
            elif elem_text.lower() in ['reactions', 'reaction']:
                current_section = 'reactions'
            elif elem_text.lower() in ['legendary actions', 'legendary action']:
                current_section = 'legendary'
                # Get the intro text
                next_p = elem.find_next('p')
                if next_p:
                    intro = self.clean_text(next_p.get_text())
                    if 'can take' in intro.lower():
                        legendary_intro = intro
            elif elem_text.lower() in ['traits', 'trait']:
                current_section = 'traits'

        # Parse traits (everything before Actions)
        actions_idx = text_content.lower().find('actions')
        if actions_idx > 0:
            traits_text = text_content[:actions_idx]
            traits = self.extract_abilities(traits_text, soup)

        # Parse actions
        reactions_idx = text_content.lower().find('reactions')
        legendary_idx = text_content.lower().find('legendary actions')

        if actions_idx > 0:
            end_idx = reactions_idx if reactions_idx > actions_idx else (legendary_idx if legendary_idx > actions_idx else len(text_content))
            actions_text = text_content[actions_idx:end_idx]
            actions = self.extract_abilities(actions_text, soup)

        # Parse reactions
        if reactions_idx > 0:
            end_idx = legendary_idx if legendary_idx > reactions_idx else len(text_content)
            reactions_text = text_content[reactions_idx:end_idx]
            reactions = self.extract_abilities(reactions_text, soup)

        # Parse legendary actions
        if legendary_idx > 0:
            legendary_text = text_content[legendary_idx:]
            legendary_actions = self.extract_abilities(legendary_text, soup)

        if traits:
            monster["traits"] = traits
        if actions:
            monster["actions"] = actions
        if reactions:
            monster["reactions"] = reactions
        if legendary_actions:
            monster["legendaryActions"] = legendary_actions
        if legendary_intro:
            monster["legendaryActionsIntro"] = legendary_intro

    def extract_abilities(self, text: str, soup: BeautifulSoup) -> List[Dict]:
        """Extract ability/action blocks from text."""
        abilities = []

        # Split by lines and look for bold/strong sections
        lines = text.split('\n')
        current_ability = None

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # Check if line starts with a bold name
            # Pattern: "Name. Description"
            match = re.match(r'^([A-Za-z\s\'-]+?)\.\s+(.+)', line)
            if match:
                # Save previous ability
                if current_ability and current_ability.get("description"):
                    abilities.append(current_ability)

                # Start new ability
                current_ability = {
                    "name": self.clean_text(match.group(1)),
                    "description": self.clean_text(match.group(2))
                }
            elif current_ability:
                # Continue description
                current_ability["description"] += " " + self.clean_text(line)

        # Add last ability
        if current_ability and current_ability.get("description"):
            abilities.append(current_ability)

        return abilities


class SpellParser(SRDParser):
    """Parser for spell descriptions."""

    def parse_spell_files(self, html_dir: str) -> List[Dict]:
        """Parse all spell HTML files in a directory."""
        spells = []

        # Find all .htm files in the directory
        files_dir = os.path.join(html_dir, "*_files")
        htm_files = []
        for pattern in [files_dir + "/*.htm", files_dir + "/*.html"]:
            htm_files.extend(glob.glob(pattern))

        if not htm_files:
            # Try alternative pattern
            htm_files = glob.glob(os.path.join(html_dir, "*.htm"))
            htm_files.extend(glob.glob(os.path.join(html_dir, "*.html")))

        print(f"Found {len(htm_files)} HTML files to parse")

        for file_path in htm_files:
            try:
                spell = self.parse_spell(file_path)
                if spell and spell.get("spell", {}).get("name"):
                    spells.append(spell)
                    print(f"Parsed: {spell['spell']['name']}")
            except Exception as e:
                print(f"Error parsing spell from {file_path}: {e}")

        return spells

    def parse_spell(self, file_path: str) -> Optional[Dict]:
        """Parse a spell from an HTML file."""
        with open(file_path, 'r', encoding='utf-8') as f:
            html_content = f.read()

        soup = BeautifulSoup(html_content, 'html.parser')

        # Try to find spell name
        name_tag = soup.find('h2') or soup.find('h1')
        if not name_tag:
            return None

        name = self.clean_text(name_tag.get_text())

        # Skip if this is not a spell page
        if not name or name.lower() in ['spell descriptions', 'spells', 'components']:
            return None

        spell_data = {
            "spell": {
                "meta": {
                    "url": "",
                    "timestamp": self.timestamp,
                    "sourceVersion": "1.0.0",
                    "edition": self.edition,
                    "source": self.source,
                    "tags": [],
                    "classes": []
                },
                "name": name
            }
        }

        text_content = soup.get_text()

        # Parse spell level and school
        level_match = re.search(r'(\d+)(?:st|nd|rd|th)[\s-]+level\s+(abjuration|conjuration|divination|enchantment|evocation|illusion|necromancy|transmutation)', text_content, re.IGNORECASE)
        if level_match:
            spell_data["spell"]["level"] = int(level_match.group(1))
            spell_data["spell"]["school"] = level_match.group(2).lower()
        elif re.search(r'(abjuration|conjuration|divination|enchantment|evocation|illusion|necromancy|transmutation)\s+cantrip', text_content, re.IGNORECASE):
            spell_data["spell"]["level"] = 0
            school_match = re.search(r'(abjuration|conjuration|divination|enchantment|evocation|illusion|necromancy|transmutation)\s+cantrip', text_content, re.IGNORECASE)
            if school_match:
                spell_data["spell"]["school"] = school_match.group(1).lower()

        # Parse casting time
        casting_match = re.search(r'Casting Time:\s*(.+?)(?=\n|Range:)', text_content, re.IGNORECASE)
        if casting_match:
            casting_time = self.clean_text(casting_match.group(1))
            spell_data["spell"]["castingTime"] = {"value": casting_time}

            # Check for reaction trigger
            if 'reaction' in casting_time.lower():
                trigger_match = re.search(r'reaction[,\s]*(?:which you take\s+)?(.+)', casting_time, re.IGNORECASE)
                if trigger_match:
                    spell_data["spell"]["castingTime"]["trigger"] = self.clean_text(trigger_match.group(1))

        # Parse range
        range_match = re.search(r'Range:\s*(.+?)(?=\n|Components:)', text_content, re.IGNORECASE)
        if range_match:
            spell_data["spell"]["range"] = self.clean_text(range_match.group(1))

        # Parse components
        comp_match = re.search(r'Components:\s*(.+?)(?=\n|Duration:)', text_content, re.IGNORECASE)
        if comp_match:
            components_text = self.clean_text(comp_match.group(1))
            spell_data["spell"]["components"] = self.parse_components(components_text)

        # Parse duration
        duration_match = re.search(r'Duration:\s*(.+?)(?=\n)', text_content, re.IGNORECASE)
        if duration_match:
            duration = self.clean_text(duration_match.group(1))
            spell_data["spell"]["duration"] = duration
            spell_data["spell"]["concentration"] = 'concentration' in duration.lower()

        # Parse description
        # Find all paragraphs after the stats
        desc_paragraphs = []
        found_duration = False
        for p in soup.find_all('p'):
            p_text = self.clean_text(p.get_text())
            if 'Duration:' in p_text:
                found_duration = True
                # Extract text after duration
                after_duration = re.search(r'Duration:[^\n]+\n?(.+)', p_text, re.DOTALL | re.IGNORECASE)
                if after_duration:
                    desc_paragraphs.append(after_duration.group(1).strip())
            elif found_duration:
                # Skip "At Higher Levels" for now
                if p_text.startswith('At Higher Levels'):
                    higher_levels = self.clean_text(p_text.replace('At Higher Levels.', '').strip())
                    spell_data["spell"]["higherLevels"] = higher_levels
                else:
                    desc_paragraphs.append(p_text)

        if desc_paragraphs:
            spell_data["spell"]["description"] = '\n\n'.join(desc_paragraphs)

        # Try to detect ritual
        if 'ritual' in text_content.lower():
            spell_data["spell"]["ritual"] = True

        return spell_data

    def parse_components(self, comp_text: str) -> Dict:
        """Parse spell components."""
        components = {
            "verbal": 'V' in comp_text,
            "somatic": 'S' in comp_text,
            "material": None
        }

        # Extract material components
        mat_match = re.search(r'M\s*\(([^)]+)\)', comp_text)
        if mat_match:
            components["material"] = self.clean_text(mat_match.group(1))

        return components


def main():
    """Main entry point for the parser."""
    base_dir = Path(__file__).parent
    input_dir = base_dir / "input" / "pdf-to-html"
    output_dir = base_dir / "output"

    # Create output directories
    for srd_version in ["srd5.1", "srd5.2.1"]:
        for entity_type in ["monsters", "spells"]:
            (output_dir / srd_version / entity_type).mkdir(parents=True, exist_ok=True)

    # Parse SRD 5.1
    print("\n=== Parsing SRD 5.1 ===\n")

    print("Parsing monsters...")
    monster_parser_51 = MonsterParser("2014", "SRD 5.1")
    monsters_51 = monster_parser_51.parse_monster_files(str(input_dir / "srd5.1" / "monsters"))

    print(f"\nParsed {len(monsters_51)} monsters from SRD 5.1")

    # Save monsters
    for monster in monsters_51:
        name = monster["monster"]["name"]
        # Sanitize filename - keep only alphanumeric, spaces, hyphens
        name = re.sub(r'[^\w\s-]', '', name)
        name = name.replace(" ", "_").replace("/", "-")[:50]  # Limit length
        output_path = output_dir / "srd5.1" / "monsters" / f"{name}.json"
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(monster, f, indent=2)

    print("\nParsing spells...")
    spell_parser_51 = SpellParser("2014", "SRD 5.1")
    spells_51 = spell_parser_51.parse_spell_files(str(input_dir / "srd5.1" / "spells"))

    print(f"\nParsed {len(spells_51)} spells from SRD 5.1")

    # Save spells
    for spell in spells_51:
        name = spell["spell"]["name"]
        # Sanitize filename - keep only alphanumeric, spaces, hyphens
        name = re.sub(r'[^\w\s-]', '', name)
        name = name.replace(" ", "_").replace("/", "-")[:50]  # Limit length
        output_path = output_dir / "srd5.1" / "spells" / f"{name}.json"
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(spell, f, indent=2)

    # Parse SRD 5.2.1
    print("\n=== Parsing SRD 5.2.1 ===\n")

    print("Parsing monsters...")
    monster_parser_52 = MonsterParser("2024", "SRD 5.2.1")
    monsters_52 = monster_parser_52.parse_monster_files(str(input_dir / "srd5.2.1" / "monsters"))

    print(f"\nParsed {len(monsters_52)} monsters from SRD 5.2.1")

    # Save monsters
    for monster in monsters_52:
        name = monster["monster"]["name"]
        # Sanitize filename - keep only alphanumeric, spaces, hyphens
        name = re.sub(r'[^\w\s-]', '', name)
        name = name.replace(" ", "_").replace("/", "-")[:50]  # Limit length
        output_path = output_dir / "srd5.2.1" / "monsters" / f"{name}.json"
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(monster, f, indent=2)

    print("\nParsing spells...")
    spell_parser_52 = SpellParser("2024", "SRD 5.2.1")
    spells_52 = spell_parser_52.parse_spell_files(str(input_dir / "srd5.2.1" / "spells"))

    print(f"\nParsed {len(spells_52)} spells from SRD 5.2.1")

    # Save spells
    for spell in spells_52:
        name = spell["spell"]["name"]
        # Sanitize filename - keep only alphanumeric, spaces, hyphens
        name = re.sub(r'[^\w\s-]', '', name)
        name = name.replace(" ", "_").replace("/", "-")[:50]  # Limit length
        output_path = output_dir / "srd5.2.1" / "spells" / f"{name}.json"
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(spell, f, indent=2)

    print("\n=== Parsing Complete ===")
    print(f"Total monsters: {len(monsters_51) + len(monsters_52)}")
    print(f"Total spells: {len(spells_51) + len(spells_52)}")


if __name__ == "__main__":
    main()
