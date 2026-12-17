from pathlib import Path
import json

root = Path("src/main/resources")
removed = []

# Keep the mod's fishing gameplay, entities and items, but stop injecting into
# Minecraft's shared fishing-hook renderer. Renderer modifications are a common
# source of incompatibilities with animation, shader, camera and fishing mods.
for config in root.glob("*.mixins.json"):
    data = json.loads(config.read_text(encoding="utf-8"))
    changed = False
    for key in ("mixins", "client", "server"):
        entries = data.get(key)
        if not isinstance(entries, list):
            continue
        kept = []
        for entry in entries:
            simple_name = str(entry).rsplit(".", 1)[-1]
            if simple_name in {"FishingHookRendererMixin", "FirstPersonSwingMixin"}:
                removed.append(f"{config}:{entry}")
                changed = True
            else:
                kept.append(entry)
        data[key] = kept
    if changed:
        config.write_text(json.dumps(data, indent=2) + "\\n", encoding="utf-8")

# A source file may remain in the archive, but without a config entry it is
# never applied. Remove the generated renderer mixin to make the intent clear.
mixin_source = Path(
    "src/main/java/io/github/esclovrrivulet/creel/mixin/FishingHookRendererMixin.java"
)
if mixin_source.exists():
    mixin_source.unlink()
    removed.append(str(mixin_source))

print("Renderer compatibility pass complete.")
print("Disabled renderer injections: " + (", ".join(removed) if removed else "none found"))
