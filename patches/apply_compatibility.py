from pathlib import Path
import json

root = Path("src/main/resources")
keep_client = {"HeldItemModelMixin", "HeldItemOwnerMixin"}
disabled = []

# Restore one visual hook at a time. HeldItemModelMixin and HeldItemOwnerMixin are the first candidates:
# it handles the custom held-rod model while all other client hooks remain off.
for config in root.glob("*.mixins.json"):
    data = json.loads(config.read_text(encoding="utf-8"))
    client_entries = data.get("client", [])
    if isinstance(client_entries, list):
        kept = [entry for entry in client_entries if entry in keep_client]
        disabled.extend(f"{config}:client:{entry}" for entry in client_entries if entry not in keep_client)
        data["client"] = kept
        config.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

# FishingHookRendererMixin is separately restored by apply_fishing_line_origin.py.
mixin_source = Path(
    "src/main/java/io/github/esclovrrivulet/creel/mixin/FishingHookRendererMixin.java"
)
if mixin_source.exists():
    mixin_source.unlink()

print("Client visual test: enabled HeldItemModelMixin and HeldItemOwnerMixin.")
print("Other disabled client mixins: " + (", ".join(disabled) if disabled else "none"))
