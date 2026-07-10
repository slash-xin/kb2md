def test_main_module_invokes_cli():
    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, "-m", "kb2md", "--version"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "kb2md 0.1.0" in result.stdout
