from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.services import WorkspaceService, CraftService

root = Path(tempfile.mkdtemp())
workspace = WorkspaceService(root)
example = Path(__file__).resolve().parent.parent / "examples/realistic/gearbox_assembly.craft"
result = workspace.import_file(example)
print("Imported:", result["id"], "libraries:", result["libraries"])
service = CraftService(workspace)
validation = service.validate(result["id"])
print("Validation:", validation)
preview = service.preview(result["id"], "gearbox_assembly")
print("Preview solids:", preview["solid_count"], "vertices:", len(preview["vertices"]))
loaded = workspace.load_examples()
print("Bundled examples loaded:", len(loaded))
assert len(loaded) >= 10
assert validation["valid"]
assert preview["solid_count"] == 2