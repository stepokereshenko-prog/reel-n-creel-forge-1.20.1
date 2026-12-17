from pathlib import Path
import json

root = Path("src/main/resources")
removed = []

# Compatibility diagnostic: keep common gameplay mixins, but disable every
# client-side mixin. Client render/model/camera hooks are the most likely source
# of early conflicts with other Forge mods. Fishing gameplay classes and items
# remain enabled; custom client rendering is temporarily sacrificed.
for config in root.glob("*.mixins.json"):
    data = json.loads(config.read_text(encoding="utf-8"))
    client_entries = data.get("client", [])
    if isinstance(client_entries, list) and client_entries:
        removed.extend(f"{config}:client:{entry}" for entry in client_entries)
        data["client"] = []
        config.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

# Also remove the known renderer mixin source if it is still present.
mixin_source = Path(
    "src/main/java/io/github/esclovrrivulet/creel/mixin/FishingHookRendererMixin.java"
)
if mixin_source.exists():
    mixin_source.unlink()
    removed.append(str(mixin_source))

print("Client compatibility diagnostic complete.")
print("Disabled client mixins: " + (", ".join(removed) if removed else "none found"))
print("Common gameplay mixins were retained.")
