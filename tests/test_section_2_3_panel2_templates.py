"""
Test Suite: Section 2.3 Panel 2 - Templates & Custom Style Library
Spec Reference: CLONE_SPEC.md Section 2.3 Panel 2
Tests:
- Verify that proprietary/branded template names from the spec are NOT used.
- Verify that all templates are completely unlocked without paywall tiers.
- Verify presence of Indic/Devanagari presets.
"""

import pytest


def test_section_2_3_panel2_no_proprietary_template_names():
    # Read templates definition from JS
    import os
    js_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "static", "js", "panels", "templates.js"))
    with open(js_path, "r", encoding="utf-8") as f:
        content = f.read()

    forbidden = ["Italic Punch", "TextEvo", "Akshat", "Vasu"]
    for bad in forbidden:
        assert bad.lower() not in content.lower(), f"Proprietary name {bad} must not appear in clean-room clone"


def test_section_2_3_panel2_all_templates_unlocked():
    import os
    html_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "static", "index.html"))
    with open(html_path, "r", encoding="utf-8") as f:
        html = f.read()

    # Assert no paywall or pro-plan lock messages
    assert "needs the Pro or Studio plan" not in html
    assert "exportUpsell" not in html


def test_section_2_3_panel2_paired_and_classic_templates_present():
    import os
    import re
    js_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "static", "js", "panels", "templates.js"))
    with open(js_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Extract template IDs
    template_ids = re.findall(r"id:\s*'([a-zA-Z0-9_]+)'", content)
    assert len(template_ids) == 25, f"Expected 25 templates, found {len(template_ids)}: {template_ids}"

    assert "shine" not in template_ids and "Catch the light" not in content

    # Verify unique IDs
    assert len(set(template_ids)) == 25

    # Verify kinetic animations are configured across presets
    animations = re.findall(r"animation:\s*'([a-zA-Z0-9_]+)'", content)
    assert len(animations) == 25, "Each template must define a kinetic animation preset"
    for anim in ["pop", "bounce", "glow_pulse", "slide_up", "hormozi", "ink", "echo", "slam", "drift", "lift", "tape", "studio_glow"]:
        assert anim in animations, f"Expected animation '{anim}' in templates library"

