"""claude.ai chat loads only the skill folder, so it must be self-contained."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
SKILL = PLUGIN / "skills" / "kor-hoca"


class ChatCompatibilityTests(unittest.TestCase):
    def test_skill_folder_runs_on_its_own(self):
        with tempfile.TemporaryDirectory() as temp:
            copy = Path(temp) / "kor-hoca"
            shutil.copytree(SKILL, copy)
            result = subprocess.run([sys.executable, str(copy / "scripts" / "doctor.py")],
                                    capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_skill_does_not_point_outside_itself(self):
        self.assertNotIn("CLAUDE_PLUGIN_ROOT", (SKILL / "SKILL.md").read_text(encoding="utf-8"))

    def test_reviewer_rules_match_the_agent(self):
        agent = (PLUGIN / "agents" / "blind-hoca.md").read_text(encoding="utf-8")
        copy = (SKILL / "references" / "denetci-kurallari.md").read_text(encoding="utf-8")
        self.assertEqual(agent.split("---\n", 2)[2].lstrip(), copy)


if __name__ == "__main__":
    unittest.main()
