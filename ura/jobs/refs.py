# Authored by ARandomName123 (https://en.wikipedia.org/wiki/User:ARandomName123), with help from ChatGPT
# and Max (https://meta.wikimedia.org/wiki/User:Max)
# SPDX-License-Identifier: GPL-3.0-or-later
import re

# templates and words that mean the page has a source, or doesn't need one
citations = [re.compile(p, re.IGNORECASE) for p in (
    r"\{\{sfn\b",
    r"\{\{harvnb\b",
    r"\{\{cite\b",
    r"\{\{refn\b",
    r"\{\{icehockeystats\b",
    r"\{\{FIBT profile\b",
    r"\{\{sports-reference\b",
    r"\{\{WTA\b",
    r"\{\{ITF\b",
    r"\{\{isu name\b",
    r"\{\{baseball stats\b",
    r"\{\{botanist\b",
    r"\{\{unreferenced\b",
    r"\{\{Wiktionary redirect\b",
    r"\{\{Set index article\b",
    r"\{\{singlechart\b",
    r"\{\{set index\b",
    r"\{\{Enzyme index\b",
    r"\{\{ATC codes lead\b",
    r"\{\{TERYT\b",
    r"\{\{surname\b",
    r"\{\{surnames\b",
    r"\{\{given name\b",
    r"\{\{nickname\b",
    r"\{\{SIA\b",
    r"\{\{Chemistry index\b",
    r"index\}\}",
    r"\{\{wi\b",
    r"\{\{Ref RFC\b",
    r"\{\{list of lists\b",
    r"\{\{GeoQuelle\b",
    r"\{\{Plant common name\b",
    r"\{\{ref\b",
    r"\{\{Short pages monitor\b",
    r"\{\{MolFormDisambig\b",
    r"\{\{Molecular formula disambiguation\b",
    r"\{\{MolFormIndex\b",
    r"\{\{Spain metadata Wikidata\b",
    r"\{\{usgs-gazetteer\b",
    r"\{\{Animal common name\b",
    r"names\]\]$",
    r"\{\{DNB-Portal",
    r"Wikipedia indexes\]\]",
    r"\{\{\:",
    r"\bgetTemplateData\b",
    r"Category:Outlines",
    r"\{\{catholic\b(?=\s*(\||\}\}))",
    r"\{\{RBD\b",
    r"\{\{CongBio",
    r"^\|\s*boxrec\s*=\s*\d+\s*$",
    r"\{\{#section(?:-h)?\s*:",
    r"\{\{2015 Canadian federal election\/",
    r"Lists of wildfires by year",
    r"men\'s basketball standings",
    r"set index articles?",
    r"Omata by-election",
    r"Wairarapa by-election",
    r"City of Nelson by-election",
    r"baseball standings}}",
    r"independents standings}}",
    r"\{\{\d{4}[^}]*standings(?: \(men\)| \(women\))?\}\}",
    r"\{\{NRL\d{4}ladder\}\}",
    r"\{\{Philippine House party-list election, \d{4}\}\}",
    r"\{\{[^}|]*weatherbox(?:\|[^}]*)?\}\}",
    r"\{\{#lst:",
    r"\|ref=e25",
    r"Category:Television stations in",
    r"Category:Chronological lists of classical composers by nationality",
    r"2024 British Columbia general election",
    r"2023 Manitoba general election",
    r"\{\{\s*Wikidata\s*\|\s*reference",
)]
ref_tag = re.compile(r"<ref\b", re.IGNORECASE)
link = re.compile(r"(https?://|www\.)", re.IGNORECASE)
template = re.compile(r"\{\{([^\|\}\n]+)")
references = re.compile(r"\s*References\s*==", re.IGNORECASE)
list_sections = re.compile(
    r"^==\s*External links\s*==|sources\s*==|==\s*sources|Further reading\s*==|Literature\s*==|Bibliography\s*==", re.IGNORECASE
)


def has_reference_list(lines):
    before = ""
    for line in lines:
        if line in ("", "{{refbegin}}", "<references />"):
            before = line
            continue
        if (line.startswith(("*", "#")) or line[0].isalpha()) and not before.endswith("|"):
            return True
        before = line
    return False


def has_manual_references(text):
    lines = [line.strip() for line in text.splitlines()]
    for i, line in enumerate(lines):
        if references.search(line) and has_reference_list(lines[i + 1:]):
            return True
        if list_sections.search(line) and any(x.startswith(("*", "#")) for x in lines[i + 1:]):
            return True
    return False


# link_templates are in capitals
def has_references(text, link_templates):
    return bool(
        ref_tag.search(text) or link.search(text)
        or any(p.search(text) for p in citations)
        or any(name.strip().upper() in link_templates for name in template.findall(text))
        or has_manual_references(text)
    )
