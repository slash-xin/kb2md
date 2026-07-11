def test_main_module_invokes_cli():
    import os
    import subprocess
    import sys

    from kb2md import __version__

    env = os.environ.copy()
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env["PYTHONPATH"] = os.path.join(project_root, "src")

    result = subprocess.run(
        [sys.executable, "-m", "kb2md", "--version"],
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0
    assert f"kb2md {__version__}" in result.stdout
