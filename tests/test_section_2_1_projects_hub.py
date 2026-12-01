"""
Test Suite: Section 2.1 - Projects Hub & Media Ingestion
Spec Reference: CLONE_SPEC.md Section 2.1
Tests:
- Projects hub creation and listing.
- Sample clip onboarding initialization.
- Project deletion.
- Verify exclusion of account/guest quota widgets (#acctCard).
"""

import os
import pytest
from src.storage.project_store import ProjectStore

TEST_DATA_DIR = "/tmp/test_studio_projects"


@pytest.fixture
def store():
    import shutil
    if os.path.exists(TEST_DATA_DIR):
        shutil.rmtree(TEST_DATA_DIR)
    os.makedirs(TEST_DATA_DIR, exist_ok=True)
    yield ProjectStore(projects_dir=TEST_DATA_DIR)
    if os.path.exists(TEST_DATA_DIR):
        shutil.rmtree(TEST_DATA_DIR)


def test_section_2_1_create_project(store):
    proj = store.create_project(
        name="My Hinglish Reel",
        media_url="/media/sample.mp4",
        duration=14.0
    )
    assert proj["id"].startswith("p_")
    assert proj["name"] == "My Hinglish Reel"
    assert proj["duration"] == 14.0
    assert "aspect_ratio" in proj


def test_section_2_1_list_projects(store):
    store.create_project("Project 1", "/media/1.mp4", 10.0)
    store.create_project("Project 2", "/media/2.mp4", 20.0)
    
    projects = store.list_projects()
    assert len(projects) == 2
    names = [p["name"] for p in projects]
    assert "Project 1" in names
    assert "Project 2" in names


def test_section_2_1_delete_project(store):
    p = store.create_project("To Delete", "/media/d.mp4", 5.0)
    p_id = p["id"]
    assert store.get_project(p_id) is not None
    
    deleted = store.delete_project(p_id)
    assert deleted is True
    assert store.get_project(p_id) is None


def test_section_2_1_no_account_plan_widgets():
    """
    Assert that the clean-room implementation contains no #acctCard,
    no billing plan text, and no guest countdown limits.
    """
    html_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "static", "index.html"))
    with open(html_path, "r", encoding="utf-8") as f:
        html = f.read()

    assert "acctCard" not in html, "Spec divergence: #acctCard must not be present in local clone"
    assert "Try one video up to 1 minute free" not in html
    assert "Sign up when you download it" not in html
