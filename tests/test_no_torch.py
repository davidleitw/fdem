"""The vLLM API imports and handles a request without importing PyTorch."""
import os
import subprocess
import sys
import unittest
from pathlib import Path


class NoTorchTests(unittest.TestCase):
    def test_vllm_api_imports_and_extracts_without_torch(self):
        script = r'''
import importlib.util
import sys
from pathlib import Path

class RejectTorch:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "torch" or fullname.startswith("torch."):
            raise ImportError("torch is blocked in this test")

sys.meta_path.insert(0, RejectTorch())
path = Path("tests/test_serve_vllm.py")
spec = importlib.util.spec_from_file_location("serve_vllm_fixtures", path)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)

case = module.ServeTests("test_main_warms_vllm_before_binding_and_reports_metadata")
case.setUp()
try:
    case.test_main_warms_vllm_before_binding_and_reports_metadata()
    from fdem import Extractor
    from unittest.mock import patch
    with patch.object(module.extract.AutoTokenizer, "from_pretrained", return_value=case.tokenizer):
        library = Extractor.vllm(case.model_dir, case.server.url)
    case.server.raw_output = '{"seller": "Acme"}'
    result = library.extract("Seller: Acme.", {"seller": {"type": "text"}})
    assert result["answers"] == {"seller": "Acme"}
    assert result["confidence"]["seller"] > 0
    assert result["model"]["prompt_version"] == "general-v7-en"
    assert result["usage"]["cached_tokens"] == 1
    assert "torch" not in sys.modules
finally:
    case.doCleanups()
'''
        env = os.environ | {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
        root = Path(__file__).resolve().parents[1]
        completed = subprocess.run([sys.executable, "-c", script], cwd=root, env=env,
                                   capture_output=True, text=True, timeout=60)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)


if __name__ == "__main__":
    unittest.main()
