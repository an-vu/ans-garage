"""Replace the installed An's Garage for Blender with an install ZIP, or link it to a source folder. Run by Blender itself
(tools/install.ps1 does):
  blender --background --python install_addon.py -- <AnsGarage-Blender-<version>.zip>
  blender --background --python install_addon.py -- --link <.../blender/ans_garage>
The add-on goes into this user's add-ons folder of the Blender that runs the script (asked from Blender, so a new Blender
version keeps working), is enabled, and the preferences are saved. An add-on that is already enabled stays enabled as it
is: turning it off would drop its preferences. Restart a Blender that is open: it keeps running the old code.
"""
import ast
import os
import shutil
import stat
import sys
import zipfile
from pathlib import Path

import addon_utils
import bpy

MODULE = "ans_garage"


def is_link(path):
    """A symbolic link or a directory junction: removed as a link, never emptied."""
    if os.path.islink(path):
        return True
    isjunction = getattr(os.path, "isjunction", None)
    if isjunction is not None:
        return isjunction(path)
    try:
        return bool(os.lstat(path).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except (OSError, AttributeError):
        return False


def remove(target):
    """Remove the installed add-on: a link is unlinked (its source stays), a folder is deleted."""
    if is_link(target):
        try:
            os.rmdir(target)
        except OSError:
            os.unlink(target)
    elif target.is_dir():
        shutil.rmtree(target)
    elif target.exists():
        target.unlink()


def version_of(folder):
    """The add-on version in a folder's __init__.py, read without importing it."""
    tree = ast.parse((Path(folder) / "__init__.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "bl_info" for t in node.targets):
            return ".".join(map(str, ast.literal_eval(node.value)["version"]))
    raise SystemExit("No bl_info in %s" % folder)


def main(args):
    link = args[0] == "--link"
    source = Path(args[1] if link else args[0]).resolve()
    addons = Path(bpy.utils.user_resource("SCRIPTS", path="addons", create=True))
    target = addons / MODULE
    elsewhere = [m.__file__ for m in addon_utils.modules(refresh=True)
                 if m.__name__ == MODULE and Path(m.__file__).parent.resolve() not in (target.resolve(), source)]
    if elsewhere:
        raise SystemExit("An's Garage is also installed outside %s: %s. Remove that one first." % (addons, elsewhere[0]))
    before = version_of(target) if (target / "__init__.py").is_file() else None
    enabled = MODULE in bpy.context.preferences.addons
    if link:
        if not (source / "__init__.py").is_file():
            raise SystemExit("Not an add-on folder: %s" % source)
        remove(target)
        import _winapi
        _winapi.CreateJunction(str(source), str(target))
    else:
        with zipfile.ZipFile(source) as z:
            names = z.namelist()
            if not names or any(not n.startswith(MODULE + "/") or ".." in n for n in names):
                raise SystemExit("Not an An's Garage for Blender ZIP: %s" % source)
            remove(target)
            z.extractall(addons)
    if not enabled:
        # A user add-ons folder made just now (a new Blender version) isn't on Blender's module path yet.
        if str(addons) not in sys.path:
            sys.path.append(str(addons))
        addon_utils.modules_refresh()
        addon_utils.enable(MODULE, default_set=True, persistent=True)
    bpy.ops.wm.save_userpref()
    if MODULE not in bpy.context.preferences.addons:
        raise SystemExit("Installed, but Blender did not enable the add-on")
    print("INSTALLED An's Garage for Blender %s (%s) in Blender %s%s: %s" % (
        version_of(target), "linked to the source" if link else "from the ZIP", bpy.app.version_string,
        ", replacing %s" % before if before else "", target))


if __name__ == "__main__":
    try:
        main(sys.argv[sys.argv.index("--") + 1:])
    except SystemExit:
        raise
    except Exception as exc:
        # A background Blender returns 0 after a Python error: make the failure the exit code.
        import traceback
        traceback.print_exc()
        raise SystemExit("Install failed: %s" % exc)
