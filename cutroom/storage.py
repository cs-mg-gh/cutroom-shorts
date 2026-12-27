"""Local project files. Caller holds the shared state lock for mutations."""
import json
import logging
import re
import shutil
import uuid

LOG = logging.getLogger(__name__)
PROJECT_ID = re.compile("[0-9a-f]{32}")
TRASH_NAME = re.compile(r"\.trash-[0-9a-f]{32}-[0-9a-f]{32}")


def valid_id(key):
    return isinstance(key, str) and PROJECT_ID.fullmatch(key) is not None


def project_folder(root, key):
    if not valid_id(key):
        raise ValueError("Invalid project identifier.")
    folder = root / key
    if folder.is_symlink() or folder.resolve().parent != root.resolve():
        raise ValueError("Invalid project directory.")
    return folder


def persist(root, project):
    folder = project_folder(root, project["id"])
    temporary = folder / "project.tmp"
    temporary.write_text(json.dumps(project, ensure_ascii=False), encoding="utf8")
    temporary.replace(folder / "project.json")


def load_projects(root):
    projects = {}
    for path in root.glob("*/project.json"):
        try:
            key = path.parent.name
            if not valid_id(key) or path.parent.is_symlink() or path.is_symlink():
                continue
            project = json.loads(path.read_text(encoding="utf8"))
            if project["id"] != key:
                continue
            if not project["done"]:
                project.update(done=True, error="Previous run interrupted.", stage="Interrupted")
            projects[key] = project
        except (ValueError, KeyError, OSError, TypeError):
            LOG.warning("Could not load %s", path)
    return projects


def move_to_trash(root, key):
    """Atomically unpublish a directory before removing its contents."""
    folder = project_folder(root, key)
    if not folder.exists():
        return None
    trash = root / f".trash-{key}-{uuid.uuid4().hex}"
    folder.rename(trash)
    return trash


def purge_trash(path):
    if path is None:
        return True
    if path.is_symlink() or not TRASH_NAME.fullmatch(path.name):
        return False
    try:
        shutil.rmtree(path)
        return True
    except OSError:
        LOG.exception("Project removed from library; disk cleanup pending: %s", path.name)
        return False


def retry_pending_cleanup(root):
    for path in root.glob(".trash-*"):
        if path.is_dir() and not path.is_symlink() and TRASH_NAME.fullmatch(path.name):
            purge_trash(path)
