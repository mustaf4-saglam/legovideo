"""Technical checks for the isolated Blender process."""


def new_test_scene():
    """Leave all existing objects and scenes untouched, even on accidental invocation."""
    import bpy

    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("Run these tests in a fresh background process with python3 run_tests.py.")
    scene = bpy.data.scenes.new("StudioTest")
    bpy.context.window.scene = scene
    return scene
